import pygame
from entorno.bosque_env import BosqueEnv
from agentes.nano_ia import AgenteIA, GestorHallOfFame


def demo_visual():
    """Ejecuta una partida visual con los cerebros ya entrenados."""
    num_jugadores = 2
    juego = BosqueEnv(num_jugadores)
    agentes = [AgenteIA(id_agente=i) for i in range(num_jugadores)]
    hall = GestorHallOfFame(carpeta_modelos=agentes[0].carpeta_modelos)
    _, record_top1 = hall.obtener_meta_ranking("campeon")
    
    # Cargamos la memoria y bajamos la exploración a 0 (solo aplican su cerebro)
    for agente in agentes:
        agente.cargar_memoria()
        agente.epsilon = 0.0 

    print("[*] Abriendo ventana gráfica para demostración en vivo...")
    if record_top1 > 0:
        print(f"[*] Récord actual del ranking (meta para las IAs): {record_top1:.1f} pts")
    print("[*] Cierra la ventana de Pygame cuando quieras salir del programa.")
    
    estados = juego.reset(meta_ranking=record_top1)
    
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
            estados = juego.reset(meta_ranking=record_top1)

if __name__ == "__main__":
    demo_visual()