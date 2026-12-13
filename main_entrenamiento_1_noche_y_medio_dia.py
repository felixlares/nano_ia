import sys
import time
from entorno.bosque_env import BosqueEnv
from agentes.nano_ia import AgenteIA, GestorHallOfFame


def entrenar_ganador_en_solitario(
    agente_ganador,
    hall=None,
    partidas=15,
    max_pasos=400,
    mostrar_juego=False,
):
    """El premio del campeón: refuerzo rápido en solitario. Devuelve la puntuación media base."""
    juego_solo = BosqueEnv(num_jugadores=1)
    juego_solo.max_pasos = max_pasos
    puntuaciones = []

    for _ in range(partidas):
        _, meta_elite = hall.obtener_meta_ranking("campeon") if hall else (0.0, 0.0)
        estados = juego_solo.reset(meta_ranking=meta_elite)
        terminado = False
        puntos_partida = 0.0

        while not terminado:
            accion = agente_ganador.tomar_decision(estados[0])
            siguientes_estados, recompensas, terminado = juego_solo.step([accion])
            puntos_partida += recompensas[0]

            recompensa_aprender = recompensas[0]
            if terminado and juego_solo.ganador_id == 0 and hall is not None:
                bonus_solo, _ = hall.calcular_bonus_ranking("campeon", puntos_partida)
                recompensa_aprender += bonus_solo

            agente_ganador.aprender(estados[0], accion, recompensa_aprender, siguientes_estados[0], terminado)
            estados = siguientes_estados
            if mostrar_juego:
                juego_solo.render()

        puntuaciones.append(puntos_partida)

    return sum(puntuaciones) / max(1, len(puntuaciones))


def entrenar_modo_rapido(episodios=50, mostrar_juego=False):
    num_jugadores = 2
    juego = BosqueEnv(num_jugadores)
    agentes = [AgenteIA(id_agente=i, reiniciar_historial=True) for i in range(num_jugadores)]
    hall = GestorHallOfFame(carpeta_modelos=agentes[0].carpeta_modelos, max_campeones=3, max_elites=2)

    # Respaldar cerebros finales previos y ajustar decaimiento de epsilon al total de episodios
    for agente in agentes:
        agente.respaldar_memoria()
        agente.configurar_decaimiento(episodios)

    print(
        f"🚀 Iniciando entrenamiento de {episodios} episodios "
        f"(decaimiento epsilon={agentes[0].decaimiento:.4f})...",
        flush=True,
    )
    tiempo_inicio = time.time()
    episodio_actual = 0

    try:
        for episodio in range(1, episodios + 1):
            episodio_actual = episodio
            _, record_actual = hall.obtener_meta_ranking("campeon")
            estados = juego.reset(meta_ranking=record_actual)
            terminado = False
            pasos = 0
            limite_pasos = 400
            ganador_episodio = None
            puntuacion_total = [0.0] * num_jugadores

            while not terminado and pasos < limite_pasos:
                estaban_vivos = [juego.jugadores[i]["hp"] > 0 for i in range(num_jugadores)]
                acciones = []
                for i, agente in enumerate(agentes):
                    if estaban_vivos[i]:
                        acciones.append(agente.tomar_decision(estados[i]))
                    else:
                        acciones.append(4)  # Si murió, se queda quieto

                siguientes_estados, recompensas, terminado = juego.step(acciones)

                for i in range(num_jugadores):
                    puntuacion_total[i] += recompensas[i]

                # Calcular bonus de ranking ANTES de registrar el nuevo récord (sin inflar puntuacion_total)
                id_campeon = juego.ganador_id if (terminado and juego.ganador_id is not None) else None
                bonus_ranking = 0.0
                tipo_bonus = None
                if id_campeon is not None:
                    bonus_ranking, tipo_bonus = hall.calcular_bonus_ranking("campeon", puntuacion_total[id_campeon])

                for i, agente in enumerate(agentes):
                    # Aprender también del paso en el que el agente muere (y con bonus si empata/supera récord)
                    if estaban_vivos[i]:
                        terminado_agente = terminado or (juego.jugadores[i]["hp"] <= 0)
                        recompensa_aprender = recompensas[i] + (bonus_ranking if i == id_campeon else 0.0)
                        agente.aprender(
                            estados[i], acciones[i], recompensa_aprender, siguientes_estados[i], terminado_agente
                        )

                estados = siguientes_estados
                pasos += 1

                if mostrar_juego:
                    juego.render()

                # Verificar si alguien ganó las 3 fases para evaluar Top-3 Campeones y Top-2 Élites
                if id_campeon is not None:
                    ganador_episodio = id_campeon
                    pts_campeon = puntuacion_total[id_campeon]

                    if tipo_bonus == "SUPERO_RECORD":
                        print(
                            f"🔥 [Ep {episodio}] ¡Agente {id_campeon} SUPERÓ el récord ({pts_campeon:.1f} > {record_actual:.1f})! "
                            f"Bonus DOBLE de aprendizaje: +{bonus_ranking:.0f}",
                            flush=True,
                        )
                    elif tipo_bonus == "EMPATO_RANKING":
                        print(
                            f"✨ [Ep {episodio}] ¡Agente {id_campeon} empató/igualó el ranking ({pts_campeon:.1f} pts)! "
                            f"Bonus de aprendizaje: +{bonus_ranking:.0f}",
                            flush=True,
                        )

                    entro_camp, puesto_camp = hall.registrar_si_mejora(
                        "campeon", agentes[id_campeon], pts_campeon, episodio
                    )
                    if entro_camp:
                        print(
                            f"🏆 [Ep {episodio}] ¡Nuevo CAMPEÓN Top #{puesto_camp}! "
                            f"(Agente {id_campeon}, {pts_campeon:.1f} pts)",
                            flush=True,
                        )

                    media_elite = entrenar_ganador_en_solitario(
                        agentes[id_campeon],
                        hall=hall,
                        partidas=15,
                        max_pasos=400,
                        mostrar_juego=mostrar_juego,
                    )

                    entro_elite, puesto_elite = hall.registrar_si_mejora(
                        "elite", agentes[id_campeon], media_elite, episodio
                    )
                    if entro_elite:
                        print(
                            f"⭐ [Ep {episodio}] ¡Nuevo ÉLITE Top #{puesto_elite}! "
                            f"(Agente {id_campeon}, media solitario {media_elite:.1f} pts)",
                            flush=True,
                        )

                    # Mantener actualizado el cerebro final del ganador
                    agentes[id_campeon].guardar_memoria()
                    juego.ganador_id = None

            # Registrar métricas en el CSV y actualizar epsilon
            for i, agente in enumerate(agentes):
                victoria = (ganador_episodio == i)
                agente.registrar_partida(episodio, puntuacion_total[i], victoria)

            niebla_info = ""
            if juego.fase_juego == 3:
                exploradas_max = max((len(s) for s in juego.exploradas_fase3), default=0)
                pct_niebla = (exploradas_max / float(juego.filas * juego.columnas)) * 100.0
                niebla_info = f" | Niebla: {pct_niebla:.0f}%"

            _, meta_post = hall.obtener_meta_ranking("campeon")
            print(
                f"[Ep {episodio:3d}/{episodios}] Fase {juego.fase_juego}{niebla_info} | "
                f"A0: {puntuacion_total[0]:6.1f} pts | A1: {puntuacion_total[1]:6.1f} pts | "
                f"Récord: {meta_post:6.1f} | eps={agentes[0].epsilon:.3f}",
                flush=True,
            )

            # Guardado periódico del cerebro final cada 25 episodios
            if episodio % 25 == 0 or episodio == episodios:
                for agente in agentes:
                    agente.guardar_memoria()
                print(f"💾 [Episodio {episodio}/{episodios}] Cerebros final actualizados.", flush=True)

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
    num_episodios = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    entrenar_modo_rapido(num_episodios)
