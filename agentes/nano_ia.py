import csv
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


NUM_CARACTERISTICAS = 163  # 38 características globales/relativas + 125 del parche local 5x5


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

    return np.concatenate((globales, canales_locales))


class RedNeuronalNano(nn.Module):
    def __init__(self, num_entradas=NUM_CARACTERISTICAS, num_acciones=5):
        super(RedNeuronalNano, self).__init__()

        self.capa_entrada = nn.Linear(num_entradas, 128)
        self.capa_oculta_1 = nn.Linear(128, 128)
        self.capa_oculta_2 = nn.Linear(128, 64)
        self.capa_salida = nn.Linear(64, num_acciones)

    def forward(self, caracteristicas):
        """Propaga el vector de características a través de la red Q."""
        x = F.relu(self.capa_entrada(caracteristicas))
        x = F.relu(self.capa_oculta_1(x))
        x = F.relu(self.capa_oculta_2(x))
        return self.capa_salida(x)


class AgenteIA:
    def __init__(self, id_agente, reiniciar_historial=False):
        self.id_agente = id_agente
        self.red = RedNeuronalNano()

        # Red Objetivo (Target Network) para estabilizar los valores Q futuros
        self.red_objetivo = RedNeuronalNano()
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
        self.archivo_historial = f"{self.carpeta_modelos}/historial_agente_{self.id_agente}.csv"

        if reiniciar_historial or not os.path.exists(self.archivo_historial):
            self.iniciar_nuevo_historial()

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
        caracteristicas = extraer_caracteristicas(estado)
        entrada_tensor = torch.from_numpy(caracteristicas).unsqueeze(0)

        with torch.no_grad():
            valores_acciones = self.red(entrada_tensor)

        return int(torch.argmax(valores_acciones, dim=1).item())

    def guardar_memoria(self, nombre_archivo=None):
        if nombre_archivo is None:
            nombre_archivo = f"cerebro_agente{self.id_agente}_final.pth"

        ruta_completa = os.path.join(self.carpeta_modelos, nombre_archivo)
        torch.save(self.red.state_dict(), ruta_completa)

    def respaldar_memoria(self, nombre_archivo=None):
        """Respalda el cerebro actual con fecha/hora antes de sobrescribirlo en un nuevo entrenamiento."""
        if nombre_archivo is None:
            nombre_archivo = f"cerebro_agente{self.id_agente}_final.pth"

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
            nombre_archivo = f"cerebro_agente{self.id_agente}_final.pth"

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
        feat_actual = extraer_caracteristicas(estado)
        feat_sig = extraer_caracteristicas(estado_siguiente)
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
            writer.writerow([numero_partida, puntuacion_total, victoria, round(self.epsilon, 3)])

        self.reducir_epsilon()