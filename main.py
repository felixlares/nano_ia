import pygame
from entorno.bosque_env import BosqueEnv
from agentes.nano_ia import AgenteIA, AgenteBestia, GestorHallOfFame


def demo_visual():
    """Ejecuta una partida visual adversarial: Héroes (H0/H1) vs Dragones IA (b0/b1)."""
    num_jugadores = 2
    juego = BosqueEnv(num_jugadores)
    agentes = [AgenteIA(id_agente=i) for i in range(num_jugadores)]
    bestias = [AgenteBestia(id_bestia=i) for i in range(num_jugadores)]
    hall = GestorHallOfFame(carpeta_modelos=agentes[0].carpeta_modelos)
    _, record_top1 = hall.obtener_meta_ranking("campeon")

    # Cargamos los cerebros de héroes y dragones en modo exhibición
    for agente in agentes + bestias:
        agente.cargar_memoria()
        agente.epsilon = 0.0

    print("[*] Abriendo ventana gráfica: Héroes (H0/H1) vs Dragones IA (b0/b1)...")
    if record_top1 > 0:
        print(f"[*] Récord actual del ranking (meta para héroes): {record_top1:.1f} pts")
    print("[*] Cierra la ventana de Pygame cuando quieras salir del programa.")

    estados = juego.reset(meta_ranking=record_top1)
    estados_bestias = juego.obtener_estados_bestias()
    juego.render()

    while True:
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

        acciones_bestias = [
            bestia.tomar_decision(estados_bestias[b_idx])
            for b_idx, bestia in enumerate(bestias)
        ]

        estados, _, terminado = juego.step(acciones, acciones_bestias=acciones_bestias)
        estados_bestias = juego.obtener_estados_bestias()
        juego.render()

        if terminado:
            if juego.ganador_bando == "heroes":
                print(f"🏆 ¡Héroe {juego.ganador_id} escapó del bosque! Reiniciando en 3 segundos...")
            elif juego.ganador_bando == "bestias":
                print("🐉 ¡Los Dragones IA (b0 y b1) acorralaron y eliminaron a los héroes! Reiniciando en 3 segundos...")
            else:
                print("⏱️ ¡Tiempo agotado! Reiniciando mapa en 3 segundos...")
            pygame.time.delay(3000)
            estados = juego.reset(meta_ranking=record_top1)
            estados_bestias = juego.obtener_estados_bestias()


if __name__ == "__main__":
    demo_visual()
