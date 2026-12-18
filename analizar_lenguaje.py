"""
Analizador y Decodificador del Mini-Lenguaje Emergente en El Bosque.

Evalúa los cerebros entrenados en `cerebros_guardados_com/` (sin ruido epsilon=0)
y mide dos pilares fundamentales de la comunicación emergente:
  1. Anclaje del Emisor (Speaker Grounding): ¿en qué contexto emite α, β o γ?
     Calcula probabilidad condicional y Lift respecto a la tasa base.
  2. Influencia Causal en el Oyente (Counterfactual Listener Test):
     ¿cambia el compañero su movimiento cuando oye α/β/γ frente a silencio en el
     mismo estado exacto, y tiende a acercarse o alejarse del emisor?

Uso:
  python analizar_lenguaje.py                  # 40 partidas con cerebros final
  python analizar_lenguaje.py --episodios 80   # Más partidas para mayor precisión
  python analizar_lenguaje.py --h0 top1 --h1 elite1
"""

import argparse
import json
import os
import numpy as np
import torch

from entorno.bosque_env import BosqueEnv, SIMBOLOS_SENAL, SIMBOLOS_SENAL_BESTIA
from agentes.nano_ia import (
    AgenteIACom,
    AgenteBestiaCom,
    AgenteIAV3,
    AgenteBestiaV3,
    GestorHallOfFame,
    NUM_SENALES,
    NUM_CARACTERISTICAS_COM,
    NUM_CARACTERISTICAS_MISION_HEROE,
    NUM_CARACTERISTICAS_MISION_BESTIA,
)


CARPETA_COM = "cerebros_guardados_com"
CARPETA_V3 = "cerebros_guardados_v3"

ATAJOS_HEROE = {
    "top1": "cerebro_campeon_top1.pth",
    "top2": "cerebro_campeon_top2.pth",
    "top3": "cerebro_campeon_top3.pth",
    "elite1": "cerebro_elite_top1.pth",
    "elite2": "cerebro_elite_top2.pth",
    "h0": "cerebro_heroe_h0_final.pth",
    "h1": "cerebro_heroe_h1_final.pth",
}
ATAJOS_BESTIA = {
    "b0": "cerebro_bestia_b0_final.pth",
    "b1": "cerebro_bestia_b1_final.pth",
}

DELTAS_MOV = {0: (0, -1), 1: (0, 1), 2: (-1, 0), 3: (1, 0), 4: (0, 0)}


def _resolver_archivo(spec, rol, id_slot):
    val = (spec or "final").strip()
    clave = val.lower()
    if clave == "final":
        return f"cerebro_{rol}_{id_slot}_final.pth"
    if rol == "heroe" and clave in ATAJOS_HEROE:
        return ATAJOS_HEROE[clave]
    if rol == "bestia" and clave in ATAJOS_BESTIA:
        return ATAJOS_BESTIA[clave]
    return val if val.endswith(".pth") else f"{val}.pth"


def _dist_min_valor(mapa, y, x, valor):
    coords = np.argwhere(mapa == valor)
    if len(coords) == 0:
        return None
    dists = np.abs(coords[:, 0] - y) + np.abs(coords[:, 1] - x)
    return int(np.min(dists))


def _contextos_heroe(estado):
    mapa = np.asarray(estado["mapa"], dtype=np.int8)
    filas, columnas = mapa.shape
    pos_yo = np.argwhere(mapa == 8)
    if len(pos_yo) == 0:
        return {}
    y, x = int(pos_yo[0, 0]), int(pos_yo[0, 1])

    en_niebla = bool(np.any(mapa == -1))
    dist_salida = _dist_min_valor(mapa, y, x, 5)
    dist_dragon = _dist_min_valor(mapa, y, x, 4)
    dist_fruta = _dist_min_valor(mapa, y, x, 3)

    y0, y1 = max(0, y - 1), min(filas, y + 2)
    x0, x1 = max(0, x - 1), min(columnas, x + 2)
    en_sombra = bool(np.any(mapa[y0:y1, x0:x1] == 2))

    mis = estado.get("mision") or {}
    return {
        "en_niebla": en_niebla,
        "salida_visible": dist_salida is not None,
        "salida_en_niebla": en_niebla and (dist_salida is not None),
        "dragon_cerca": (dist_dragon is not None and dist_dragon <= 4),
        "peligro_inmediato": (dist_dragon is not None and dist_dragon <= 2 and not en_sombra),
        "en_sombra": en_sombra,
        "hp_bajo": int(estado.get("hp", 2)) == 1,
        "fruta_cerca": (dist_fruta is not None and dist_fruta <= 3),
        "paralizado": bool(mis.get("yo_paralizado")),
        "puerta_trancada": bool(mis.get("activa") and not mis.get("salida_abierta", True)),
        "compa_paralizado": bool(mis.get("compa_paralizado") is not None),
    }


def _contextos_bestia(estado):
    mapa = np.asarray(estado["mapa"], dtype=np.int8)
    pos_yo = np.argwhere(mapa == 8)
    if len(pos_yo) == 0:
        return {}
    y, x = int(pos_yo[0, 0]), int(pos_yo[0, 1])

    heroes = list(estado.get("heroes") or [])
    heroes.sort(key=lambda h: abs(h["x"] - x) + abs(h["y"] - y))
    if heroes:
        h0 = heroes[0]
        dist_h = abs(h0["x"] - x) + abs(h0["y"] - y)
        heroe_cerca = dist_h <= 4
        heroe_expuesto = not bool(h0.get("en_sombra"))
        heroe_en_sombra = bool(h0.get("en_sombra"))
    else:
        heroe_cerca = False
        heroe_expuesto = False
        heroe_en_sombra = False

    dist_salida = _dist_min_valor(mapa, y, x, 5)
    dist_compa = _dist_min_valor(mapa, y, x, 7)

    mis_b = estado.get("mision") or {}
    return {
        "heroe_cerca": heroe_cerca,
        "heroe_expuesto": heroe_expuesto,
        "heroe_en_sombra": heroe_en_sombra,
        "cerca_salida": (dist_salida is not None and dist_salida <= 4),
        "companero_cerca": (dist_compa is not None and dist_compa <= 5),
        "fase_3": int(estado.get("fase_juego", 1)) == 3,
        "heroe_en_linea_fuego": bool(mis_b.get("heroe_en_linea")),
        "hay_paralizado": bool(mis_b.get("paralizados")),
    }


def _evaluar_contrafactual_oyente(agente, estado, pos_agente):
    """
    Si el agente está oyendo un ping activo del compañero, compara su acción elegida
    con la que elegiría en el MISMO estado exacto si el compañero hubiera guardado silencio.
    Devuelve (simbolo_oido, cambio_accion, efecto_dir) donde efecto_dir es 'acerca', 'aleja' o 'neutro'.
    """
    com = estado.get("comunicacion") or {}
    if not com.get("ping_activo"):
        return None

    sim = int(com.get("simbolo", 0))
    if not (1 <= sim <= 3):
        return None

    feat_real = agente._extraer(estado)
    feat_sil = feat_real.copy()
    # Limpiar solo la parte recibida del compañero (primeros 10 floats del bloque de 13 de comunicación)
    extra_v3 = 0
    if isinstance(agente, AgenteBestiaV3):
        extra_v3 = NUM_CARACTERISTICAS_MISION_BESTIA
    elif isinstance(agente, AgenteIAV3):
        extra_v3 = NUM_CARACTERISTICAS_MISION_HEROE
    ini_com = len(feat_sil) - extra_v3 - NUM_CARACTERISTICAS_COM
    feat_sil[ini_com : ini_com + 10] = 0.0
    feat_sil[ini_com + 9] = 1.0  # dist por defecto en silencio

    batch = torch.from_numpy(np.stack([feat_real, feat_sil], axis=0))
    with torch.no_grad():
        q_mov, _ = agente.red(batch)
    acc_real = int(torch.argmax(q_mov[0]).item())
    acc_sil = int(torch.argmax(q_mov[1]).item())

    cambio = acc_real != acc_sil

    ax, ay = pos_agente
    px, py = int(com.get("x", ax)), int(com.get("y", ay))
    dx_r, dy_r = DELTAS_MOV.get(acc_real, (0, 0))
    dx_s, dy_s = DELTAS_MOV.get(acc_sil, (0, 0))
    dist_real = abs((ax + dx_r) - px) + abs((ay + dy_r) - py)
    dist_sil = abs((ax + dx_s) - px) + abs((ay + dy_s) - py)

    if dist_real < dist_sil:
        efecto_dir = "acerca"
    elif dist_real > dist_sil:
        efecto_dir = "aleja"
    else:
        efecto_dir = "neutro"

    return sim, cambio, efecto_dir


class AcumuladorLenguaje:
    def __init__(self, nombres_contextos):
        self.nombres_contextos = list(nombres_contextos)
        self.conteo_senales = [0] * NUM_SENALES
        self.conteo_ctx_total = {c: 0 for c in self.nombres_contextos}
        self.conteo_ctx_por_senal = {
            s: {c: 0 for c in self.nombres_contextos} for s in range(NUM_SENALES)
        }
        self.oyente_total = {1: 0, 2: 0, 3: 0}
        self.oyente_cambio = {1: 0, 2: 0, 3: 0}
        self.oyente_acerca = {1: 0, 2: 0, 3: 0}
        self.oyente_aleja = {1: 0, 2: 0, 3: 0}

    def registrar_emision(self, senal, contextos):
        self.conteo_senales[senal] += 1
        for c, activo in contextos.items():
            if activo and c in self.conteo_ctx_total:
                self.conteo_ctx_total[c] += 1
                self.conteo_ctx_por_senal[senal][c] += 1

    def registrar_oyente(self, resultado):
        if resultado is None:
            return
        sim, cambio, efecto_dir = resultado
        self.oyente_total[sim] += 1
        if cambio:
            self.oyente_cambio[sim] += 1
            if efecto_dir == "acerca":
                self.oyente_acerca[sim] += 1
            elif efecto_dir == "aleja":
                self.oyente_aleja[sim] += 1

    def construir_diccionario(self, etiquetas_legibles, etiquetas_cortas, simbolos=SIMBOLOS_SENAL):
        """Genera un diccionario JSON estructurado del lenguaje emergente para Rayos-X web."""
        total = max(1, sum(self.conteo_senales))
        resultado = {
            "muestras": int(sum(self.conteo_senales)),
            "silencio_pct": round((self.conteo_senales[0] / total) * 100.0, 1),
            "simbolos": {},
        }
        for s in (1, 2, 3):
            n_s = self.conteo_senales[s]
            sim = simbolos[s]
            freq = round((n_s / total) * 100.0, 1)
            pistas = []
            if n_s > 0:
                for c in self.nombres_contextos:
                    p_base = self.conteo_ctx_total[c] / total
                    p_cond = self.conteo_ctx_por_senal[s][c] / n_s
                    if p_base > 0.005 and p_cond >= 0.05:
                        lift = p_cond / p_base
                        pistas.append((lift, p_cond, p_base, c))
                pistas.sort(key=lambda t: t[0], reverse=True)

            top_ctx = [
                {
                    "clave": c,
                    "etiqueta": etiquetas_legibles.get(c, c),
                    "corta": etiquetas_cortas.get(c, etiquetas_legibles.get(c, c)),
                    "prob_pct": round(p_cond * 100.0, 1),
                    "base_pct": round(p_base * 100.0, 1),
                    "lift": round(lift, 2),
                }
                for lift, p_cond, p_base, c in pistas[:3]
            ]

            n_oy = self.oyente_total[s]
            pct_cambio = round((self.oyente_cambio[s] / n_oy) * 100.0, 1) if n_oy > 0 else 0.0
            n_camb = max(1, self.oyente_cambio[s])
            pct_acerca = round((self.oyente_acerca[s] / n_camb) * 100.0, 1) if self.oyente_cambio[s] > 0 else 0.0
            pct_aleja = round((self.oyente_aleja[s] / n_camb) * 100.0, 1) if self.oyente_cambio[s] > 0 else 0.0

            if n_s == 0:
                glosa = "Señal en desuso"
            elif top_ctx:
                mejor = top_ctx[0]
                if mejor["lift"] >= 1.15:
                    glosa = mejor["corta"]
                elif len(top_ctx) > 1 and top_ctx[1]["lift"] >= 1.15:
                    glosa = top_ctx[1]["corta"]
                else:
                    glosa = f"Pulso táctico ({mejor['corta'].lower()})"
            else:
                glosa = "Pulso táctico general"

            efecto_resumen = "Sin efecto medido"
            if n_oy > 0:
                if pct_cambio < 5.0:
                    efecto_resumen = f"Casi ignorada ({pct_cambio:.0f}% cambio)"
                elif pct_acerca >= pct_aleja + 12.0:
                    efecto_resumen = f"Atrae compañero ({pct_cambio:.0f}% cambia · {pct_acerca:.0f}% acerca)"
                elif pct_aleja >= pct_acerca + 12.0:
                    efecto_resumen = f"Aleja/dispersa ({pct_cambio:.0f}% cambia · {pct_aleja:.0f}% aleja)"
                else:
                    efecto_resumen = f"Redirige ruta ({pct_cambio:.0f}% cambia)"

            resultado["simbolos"][str(s)] = {
                "simbolo": sim,
                "usos": int(n_s),
                "frecuencia_pct": freq,
                "significado": glosa,
                "lift_principal": top_ctx[0]["lift"] if top_ctx else 1.0,
                "contextos": top_ctx,
                "oyente": {
                    "n": int(n_oy),
                    "cambio_pct": pct_cambio,
                    "acerca_pct": pct_acerca,
                    "aleja_pct": pct_aleja,
                    "resumen": efecto_resumen,
                },
            }
        return resultado

    def imprimir_reporte(self, titulo, etiquetas_legibles, simbolos=SIMBOLOS_SENAL):
        total = sum(self.conteo_senales)
        print(f"\n{'=' * 72}")
        print(f"  {titulo} (muestras: {total} turnos)")
        print(f"{'=' * 72}")
        if total == 0:
            print("  (sin datos)")
            return

        # 1. Distribución del vocabulario
        print("\n  1) Frecuencia de símbolos emitidos:")
        for s in range(NUM_SENALES):
            pct = (self.conteo_senales[s] / total) * 100.0
            nombre = "Silencio (·)" if s == 0 else f"Señal {simbolos[s]}     "
            barra = "█" * int(pct / 2.5)
            print(f"     {nombre} : {pct:5.1f}% ({self.conteo_senales[s]:5d}) {barra}")

        # 2. Diccionario emergente por señal activa
        print("\n  2) Diccionario Emergente (Contexto del emisor + Reacción causal del oyente):")
        for s in (1, 2, 3):
            n_s = self.conteo_senales[s]
            sim = simbolos[s]
            if n_s == 0:
                print(f"\n     [{sim}] Nunca utilizada (0 veces).")
                continue

            print(f"\n     [{sim}] Emitida {n_s} veces ({(n_s / total) * 100.0:.1f}% del tiempo):")
            pistas = []
            for c in self.nombres_contextos:
                p_base = self.conteo_ctx_total[c] / total
                p_cond = self.conteo_ctx_por_senal[s][c] / n_s
                if p_base > 0.005 and p_cond >= 0.05:
                    lift = p_cond / p_base
                    pistas.append((lift, p_cond, p_base, c))
            pistas.sort(key=lambda t: t[0], reverse=True)

            if pistas:
                print("         Contextos más asociados al emitirla:")
                for lift, p_cond, p_base, c in pistas[:3]:
                    marca = "★" if lift >= 1.25 else "·"
                    desc = etiquetas_legibles.get(c, c)
                    print(
                        f"          {marca} {desc:34s}: {p_cond * 100:5.1f}% "
                        f"(base {p_base * 100:4.1f}% | lift {lift:4.2f}x)"
                    )
            else:
                print("         (sin correlación fuerte con los contextos medidos)")

            n_oy = self.oyente_total[s]
            if n_oy > 0:
                pct_cambio = (self.oyente_cambio[s] / n_oy) * 100.0
                n_camb = max(1, self.oyente_cambio[s])
                pct_acerca = (self.oyente_acerca[s] / n_camb) * 100.0
                pct_aleja = (self.oyente_aleja[s] / n_camb) * 100.0
                print(
                    f"         Efecto causal en el compañero (n={n_oy} veces oída): "
                    f"cambia su acción el {pct_cambio:4.1f}% de las veces"
                )
                if self.oyente_cambio[s] > 0:
                    print(
                        f"          ↳ Cuando cambia: {pct_acerca:4.1f}% se ACERCA al emisor | "
                        f"{pct_aleja:4.1f}% se ALEJA del emisor"
                    )
            else:
                print("         Efecto causal en el compañero: no fue oída por un compañero vivo.")


def analizar(
    episodios=40,
    sel_h0="final",
    sel_h1="final",
    sel_b0="final",
    sel_b1="final",
    guardar_json=True,
    carpeta=None,
    modo_v3=False,
):
    if carpeta is None:
        carpeta = CARPETA_V3 if modo_v3 else CARPETA_COM
    if not os.path.isdir(carpeta):
        cmd = "python entrenar_v3.py 150" if modo_v3 else "python entrenar_comunicacion.py 150"
        print(f"[!] No existe la carpeta {carpeta}/. Entrena primero con: {cmd}")
        return None

    juego = BosqueEnv(2, comunicacion=True, modo_cooperativo=True, modo_mision=modo_v3)
    if modo_v3:
        agentes = [AgenteIAV3(id_agente=i, carpeta_modelos=carpeta) for i in range(2)]
        bestias = [AgenteBestiaV3(id_bestia=i, carpeta_modelos=carpeta) for i in range(2)]
    else:
        agentes = [AgenteIACom(id_agente=i, carpeta_modelos=carpeta) for i in range(2)]
        bestias = [AgenteBestiaCom(id_bestia=i, carpeta_modelos=carpeta) for i in range(2)]
    hall = GestorHallOfFame(carpeta_modelos=carpeta)
    _, record_top1 = hall.obtener_meta_ranking("campeon")

    cargados = 0
    for i, spec in enumerate((sel_h0, sel_h1)):
        arch = _resolver_archivo(spec, "heroe", agentes[i].id_agente)
        if agentes[i].cargar_memoria(arch, modo_exhibicion=True):
            cargados += 1
        agentes[i].epsilon = 0.0
        agentes[i].epsilon_senal = 0.0

    for i, spec in enumerate((sel_b0, sel_b1)):
        arch = _resolver_archivo(spec, "bestia", bestias[i].id_agente)
        if bestias[i].cargar_memoria(arch, modo_exhibicion=True):
            cargados += 1
        bestias[i].epsilon = 0.0
        bestias[i].epsilon_senal = 0.0

    if cargados == 0:
        print(f"[!] No se encontraron cerebros entrenados en {CARPETA_COM}/. Ejecuta entrenar_comunicacion.py primero.")
        return

    ctx_h_labels = {
        "en_niebla": "En Fase 3 (Niebla de guerra)",
        "salida_visible": "Ve la Salida",
        "salida_en_niebla": "¡Encontró la Salida en Niebla!",
        "dragon_cerca": "Dragón visible cerca (≤4)",
        "peligro_inmediato": "Peligro inmediato (dragón ≤2)",
        "en_sombra": "Refugiado en sombra segura",
        "hp_bajo": "Herido (1 HP restante)",
        "fruta_cerca": "Fruta visible cerca (≤3)",
    }
    ctx_b_labels = {
        "heroe_cerca": "Héroe cerca (≤4)",
        "heroe_expuesto": "Héroe más cercano expuesto",
        "heroe_en_sombra": "Héroe escondido en sombra",
        "cerca_salida": "Dragón vigilando la Salida (≤4)",
        "companero_cerca": "Compañero dragón cerca (≤5)",
        "fase_3": "Partida en Fase 3",
    }

    ctx_h_cortas = {
        "en_niebla": "Explorando niebla",
        "salida_visible": "Veo el portal",
        "salida_en_niebla": "¡Portal hallado en niebla!",
        "dragon_cerca": "¡Dragón cerca!",
        "peligro_inmediato": "¡Peligro inmediato!",
        "en_sombra": "A salvo en sombra",
        "hp_bajo": "¡Herido (1 ❤️)!",
        "fruta_cerca": "Fruta cerca",
        "paralizado": "¡Paralizado — auxilio!",
        "puerta_trancada": "Buscando tarea 🔒",
        "compa_paralizado": "Compañero paralizado ❄️",
    }
    ctx_b_cortas = {
        "heroe_cerca": "¡Presa cerca!",
        "heroe_expuesto": "¡Héroe expuesto!",
        "heroe_en_sombra": "Presa en sombra",
        "cerca_salida": "Vigilando portal",
        "companero_cerca": "Caza en pareja",
        "fase_3": "Acecho en niebla",
        "heroe_en_linea_fuego": "¡En línea de fuego 🔥!",
        "hay_paralizado": "¡Presa paralizada ❄️!",
    }
    if modo_v3:
        ctx_h_labels["paralizado"] = "¡Paralizado pidiendo rescate!"
        ctx_h_labels["puerta_trancada"] = "Portal trancado (cumpliendo tareas)"
        ctx_h_labels["compa_paralizado"] = "Ve compañero paralizado"
        ctx_b_labels["heroe_en_linea_fuego"] = "Héroe en línea de fuego 🔥"
        ctx_b_labels["hay_paralizado"] = "Hay un héroe paralizado ❄️"

    acum_h = AcumuladorLenguaje(ctx_h_labels.keys())
    acum_b = AcumuladorLenguaje(ctx_b_labels.keys())

    wins_h = 0
    wins_h_ambos = 0
    wins_b = 0
    timeouts = 0
    fase_max_sum = 0

    for _ in range(episodios):
        estados = juego.reset(meta_ranking=record_top1)
        estados_b = juego.obtener_estados_bestias()
        terminado = False

        while not terminado:
            acciones, senales = [], []
            for i, ag in enumerate(agentes):
                if juego.jugadores[i]["hp"] > 0:
                    acc, sen = ag.tomar_decision(estados[i])
                    acciones.append(acc)
                    senales.append(sen)
                    acum_h.registrar_emision(sen, _contextos_heroe(estados[i]))
                    acum_h.registrar_oyente(
                        _evaluar_contrafactual_oyente(
                            ag, estados[i], (juego.jugadores[i]["x"], juego.jugadores[i]["y"])
                        )
                    )
                elif modo_v3 and juego.jugadores[i].get("paralizado"):
                    _, sen = ag.tomar_decision(estados[i])
                    acciones.append(4)
                    senales.append(sen)
                    acum_h.registrar_emision(sen, _contextos_heroe(estados[i]))
                else:
                    acciones.append(4)
                    senales.append(0)

            acciones_b, senales_b = [], []
            for b_idx, bst in enumerate(bestias):
                acc_b, sen_b = bst.tomar_decision(estados_b[b_idx])
                acciones_b.append(acc_b)
                senales_b.append(sen_b)
                acum_b.registrar_emision(sen_b, _contextos_bestia(estados_b[b_idx]))
                acum_b.registrar_oyente(
                    _evaluar_contrafactual_oyente(bst, estados_b[b_idx], juego.criaturas[b_idx])
                )

            estados, _, terminado = juego.step(
                acciones,
                acciones_bestias=acciones_b,
                senales=senales,
                senales_bestias=senales_b,
            )
            estados_b = juego.obtener_estados_bestias()

        fase_max_sum += juego.fase_juego
        if juego.ganador_bando == "heroes":
            wins_h += 1
            if all(j["hp"] > 0 for j in juego.jugadores):
                wins_h_ambos += 1
        elif juego.ganador_bando == "bestias":
            wins_b += 1
        else:
            timeouts += 1

    print(f"\n📊 RESUMEN DE EVALUACIÓN ({episodios} partidas deterministas, epsilon=0)")
    print(
        f"   Héroes ganan: {wins_h}/{episodios} ({wins_h / episodios * 100:.1f}% | ambos vivos: {wins_h_ambos}) "
        f"| Dragones ganan: {wins_b}/{episodios} ({wins_b / episodios * 100:.1f}%) "
        f"| Tiempo: {timeouts} | Fase media: {fase_max_sum / episodios:.2f}/3"
    )

    acum_h.imprimir_reporte("🗣️ LENGUAJE DE LOS HÉROES (h0 ↔ h1 · α β γ)", ctx_h_labels, simbolos=SIMBOLOS_SENAL)
    acum_b.imprimir_reporte("🐉 LENGUA ANCESTRAL DE LOS DRAGONES (b0 ↔ b1 · Ω Ψ Δ)", ctx_b_labels, simbolos=SIMBOLOS_SENAL_BESTIA)
    print()

    diccionario = {
        "episodios_evaluados": int(episodios),
        "modelos": {"h0": sel_h0, "h1": sel_h1, "b0": sel_b0, "b1": sel_b1},
        "resumen": {
            "victorias_heroes_pct": round((wins_h / max(1, episodios)) * 100.0, 1),
            "victorias_dragones_pct": round((wins_b / max(1, episodios)) * 100.0, 1),
            "fase_media": round(fase_max_sum / max(1, episodios), 2),
        },
        "heroes": acum_h.construir_diccionario(ctx_h_labels, ctx_h_cortas, simbolos=SIMBOLOS_SENAL),
        "bestias": acum_b.construir_diccionario(ctx_b_labels, ctx_b_cortas, simbolos=SIMBOLOS_SENAL_BESTIA),
    }

    if guardar_json:
        ruta_json = os.path.join(carpeta, "diccionario_lenguaje.json")
        with open(ruta_json, "w", encoding="utf-8") as fh:
            json.dump(diccionario, fh, indent=2, ensure_ascii=False)
        print(f"[*] Diccionario emergente guardado en {ruta_json}")

    return diccionario


def main():
    parser = argparse.ArgumentParser(
        description="Analiza y decodifica el lenguaje emergente de las Nano IAs en El Bosque."
    )
    parser.add_argument("--episodios", type=int, default=40, help="Partidas de evaluación (defecto: 40)")
    parser.add_argument("--h0", default="final", help="Cerebro para Héroe h0 (final, top1..3, elite1..2 o .pth)")
    parser.add_argument("--h1", default="final", help="Cerebro para Héroe h1")
    parser.add_argument("--b0", default="final", help="Cerebro para Dragón b0")
    parser.add_argument("--b1", default="final", help="Cerebro para Dragón b1")
    parser.add_argument("--no-json", action="store_true", help="No guardar diccionario_lenguaje.json")
    parser.add_argument("--v3", action="store_true", help="Analizar cerebros Motor v3 (cerebros_guardados_v3/)")
    args = parser.parse_args()

    analizar(args.episodios, args.h0, args.h1, args.b0, args.b1, guardar_json=not args.no_json, modo_v3=args.v3)


if __name__ == "__main__":
    main()
