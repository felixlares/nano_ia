import random
import pygame
import sys

class BosqueEnv:
    def __init__(self, num_jugadores):
        self.columnas = 20
        self.filas = 30
        self.num_jugadores = num_jugadores
        self.tamano_celda = 20
        self.juego_terminado = False

        # NUEVO: Control de tiempo máximo por partida para evitar bucles
        self.pasos_actuales = 0
        self.max_pasos = 400 # Límite de 400 movimientos por partida
        self.radio_niebla = 2
        self.recompensa_niebla = 0.5 # Premio por cada casilla nueva revelada en Fase 3
        self.recompensa_acercamiento = 1.5 # Reward shaping por acercarse/alejarse de la salida visible
        self.meta_ranking = 0.0 # Récord actual del ranking (para que las IAs conozcan la meta)
        
        self.entrada = None
        self.salida = None
        self.arboles = []
        self.frutas = []
        self.criaturas = []
        self.jugadores = []
        self.exploradas_fase3 = [set() for _ in range(num_jugadores)]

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
        self.exploradas_fase3 = [set() for _ in range(self.num_jugadores)]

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
        # print(f"¡Jugador {i} ha MUERTO!")
        # El bosque recupera las frutas
        for _ in range(jugador["frutas_comidas"]):
            self._generar_fruta_nueva()
        jugador["frutas_comidas"] = 0

    def _finalizar_step(self, recompensas):
        """Acumula la puntuación base de cada jugador y devuelve el estado actualizado."""
        for i, jugador in enumerate(self.jugadores):
            jugador["puntuacion_actual"] += recompensas[i]
        return self.obtener_estado(), recompensas, self.juego_terminado

    def step(self, acciones):
        if self.juego_terminado:
            return self.obtener_estado(), [0.0] * self.num_jugadores, True
        
        # NUEVO: Incrementar el contador de pasos en cada tick del juego
        self.pasos_actuales += 1

        recompensas = [0.0] * self.num_jugadores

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

            # Comer fruta (Aumentamos el premio para motivarlos a desviarse)
            if pos in self.frutas:
                jugador["hp"] += 1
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
                    # Intercambiar Puertas nuevamente
                    self.entrada, self.salida = self.salida, self.entrada
                    self.fase_juego = 3
                    self._inicializar_exploracion_fase3()
                    fase_cambiada_este_turno = True
                    
                elif self.fase_juego == 3:
                    recompensas[i] += 1000
                    self.ganador_id = i # Registramos quién fue el campeón
                    self.juego_terminado = True
                    return self._finalizar_step(recompensas)

        # 2. MOVER CRIATURAS
        nuevas_criaturas = []
        for cx, cy in self.criaturas:
            nx, ny = self._mover_entidad(cx, cy, random.randint(0, 4))
            
            # Si la criatura come una fruta
            if (nx, ny) in self.frutas:
                self.frutas.remove((nx, ny))
                self._generar_fruta_nueva()
                # print("¡Una criatura se comió una fruta! El bosque generó otra.")

            # Si la criatura pisa Entrada o Salida (Ataque global)
            if (nx, ny) == self.salida or (nx, ny) == self.entrada:
                # print("¡ALERTA GLOBAL! Criatura en puerta.")
                for i, jugador in enumerate(self.jugadores):
                    if jugador["hp"] > 0 and not self._en_zona_segura(jugador["x"], jugador["y"]):
                        jugador["hp"] -= 1
                        recompensas[i] -= 10
                        # print(f"Jugador {i} sufre daño global. HP: {jugador['hp']}")
                        if jugador["hp"] <= 0:
                            self._matar_jugador(i, recompensas)

            nuevas_criaturas.append((nx, ny))
        self.criaturas = nuevas_criaturas

        # 3. COLISIONES DIRECTAS JUGADOR-CRIATURA
        for i, jugador in enumerate(self.jugadores):
            if jugador["hp"] <= 0: continue
            pos = (jugador["x"], jugador["y"])
            
            if pos in self.criaturas:
                if self._en_zona_segura(jugador["x"], jugador["y"]):
                    # print(f"Jugador {i} se escondió en la sombra de un árbol.")
                    pass
                else:
                    jugador["hp"] -= 1
                    recompensas[i] -= 20
                    # print(f"Jugador {i} fue mordido! HP: {jugador['hp']}")
                    if jugador["hp"] <= 0:
                        self._matar_jugador(i, recompensas)

        # NUEVO CONDICIONAL DE CIERRE: 
        # A. Si se acabaron los pasos permitidos (Timeout)
        if self.pasos_actuales >= self.max_pasos:
            self.juego_terminado = True
            for i in range(self.num_jugadores):
                recompensas[i] -= 20 # Castigo leve por agotamiento de tiempo
            return self._finalizar_step(recompensas)

        # B. Si todos los jugadores murieron, la partida termina de inmediato
        if all(j["hp"] <= 0 for j in self.jugadores):
            self.juego_terminado = True
            return self._finalizar_step(recompensas)

        return self._finalizar_step(recompensas)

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

            # 9. Empaquetar la matriz junto con las estadísticas personales
            estado_personal = {
                "mapa": mapa,             # Lo que la IA "ve"
                "hp": jugador["hp"],      # Su vida actual
                "frutas": jugador["frutas_comidas"], # Su inventario
                "exploradas_fase3": set(self.exploradas_fase3[i]) if self.fase_juego == 3 else set(),
                "puntuacion_actual": jugador["puntuacion_actual"],
                "meta_ranking": self.meta_ranking,
            }
            
            estados_jugadores.append(estado_personal)

        return estados_jugadores

    def render(self):
        # 1. Inicializar ventana
        if not hasattr(self, 'pantalla'):
            pygame.init()
            self.pantalla = pygame.display.set_mode((self.columnas * self.tamano_celda, self.filas * self.tamano_celda))
            pygame.display.set_caption("Gimnasio Nano IA: El Bosque")
            self.reloj = pygame.time.Clock()

        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

        # Colores
        COLOR_SUELO = (34, 139, 34)      # Verde oscuro para el pasto
        COLOR_ENTRADA = (0, 0, 255)      # Azul
        COLOR_SALIDA = (255, 215, 0)     # Dorado / Amarillo
        COLOR_ARBOL = (139, 69, 19)      # Marrón
        COLOR_FRUTA = (255, 69, 0)       # Rojo anaranjado
        COLOR_CRIATURA = (128, 0, 128)   # Morado
        COLOR_JUGADOR = (0, 255, 255)    # Cian (Celeste)
        COLOR_SOMBRA = (25, 110, 25)     # Verde un poco más oscuro para la zona segura

        self.pantalla.fill(COLOR_SUELO)

        def dibujar_celda(coordenada, color):
            x, y = coordenada
            rect = pygame.Rect(x * self.tamano_celda, y * self.tamano_celda, self.tamano_celda, self.tamano_celda)
            pygame.draw.rect(self.pantalla, color, rect)
            pygame.draw.rect(self.pantalla, (20, 100, 20), rect, 1)

        # Dibujar zonas seguras (sombras de los árboles)
        for ax, ay in self.arboles:
            for dx in [-1, 0, 1]:
                for dy in [-1, 0, 1]:
                    nx, ny = ax + dx, ay + dy
                    if 0 <= nx < self.columnas and 0 <= ny < self.filas:
                        dibujar_celda((nx, ny), COLOR_SOMBRA)

        # Dibujar elementos
        dibujar_celda(self.entrada, COLOR_ENTRADA)
        dibujar_celda(self.salida, COLOR_SALIDA)
        for a in self.arboles: dibujar_celda(a, COLOR_ARBOL)
        for f in self.frutas: dibujar_celda(f, COLOR_FRUTA)
        for c in self.criaturas: dibujar_celda(c, COLOR_CRIATURA)
        for j in self.jugadores: 
            if j["hp"] > 0: # Solo dibujamos IAs vivas
                dibujar_celda((j["x"], j["y"]), COLOR_JUGADOR)

        # ==========================================
        # EFECTO VISUAL: NIEBLA DE GUERRA DE 2 NIVELES (Fase 3)
        # ==========================================
        if hasattr(self, 'fase_juego') and self.fase_juego == 3:
            exploradas_global = set().union(*self.exploradas_fase3) if self.exploradas_fase3 else set()

            sombra_virgen = pygame.Surface((self.tamano_celda, self.tamano_celda))
            sombra_virgen.set_alpha(240)  # Niebla nunca explorada (casi negro)
            sombra_virgen.fill((0, 0, 0))

            sombra_explorada = pygame.Surface((self.tamano_celda, self.tamano_celda))
            sombra_explorada.set_alpha(140)  # Zona ya descubierta fuera del radio actual
            sombra_explorada.fill((10, 15, 25))

            for y in range(self.filas):
                for x in range(self.columnas):
                    visible = False
                    for jugador in self.jugadores:
                        if jugador["hp"] > 0:
                            if abs(x - jugador["x"]) <= self.radio_niebla and abs(y - jugador["y"]) <= self.radio_niebla:
                                visible = True
                                break

                    if not visible:
                        sombra = sombra_explorada if (x, y) in exploradas_global else sombra_virgen
                        self.pantalla.blit(sombra, (x * self.tamano_celda, y * self.tamano_celda))

        pygame.display.flip()
        self.reloj.tick(10)