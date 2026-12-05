import pygame
from entorno.bosque_env import BosqueEnv
from agentes.nano_ia import AgenteIA

def entrenar_ias():
    num_jugadores = 2
    juego = BosqueEnv(num_jugadores)
    
    # Inicializar a los agentes (historial limpio para esta sesión)
    agentes = [AgenteIA(id_agente=i, reiniciar_historial=True) for i in range(num_jugadores)]
    
    # Respaldar cerebros previos y cargar memorias compatibles manteniendo exploración
    total_partidas = 500
    for agente in agentes:
        agente.respaldar_memoria()
        agente.cargar_memoria(modo_exhibicion=False)
        agente.configurar_decaimiento(total_partidas)

    print(f"\n[*] Iniciando entrenamiento masivo por {total_partidas} partidas...")
    episodio_actual = 0

    try:
        for episodio in range(1, total_partidas + 1):
            episodio_actual = episodio
            estados = juego.reset()
            terminado = False
            
            puntuaciones = [0] * num_jugadores
            victorias = [False] * num_jugadores

            while not terminado:
                estaban_vivos = [juego.jugadores[i]["hp"] > 0 for i in range(num_jugadores)]

                # 1. Cada IA toma su decisión basada en el estado actual
                acciones = []
                for i, agente in enumerate(agentes):
                    if estaban_vivos[i]:
                        accion = agente.tomar_decision(estados[i])
                        acciones.append(accion)
                    else:
                        acciones.append(4) # Si está muerto, se queda quieto

                # 2. El entorno procesa las acciones de todos
                siguientes_estados, recompensas, terminado = juego.step(acciones)

                # 3. Acumular las recompensas y entrenar a los agentes que estaban vivos
                for i, agente in enumerate(agentes):
                    puntuaciones[i] += recompensas[i]
                    if estaban_vivos[i]:
                        terminado_agente = terminado or (juego.jugadores[i]["hp"] <= 0)
                        agente.aprender(estados[i], acciones[i], recompensas[i], siguientes_estados[i], terminado_agente)

                estados = siguientes_estados

            if juego.ganador_id is not None:
                victorias[juego.ganador_id] = True

            # 4. Registrar la partida en el historial CSV y actualizar epsilon de cada agente
            for i, agente in enumerate(agentes):
                agente.registrar_partida(episodio, puntuaciones[i], victorias[i])

            # Mostrar progreso y actualizar cerebros cada 50 partidas
            if episodio % 50 == 0:
                for agente in agentes:
                    agente.guardar_memoria()
                print(f"--- Partida {episodio}/{total_partidas} completada (cerebros actualizados) ---")
                print(f"   -> Agente 0 | Puntuación: {puntuaciones[0]} | Epsilon: {agentes[0].epsilon:.3f}")
                print(f"   -> Agente 1 | Puntuación: {puntuaciones[1]} | Epsilon: {agentes[1].epsilon:.3f}")
    except KeyboardInterrupt:
        print(f"\n[!] Entrenamiento interrumpido en la partida {episodio_actual}. Guardando progreso...")

    # 5. Guardar los cerebros definitivos en el disco duro (.pth)
    for agente in agentes:
        agente.guardar_memoria()

    print("\n[*] ¡Entrenamiento finalizado con éxito! Cerebros guardados.\n")

def demo_visual():
    """Ejecuta una partida visual con los cerebros ya entrenados."""
    num_jugadores = 2
    juego = BosqueEnv(num_jugadores)
    agentes = [AgenteIA(id_agente=i) for i in range(num_jugadores)]
    
    # Cargamos la memoria y bajamos la exploración a 0 (solo aplican su cerebro)
    for agente in agentes:
        agente.cargar_memoria()
        agente.epsilon = 0.0 

    print("[*] Abriendo ventana gráfica para demostración en vivo...")
    print("[*] Cierra la ventana de Pygame cuando quieras salir del programa.")
    
    estados = juego.reset()
    
    juego.render()

    while True:
        # Escuchar eventos de cierre de ventana
        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                pygame.quit()
                return

        acciones = []
        for i, agente in enumerate(agentes):
            if juego.jugadores[i]["hp"] > 0:
                acciones.append(agente.tomar_decision(estados[i]))
            else:
                acciones.append(4)

        estados, _, terminado = juego.step(acciones)
        juego.render()

        if terminado:
            print("¡Partida de demostración finalizada! Reiniciando mapa en 3 segundos...")
            pygame.time.delay(3000)
            estados = juego.reset()

def demo_una_partida():
    """Ejecuta una ÚNICA partida visual con los cerebros ya entrenados."""
    num_jugadores = 2
    juego = BosqueEnv(num_jugadores)
    agentes = [AgenteIA(id_agente=i) for i in range(num_jugadores)]
    
    # Cargamos la memoria guardada y desactivamos la exploración (epsilon = 0)
    for agente in agentes:
        agente.cargar_memoria()
        agente.epsilon = 0.0 

    print("[*] Iniciando una única partida en vivo con los cerebros entrenados...")
    estados = juego.reset()

    juego.render()

    terminado = False
    while not terminado:
        # Permitir cerrar la ventana manualmente si se desea
        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                pygame.quit()
                return

        acciones = []
        for i, agente in enumerate(agentes):
            if juego.jugadores[i]["hp"] > 0:
                acciones.append(agente.tomar_decision(estados[i]))
            else:
                acciones.append(4) # Quieto si está muerto

        estados, _, terminado = juego.step(acciones)
        juego.render()

    print("[*] ¡Partida finalizada! Pausando 3 segundos antes de cerrar la ventana...")
    pygame.time.delay(3000)
    pygame.quit()

if __name__ == "__main__":
    # Paso 1: Entrenar en segundo plano
    entrenar_ias()
    
    # Paso 2: Mostrar el resultado visualmente
    demo_visual()

    # Ejecutamos únicamente la partida individual de prueba
    # demo_una_partida()