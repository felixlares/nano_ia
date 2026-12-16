from collections import deque
import random
import sys
import numpy as np
import pygame
from entorno.sprites_bosque import BibliotecaSprites
from entorno.sonidos_bosque import SintetizadorHormiga

SIMBOLOS_SENAL = {0: "·", 1: "α", 2: "β", 3: "γ"}
COLORES_SENAL = {
    1: (64, 230, 255),   # α - Cian (Héroes)
    2: (255, 206, 64),   # β - Ámbar (Héroes)
    3: (244, 96, 255),   # γ - Magenta (Héroes)
}

# Lengua ancestral de los Dragones (canal independiente con glifos y paleta volcánica)
SIMBOLOS_SENAL_BESTIA = {0: "·", 1: "Ω", 2: "Ψ", 3: "Δ"}
COLORES_SENAL_BESTIA = {
    1: (255, 75, 75),    # Ω - Lava Carmesí
    2: (255, 140, 46),   # Ψ - Brasa Naranja
    3: (78, 255, 122),   # Δ - Veneno Esmeralda
}


class BosqueEnv:
    def __init__(self, num_jugadores, comunicacion=False, modo_cooperativo=False):
        self.columnas = 20
        self.filas = 30
        self.num_jugadores = num_jugadores
        self.comunicacion = bool(comunicacion)
        self.modo_cooperativo = bool(modo_cooperativo)
        self.ttl_senal = 4       # Turnos que resuena una señal emitida antes de desvanecerse
        self.costo_senal = 0.05  # Pequeño costo vocal para evitar ruido constante sin sentido
        self.tamano_celda = 24
        self.altura_hud = 64 if self.comunicacion else 48
        self.frame_render = 0
        self.flash_alerta = 0
        self.juego_terminado = False

        # NUEVO: Control de tiempo máximo por partida para evitar bucles
        self.pasos_actuales = 0
        self.max_pasos = 400 # Límite de 400 movimientos por partida
        self.capacidad_memoria = 400 # Memoria episódica completa de los 400 movimientos
        self.radio_niebla = 2
        self.recompensa_niebla = 0.5 # Premio por cada casilla nueva revelada en Fase 3
        self.recompensa_acercamiento = 1.5 # Reward shaping por acercarse/alejarse de la salida visible
        self.meta_ranking = 0.0 # Récord actual del ranking (para que las IAs conozcan la meta)
        self.hp_max_heroe = 2 # 2 toques directos de bestia eliminan al héroe
        self.ataque_global_puertas = False # Las bestias IA solo ganan acorralando y tocando 2 veces
        
        self.entrada = None
        self.salida = None
        self.arboles = []
        self.frutas = []
        self.criaturas = []
        self.jugadores = []
        self.ganador_bando = None
        self.ultimas_recompensas_bestias = [0.0] * num_jugadores
        self.puntuaciones_bestias = [0.0] * num_jugadores
        self.exploradas_fase3 = [set() for _ in range(num_jugadores)]
        self.historial_movs_heroes = []
        self.visitas_heroes = []
        self.ultimo_paso_heroes = []
        self.historial_movs_bestias = []
        self.visitas_bestias = []
        self.ultimo_paso_bestias = []
        self.senales_heroes = []
        self.senales_bestias = []
        self.eventos_sonido_heroes = []
        self.sonidos = None

    def alternar_silencio(self):
        """Activa o silencia las voces de hormiga de los héroes (tecla M)."""
        if self.sonidos is not None:
            return self.sonidos.alternar_silencio()
        return False

    def _inicializar_comunicacion(self):
        """Reinicia los canales de comunicación de héroes y bestias al iniciar partida."""
        self.senales_heroes = [
            {"simbolo": 0, "x": j["x"], "y": j["y"], "paso": -999, "ultimo_turno": 0}
            for j in self.jugadores
        ]
        self.senales_bestias = [
            {"simbolo": 0, "x": bx, "y": by, "paso": -999, "ultimo_turno": 0}
            for (bx, by) in self.criaturas
        ]
        self.eventos_sonido_heroes = []

    def _registrar_senal(self, es_bestia, idx, x, y, senal, recompensas_lista):
        """Registra una señal emitida (0=Silencio, 1=α, 2=β, 3=γ) en el canal del equipo."""
        s = int(senal) if senal is not None else 0
        if s < 0 or s > 3:
            s = 0
        canal = self.senales_bestias if es_bestia else self.senales_heroes
        if idx >= len(canal):
            return
        canal[idx]["ultimo_turno"] = s
        if s > 0:
            canal[idx]["simbolo"] = s
            canal[idx]["x"] = int(x)
            canal[idx]["y"] = int(y)
            canal[idx]["paso"] = self.pasos_actuales
            # Solo los héroes emiten voz de hormiga (los dragones permanecen en silencio)
            if self.comunicacion and not es_bestia:
                self.eventos_sonido_heroes.append((idx, s))
            if self.comunicacion and self.costo_senal > 0.0:
                recompensas_lista[idx] -= self.costo_senal

    def _obtener_info_comunicacion(self, es_bestia, idx):
        """
        Devuelve el estado acústico que percibe el agente `idx` de sus compañeros de bando:
        la señal más reciente aún vigente (dentro de `ttl_senal`) emitida por un compañero,
        junto con el origen (x, y) desde donde sonó y su recencia [0, 1].
        """
        canal = self.senales_bestias if es_bestia else self.senales_heroes
        mi_ultima = canal[idx]["ultimo_turno"] if idx < len(canal) else 0

        mejor = None
        for otro_idx, entry in enumerate(canal):
            if otro_idx == idx:
                continue
            edad = self.pasos_actuales - entry["paso"]
            if entry["simbolo"] > 0 and 0 <= edad < self.ttl_senal:
                if mejor is None or entry["paso"] > mejor["paso"]:
                    mejor = entry

        if mejor is None:
            return {
                "ping_activo": False,
                "simbolo": 0,
                "x": 0,
                "y": 0,
                "recencia": 0.0,
                "mi_ultima_senal": mi_ultima,
            }

        edad = self.pasos_actuales - mejor["paso"]
        recencia = max(0.0, 1.0 - float(edad) / float(self.ttl_senal))
        return {
            "ping_activo": True,
            "simbolo": int(mejor["simbolo"]),
            "x": int(mejor["x"]),
            "y": int(mejor["y"]),
            "recencia": recencia,
            "mi_ultima_senal": mi_ultima,
        }

    def _inicializar_memoria_episodica(self):
        """Reinicia la memoria de 400 movimientos para cada héroe y cada bestia al iniciar partida."""
        self.historial_movs_heroes = [deque(maxlen=self.capacidad_memoria) for _ in range(self.num_jugadores)]
        self.visitas_heroes = [np.zeros((self.filas, self.columnas), dtype=np.int16) for _ in range(self.num_jugadores)]
        self.ultimo_paso_heroes = [np.full((self.filas, self.columnas), -1, dtype=np.int16) for _ in range(self.num_jugadores)]
        for i, j in enumerate(self.jugadores):
            self.visitas_heroes[i][j["y"], j["x"]] = 1
            self.ultimo_paso_heroes[i][j["y"], j["x"]] = 0

        num_bestias = len(self.criaturas)
        self.historial_movs_bestias = [deque(maxlen=self.capacidad_memoria) for _ in range(num_bestias)]
        self.visitas_bestias = [np.zeros((self.filas, self.columnas), dtype=np.int16) for _ in range(num_bestias)]
        self.ultimo_paso_bestias = [np.full((self.filas, self.columnas), -1, dtype=np.int16) for _ in range(num_bestias)]
        for b_idx, (bx, by) in enumerate(self.criaturas):
            self.visitas_bestias[b_idx][by, bx] = 1
            self.ultimo_paso_bestias[b_idx][by, bx] = 0

    def _registrar_movimiento_memoria(self, es_bestia, idx, x, y, accion):
        """Registra el movimiento (x, y, acción) en la memoria de 400 pasos del agente."""
        if es_bestia:
            self.historial_movs_bestias[idx].append((x, y, int(accion)))
            self.visitas_bestias[idx][y, x] += 1
            self.ultimo_paso_bestias[idx][y, x] = self.pasos_actuales
        else:
            self.historial_movs_heroes[idx].append((x, y, int(accion)))
            self.visitas_heroes[idx][y, x] += 1
            self.ultimo_paso_heroes[idx][y, x] = self.pasos_actuales

    def _celdas_en_vision(self, x, y):
        """Devuelve el conjunto de coordenadas visibles dentro del radio de niebla."""
        celdas = set()
        for dy in range(-self.radio_niebla, self.radio_niebla + 1):
            ny = y + dy
            if 0 <= ny < self.filas:
                for dx in range(-self.radio_niebla, self.radio_niebla + 1):
                    nx = x + dx
                    if 0 <= nx < self.columnas:
                        celdas.add((nx, ny))
        return celdas

    def _inicializar_exploracion_fase3(self):
        """Marca el 5x5 inicial de cada jugador vivo como ya visible al arrancar la Fase 3."""
        self.exploradas_fase3 = []
        for jugador in self.jugadores:
            if jugador["hp"] > 0:
                self.exploradas_fase3.append(self._celdas_en_vision(jugador["x"], jugador["y"]))
            else:
                self.exploradas_fase3.append(set())

    def generar_coordenada_vacia(self):
        """Genera una coordenada aleatoria verificando TODOS los elementos actuales."""
        ocupadas = set(self.arboles + self.frutas + self.criaturas)
        if self.entrada: ocupadas.add(self.entrada)
        if self.salida: ocupadas.add(self.salida)
        for j in self.jugadores:
            ocupadas.add((j["x"], j["y"]))

        if len(ocupadas) >= self.columnas * self.filas:
            return None

        while True:
            x = random.randint(0, self.columnas - 1)
            y = random.randint(0, self.filas - 1)
            if (x, y) not in ocupadas:
                return (x, y)

    def _generar_fruta_nueva(self):
        """Genera una fruta nueva en el mapa."""
        nueva_pos = self.generar_coordenada_vacia()
        if nueva_pos is not None:
            self.frutas.append(nueva_pos)

    def reset(self, meta_ranking=None):
        if meta_ranking is not None:
            self.meta_ranking = float(meta_ranking)

        # 1. LIMPIEZA TOTAL: Borramos todo rastro de la partida anterior
        self.entrada = None
        self.salida = None
        self.arboles = []
        self.frutas = []
        self.criaturas = []
        self.jugadores = []

        # 2. Generar entrada
        self.entrada = self.generar_coordenada_vacia()

        # 3. Generar salida (Garantizando distancia de 6 casillas)
        while True:
            posible_salida = self.generar_coordenada_vacia()
            # Calculamos la distancia en pasos (Distancia Manhattan)
            distancia = abs(self.entrada[0] - posible_salida[0]) + abs(self.entrada[1] - posible_salida[1])
            
            if distancia >= 6:
                self.salida = posible_salida
                break

        # 4. Generar Árboles (Añadiendo uno por uno)
        for _ in range(self.num_jugadores * 2):
            nuevo_arbol = self.generar_coordenada_vacia()
            self.arboles.append(nuevo_arbol)

        # 5. Generar Frutas (Añadiendo una por una)
        for _ in range(self.num_jugadores * 5):
            nueva_fruta = self.generar_coordenada_vacia()
            self.frutas.append(nueva_fruta)

        # 6. Generar Criaturas (Añadiendo una por una)
        for _ in range(self.num_jugadores):
            nueva_criatura = self.generar_coordenada_vacia()
            self.criaturas.append(nueva_criatura)

        # 7. Ubicar a los Jugadores en la Entrada
        for i in range(self.num_jugadores):
            self.jugadores.append({
                "id": i,
                "x": self.entrada[0],
                "y": self.entrada[1],
                "hp": 2,
                "frutas_comidas": 0, # Nuevo: rastreamos cuántas frutas ha comido
                "puntuacion_actual": 0.0, # Puntuación base acumulada en la partida actual
            })

        self.juego_terminado = False
        self.pasos_actuales = 0 # Reiniciar contador de pasos
        
        # --- NUEVO: Control de Fases y Ganador ---
        self.fase_juego = 1
        self.ganador_id = None
        self.ganador_bando = None
        self.flash_alerta = 0
        self.ultimas_recompensas_bestias = [0.0] * len(self.criaturas)
        self.puntuaciones_bestias = [0.0] * len(self.criaturas)
        self.exploradas_fase3 = [set() for _ in range(self.num_jugadores)]
        self._inicializar_memoria_episodica()
        self._inicializar_comunicacion()

        return self.obtener_estado()

    def _es_movimiento_valido(self, x, y):
        """Verifica que no salga del mapa ni pise un árbol."""
        if x < 0 or x >= self.columnas or y < 0 or y >= self.filas:
            return False
        if (x, y) in self.arboles: # Los árboles ahora son obstáculos sólidos
            return False
        return True

    def _mover_entidad(self, x, y, accion):
        nx, ny = x, y
        if accion == 0: ny -= 1
        elif accion == 1: ny += 1
        elif accion == 2: nx -= 1
        elif accion == 3: nx += 1
        
        if self._es_movimiento_valido(nx, ny):
            return nx, ny
        return x, y # Si choca con la pared o árbol, se queda donde estaba

    def _en_zona_segura(self, x, y):
        """Verifica si la coordenada está a 1 paso de un árbol (sombra segura)."""
        # Revisamos si hay algún árbol a 1 cuadrito de distancia (diagonales incluidas)
        for ax, ay in self.arboles:
            if abs(ax - x) <= 1 and abs(ay - y) <= 1:
                return True
        return False

    def _matar_jugador(self, i, recompensas):
        """Lógica que se dispara cuando un jugador llega a 0 HP"""
        jugador = self.jugadores[i]
        recompensas[i] -= 50
        # En modo cooperativo, perder al compañero también duele al equipo
        if self.modo_cooperativo:
            for k, otro in enumerate(self.jugadores):
                if k != i and otro["hp"] > 0:
                    recompensas[k] -= 30
        # print(f"¡Jugador {i} ha MUERTO!")
        # El bosque recupera las frutas
        for _ in range(jugador["frutas_comidas"]):
            self._generar_fruta_nueva()
        jugador["frutas_comidas"] = 0

    def _finalizar_step(self, recompensas, recompensas_bestias=None):
        """Acumula la puntuación base de héroes y bestias y devuelve el estado actualizado."""
        for i, jugador in enumerate(self.jugadores):
            jugador["puntuacion_actual"] += recompensas[i]
        if recompensas_bestias is None:
            recompensas_bestias = [0.0] * len(self.criaturas)
        self.ultimas_recompensas_bestias = recompensas_bestias
        for b_idx in range(len(self.criaturas)):
            self.puntuaciones_bestias[b_idx] += recompensas_bestias[b_idx]
        return self.obtener_estado(), recompensas, self.juego_terminado

    def step(self, acciones, acciones_bestias=None, senales=None, senales_bestias=None):
        if self.juego_terminado:
            self.ultimas_recompensas_bestias = [0.0] * len(self.criaturas)
            return self.obtener_estado(), [0.0] * self.num_jugadores, True
        
        # NUEVO: Incrementar el contador de pasos en cada tick del juego
        self.pasos_actuales += 1
        self.eventos_sonido_heroes = []

        recompensas = [0.0] * self.num_jugadores
        recompensas_bestias = [0.0] * len(self.criaturas)
        pos_heroes_ant = [(j["x"], j["y"]) for j in self.jugadores]

        # # 1. MOVER JUGADORES
        # for i, jugador in enumerate(self.jugadores):
        #     if jugador["hp"] <= 0: continue

        #     jugador["x"], jugador["y"] = self._mover_entidad(jugador["x"], jugador["y"], acciones[i])
        #     pos = (jugador["x"], jugador["y"])
        #     recompensas[i] -= 1 # Penalización por tiempo

        #     # Comer fruta
        #     if pos in self.frutas:
        #         jugador["hp"] += 1
        #         jugador["frutas_comidas"] += 1
        #         self.frutas.remove(pos)
        #         recompensas[i] += 10
        #         # print(f"Jugador {i} comió fruta! HP: {jugador['hp']}")

        #     # Ganar
        #     if pos == self.salida:
        #         recompensas[i] += 100
        #         self.juego_terminado = True
        #         # print(f"¡Jugador {i} GANÓ EL JUEGO!")
        #         return self.obtener_estado(), recompensas, self.juego_terminado

        # 1. MOVER JUGADORES
        fase_cambiada_este_turno = False
        for i, jugador in enumerate(self.jugadores):
            if jugador["hp"] <= 0: continue

            # Guardamos la posición antes de mover para saber si se quedó trabado
            x_ant, y_ant = jugador["x"], jugador["y"]
            salida_visible_antes = (self.fase_juego < 3) or (
                abs(x_ant - self.salida[0]) <= self.radio_niebla
                and abs(y_ant - self.salida[1]) <= self.radio_niebla
            )
            dist_salida_ant = abs(x_ant - self.salida[0]) + abs(y_ant - self.salida[1])

            jugador["x"], jugador["y"] = self._mover_entidad(jugador["x"], jugador["y"], acciones[i])
            pos = (jugador["x"], jugador["y"])
            self._registrar_movimiento_memoria(False, i, jugador["x"], jugador["y"], acciones[i])
            if self.comunicacion:
                senal_i = senales[i] if (senales is not None and i < len(senales)) else 0
                self._registrar_senal(False, i, jugador["x"], jugador["y"], senal_i, recompensas)
            
            # --- NUEVO SISTEMA DE PREMIOS Y CASTIGOS ---
            # Si intentó moverse pero se quedó en el mismo sitio (chocó con pared o árbol)
            if x_ant == jugador["x"] and y_ant == jugador["y"] and acciones[i] != 4:
                recompensas[i] -= 5  # Fuerte dolor de cabeza por chocar
            else:
                recompensas[i] -= 1  # Penalización normal por el paso del tiempo

            # Reward Shaping: premiar acercarse / castigar alejarse solo si la salida era visible
            if salida_visible_antes:
                dist_salida_nueva = abs(jugador["x"] - self.salida[0]) + abs(jugador["y"] - self.salida[1])
                recompensas[i] += (dist_salida_ant - dist_salida_nueva) * self.recompensa_acercamiento

            # Comer fruta (cura hasta hp_max_heroe para mantener la regla de 2 toques letales)
            if pos in self.frutas:
                jugador["hp"] = min(self.hp_max_heroe, jugador["hp"] + 1)
                jugador["frutas_comidas"] += 1
                self.frutas.remove(pos)
                recompensas[i] += 20  # ¡Antes era 10, ahora es un manjar!

            # Exploración en Fase 3: premiar descubrimiento de niebla nueva (1 vez por casilla)
            if self.fase_juego == 3:
                visibles = self._celdas_en_vision(jugador["x"], jugador["y"])
                nuevas = visibles - self.exploradas_fase3[i]
                if nuevas:
                    self.exploradas_fase3[i].update(nuevas)
                    recompensas[i] += len(nuevas) * self.recompensa_niebla

            # Ganar
            # --- NUEVO: SISTEMA DE 3 FASES ---
            if pos == self.salida and not fase_cambiada_este_turno:
                if self.fase_juego == 1:
                    recompensas[i] += 100
                    if self.modo_cooperativo:
                        for k, otro in enumerate(self.jugadores):
                            if k != i and otro["hp"] > 0:
                                recompensas[k] += 70
                    # Regenerar todas las frutas sin duplicar coordenadas
                    self.frutas = []
                    for _ in range(self.num_jugadores * 5):
                        self._generar_fruta_nueva()
                    # Intercambiar Puertas (Teletransporte de salida)
                    self.entrada, self.salida = self.salida, self.entrada
                    self.fase_juego = 2
                    fase_cambiada_este_turno = True
                    
                elif self.fase_juego == 2:
                    recompensas[i] += 200
                    if self.modo_cooperativo:
                        for k, otro in enumerate(self.jugadores):
                            if k != i and otro["hp"] > 0:
                                recompensas[k] += 150
                    # Intercambiar Puertas nuevamente
                    self.entrada, self.salida = self.salida, self.entrada
                    self.fase_juego = 3
                    self._inicializar_exploracion_fase3()
                    fase_cambiada_este_turno = True
                    
                elif self.fase_juego == 3:
                    recompensas[i] += 1000
                    if self.modo_cooperativo:
                        companeros_vivos = [
                            k for k, otro in enumerate(self.jugadores) if k != i and otro["hp"] > 0
                        ]
                        if companeros_vivos:
                            # Sinergia de equipo: nadie queda atrás
                            recompensas[i] += 200
                            for k in companeros_vivos:
                                recompensas[k] += 800
                    self.ganador_id = i # Registramos quién fue el campeón
                    self.ganador_bando = "heroes"
                    self.juego_terminado = True
                    for b_idx in range(len(self.criaturas)):
                        recompensas_bestias[b_idx] -= 200.0
                    return self._finalizar_step(recompensas, recompensas_bestias)

        # 2. MOVER CRIATURAS / BESTIAS (IA b0, b1 o aleatorio si acciones_bestias es None)
        pos_bestias_ant = list(self.criaturas)
        heroes_vivos_pos = [(j["x"], j["y"]) for j in self.jugadores if j["hp"] > 0]
        nuevas_criaturas = []

        for b_idx, (cx, cy) in enumerate(self.criaturas):
            if acciones_bestias is not None and b_idx < len(acciones_bestias):
                accion_b = acciones_bestias[b_idx]
            else:
                accion_b = random.randint(0, 4)

            dist_ant = (
                min(abs(cx - hx) + abs(cy - hy) for hx, hy in heroes_vivos_pos)
                if heroes_vivos_pos
                else 0
            )
            nx, ny = self._mover_entidad(cx, cy, accion_b)
            self._registrar_movimiento_memoria(True, b_idx, nx, ny, accion_b)
            if self.comunicacion:
                senal_b = senales_bestias[b_idx] if (senales_bestias is not None and b_idx < len(senales_bestias)) else 0
                self._registrar_senal(True, b_idx, nx, ny, senal_b, recompensas_bestias)

            # Castigo por chocar con árbol/borde o por paso del tiempo
            if nx == cx and ny == cy and accion_b != 4:
                recompensas_bestias[b_idx] -= 5.0
            else:
                recompensas_bestias[b_idx] -= 1.0

            # Reward Shaping de caza: acercarse al héroe vivo más cercano
            if heroes_vivos_pos:
                dist_nueva = min(abs(nx - hx) + abs(ny - hy) for hx, hy in heroes_vivos_pos)
                recompensas_bestias[b_idx] += (dist_ant - dist_nueva) * self.recompensa_acercamiento

            # Si la bestia come una fruta (niega curación a los héroes)
            if (nx, ny) in self.frutas:
                self.frutas.remove((nx, ny))
                self._generar_fruta_nueva()
                recompensas_bestias[b_idx] += 10.0

            # Ataque global en puertas (desactivado por defecto cuando las bestias son IA)
            if self.ataque_global_puertas and ((nx, ny) == self.salida or (nx, ny) == self.entrada):
                self.flash_alerta = 4
                for i, jugador in enumerate(self.jugadores):
                    if jugador["hp"] > 0 and not self._en_zona_segura(jugador["x"], jugador["y"]):
                        jugador["hp"] -= 1
                        recompensas[i] -= 10
                        if jugador["hp"] <= 0:
                            self._matar_jugador(i, recompensas)

            nuevas_criaturas.append((nx, ny))
        self.criaturas = nuevas_criaturas

        # 3. COLISIONES DIRECTAS HÉROE-BESTIA (2 toques fuera de sombra = eliminación)
        for i, jugador in enumerate(self.jugadores):
            if jugador["hp"] <= 0: continue
            pos = (jugador["x"], jugador["y"])

            bestias_que_tocaron = []
            for b_idx, pos_b in enumerate(self.criaturas):
                cruce_frontal = (pos == pos_bestias_ant[b_idx] and pos_b == pos_heroes_ant[i])
                if pos == pos_b or cruce_frontal:
                    bestias_que_tocaron.append(b_idx)

            if bestias_que_tocaron:
                if self._en_zona_segura(jugador["x"], jugador["y"]):
                    # El héroe está protegido bajo la sombra de un árbol
                    pass
                else:
                    jugador["hp"] -= 1
                    recompensas[i] -= 20
                    self.flash_alerta = 3
                    for b_idx in bestias_que_tocaron:
                        recompensas_bestias[b_idx] += 150.0  # Premio por tocar/morder al héroe
                    if self.comunicacion or self.modo_cooperativo:
                        for otro_b in range(len(self.criaturas)):
                            if otro_b not in bestias_que_tocaron:
                                recompensas_bestias[otro_b] += 40.0  # Asistencia de manada
                    if jugador["hp"] <= 0:
                        self._matar_jugador(i, recompensas)
                        for b_idx in bestias_que_tocaron:
                            recompensas_bestias[b_idx] += 400.0  # Gran premio por eliminar al héroe
                        if self.comunicacion or self.modo_cooperativo:
                            for otro_b in range(len(self.criaturas)):
                                if otro_b not in bestias_que_tocaron:
                                    recompensas_bestias[otro_b] += 100.0  # Asistencia en eliminación

        # NUEVO CONDICIONAL DE CIERRE:
        # A. Si todos los héroes murieron, ¡GANAN LAS BESTIAS!
        if all(j["hp"] <= 0 for j in self.jugadores):
            self.juego_terminado = True
            self.ganador_bando = "bestias"
            for b_idx in range(len(self.criaturas)):
                recompensas_bestias[b_idx] += 800.0
            return self._finalizar_step(recompensas, recompensas_bestias)

        # B. Si se acabaron los pasos permitidos (Timeout)
        if self.pasos_actuales >= self.max_pasos:
            self.juego_terminado = True
            for i in range(self.num_jugadores):
                recompensas[i] -= 20
            for b_idx in range(len(self.criaturas)):
                recompensas_bestias[b_idx] -= 20.0
            return self._finalizar_step(recompensas, recompensas_bestias)

        return self._finalizar_step(recompensas, recompensas_bestias)

    def obtener_estados_bestias(self):
        """
        Genera el estado de observación para cada bestia IA (b0, b1...).
        Códigos del mapa de bestia:
          0=suelo, 1=sombra, 2=árbol, 3=fruta, 5=salida, 6=entrada,
          7=otra bestia, 8=YO (esta bestia), 9=héroe vivo.
        """
        estados_bestias = []
        heroes_vivos = [
            {
                "x": j["x"],
                "y": j["y"],
                "hp": j["hp"],
                "en_sombra": self._en_zona_segura(j["x"], j["y"]),
            }
            for j in self.jugadores
            if j["hp"] > 0
        ]

        for b_idx, (bx, by) in enumerate(self.criaturas):
            mapa = [[0 for _ in range(self.columnas)] for _ in range(self.filas)]

            for ax, ay in self.arboles:
                for dx in [-1, 0, 1]:
                    for dy in [-1, 0, 1]:
                        nx, ny = ax + dx, ay + dy
                        if 0 <= nx < self.columnas and 0 <= ny < self.filas:
                            mapa[ny][nx] = 1
            for ax, ay in self.arboles:
                mapa[ay][ax] = 2
            for fx, fy in self.frutas:
                mapa[fy][fx] = 3

            mapa[self.entrada[1]][self.entrada[0]] = 6
            mapa[self.salida[1]][self.salida[0]] = 5

            for j_idx, (ox, oy) in enumerate(self.criaturas):
                if j_idx != b_idx:
                    mapa[oy][ox] = 7
            for h in heroes_vivos:
                mapa[h["y"]][h["x"]] = 9
            mapa[by][bx] = 8

            hist_b = self.historial_movs_bestias[b_idx]
            ult_acc_b = (
                hist_b[-1][2] if len(hist_b) >= 1 else -1,
                hist_b[-2][2] if len(hist_b) >= 2 else -1,
            )
            estados_bestias.append(
                {
                    "mapa": mapa,
                    "heroes": heroes_vivos,
                    "fase_juego": self.fase_juego,
                    "num_heroes_total": self.num_jugadores,
                    "puntuacion_actual": self.puntuaciones_bestias[b_idx],
                    "memoria_visitas": self.visitas_bestias[b_idx].copy(),
                    "memoria_ultimo_paso": self.ultimo_paso_bestias[b_idx].copy(),
                    "ultimas_acciones": ult_acc_b,
                    "pasos_actuales": self.pasos_actuales,
                    "max_pasos": self.max_pasos,
                    "casillas_unicas": int(np.count_nonzero(self.visitas_bestias[b_idx])),
                    "comunicacion": self._obtener_info_comunicacion(True, b_idx),
                }
            )

        return estados_bestias

    def obtener_estado(self):
        """
        Genera una "fotografía" matemática del tablero para cada IA.
        Devuelve una lista de diccionarios, uno por cada jugador vivo.
        """
        estados_jugadores = []

        for i, jugador in enumerate(self.jugadores):
            # 1. Crear una matriz vacía llena de ceros (Suelo)
            # Nota: En programación de matrices se usa [Y][X] (Filas x Columnas)
            mapa = [[0 for _ in range(self.columnas)] for _ in range(self.filas)]

            # 2. Imprimir las Zonas Seguras (Sombras) -> Valor 1
            for ax, ay in self.arboles:
                for dx in [-1, 0, 1]:
                    for dy in [-1, 0, 1]:
                        nx, ny = ax + dx, ay + dy
                        if 0 <= nx < self.columnas and 0 <= ny < self.filas:
                            mapa[ny][nx] = 1
                            
            # 3. Imprimir Árboles (Paredes) -> Valor 2 (Sobrescribe la sombra central)
            for ax, ay in self.arboles:
                mapa[ay][ax] = 2

            # 4. Imprimir Frutas -> Valor 3
            for fx, fy in self.frutas:
                mapa[fy][fx] = 3

            # 5. Imprimir Criaturas -> Valor 4
            for cx, cy in self.criaturas:
                mapa[cy][cx] = 4

            # 6. Imprimir Puertas -> Entrada (6) y Salida (5)
            mapa[self.entrada[1]][self.entrada[0]] = 6
            mapa[self.salida[1]][self.salida[0]] = 5

            # 7. Imprimir a los Rivales -> Valor 7
            for j, otro_jugador in enumerate(self.jugadores):
                if otro_jugador["hp"] > 0 and j != i:
                    mapa[otro_jugador["y"]][otro_jugador["x"]] = 7

            # 8. Imprimir a la propia IA ("YO") -> Valor 8
            if jugador["hp"] > 0:
                mapa[jugador["y"]][jugador["x"]] = 8

            # --- NUEVO: NIEBLA DE GUERRA (Solo en Fase 3) ---
            if self.fase_juego == 3:
                for y in range(self.filas):
                    for x in range(self.columnas):
                        # Calculamos la distancia desde el jugador a cada casilla
                        distancia_x = abs(x - jugador["x"])
                        distancia_y = abs(y - jugador["y"])
                        
                        # Si está a más de 2 casillas en cualquier dirección, ocultamos la info
                        if distancia_x > 2 or distancia_y > 2:
                            mapa[y][x] = -1 # -1 significa "Oscuridad/Desconocido" para la Red Neuronal

            # 9. Empaquetar la matriz junto con las estadísticas personales y memoria de 400 pasos
            hist_h = self.historial_movs_heroes[i]
            ult_acc_h = (
                hist_h[-1][2] if len(hist_h) >= 1 else -1,
                hist_h[-2][2] if len(hist_h) >= 2 else -1,
            )
            estado_personal = {
                "mapa": mapa,             # Lo que la IA "ve"
                "hp": jugador["hp"],      # Su vida actual
                "frutas": jugador["frutas_comidas"], # Su inventario
                "exploradas_fase3": set(self.exploradas_fase3[i]) if self.fase_juego == 3 else set(),
                "puntuacion_actual": jugador["puntuacion_actual"],
                "meta_ranking": self.meta_ranking,
                "memoria_visitas": self.visitas_heroes[i].copy(),
                "memoria_ultimo_paso": self.ultimo_paso_heroes[i].copy(),
                "ultimas_acciones": ult_acc_h,
                "pasos_actuales": self.pasos_actuales,
                "max_pasos": self.max_pasos,
                "casillas_unicas": int(np.count_nonzero(self.visitas_heroes[i])),
                "comunicacion": self._obtener_info_comunicacion(False, i),
            }
            
            estados_jugadores.append(estado_personal)

        return estados_jugadores

    def render(self):
        # 1. Inicializar ventana y cache de sprites 16-bit una sola vez
        ancho_mapa = self.columnas * self.tamano_celda
        alto_mapa = self.filas * self.tamano_celda

        if not hasattr(self, 'pantalla'):
            pygame.init()
            self.pantalla = pygame.display.set_mode((ancho_mapa, alto_mapa + self.altura_hud))
            pygame.display.set_caption("Gimnasio Nano IA: El Bosque")
            self.reloj = pygame.time.Clock()
            self.sprites = BibliotecaSprites(self.tamano_celda)
            self.fuente_hud = pygame.font.SysFont("consolas", 13, bold=True)
            self.fuente_hud_peq = pygame.font.SysFont("consolas", 11, bold=True)

            self.sombra_virgen = pygame.Surface((self.tamano_celda, self.tamano_celda))
            self.sombra_virgen.set_alpha(235)
            self.sombra_virgen.fill((6, 8, 14))

            self.sombra_explorada = pygame.Surface((self.tamano_celda, self.tamano_celda))
            self.sombra_explorada.set_alpha(135)
            self.sombra_explorada.fill((14, 22, 34))

            if self.comunicacion:
                self.sonidos = SintetizadorHormiga()

        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif evento.type == pygame.KEYDOWN and evento.key == pygame.K_m:
                self.alternar_silencio()

        # Reproducir voces de hormiga de los héroes que hablaron en este turno (dragones mudos)
        if self.comunicacion and self.sonidos is not None and self.eventos_sonido_heroes:
            for h_idx, sim in self.eventos_sonido_heroes:
                self.sonidos.reproducir_heroe(h_idx, sim)
            self.eventos_sonido_heroes = []

        self.frame_render += 1
        y_off = self.altura_hud

        # --- 2. DIBUJAR HUD SUPERIOR RETRO ---
        pygame.draw.rect(self.pantalla, (24, 20, 30), (0, 0, ancho_mapa, self.altura_hud))
        pygame.draw.line(self.pantalla, (218, 174, 52), (0, self.altura_hud - 2), (ancho_mapa, self.altura_hud - 2), 2)

        fase_texto = f"FASE {self.fase_juego}/3" + (" [NIEBLA]" if self.fase_juego == 3 else "")
        fase_color = (255, 214, 72) if self.fase_juego == 3 else (152, 232, 168)
        self.pantalla.blit(self.fuente_hud.render(fase_texto, True, fase_color), (10, 6))

        pasos_txt = self.fuente_hud_peq.render(f"Turnos: {self.pasos_actuales}/{self.max_pasos}", True, (205, 210, 220))
        self.pantalla.blit(pasos_txt, (10, 26))

        # Mostrar estado (corazones + puntos) de los primeros 2 héroes en el HUD
        for idx, j in enumerate(self.jugadores[:2]):
            col_x = 175 + idx * 155
            color_badge = (78, 204, 86) if idx == 0 else (92, 178, 250)
            etiqueta = self.fuente_hud_peq.render(f"H{idx}:", True, color_badge)
            self.pantalla.blit(etiqueta, (col_x, 7))

            if j["hp"] > 0:
                corazones_visibles = min(j["hp"], 5)
                for h_i in range(corazones_visibles):
                    self.pantalla.blit(self.sprites.corazon, (col_x + 26 + h_i * 15, 6))
                if j["hp"] > 5:
                    extra = self.fuente_hud_peq.render(f"+{j['hp'] - 5}", True, (255, 168, 178))
                    self.pantalla.blit(extra, (col_x + 26 + 5 * 15 + 2, 7))
            else:
                ko_txt = self.fuente_hud_peq.render("CAÍDO", True, (230, 82, 82))
                self.pantalla.blit(ko_txt, (col_x + 26, 7))

            pts_j = j.get("puntuacion_actual", 0.0)
            info_j = self.fuente_hud_peq.render(f"Pts:{pts_j:5.0f} F:{j['frutas_comidas']}", True, (226, 226, 232))
            self.pantalla.blit(info_j, (col_x, 26))

        # Barra de señales emergentes en el HUD cuando la comunicación está activa
        if self.comunicacion:
            pygame.draw.line(self.pantalla, (58, 52, 74), (0, 44), (ancho_mapa, 44), 1)
            etiq_com = self.fuente_hud_peq.render("COM:", True, (180, 186, 210))
            self.pantalla.blit(etiq_com, (10, 47))

            def _simbolo_activo(entry):
                edad = self.pasos_actuales - entry["paso"]
                if entry["simbolo"] > 0 and 0 <= edad < self.ttl_senal:
                    return entry["simbolo"]
                return 0

            cx_hud = 52
            slots_hud = []
            for idx_h, sh in enumerate(self.senales_heroes[:2]):
                slots_hud.append((f"H{idx_h}", _simbolo_activo(sh), (110, 215, 145), False))
            for idx_b, sb in enumerate(self.senales_bestias[:2]):
                slots_hud.append((f"B{idx_b}", _simbolo_activo(sb), (240, 128, 118), True))

            for nombre_slot, sim_s, col_lbl, es_bestia_slot in slots_hud:
                lbl_surf = self.fuente_hud_peq.render(f"{nombre_slot}:", True, col_lbl)
                self.pantalla.blit(lbl_surf, (cx_hud, 47))
                cx_hud += lbl_surf.get_width() + 2
                paleta_col = COLORES_SENAL_BESTIA if es_bestia_slot else COLORES_SENAL
                paleta_sim = SIMBOLOS_SENAL_BESTIA if es_bestia_slot else SIMBOLOS_SENAL
                col_s = paleta_col.get(sim_s, (110, 115, 130))
                txt_s = paleta_sim.get(sim_s, "·")
                sim_surf = self.fuente_hud_peq.render(txt_s, True, col_s)
                self.pantalla.blit(sim_surf, (cx_hud, 47))
                cx_hud += 28

            sfx_txt = "[M:MUTE]" if (self.sonidos is not None and self.sonidos.silenciado) else "[M:SFX]"
            sfx_col = (210, 110, 110) if (self.sonidos is not None and self.sonidos.silenciado) else (150, 215, 175)
            leyenda = self.fuente_hud_peq.render(sfx_txt, True, sfx_col)
            self.pantalla.blit(leyenda, (ancho_mapa - leyenda.get_width() - 10, 47))

        # --- 3. DIBUJAR TERRENO DEL BOSQUE ---
        def pos_px(coordenada):
            return coordenada[0] * self.tamano_celda, y_off + coordenada[1] * self.tamano_celda

        for y in range(self.filas):
            py = y_off + y * self.tamano_celda
            for x in range(self.columnas):
                self.pantalla.blit(self.sprites.obtener_suelo(x, y), (x * self.tamano_celda, py))

        # Zonas seguras (sombra 3x3 alrededor de los árboles)
        sombras_dibujadas = set()
        for ax, ay in self.arboles:
            for dx in [-1, 0, 1]:
                for dy in [-1, 0, 1]:
                    nx, ny = ax + dx, ay + dy
                    if 0 <= nx < self.columnas and 0 <= ny < self.filas and (nx, ny) not in sombras_dibujadas:
                        sombras_dibujadas.add((nx, ny))
                        self.pantalla.blit(self.sprites.sombra_zona, pos_px((nx, ny)))

        # Portales (Entrada rúnica azul y Salida dorada animada)
        self.pantalla.blit(self.sprites.entrada, pos_px(self.entrada))
        sprite_salida = self.sprites.salidas[(self.frame_render // 4) % 2]
        self.pantalla.blit(sprite_salida, pos_px(self.salida))

        # Árboles frondosos y frutas brillantes
        for a in self.arboles:
            self.pantalla.blit(self.sprites.arbol, pos_px(a))
        for f in self.frutas:
            self.pantalla.blit(self.sprites.fruta, pos_px(f))

        # Dragones IA animados (B0 carmesí, B1 obsidiana/esmeralda, aleteo en 2 frames)
        for idx, c in enumerate(self.criaturas):
            sprite_dragon = self.sprites.obtener_dragon(idx, (self.frame_render // 3 + idx) % 2)
            self.pantalla.blit(sprite_dragon, pos_px(c))

        # Héroes (estilo Link con túnica verde/azul)
        for j in self.jugadores:
            if j["hp"] > 0:
                px, py = pos_px((j["x"], j["y"]))
                if self._en_zona_segura(j["x"], j["y"]):
                    # Halo sutil de protección cuando el héroe está bajo sombra segura
                    pygame.draw.circle(
                        self.pantalla,
                        (120, 238, 168),
                        (px + self.tamano_celda // 2, py + self.tamano_celda // 2),
                        self.tamano_celda // 2 - 1,
                        1,
                    )
                self.pantalla.blit(self.sprites.obtener_heroe(j["id"]), (px, py))

        # --- 4. NIEBLA DE GUERRA DE 2 NIVELES (Fase 3) ---
        if hasattr(self, 'fase_juego') and self.fase_juego == 3:
            exploradas_global = set().union(*self.exploradas_fase3) if self.exploradas_fase3 else set()
            for y in range(self.filas):
                py = y_off + y * self.tamano_celda
                for x in range(self.columnas):
                    visible = False
                    for jugador in self.jugadores:
                        if jugador["hp"] > 0:
                            if abs(x - jugador["x"]) <= self.radio_niebla and abs(y - jugador["y"]) <= self.radio_niebla:
                                visible = True
                                break

                    if not visible:
                        sombra = self.sombra_explorada if (x, y) in exploradas_global else self.sombra_virgen
                        self.pantalla.blit(sombra, (x * self.tamano_celda, py))

        # --- 5. ONDAS SONORAS Y BURBUJAS DE COMUNICACIÓN EMERGENTE (atraviesan la niebla) ---
        if self.comunicacion:
            capa_ondas = pygame.Surface((ancho_mapa, alto_mapa), pygame.SRCALPHA)
            emisores = [
                ("H", idx, entry, False) for idx, entry in enumerate(self.senales_heroes)
            ] + [
                ("B", idx, entry, True) for idx, entry in enumerate(self.senales_bestias)
            ]
            for pref, idx_e, entry, es_dragon in emisores:
                edad = self.pasos_actuales - entry["paso"]
                sim = entry["simbolo"]
                if sim > 0 and 0 <= edad < self.ttl_senal:
                    paleta_col = COLORES_SENAL_BESTIA if es_dragon else COLORES_SENAL
                    paleta_sim = SIMBOLOS_SENAL_BESTIA if es_dragon else SIMBOLOS_SENAL
                    color_rgb = paleta_col.get(sim, (220, 220, 220))
                    rec = max(0.2, 1.0 - float(edad) / float(self.ttl_senal))
                    cx_px = entry["x"] * self.tamano_celda + self.tamano_celda // 2
                    cy_px = entry["y"] * self.tamano_celda + self.tamano_celda // 2
                    radio_base = int(12 + edad * 11 + (self.frame_render % 4))
                    alpha_ext = int(185 * rec)

                    if es_dragon:
                        # Onda angular (rombo rúnico) para la lengua ancestral dracónica
                        pts_ext = [
                            (cx_px, cy_px - radio_base),
                            (cx_px + radio_base, cy_px),
                            (cx_px, cy_px + radio_base),
                            (cx_px - radio_base, cy_px),
                        ]
                        pygame.draw.polygon(capa_ondas, (*color_rgb, alpha_ext), pts_ext, 2)
                        if edad <= 1:
                            r_int = max(6, radio_base - 8)
                            pts_int = [
                                (cx_px, cy_px - r_int),
                                (cx_px + r_int, cy_px),
                                (cx_px, cy_px + r_int),
                                (cx_px - r_int, cy_px),
                            ]
                            pygame.draw.polygon(capa_ondas, (*color_rgb, int(110 * rec)), pts_int, 1)
                    else:
                        # Onda circular suave para las voces de los héroes
                        pygame.draw.circle(capa_ondas, (*color_rgb, alpha_ext), (cx_px, cy_px), radio_base, 2)
                        if edad <= 1:
                            pygame.draw.circle(
                                capa_ondas, (*color_rgb, int(110 * rec)), (cx_px, cy_px), max(6, radio_base - 8), 1
                            )

                    # Etiqueta/burbuja compacta sobre el emisor
                    txt_badge = f"{pref}{idx_e}:{paleta_sim[sim]}"
                    surf_txt = self.fuente_hud_peq.render(txt_badge, True, color_rgb)
                    bw = surf_txt.get_width() + 6
                    bh = surf_txt.get_height() + 2
                    bx_pill = max(2, min(ancho_mapa - bw - 2, cx_px - bw // 2))
                    by_pill = max(2, cy_px - self.tamano_celda // 2 - bh - 2)
                    pygame.draw.rect(capa_ondas, (16, 16, 26, int(215 * rec)), (bx_pill, by_pill, bw, bh), border_radius=4)
                    pygame.draw.rect(capa_ondas, (*color_rgb, int(220 * rec)), (bx_pill, by_pill, bw, bh), 1, border_radius=4)
                    capa_ondas.blit(surf_txt, (bx_pill + 3, by_pill + 1))

            self.pantalla.blit(capa_ondas, (0, y_off))

        # Destello rojo breve en el borde si un dragón lanzó ataque global en una puerta
        if self.flash_alerta > 0:
            pygame.draw.rect(self.pantalla, (235, 52, 52), (0, y_off, ancho_mapa, alto_mapa), 4)
            self.flash_alerta -= 1

        pygame.display.flip()
        self.reloj.tick(10)