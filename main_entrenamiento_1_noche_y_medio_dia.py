import time
from entorno.bosque_env import BosqueEnv
from agentes.nano_ia import AgenteIA


def entrenar_ganador_en_solitario(agente_ganador, partidas=15, max_pasos=400, mostrar_juego=False):
    """El premio del campeón: refuerzo rápido en solitario sin bloquear el entrenamiento."""
    juego_solo = BosqueEnv(num_jugadores=1)
    juego_solo.max_pasos = max_pasos

    for _ in range(partidas):
        estados = juego_solo.reset()
        terminado = False

        while not terminado:
            accion = agente_ganador.tomar_decision(estados[0])
            siguientes_estados, recompensas, terminado = juego_solo.step([accion])
            agente_ganador.aprender(estados[0], accion, recompensas[0], siguientes_estados[0], terminado)
            estados = siguientes_estados
            if mostrar_juego:
                juego_solo.render()


def entrenar_modo_rapido(episodios=100, mostrar_juego=False):
    num_jugadores = 2
    juego = BosqueEnv(num_jugadores)
    agentes = [AgenteIA(id_agente=i, reiniciar_historial=True) for i in range(num_jugadores)]

    # Respaldar cerebros finales previos y ajustar decaimiento de epsilon al total de episodios
    for agente in agentes:
        agente.respaldar_memoria()
        agente.configurar_decaimiento(episodios)

    print(
        f"🚀 Iniciando entrenamiento de {episodios} episodios "
        f"(decaimiento epsilon={agentes[0].decaimiento:.4f})..."
    )
    tiempo_inicio = time.time()
    episodio_actual = 0

    try:
        for episodio in range(1, episodios + 1):
            episodio_actual = episodio
            estados = juego.reset()
            terminado = False
            pasos = 0
            limite_pasos = 400
            ganador_episodio = None
            puntuacion_total = [0] * num_jugadores

            while not terminado and pasos < limite_pasos:
                estaban_vivos = [juego.jugadores[i]["hp"] > 0 for i in range(num_jugadores)]
                acciones = []
                for i, agente in enumerate(agentes):
                    if estaban_vivos[i]:
                        acciones.append(agente.tomar_decision(estados[i]))
                    else:
                        acciones.append(4)  # Si murió, se queda quieto

                siguientes_estados, recompensas, terminado = juego.step(acciones)

                for i, agente in enumerate(agentes):
                    puntuacion_total[i] += recompensas[i]

                    # Aprender también del paso en el que el agente muere
                    if estaban_vivos[i]:
                        terminado_agente = terminado or (juego.jugadores[i]["hp"] <= 0)
                        agente.aprender(
                            estados[i], acciones[i], recompensas[i], siguientes_estados[i], terminado_agente
                        )

                estados = siguientes_estados
                pasos += 1

                if mostrar_juego:
                    juego.render()

                # Verificar si alguien ganó las 3 fases para darle el entrenamiento de élite
                if terminado and hasattr(juego, "ganador_id") and juego.ganador_id is not None:
                    id_campeon = juego.ganador_id
                    ganador_episodio = id_campeon

                    print(f"🏆 [Ep {episodio}] ¡Agente {id_campeon} superó las 3 fases! Refuerzo élite (15 partidas)...")
                    agentes[id_campeon].guardar_memoria(f"cerebro_agente{id_campeon}_CAMPEON_ep{episodio}.pth")

                    entrenar_ganador_en_solitario(
                        agentes[id_campeon], partidas=15, max_pasos=400, mostrar_juego=mostrar_juego
                    )

                    agentes[id_campeon].guardar_memoria(f"cerebro_agente{id_campeon}_ELITE_ep{episodio}.pth")
                    # Actualizar también el cerebro final de inmediato para que main.py tenga lo más reciente
                    agentes[id_campeon].guardar_memoria()
                    juego.ganador_id = None

            # Registrar métricas en el CSV y actualizar epsilon
            for i, agente in enumerate(agentes):
                victoria = (ganador_episodio == i)
                agente.registrar_partida(episodio, puntuacion_total[i], victoria)

            # Guardado periódico del cerebro final + reporte de progreso cada 25 episodios
            if episodio % 25 == 0 or episodio == episodios:
                for agente in agentes:
                    agente.guardar_memoria()
                print(
                    f"💾 [Episodio {episodio}/{episodios}] Cerebros final actualizados | "
                    f"Agente 0: {puntuacion_total[0]} pts (eps={agentes[0].epsilon:.3f}) | "
                    f"Agente 1: {puntuacion_total[1]} pts (eps={agentes[1].epsilon:.3f})"
                )

            if episodio % 1000 == 0:
                print(f"💾 [Episodio {episodio}] Guardando checkpoint de seguridad...")
                for i, agente in enumerate(agentes):
                    agente.guardar_memoria(f"cerebro_agente{i}_ep{episodio}.pth")

    except KeyboardInterrupt:
        print(f"\n[!] Entrenamiento interrumpido manualmente en el episodio {episodio_actual}.")

    # Guardado final garantizado (tanto al terminar como al pulsar Ctrl+C)
    print(f"💾 Guardando cerebros finales (cerebro_agente*_final.pth) tras {episodio_actual} episodios...")
    for agente in agentes:
        agente.guardar_memoria()

    tiempo_fin = time.time()
    minutos = round((tiempo_fin - tiempo_inicio) / 60, 2)
    print(f"✅ ¡Entrenamiento finalizado en {minutos} minutos! Ya puedes probar con: python main.py")


if __name__ == "__main__":
    entrenar_modo_rapido(100)
