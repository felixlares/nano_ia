import csv
import json
import os
import random
import shutil
from collections import deque
from datetime import datetime

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim


NUM_CARACTERISTICAS_MEMORIA = 70  # Memoria episódica de 400 movimientos (50 parche 5x5 + 8 direccionales + 12 secuencia)
NUM_CARACTERISTICAS = 172 + NUM_CARACTERISTICAS_MEMORIA        # 242 entradas para Héroes (h0, h1)
NUM_CARACTERISTICAS_BESTIA = 160 + NUM_CARACTERISTICAS_MEMORIA # 230 entradas para Dragones (b0, b1)

NUM_SENALES = 4                                                # 0=Silencio, 1=α, 2=β, 3=γ
NUM_CARACTERISTICAS_COM = 13                                   # Canal acústico del compañero + señal propia
NUM_CARACTERISTICAS_HEROE_COM = NUM_CARACTERISTICAS + NUM_CARACTERISTICAS_COM        # 255 entradas
NUM_CARACTERISTICAS_BESTIA_COM = NUM_CARACTERISTICAS_BESTIA + NUM_CARACTERISTICAS_COM # 243 entradas

# Motor v3 (Tareas aleatorias + Portal trancado + Parálisis/Rescate + Fuego de dragón)
NUM_CARACTERISTICAS_MISION_HEROE = 18
NUM_CARACTERISTICAS_MISION_BESTIA = 10
NUM_CARACTERISTICAS_HEROE_V3 = NUM_CARACTERISTICAS_HEROE_COM + NUM_CARACTERISTICAS_MISION_HEROE     # 273 entradas
NUM_CARACTERISTICAS_BESTIA_V3 = NUM_CARACTERISTICAS_BESTIA_COM + NUM_CARACTERISTICAS_MISION_BESTIA  # 253 entradas
NUM_ACCIONES_BESTIA_V3 = 6  # 0..4 movimiento/esperar + 5=Aliento de Fuego (empuje)


def _extraer_memoria_400(estado, y, x, filas, columnas):
    """
    Extrae 70 características normalizadas [0, 1] a partir de la memoria episódica
    completa de los 400 movimientos del agente (sin imponer reglas externas):
      - Parche local 5x5 de frecuencia de visitas (25) y recencia de pasos (25)
      - Visitas inmediatas en Arriba/Abajo/Izq/Der (4)
      - Densidad ya visitada en cuadrantes Norte/Sur/Oeste/Este (4)
      - Última y penúltima acción en one-hot (10)
      - Ratio de casillas únicas y progreso de la partida pasos/400 (2)
    """
    visitas = estado.get("memoria_visitas")
    ultimo_paso = estado.get("memoria_ultimo_paso")
    pasos = max(0, int(estado.get("pasos_actuales", 0)))
    max_pasos = max(1.0, float(estado.get("max_pasos", 400)))

    if visitas is None or ultimo_paso is None:
        return np.zeros(NUM_CARACTERISTICAS_MEMORIA, dtype=np.float32)

    visitas = np.asarray(visitas, dtype=np.float32)
    ultimo_paso = np.asarray(ultimo_paso, dtype=np.float32)

    # 1. Parche local 5x5 de visitas y recencia (25 + 25 = 50)
    vis_pad = np.pad(visitas, pad_width=2, mode="constant", constant_values=0.0)
    ult_pad = np.pad(ultimo_paso, pad_width=2, mode="constant", constant_values=-1.0)
    parche_vis = np.clip(vis_pad[y : y + 5, x : x + 5] / 10.0, 0.0, 1.0).reshape(-1)
    parche_ult_raw = ult_pad[y : y + 5, x : x + 5]
    parche_rec = np.where(
        parche_ult_raw >= 0.0,
        np.clip(1.0 - (float(pasos) - parche_ult_raw) / max_pasos, 0.0, 1.0),
        0.0,
    ).astype(np.float32).reshape(-1)

    # 2. Visitas inmediatas en las 4 direcciones cardinales (4)
    def vis_en(nx, ny):
        if nx < 0 or nx >= columnas or ny < 0 or ny >= filas:
            return 1.0
        return float(min(visitas[ny, nx], 10.0) / 10.0)

    vis_card = np.array(
        [vis_en(x, y - 1), vis_en(x, y + 1), vis_en(x - 1, y), vis_en(x + 1, y)],
        dtype=np.float32,
    )

    # 3. Proporción de casillas ya visitadas en cada mitad del mapa respecto al agente (4)
    visitadas_bin = (visitas > 0.0)
    norte = float(visitadas_bin[:y, :].mean()) if y > 0 else 1.0
    sur = float(visitadas_bin[y + 1 :, :].mean()) if y + 1 < filas else 1.0
    oeste = float(visitadas_bin[:, :x].mean()) if x > 0 else 1.0
    este = float(visitadas_bin[:, x + 1 :].mean()) if x + 1 < columnas else 1.0
    dens_cuadrantes = np.array([norte, sur, oeste, este], dtype=np.float32)

    # 4. Últimas 2 acciones ejecutadas en one-hot (5 + 5 = 10)
    ult_acc = estado.get("ultimas_acciones", (-1, -1))
    acc_oh = np.zeros(10, dtype=np.float32)
    if 0 <= ult_acc[0] <= 4:
        acc_oh[ult_acc[0]] = 1.0
    if 0 <= ult_acc[1] <= 4:
        acc_oh[5 + ult_acc[1]] = 1.0

    # 5. Ratio de casillas únicas y progreso de la partida (2)
    unicas = float(estado.get("casillas_unicas", int(np.count_nonzero(visitadas_bin))))
    ratio_unicas = float(np.clip(unicas / float(pasos + 1), 0.0, 1.0))
    progreso = float(np.clip(float(pasos) / max_pasos, 0.0, 1.0))
    resumen = np.array([ratio_unicas, progreso], dtype=np.float32)

    return np.concatenate((parche_vis, parche_rec, vis_card, dens_cuadrantes, acc_oh, resumen))


def extraer_caracteristicas(estado):
    """
    Convierte el diccionario de estado del entorno en un vector compacto y
    normalizado (163 floats) mucho más fácil de aprender para una red neuronal.

    Respeta completamente la niebla de guerra de la Fase 3: solo usa la
    información visible dentro de `estado["mapa"]`.
    """
    mapa = np.asarray(estado["mapa"], dtype=np.int8)
    filas, columnas = mapa.shape

    pos_yo = np.argwhere(mapa == 8)
    if len(pos_yo) == 0:
        return np.zeros(NUM_CARACTERISTICAS, dtype=np.float32)

    y, x = int(pos_yo[0, 0]), int(pos_yo[0, 1])
    max_dist = float(filas + columnas)

    def vector_mas_cercano(valor):
        coords = np.argwhere(mapa == valor)
        if len(coords) == 0:
            return 0.0, 0.0, 0.0, 0.0, 0.0, 1.0
        dists = np.abs(coords[:, 0] - y) + np.abs(coords[:, 1] - x)
        idx = int(np.argmin(dists))
        ty, tx = int(coords[idx, 0]), int(coords[idx, 1])
        dx = tx - x
        dy = ty - y
        return (
            1.0,
            dx / float(columnas),
            dy / float(filas),
            float(np.sign(dx)),
            float(np.sign(dy)),
            float(dists[idx]) / max_dist,
        )

    # 1. Posición propia normalizada (2)
    pos_x_norm = x / max(1.0, float(columnas - 1))
    pos_y_norm = y / max(1.0, float(filas - 1))

    # 2. Obstáculos inmediatos en las 4 direcciones cardinales (4)
    def esta_bloqueado(nx, ny):
        if nx < 0 or nx >= columnas or ny < 0 or ny >= filas:
            return 1.0
        return 1.0 if mapa[ny, nx] == 2 else 0.0

    bloq_arriba = esta_bloqueado(x, y - 1)
    bloq_abajo = esta_bloqueado(x, y + 1)
    bloq_izq = esta_bloqueado(x - 1, y)
    bloq_der = esta_bloqueado(x + 1, y)

    # 3. Vectores relativos a elementos clave visibles (6 + 6 + 7 + 7 + 3 = 29)
    salida_feat = vector_mas_cercano(5)
    fruta_feat = vector_mas_cercano(3)

    criat_vis, cdx, cdy, csx, csy, cdist = vector_mas_cercano(4)
    peligro_inmediato = 1.0 if (criat_vis > 0.0 and (cdist * max_dist) <= 2.0) else 0.0

    # El jugador está en sombra segura si hay algún árbol (2) en su vecindario 3x3
    y0, y1 = max(0, y - 1), min(filas, y + 2)
    x0, x1 = max(0, x - 1), min(columnas, x + 2)
    en_sombra = 1.0 if np.any(mapa[y0:y1, x0:x1] == 2) else 0.0
    sombra_feat = vector_mas_cercano(1)

    riv_vis, rdx, rdy, _, _, _ = vector_mas_cercano(7)

    # 4. Estadísticas personales y contexto de fase/niebla (3)
    hp_norm = min(float(estado["hp"]), 10.0) / 10.0
    frutas_norm = min(float(estado["frutas"]), 10.0) / 10.0
    en_niebla = 1.0 if np.any(mapa == -1) else 0.0

    # 4b. Sensor de frontera de niebla en Fase 3 (7):
    #     Solo usa la memoria de casillas ya visitadas/reveladas (sin revelar nada oculto).
    if en_niebla > 0.0:
        exploradas = estado.get("exploradas_fase3") or set()
        sin_explorar = np.ones((filas, columnas), dtype=bool)
        if exploradas:
            ex_arr = np.fromiter((c for par in exploradas for c in par), dtype=np.int16).reshape(-1, 2)
            sin_explorar[ex_arr[:, 1], ex_arr[:, 0]] = False
        coords_niebla = np.argwhere(sin_explorar)
        pct_explorado = float(len(exploradas)) / float(filas * columnas)
        if len(coords_niebla) > 0:
            dists_n = np.abs(coords_niebla[:, 0] - y) + np.abs(coords_niebla[:, 1] - x)
            idx_n = int(np.argmin(dists_n))
            ny_f, nx_f = int(coords_niebla[idx_n, 0]), int(coords_niebla[idx_n, 1])
            ndx, ndy = nx_f - x, ny_f - y
            niebla_feat = (
                1.0,
                ndx / float(columnas),
                ndy / float(filas),
                float(np.sign(ndx)),
                float(np.sign(ndy)),
                float(dists_n[idx_n]) / max_dist,
                pct_explorado,
            )
        else:
            niebla_feat = (0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0)
    else:
        niebla_feat = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

    # 4c. Conciencia del ranking (2): puntuación actual y brecha respecto al récord objetivo
    pts_actual = float(estado.get("puntuacion_actual", 0.0))
    meta_ranking = float(estado.get("meta_ranking", 0.0))
    puntuacion_norm = float(np.clip(pts_actual / 1500.0, -1.0, 1.0))
    if meta_ranking > 0.0:
        brecha_ranking = float(np.clip((pts_actual - meta_ranking) / 1500.0, -1.0, 1.0))
    else:
        brecha_ranking = 0.0

    globales = np.array(
        [
            pos_x_norm,
            pos_y_norm,
            bloq_arriba,
            bloq_abajo,
            bloq_izq,
            bloq_der,
            *salida_feat,
            *fruta_feat,
            criat_vis,
            cdx,
            cdy,
            csx,
            csy,
            cdist,
            peligro_inmediato,
            en_sombra,
            *sombra_feat,
            riv_vis,
            rdx,
            rdy,
            hp_norm,
            frutas_norm,
            en_niebla,
            *niebla_feat,
            puntuacion_norm,
            brecha_ranking,
        ],
        dtype=np.float32,
    )

    # 5. Ventana local 5x5 alrededor del agente en 5 canales binarios (5 * 25 = 125)
    # Rellenamos fuera de los bordes con 2 (obstáculo sólido)
    mapa_pad = np.pad(mapa, pad_width=2, mode="constant", constant_values=2)
    parche = mapa_pad[y : y + 5, x : x + 5]

    canales_locales = np.stack(
        [
            (parche == 2),  # Paredes y árboles
            (parche == 1),  # Sombra segura
            (parche == 3),  # Frutas
            (parche == 4),  # Criaturas
            (parche == 5),  # Salida
        ],
        axis=0,
    ).astype(np.float32).reshape(-1)

    memoria_400 = _extraer_memoria_400(estado, y, x, filas, columnas)
    return np.concatenate((globales, canales_locales, memoria_400))


def extraer_caracteristicas_bestia(estado_bestia):
    """
    Convierte el estado de una bestia IA (b0, b1) en un vector compacto (160 floats)
    orientado a perseguir, coordinar encerronas y acorralar a los héroes.
    """
    mapa = np.asarray(estado_bestia["mapa"], dtype=np.int8)
    filas, columnas = mapa.shape
    max_dist = float(filas + columnas)

    pos_yo = np.argwhere(mapa == 8)
    if len(pos_yo) == 0:
        return np.zeros(NUM_CARACTERISTICAS_BESTIA, dtype=np.float32)

    y, x = int(pos_yo[0, 0]), int(pos_yo[0, 1])

    def esta_bloqueado(nx, ny):
        if nx < 0 or nx >= columnas or ny < 0 or ny >= filas:
            return 1.0
        return 1.0 if mapa[ny, nx] == 2 else 0.0

    def vector_mas_cercano(valor):
        coords = np.argwhere(mapa == valor)
        if len(coords) == 0:
            return 0.0, 0.0, 0.0, 0.0, 0.0, 1.0
        dists = np.abs(coords[:, 0] - y) + np.abs(coords[:, 1] - x)
        idx = int(np.argmin(dists))
        ty, tx = int(coords[idx, 0]), int(coords[idx, 1])
        dx, dy = tx - x, ty - y
        return (
            1.0,
            dx / float(columnas),
            dy / float(filas),
            float(np.sign(dx)),
            float(np.sign(dy)),
            float(dists[idx]) / max_dist,
        )

    # 1. Posición propia y obstáculos inmediatos (2 + 4 = 6)
    pos_x_norm = x / max(1.0, float(columnas - 1))
    pos_y_norm = y / max(1.0, float(filas - 1))
    bloqs = (
        esta_bloqueado(x, y - 1),
        esta_bloqueado(x, y + 1),
        esta_bloqueado(x - 1, y),
        esta_bloqueado(x + 1, y),
    )

    # 2. Héroes ordenados por cercanía (héroe #1: 8 floats, héroe #2: 7 floats -> 15)
    heroes = list(estado_bestia.get("heroes") or [])
    heroes.sort(key=lambda h: abs(h["x"] - x) + abs(h["y"] - y))

    if len(heroes) >= 1:
        h1 = heroes[0]
        dx1, dy1 = h1["x"] - x, h1["y"] - y
        d1 = (abs(dx1) + abs(dy1)) / max_dist
        h1_feat = (
            1.0,
            dx1 / float(columnas),
            dy1 / float(filas),
            float(np.sign(dx1)),
            float(np.sign(dy1)),
            d1,
            min(float(h1["hp"]), 2.0) / 2.0,
            1.0 if h1.get("en_sombra") else 0.0,
        )
    else:
        h1_feat = (0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0)

    if len(heroes) >= 2:
        h2 = heroes[1]
        dx2, dy2 = h2["x"] - x, h2["y"] - y
        d2 = (abs(dx2) + abs(dy2)) / max_dist
        h2_feat = (
            1.0,
            dx2 / float(columnas),
            dy2 / float(filas),
            float(np.sign(dx2)),
            float(np.sign(dy2)),
            d2,
            1.0 if h2.get("en_sombra") else 0.0,
        )
    else:
        h2_feat = (0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0)

    # 3. Compañero dragón (6) y puerta de salida (5) para coordinar encerronas
    compa_feat = vector_mas_cercano(7)
    s_vis, sdx, sdy, ssx, ssy, _ = vector_mas_cercano(5)
    salida_feat = (s_vis, sdx, sdy, ssx, ssy)

    # 4. Contexto global (3)
    fase_norm = float(estado_bestia.get("fase_juego", 1)) / 3.0
    total_h = max(1, int(estado_bestia.get("num_heroes_total", 2)))
    ratio_vivos = float(len(heroes)) / float(total_h)
    pts_norm = float(np.clip(float(estado_bestia.get("puntuacion_actual", 0.0)) / 1500.0, -1.0, 1.0))

    globales = np.array(
        [
            pos_x_norm,
            pos_y_norm,
            *bloqs,
            *h1_feat,
            *h2_feat,
            *compa_feat,
            *salida_feat,
            fase_norm,
            ratio_vivos,
            pts_norm,
        ],
        dtype=np.float32,
    )

    # 5. Ventana local 5x5 en 5 canales binarios (125)
    mapa_pad = np.pad(mapa, pad_width=2, mode="constant", constant_values=2)
    parche = mapa_pad[y : y + 5, x : x + 5]
    canales_locales = np.stack(
        [
            (parche == 2),  # Paredes y árboles
            (parche == 1),  # Sombra segura (donde el héroe no recibe daño)
            (parche == 9),  # Héroes vivos
            (parche == 7),  # Compañero dragón
            (parche == 5),  # Salida
        ],
        axis=0,
    ).astype(np.float32).reshape(-1)

    memoria_400 = _extraer_memoria_400(estado_bestia, y, x, filas, columnas)
    return np.concatenate((globales, canales_locales, memoria_400))


def _extraer_comunicacion(estado):
    """
    Extrae 13 características normalizadas del canal de comunicación del equipo:
      - ping_activo (1)
      - símbolo oído en one-hot para α, β, γ (3)
      - recencia del eco [0, 1] (1)
      - dirección/distancia relativa desde donde vino el ping: dx, dy, sign(dx), sign(dy), dist (5)
      - mi última señal emitida en one-hot para α, β, γ (3)
    """
    com = estado.get("comunicacion") or {}
    mapa = np.asarray(estado["mapa"], dtype=np.int8)
    filas, columnas = mapa.shape
    max_dist = float(filas + columnas)

    pos_yo = np.argwhere(mapa == 8)
    vec = np.zeros(NUM_CARACTERISTICAS_COM, dtype=np.float32)
    vec[9] = 1.0  # dist por defecto = 1.0 cuando no hay ping activo

    if len(pos_yo) > 0 and com.get("ping_activo"):
        y, x = int(pos_yo[0, 0]), int(pos_yo[0, 1])
        sim = int(com.get("simbolo", 0))
        if 1 <= sim <= 3:
            vec[0] = 1.0
            vec[sim] = 1.0  # índices 1, 2, 3 -> α, β, γ
            vec[4] = float(np.clip(com.get("recencia", 0.0), 0.0, 1.0))
            dx = int(com.get("x", x)) - x
            dy = int(com.get("y", y)) - y
            dist = abs(dx) + abs(dy)
            vec[5] = dx / float(columnas)
            vec[6] = dy / float(filas)
            vec[7] = float(np.sign(dx))
            vec[8] = float(np.sign(dy))
            vec[9] = float(dist) / max_dist

    mi_sen = int(com.get("mi_ultima_senal", 0))
    if 1 <= mi_sen <= 3:
        vec[9 + mi_sen] = 1.0  # índices 10, 11, 12 -> α, β, γ

    return vec


def extraer_caracteristicas_com(estado):
    """Vector de 255 floats para Héroes con comunicación emergente (242 base + 13 canal)."""
    return np.concatenate((extraer_caracteristicas(estado), _extraer_comunicacion(estado)))


def extraer_caracteristicas_bestia_com(estado_bestia):
    """Vector de 243 floats para Dragones con comunicación emergente (230 base + 13 canal)."""
    return np.concatenate((extraer_caracteristicas_bestia(estado_bestia), _extraer_comunicacion(estado_bestia)))


def _extraer_mision_heroe(estado):
    """
    Extrae 18 características de Motor v3 para Héroes:
      - salida_abierta (1), progreso_tareas (1), falta_frutas/switch/gemas (3)
      - vector objetivo de tarea más cercano: existe, dx, dy, sign(dx), sign(dy), dist (6)
      - yo_paralizado (1)
      - vector compañero paralizado visible: existe, dx, dy, sign(dx), sign(dy), dist (6)
    """
    vec = np.zeros(NUM_CARACTERISTICAS_MISION_HEROE, dtype=np.float32)
    vec[10] = 1.0  # dist por defecto objetivo tarea = 1.0
    vec[17] = 1.0  # dist por defecto compañero paralizado = 1.0

    mis = estado.get("mision") or {}
    if not mis.get("activa"):
        vec[0] = 1.0
        vec[1] = 1.0
        return vec

    mapa = np.asarray(estado["mapa"], dtype=np.int8)
    filas, columnas = mapa.shape
    max_dist = float(filas + columnas)
    pos_yo = np.argwhere(mapa == 8)
    if len(pos_yo) == 0:
        return vec
    y, x = int(pos_yo[0, 0]), int(pos_yo[0, 1])

    vec[0] = 1.0 if mis.get("salida_abierta", True) else 0.0
    vec[1] = float(np.clip(mis.get("progreso_tareas", 1.0), 0.0, 1.0))
    vec[2] = 1.0 if mis.get("falta_frutas") else 0.0
    vec[3] = 1.0 if mis.get("falta_switch") else 0.0
    vec[4] = 1.0 if mis.get("falta_gemas") else 0.0

    obj = mis.get("objetivo_tarea")
    if obj is not None:
        ox, oy = int(obj[0]), int(obj[1])
        dx, dy = ox - x, oy - y
        vec[5] = 1.0
        vec[6] = dx / float(columnas)
        vec[7] = dy / float(filas)
        vec[8] = float(np.sign(dx))
        vec[9] = float(np.sign(dy))
        vec[10] = float(abs(dx) + abs(dy)) / max_dist

    vec[11] = 1.0 if mis.get("yo_paralizado") else 0.0

    compa_par = mis.get("compa_paralizado")
    if compa_par is not None:
        px, py = int(compa_par[0]), int(compa_par[1])
        dxp, dyp = px - x, py - y
        vec[12] = 1.0
        vec[13] = dxp / float(columnas)
        vec[14] = dyp / float(filas)
        vec[15] = float(np.sign(dxp))
        vec[16] = float(np.sign(dyp))
        vec[17] = float(abs(dxp) + abs(dyp)) / max_dist

    return vec


def _extraer_mision_bestia(estado_bestia):
    """
    Extrae 10 características de Motor v3 para Dragones:
      - fuego_listo (1), fuego_cooldown_norm (1)
      - heroe_en_linea (1), heroe_en_linea_sombra (1), heroe_en_linea_salida (1)
      - salida_abierta (1)
      - hay_paralizado (1), paralizado_dx (1), paralizado_dy (1), paralizado_dist (1)
    """
    vec = np.zeros(NUM_CARACTERISTICAS_MISION_BESTIA, dtype=np.float32)
    vec[9] = 1.0  # dist por defecto a paralizado = 1.0

    mis = estado_bestia.get("mision") or {}
    if not mis.get("activa"):
        vec[5] = 1.0
        return vec

    mapa = np.asarray(estado_bestia["mapa"], dtype=np.int8)
    filas, columnas = mapa.shape
    max_dist = float(filas + columnas)
    pos_yo = np.argwhere(mapa == 8)
    if len(pos_yo) == 0:
        return vec
    y, x = int(pos_yo[0, 0]), int(pos_yo[0, 1])

    cd = int(mis.get("fuego_cooldown", 0))
    cd_max = max(1, int(mis.get("fuego_cooldown_max", 6)))
    vec[0] = 1.0 if cd <= 0 else 0.0
    vec[1] = float(np.clip(cd / float(cd_max), 0.0, 1.0))
    vec[2] = 1.0 if mis.get("heroe_en_linea") else 0.0
    vec[3] = 1.0 if mis.get("heroe_en_linea_sombra") else 0.0
    vec[4] = 1.0 if mis.get("heroe_en_linea_salida") else 0.0
    vec[5] = 1.0 if mis.get("salida_abierta", True) else 0.0

    pars = mis.get("paralizados") or []
    if pars:
        p0 = min(pars, key=lambda p: abs(p["x"] - x) + abs(p["y"] - y))
        dx, dy = int(p0["x"]) - x, int(p0["y"]) - y
        vec[6] = 1.0
        vec[7] = dx / float(columnas)
        vec[8] = dy / float(filas)
        vec[9] = float(abs(dx) + abs(dy)) / max_dist

    return vec


def extraer_caracteristicas_v3(estado):
    """Vector de 273 floats para Héroes v3 (255 COM + 18 Misión/Parálisis)."""
    return np.concatenate((extraer_caracteristicas_com(estado), _extraer_mision_heroe(estado)))


def extraer_caracteristicas_bestia_v3(estado_bestia):
    """Vector de 253 floats para Dragones v3 (243 COM + 10 Fuego/Táctica)."""
    return np.concatenate((extraer_caracteristicas_bestia_com(estado_bestia), _extraer_mision_bestia(estado_bestia)))


class RedNeuronalNano(nn.Module):
    def __init__(self, num_entradas=NUM_CARACTERISTICAS, num_acciones=5):
        super(RedNeuronalNano, self).__init__()

        self.capa_entrada = nn.Linear(num_entradas, 256)
        self.capa_oculta_1 = nn.Linear(256, 128)
        self.capa_oculta_2 = nn.Linear(128, 64)
        self.capa_salida = nn.Linear(64, num_acciones)

    def forward(self, caracteristicas):
        """Propaga el vector de características a través de la red Q."""
        x = F.relu(self.capa_entrada(caracteristicas))
        x = F.relu(self.capa_oculta_1(x))
        x = F.relu(self.capa_oculta_2(x))
        return self.capa_salida(x)


class AgenteIA:
    def __init__(self, id_agente, reiniciar_historial=False, num_entradas=NUM_CARACTERISTICAS, prefijo="heroe"):
        if isinstance(id_agente, int) and prefijo == "heroe":
            self.id_agente = f"h{id_agente}"
        else:
            self.id_agente = str(id_agente)
        self.prefijo = prefijo
        self.red = RedNeuronalNano(num_entradas=num_entradas)

        # Red Objetivo (Target Network) para estabilizar los valores Q futuros
        self.red_objetivo = RedNeuronalNano(num_entradas=num_entradas)
        self.red_objetivo.load_state_dict(self.red.state_dict())
        self.red_objetivo.eval()

        # --- CARPETA DE GUARDADO ---
        self.carpeta_modelos = "cerebros_guardados"
        os.makedirs(self.carpeta_modelos, exist_ok=True)

        # --- PARÁMETROS DE APRENDIZAJE (Double DQN) ---
        self.epsilon = 1.0
        self.epsilon_minimo = 0.05
        self.decaimiento = 0.995
        self.gamma = 0.95  # Horizonte más amplio para rutas largas hacia la salida

        self.tasa_aprendizaje = 0.0005
        self.optimizador = optim.Adam(self.red.parameters(), lr=self.tasa_aprendizaje)
        self.criterio = nn.SmoothL1Loss()  # Huber Loss: robusto ante recompensas grandes (+1000)

        # Experience Replay Buffer y frecuencias de actualización
        self.memoria = deque(maxlen=20000)
        self.batch_size = 64
        self.tamano_minimo_memoria = 256
        self.frecuencia_entrenamiento = 4
        self.frecuencia_target = 200
        self.escala_recompensa = 20.0
        self.pasos_totales = 0
        self.actualizaciones = 0

        # Archivos de guardado
        self.archivo_historial = f"{self.carpeta_modelos}/historial_{self.prefijo}_{self.id_agente}.csv"

        if reiniciar_historial or not os.path.exists(self.archivo_historial):
            self.iniciar_nuevo_historial()

    def _extraer(self, estado):
        return extraer_caracteristicas(estado)

    def _nombre_archivo_final(self):
        return f"cerebro_{self.prefijo}_{self.id_agente}_final.pth"

    def iniciar_nuevo_historial(self):
        """Crea o limpia el archivo CSV del agente para una nueva sesión de entrenamiento."""
        with open(self.archivo_historial, mode="w", newline="") as archivo:
            writer = csv.writer(archivo)
            writer.writerow(["Partida", "Puntuacion_Total", "Victoria", "Epsilon"])

    def tomar_decision(self, estado):
        # 1. EXPLORACIÓN
        if random.random() < self.epsilon:
            return random.randint(0, 4)

        # 2. EXPLOTACIÓN
        caracteristicas = self._extraer(estado)
        entrada_tensor = torch.from_numpy(caracteristicas).unsqueeze(0)

        with torch.no_grad():
            valores_acciones = self.red(entrada_tensor)

        return int(torch.argmax(valores_acciones, dim=1).item())

    def guardar_memoria(self, nombre_archivo=None):
        if nombre_archivo is None:
            nombre_archivo = self._nombre_archivo_final()

        ruta_completa = os.path.join(self.carpeta_modelos, nombre_archivo)
        torch.save(self.red.state_dict(), ruta_completa)

    def respaldar_memoria(self, nombre_archivo=None):
        """Respalda el cerebro actual con fecha/hora antes de sobrescribirlo en un nuevo entrenamiento."""
        if nombre_archivo is None:
            nombre_archivo = self._nombre_archivo_final()

        ruta_actual = os.path.join(self.carpeta_modelos, nombre_archivo)
        if not os.path.exists(ruta_actual):
            return None

        carpeta_respaldos = os.path.join(self.carpeta_modelos, "respaldos")
        os.makedirs(carpeta_respaldos, exist_ok=True)

        base, ext = os.path.splitext(nombre_archivo)
        marca_tiempo = datetime.now().strftime("%Y%m%d_%H%M%S")
        ruta_respaldo = os.path.join(carpeta_respaldos, f"{base}_{marca_tiempo}{ext}")
        shutil.copy2(ruta_actual, ruta_respaldo)
        print(f"[*] Respaldo guardado: {ruta_respaldo}")
        return ruta_respaldo

    def configurar_decaimiento(self, total_episodios, fraccion_objetivo=0.8):
        """Ajusta el decaimiento de epsilon para alcanzar epsilon_minimo hacia el 80% del entrenamiento."""
        pasos = max(1, int(total_episodios * fraccion_objetivo))
        ratio = self.epsilon_minimo / max(self.epsilon, 1e-6)
        self.decaimiento = min(0.999, max(0.5, ratio ** (1.0 / pasos)))

    def cargar_memoria(self, nombre_archivo=None, modo_exhibicion=True):
        if nombre_archivo is None:
            nombre_archivo = self._nombre_archivo_final()

        ruta_completa = os.path.join(self.carpeta_modelos, nombre_archivo)
        if not os.path.exists(ruta_completa):
            print(f"[!] ERROR: No se encontró {ruta_completa}")
            return False

        try:
            pesos = torch.load(ruta_completa, weights_only=True)
            self.red.load_state_dict(pesos)
            self.red_objetivo.load_state_dict(self.red.state_dict())
            if modo_exhibicion:
                self.epsilon = 0.0
            print(f"[*] Cerebro cargado: {ruta_completa}")
            return True
        except RuntimeError:
            print(
                f"[!] AVISO: {ruta_completa} pertenece a una arquitectura anterior "
                f"y no es compatible con el nuevo cerebro DQN. Se iniciará con pesos nuevos."
            )
            return False

    def aprender(self, estado, accion, recompensa, estado_siguiente, terminado):
        """
        Guarda la experiencia en el Replay Buffer y entrena por mini-batches
        usando Double DQN + Target Network + Huber Loss.
        """
        feat_actual = self._extraer(estado)
        feat_sig = self._extraer(estado_siguiente)
        recompensa_esc = float(recompensa) / self.escala_recompensa

        self.memoria.append(
            (feat_actual, int(accion), recompensa_esc, feat_sig, 1.0 if terminado else 0.0)
        )
        self.pasos_totales += 1

        if (
            len(self.memoria) < self.tamano_minimo_memoria
            or self.pasos_totales % self.frecuencia_entrenamiento != 0
        ):
            return

        # 1. Muestrear un mini-batch aleatorio para romper la correlación temporal
        lote = random.sample(self.memoria, self.batch_size)
        estados_np, acciones_t, recompensas_t, estados_sig_np, terminados_t = zip(*lote)

        estados_tensor = torch.from_numpy(np.asarray(estados_np, dtype=np.float32))
        acciones_tensor = torch.tensor(acciones_t, dtype=torch.long).unsqueeze(1)
        recompensas_tensor = torch.tensor(recompensas_t, dtype=torch.float32)
        estados_sig_tensor = torch.from_numpy(np.asarray(estados_sig_np, dtype=np.float32))
        terminados_tensor = torch.tensor(terminados_t, dtype=torch.float32)

        # 2. Predicción Q(s, a) de la red principal
        q_actuales = self.red(estados_tensor).gather(1, acciones_tensor).squeeze(1)

        # 3. Objetivo Double DQN:
        #    - La red principal elige la mejor acción futura a*
        #    - La red objetivo evalúa Q_target(s', a*)
        with torch.no_grad():
            mejores_acciones_sig = self.red(estados_sig_tensor).argmax(dim=1, keepdim=True)
            q_futuros = self.red_objetivo(estados_sig_tensor).gather(1, mejores_acciones_sig).squeeze(1)
            q_objetivo = recompensas_tensor + (1.0 - terminados_tensor) * self.gamma * q_futuros

        # 4. Retropropagación con Huber Loss y gradient clipping
        perdida = self.criterio(q_actuales, q_objetivo)
        self.optimizador.zero_grad()
        perdida.backward()
        torch.nn.utils.clip_grad_norm_(self.red.parameters(), max_norm=10.0)
        self.optimizador.step()

        self.actualizaciones += 1

        # 5. Sincronizar Target Network periódicamente
        if self.actualizaciones % self.frecuencia_target == 0:
            self.red_objetivo.load_state_dict(self.red.state_dict())

    def reducir_epsilon(self):
        """Llamado al final de cada partida para reducir la aleatoriedad."""
        if self.epsilon > self.epsilon_minimo:
            self.epsilon = max(self.epsilon_minimo, self.epsilon * self.decaimiento)

    def registrar_partida(self, numero_partida, puntuacion_total, victoria):
        """Guarda las métricas en el archivo CSV y ajusta el epsilon."""
        with open(self.archivo_historial, mode="a", newline="") as archivo:
            writer = csv.writer(archivo)
            writer.writerow([numero_partida, round(puntuacion_total, 1), victoria, round(self.epsilon, 3)])

        self.reducir_epsilon()


class AgenteBestia(AgenteIA):
    """
    Agente IA cazador (dragones b0, b1). Comparte el motor Double DQN de AgenteIA
    pero usa sensores orientados a perseguir, coordinar encerronas y eliminar héroes.
    """

    def __init__(self, id_bestia, reiniciar_historial=False):
        etiqueta = id_bestia if isinstance(id_bestia, str) else f"b{id_bestia}"
        super().__init__(
            id_agente=etiqueta,
            reiniciar_historial=reiniciar_historial,
            num_entradas=NUM_CARACTERISTICAS_BESTIA,
            prefijo="bestia",
        )

    def _extraer(self, estado):
        return extraer_caracteristicas_bestia(estado)

    def _nombre_archivo_final(self):
        return f"cerebro_bestia_{self.id_agente}_final.pth"


class RedNeuronalNanoCom(nn.Module):
    """
    Red de doble cabeza (RIAL - Reinforced Inter-Agent Learning):
    comparte el tronco perceptivo y decide simultáneamente:
      - `capa_salida`: Q-valores de movimiento (5 acciones)
      - `capa_senal`:  Q-valores de señal acústica (4 símbolos: Silencio, α, β, γ)
    """

    def __init__(self, num_entradas=NUM_CARACTERISTICAS_HEROE_COM, num_acciones=5, num_senales=NUM_SENALES):
        super(RedNeuronalNanoCom, self).__init__()
        self.num_entradas = num_entradas
        self.num_acciones = num_acciones
        self.num_senales = num_senales

        self.capa_entrada = nn.Linear(num_entradas, 256)
        self.capa_oculta_1 = nn.Linear(256, 128)
        self.capa_oculta_2 = nn.Linear(128, 64)
        self.capa_salida = nn.Linear(64, num_acciones)
        self.capa_senal = nn.Linear(64, num_senales)

    def forward(self, caracteristicas):
        """Devuelve (q_movimiento, q_senal)."""
        x = F.relu(self.capa_entrada(caracteristicas))
        x = F.relu(self.capa_oculta_1(x))
        x = F.relu(self.capa_oculta_2(x))
        return self.capa_salida(x), self.capa_senal(x)


class AgenteIACom(AgenteIA):
    """
    Agente Double DQN de doble cabeza (movimiento + señal) para comunicación emergente.
    Guarda sus cerebros en `cerebros_guardados_com/` para no sobrescribir los modelos base
    y soporta transferir/heredar los pesos de un cerebro ya entrenado (`heredar_cerebro_base`).
    """

    def __init__(
        self,
        id_agente,
        reiniciar_historial=False,
        num_entradas=NUM_CARACTERISTICAS_HEROE_COM,
        num_acciones=5,
        prefijo="heroe",
        carpeta_modelos="cerebros_guardados_com",
    ):
        if isinstance(id_agente, int) and prefijo == "heroe":
            self.id_agente = f"h{id_agente}"
        else:
            self.id_agente = str(id_agente)
        self.prefijo = prefijo
        self.num_entradas = num_entradas
        self.num_acciones = num_acciones
        self.red = RedNeuronalNanoCom(num_entradas=num_entradas, num_acciones=num_acciones)

        self.red_objetivo = RedNeuronalNanoCom(num_entradas=num_entradas, num_acciones=num_acciones)
        self.red_objetivo.load_state_dict(self.red.state_dict())
        self.red_objetivo.eval()

        self.carpeta_modelos = carpeta_modelos
        os.makedirs(self.carpeta_modelos, exist_ok=True)

        # Parámetros Double DQN con exploración independiente para movimiento y señal
        self.epsilon = 1.0
        self.epsilon_minimo = 0.05
        self.decaimiento = 0.995

        self.epsilon_senal = 1.0
        self.epsilon_senal_minimo = 0.05
        self.decaimiento_senal = 0.995

        self.gamma = 0.95
        self.tasa_aprendizaje = 0.0005
        self.optimizador = optim.Adam(self.red.parameters(), lr=self.tasa_aprendizaje)
        self.criterio = nn.SmoothL1Loss()

        self.memoria = deque(maxlen=25000)
        self.batch_size = 64
        self.tamano_minimo_memoria = 256
        self.frecuencia_entrenamiento = 4
        self.frecuencia_target = 200
        self.escala_recompensa = 20.0
        self.pasos_totales = 0
        self.actualizaciones = 0

        self.archivo_historial = f"{self.carpeta_modelos}/historial_{self.prefijo}_{self.id_agente}.csv"
        if reiniciar_historial or not os.path.exists(self.archivo_historial):
            self.iniciar_nuevo_historial()

    def _extraer(self, estado):
        return extraer_caracteristicas_com(estado)

    def iniciar_nuevo_historial(self):
        with open(self.archivo_historial, mode="w", newline="") as archivo:
            writer = csv.writer(archivo)
            writer.writerow(["Partida", "Puntuacion_Total", "Victoria", "Epsilon", "Epsilon_Senal"])

    def configurar_decaimiento(self, total_episodios, fraccion_objetivo=0.8):
        pasos = max(1, int(total_episodios * fraccion_objetivo))
        ratio_mov = self.epsilon_minimo / max(self.epsilon, 1e-6)
        self.decaimiento = min(0.999, max(0.5, ratio_mov ** (1.0 / pasos)))
        ratio_sen = self.epsilon_senal_minimo / max(self.epsilon_senal, 1e-6)
        self.decaimiento_senal = min(0.999, max(0.5, ratio_sen ** (1.0 / pasos)))

    def heredar_cerebro_base(self, ruta_pth, epsilon_mov_inicial=0.35, epsilon_sen_inicial=1.0):
        """
        Warm-start: transfiere los pesos de un cerebro base (sin comunicación, 242 o 230 entradas)
        hacia la arquitectura de doble cabeza, inicializando las 13 entradas nuevas de comunicación
        y la cabeza `capa_senal` con pesos pequeños para aprender lenguaje sin olvidar cómo jugar.
        """
        if not ruta_pth or not os.path.exists(ruta_pth):
            return False

        try:
            pesos_base = torch.load(ruta_pth, weights_only=True, map_location="cpu")
        except Exception as exc:
            print(f"[!] No se pudo leer cerebro base {ruta_pth}: {exc}")
            return False

        w_in_base = pesos_base.get("capa_entrada.weight")
        if w_in_base is None:
            return False

        entradas_base = int(w_in_base.shape[1])
        esperadas_base = self.num_entradas - NUM_CARACTERISTICAS_COM
        if entradas_base != esperadas_base:
            print(
                f"[!] {ruta_pth} tiene {entradas_base} entradas (esperadas {esperadas_base} para warm-start)."
            )
            return False

        with torch.no_grad():
            # Copiar columnas base y dejar las 13 nuevas columnas de comunicación casi en cero
            self.red.capa_entrada.weight[:, :entradas_base].copy_(w_in_base)
            nn.init.normal_(self.red.capa_entrada.weight[:, entradas_base:], mean=0.0, std=0.02)
            self.red.capa_entrada.bias.copy_(pesos_base["capa_entrada.bias"])

            self.red.capa_oculta_1.weight.copy_(pesos_base["capa_oculta_1.weight"])
            self.red.capa_oculta_1.bias.copy_(pesos_base["capa_oculta_1.bias"])
            self.red.capa_oculta_2.weight.copy_(pesos_base["capa_oculta_2.weight"])
            self.red.capa_oculta_2.bias.copy_(pesos_base["capa_oculta_2.bias"])
            self.red.capa_salida.weight.copy_(pesos_base["capa_salida.weight"])
            self.red.capa_salida.bias.copy_(pesos_base["capa_salida.bias"])

            # Cabeza de señal inicializada suavemente para explorar el vocabulario
            nn.init.normal_(self.red.capa_senal.weight, mean=0.0, std=0.02)
            nn.init.zeros_(self.red.capa_senal.bias)

        self.red_objetivo.load_state_dict(self.red.state_dict())
        self.epsilon = float(epsilon_mov_inicial)
        self.epsilon_senal = float(epsilon_sen_inicial)
        print(f"[*] Warm-start aplicado a {self.id_agente} desde {ruta_pth}")
        return True

    def cargar_memoria(self, nombre_archivo=None, modo_exhibicion=True):
        ok = super().cargar_memoria(nombre_archivo=nombre_archivo, modo_exhibicion=modo_exhibicion)
        if ok and modo_exhibicion:
            self.epsilon_senal = 0.0
        return ok

    def tomar_decision(self, estado):
        """Devuelve (accion_movimiento, senal) usando exploración independiente por cabeza."""
        explorar_mov = random.random() < self.epsilon
        explorar_sen = random.random() < self.epsilon_senal

        if explorar_mov and explorar_sen:
            return random.randint(0, self.num_acciones - 1), random.randint(0, NUM_SENALES - 1)

        caracteristicas = self._extraer(estado)
        entrada_tensor = torch.from_numpy(caracteristicas).unsqueeze(0)
        with torch.no_grad():
            q_mov, q_sen = self.red(entrada_tensor)

        accion_mov = (
            random.randint(0, self.num_acciones - 1)
            if explorar_mov
            else int(torch.argmax(q_mov, dim=1).item())
        )
        senal = random.randint(0, NUM_SENALES - 1) if explorar_sen else int(torch.argmax(q_sen, dim=1).item())
        return accion_mov, senal

    def aprender(self, estado, accion_mov, senal, recompensa, estado_siguiente, terminado):
        """Double DQN conjunto (RIAL) para cabeza de movimiento y cabeza de señal."""
        feat_actual = self._extraer(estado)
        feat_sig = self._extraer(estado_siguiente)
        recompensa_esc = float(recompensa) / self.escala_recompensa

        self.memoria.append(
            (feat_actual, int(accion_mov), int(senal), recompensa_esc, feat_sig, 1.0 if terminado else 0.0)
        )
        self.pasos_totales += 1

        if (
            len(self.memoria) < self.tamano_minimo_memoria
            or self.pasos_totales % self.frecuencia_entrenamiento != 0
        ):
            return

        lote = random.sample(self.memoria, self.batch_size)
        estados_np, accs_mov_t, accs_sen_t, recompensas_t, estados_sig_np, terminados_t = zip(*lote)

        estados_tensor = torch.from_numpy(np.asarray(estados_np, dtype=np.float32))
        mov_tensor = torch.tensor(accs_mov_t, dtype=torch.long).unsqueeze(1)
        sen_tensor = torch.tensor(accs_sen_t, dtype=torch.long).unsqueeze(1)
        recompensas_tensor = torch.tensor(recompensas_t, dtype=torch.float32)
        estados_sig_tensor = torch.from_numpy(np.asarray(estados_sig_np, dtype=np.float32))
        terminados_tensor = torch.tensor(terminados_t, dtype=torch.float32)

        q_mov_all, q_sen_all = self.red(estados_tensor)
        q_mov_act = q_mov_all.gather(1, mov_tensor).squeeze(1)
        q_sen_act = q_sen_all.gather(1, sen_tensor).squeeze(1)

        with torch.no_grad():
            q_mov_sig_online, q_sen_sig_online = self.red(estados_sig_tensor)
            mejor_mov_sig = q_mov_sig_online.argmax(dim=1, keepdim=True)
            mejor_sen_sig = q_sen_sig_online.argmax(dim=1, keepdim=True)

            q_mov_sig_target, q_sen_sig_target = self.red_objetivo(estados_sig_tensor)
            q_mov_fut = q_mov_sig_target.gather(1, mejor_mov_sig).squeeze(1)
            q_sen_fut = q_sen_sig_target.gather(1, mejor_sen_sig).squeeze(1)

            objetivo_mov = recompensas_tensor + (1.0 - terminados_tensor) * self.gamma * q_mov_fut
            objetivo_sen = recompensas_tensor + (1.0 - terminados_tensor) * self.gamma * q_sen_fut

        perdida = self.criterio(q_mov_act, objetivo_mov) + self.criterio(q_sen_act, objetivo_sen)
        self.optimizador.zero_grad()
        perdida.backward()
        torch.nn.utils.clip_grad_norm_(self.red.parameters(), max_norm=10.0)
        self.optimizador.step()

        self.actualizaciones += 1
        if self.actualizaciones % self.frecuencia_target == 0:
            self.red_objetivo.load_state_dict(self.red.state_dict())

    def reducir_epsilon(self):
        super().reducir_epsilon()
        if self.epsilon_senal > self.epsilon_senal_minimo:
            self.epsilon_senal = max(self.epsilon_senal_minimo, self.epsilon_senal * self.decaimiento_senal)

    def registrar_partida(self, numero_partida, puntuacion_total, victoria):
        with open(self.archivo_historial, mode="a", newline="") as archivo:
            writer = csv.writer(archivo)
            writer.writerow(
                [
                    numero_partida,
                    round(puntuacion_total, 1),
                    victoria,
                    round(self.epsilon, 3),
                    round(self.epsilon_senal, 3),
                ]
            )
        self.reducir_epsilon()


class AgenteBestiaCom(AgenteIACom):
    """Dragón IA (b0, b1) con canal de comunicación emergente de doble cabeza."""

    def __init__(self, id_bestia, reiniciar_historial=False, carpeta_modelos="cerebros_guardados_com"):
        etiqueta = id_bestia if isinstance(id_bestia, str) else f"b{id_bestia}"
        super().__init__(
            id_agente=etiqueta,
            reiniciar_historial=reiniciar_historial,
            num_entradas=NUM_CARACTERISTICAS_BESTIA_COM,
            prefijo="bestia",
            carpeta_modelos=carpeta_modelos,
        )

    def _extraer(self, estado):
        return extraer_caracteristicas_bestia_com(estado)

    def _nombre_archivo_final(self):
        return f"cerebro_bestia_{self.id_agente}_final.pth"


class AgenteIAV3(AgenteIACom):
    """Héroe IA v3 (273 entradas, 5 mov + 4 señales): Tareas, Portal trancado, Parálisis/Rescate y Lenguaje."""

    def __init__(self, id_agente, reiniciar_historial=False, carpeta_modelos="cerebros_guardados_v3"):
        super().__init__(
            id_agente=id_agente,
            reiniciar_historial=reiniciar_historial,
            num_entradas=NUM_CARACTERISTICAS_HEROE_V3,
            num_acciones=5,
            prefijo="heroe",
            carpeta_modelos=carpeta_modelos,
        )

    def _extraer(self, estado):
        return extraer_caracteristicas_v3(estado)

    def heredar_cerebro_previo(self, ruta_pth, epsilon_mov_inicial=0.40, epsilon_sen_inicial=0.65):
        """Warm-start flexible desde un cerebro COM (255 entradas) o base (242 entradas)."""
        if not ruta_pth or not os.path.exists(ruta_pth):
            return False
        try:
            pesos = torch.load(ruta_pth, weights_only=True, map_location="cpu")
        except Exception as exc:
            print(f"[!] No se pudo leer cerebro previo {ruta_pth}: {exc}")
            return False

        w_in = pesos.get("capa_entrada.weight")
        if w_in is None:
            return False
        in_prev = int(w_in.shape[1])
        if in_prev > self.num_entradas:
            return False

        with torch.no_grad():
            self.red.capa_entrada.weight[:, :in_prev].copy_(w_in)
            if in_prev < self.num_entradas:
                nn.init.normal_(self.red.capa_entrada.weight[:, in_prev:], mean=0.0, std=0.02)
            self.red.capa_entrada.bias.copy_(pesos["capa_entrada.bias"])
            self.red.capa_oculta_1.weight.copy_(pesos["capa_oculta_1.weight"])
            self.red.capa_oculta_1.bias.copy_(pesos["capa_oculta_1.bias"])
            self.red.capa_oculta_2.weight.copy_(pesos["capa_oculta_2.weight"])
            self.red.capa_oculta_2.bias.copy_(pesos["capa_oculta_2.bias"])

            out_prev = int(pesos["capa_salida.weight"].shape[0])
            n_cop = min(out_prev, self.num_acciones)
            self.red.capa_salida.weight[:n_cop].copy_(pesos["capa_salida.weight"][:n_cop])
            self.red.capa_salida.bias[:n_cop].copy_(pesos["capa_salida.bias"][:n_cop])
            if n_cop < self.num_acciones:
                nn.init.normal_(self.red.capa_salida.weight[n_cop:], mean=0.0, std=0.02)
                nn.init.zeros_(self.red.capa_salida.bias[n_cop:])

            if "capa_senal.weight" in pesos:
                self.red.capa_senal.weight.copy_(pesos["capa_senal.weight"])
                self.red.capa_senal.bias.copy_(pesos["capa_senal.bias"])
            else:
                nn.init.normal_(self.red.capa_senal.weight, mean=0.0, std=0.02)
                nn.init.zeros_(self.red.capa_senal.bias)

        self.red_objetivo.load_state_dict(self.red.state_dict())
        self.epsilon = float(epsilon_mov_inicial)
        self.epsilon_senal = float(epsilon_sen_inicial)
        print(f"[*] Warm-start v3 aplicado a {self.id_agente} desde {ruta_pth} ({in_prev}->{self.num_entradas} in)")
        return True


class AgenteBestiaV3(AgenteIAV3):
    """Dragón IA v3 (253 entradas, 6 acciones incl. Fuego + 4 señales Ω/Ψ/Δ)."""

    def __init__(self, id_bestia, reiniciar_historial=False, carpeta_modelos="cerebros_guardados_v3"):
        etiqueta = id_bestia if isinstance(id_bestia, str) else f"b{id_bestia}"
        AgenteIACom.__init__(
            self,
            id_agente=etiqueta,
            reiniciar_historial=reiniciar_historial,
            num_entradas=NUM_CARACTERISTICAS_BESTIA_V3,
            num_acciones=NUM_ACCIONES_BESTIA_V3,
            prefijo="bestia",
            carpeta_modelos=carpeta_modelos,
        )

    def _extraer(self, estado):
        return extraer_caracteristicas_bestia_v3(estado)

    def _nombre_archivo_final(self):
        return f"cerebro_bestia_{self.id_agente}_final.pth"


class GestorHallOfFame:
    """
    Mantiene únicamente los mejores cerebros en disco para no llenar la carpeta:
      - Top 3 Campeones (`cerebro_campeon_top1..3.pth`)
      - Top 2 Élites (`cerebro_elite_top1..2.pth`)
    Cuando aparece un cerebro con mayor puntuación, desplaza/reemplaza al menor.
    """

    def __init__(self, carpeta_modelos="cerebros_guardados", max_campeones=3, max_elites=2):
        self.carpeta_modelos = carpeta_modelos
        os.makedirs(self.carpeta_modelos, exist_ok=True)
        self.limites = {"campeon": max_campeones, "elite": max_elites}
        self.archivo_ranking = os.path.join(self.carpeta_modelos, "ranking_cerebros.json")
        self.ranking = self._cargar_ranking()

    def _cargar_ranking(self):
        ranking_vacio = {"campeon": [], "elite": []}
        if not os.path.exists(self.archivo_ranking):
            return ranking_vacio

        try:
            with open(self.archivo_ranking, mode="r", encoding="utf-8") as fh:
                datos = json.load(fh)
        except (OSError, json.JSONDecodeError):
            return ranking_vacio

        limpio = {"campeon": [], "elite": []}
        for cat in ("campeon", "elite"):
            entradas = datos.get(cat, [])
            validas = [
                e for e in entradas
                if os.path.exists(os.path.join(self.carpeta_modelos, e.get("archivo", "")))
            ]
            validas.sort(key=lambda e: float(e.get("puntuacion", -1e9)), reverse=True)
            limpio[cat] = validas[: self.limites[cat]]
        return limpio

    def _guardar_ranking(self):
        with open(self.archivo_ranking, mode="w", encoding="utf-8") as fh:
            json.dump(self.ranking, fh, indent=2, ensure_ascii=False)

    def obtener_meta_ranking(self, categoria="campeon"):
        """
        Devuelve (umbral_top, record_top1) de la categoría solicitada.
        Si todavía no hay registros, devuelve (0.0, 0.0).
        """
        lista = self.ranking.get(categoria, [])
        if not lista:
            return 0.0, 0.0
        record_top1 = float(lista[0]["puntuacion"])
        umbral_top = float(lista[-1]["puntuacion"])
        return umbral_top, record_top1

    def calcular_bonus_ranking(self, categoria, puntuacion_base, bonus_base=150.0, margen_empate=15.0):
        """
        Calcula el bonus de aprendizaje (separado de la puntuación base para evitar inflación):
          - Superar el récord #1 (> record_top1): bonus doble (+300 por defecto)
          - Empatar/igualar el ranking (dentro de ±margen_empate del Top o entrar al Top): bonus simple (+150)
          - Primer récord absoluto (ranking vacío): bonus simple (+150)
        Devuelve (bonus, etiqueta) donde etiqueta es 'SUPERO_RECORD', 'EMPATO_RANKING', 'PRIMER_RECORD' o None.
        """
        umbral_top, record_top1 = self.obtener_meta_ranking(categoria)
        puntuacion_base = float(puntuacion_base)

        if record_top1 <= 0.0:
            return float(bonus_base), "PRIMER_RECORD"
        if puntuacion_base > record_top1:
            return float(bonus_base * 2.0), "SUPERO_RECORD"
        if puntuacion_base >= (umbral_top - margen_empate):
            return float(bonus_base), "EMPATO_RANKING"
        return 0.0, None

    def registrar_si_mejora(self, categoria, agente, puntuacion, episodio):
        """
        Evalúa si `agente` entra en el Top de `categoria` ('campeon' o 'elite').
        Si entra, guarda y reordena los archivos top1..topK y devuelve (True, puesto).
        """
        if categoria not in self.limites:
            raise ValueError(f"Categoría desconocida: {categoria}")

        limite = self.limites[categoria]
        lista = self.ranking[categoria]
        puntuacion = round(float(puntuacion), 1)

        if len(lista) >= limite and puntuacion <= float(lista[-1]["puntuacion"]):
            return False, None

        # 1. Guardar temporalmente el nuevo candidato
        ruta_nuevo_tmp = os.path.join(self.carpeta_modelos, f"_tmp_{categoria}_nuevo.pth")
        torch.save(agente.red.state_dict(), ruta_nuevo_tmp)

        nueva_entrada = {
            "agente": str(agente.id_agente),
            "episodio": int(episodio),
            "puntuacion": puntuacion,
            "_ruta_origen": ruta_nuevo_tmp,
            "_es_nuevo": True,
        }

        candidatos = []
        for e in lista:
            ruta_exist = os.path.join(self.carpeta_modelos, e["archivo"])
            if os.path.exists(ruta_exist):
                copia = dict(e)
                copia["_ruta_origen"] = ruta_exist
                copia["_es_nuevo"] = False
                candidatos.append(copia)
        candidatos.append(nueva_entrada)

        # 2. Ordenar de mayor a menor puntuación y recortar al límite
        candidatos.sort(key=lambda e: float(e["puntuacion"]), reverse=True)
        ganadores = candidatos[:limite]
        descartados = candidatos[limite:]

        # 3. Mover a nombres temporales intermedios para evitar colisiones al reordenar
        rutas_intermedias = []
        for idx, item in enumerate(ganadores, start=1):
            ruta_inter = os.path.join(self.carpeta_modelos, f"_tmp_{categoria}_slot_{idx}.pth")
            shutil.move(item["_ruta_origen"], ruta_inter)
            rutas_intermedias.append((idx, item, ruta_inter))

        # 4. Eliminar archivos desplazados fuera del Top
        for desc in descartados:
            if os.path.exists(desc["_ruta_origen"]):
                os.remove(desc["_ruta_origen"])

        # 5. Renombrar a nombres definitivos top1..topK y actualizar JSON
        nuevo_ranking = []
        puesto_nuevo = None
        for idx, item, ruta_inter in rutas_intermedias:
            nombre_final = f"cerebro_{categoria}_top{idx}.pth"
            ruta_final = os.path.join(self.carpeta_modelos, nombre_final)
            shutil.move(ruta_inter, ruta_final)
            if item["_es_nuevo"]:
                puesto_nuevo = idx
            nuevo_ranking.append(
                {
                    "puesto": idx,
                    "archivo": nombre_final,
                    "agente": item["agente"],
                    "episodio": item["episodio"],
                    "puntuacion": item["puntuacion"],
                }
            )

        self.ranking[categoria] = nuevo_ranking
        self._guardar_ranking()
        return True, puesto_nuevo