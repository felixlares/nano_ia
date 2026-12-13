import sys
import time
from entorno.bosque_env import BosqueEnv
from agentes.nano_ia import AgenteIA, AgenteBestia, GestorHallOfFame


def entrenar_ganador_en_solitario(
    agente_ganador,
    hall=None,
    bestia_sparring=None,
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
        estados_b = juego_solo.obtener_estados_bestias()
        terminado = False
        puntos_partida = 0.0

        while not terminado:
            accion = agente_ganador.tomar_decision(estados[0])
            acciones_b = (
                [bestia_sparring.tomar_decision(estados_b[0])]
                if bestia_sparring is not None
                else None
            )
            siguientes_estados, recompensas, terminado = juego_solo.step([accion], acciones_bestias=acciones_b)
            puntos_partida += recompensas[0]

            recompensa_aprender = recompensas[0]
            if terminado and juego_solo.ganador_id == 0 and hall is not None:
                bonus_solo, _ = hall.calcular_bonus_ranking("campeon", puntos_partida)
                recompensa_aprender += bonus_solo

            agente_ganador.aprender(estados[0], accion, recompensa_aprender, siguientes_estados[0], terminado)
            estados = siguientes_estados
            estados_b = juego_solo.obtener_estados_bestias()
            if mostrar_juego:
                juego_solo.render()

        puntuaciones.append(puntos_partida)

    return sum(puntuaciones) / max(1, len(puntuaciones))


def entrenar_modo_rapido(episodios=50, mostrar_juego=False):
    num_jugadores = 2
    juego = BosqueEnv(num_jugadores)
    agentes = [AgenteIA(id_agente=i, reiniciar_historial=True) for i in range(num_jugadores)]
    bestias = [AgenteBestia(id_bestia=i, reiniciar_historial=True) for i in range(num_jugadores)]
    hall = GestorHallOfFame(carpeta_modelos=agentes[0].carpeta_modelos, max_campeones=3, max_elites=2)

    # Respaldar cerebros previos y ajustar decaimiento de epsilon de héroes y bestias (b0, b1)
    for agente in agentes + bestias:
        agente.respaldar_memoria()
        agente.configurar_decaimiento(episodios)

    print(
        f"🚀 Iniciando entrenamiento adversarial (Héroes h0/h1 vs Dragones b0/b1) por {episodios} episodios "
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
            estados_bestias = juego.obtener_estados_bestias()
            terminado = False
            pasos = 0
            limite_pasos = 400
            ganador_episodio = None
            puntuacion_total = [0.0] * num_jugadores
            puntuacion_bestias = [0.0] * num_jugadores

            while not terminado and pasos < limite_pasos:
                estaban_vivos = [juego.jugadores[i]["hp"] > 0 for i in range(num_jugadores)]
                acciones = []
                for i, agente in enumerate(agentes):
                    if estaban_vivos[i]:
                        acciones.append(agente.tomar_decision(estados[i]))
                    else:
                        acciones.append(4)  # Si murió, se queda quieto

                acciones_bestias = [
                    bestia.tomar_decision(estados_bestias[b_idx])
                    for b_idx, bestia in enumerate(bestias)
                ]

                siguientes_estados, recompensas, terminado = juego.step(
                    acciones, acciones_bestias=acciones_bestias
                )
                siguientes_estados_bestias = juego.obtener_estados_bestias()
                recompensas_bestias = juego.ultimas_recompensas_bestias

                for i in range(num_jugadores):
                    puntuacion_total[i] += recompensas[i]
                for b_idx in range(num_jugadores):
                    puntuacion_bestias[b_idx] += recompensas_bestias[b_idx]

                # Calcular bonus de ranking ANTES de registrar el nuevo récord (sin inflar puntuacion_total)
                id_campeon = juego.ganador_id if (terminado and juego.ganador_id is not None) else None
                bonus_ranking = 0.0
                tipo_bonus = None
                if id_campeon is not None:
                    bonus_ranking, tipo_bonus = hall.calcular_bonus_ranking("campeon", puntuacion_total[id_campeon])

                # Aprender: Héroes
                for i, agente in enumerate(agentes):
                    if estaban_vivos[i]:
                        terminado_agente = terminado or (juego.jugadores[i]["hp"] <= 0)
                        recompensa_aprender = recompensas[i] + (bonus_ranking if i == id_campeon else 0.0)
                        agente.aprender(
                            estados[i], acciones[i], recompensa_aprender, siguientes_estados[i], terminado_agente
                        )

                # Aprender: Dragones IA (b0, b1)
                for b_idx, bestia in enumerate(bestias):
                    bestia.aprender(
                        estados_bestias[b_idx],
                        acciones_bestias[b_idx],
                        recompensas_bestias[b_idx],
                        siguientes_estados_bestias[b_idx],
                        terminado,
                    )

                estados = siguientes_estados
                estados_bestias = siguientes_estados_bestias
                pasos += 1

                if mostrar_juego:
                    juego.render()

                # Verificar si un héroe ganó las 3 fases para evaluar Top-3 Campeones y Top-2 Élites
                if id_campeon is not None:
                    ganador_episodio = id_campeon
                    nombre_campeon = agentes[id_campeon].id_agente
                    pts_campeon = puntuacion_total[id_campeon]

                    if tipo_bonus == "SUPERO_RECORD":
                        print(
                            f"🔥 [Ep {episodio}] ¡Héroe {nombre_campeon} SUPERÓ el récord ({pts_campeon:.1f} > {record_actual:.1f})! "
                            f"Bonus DOBLE: +{bonus_ranking:.0f}",
                            flush=True,
                        )
                    elif tipo_bonus == "EMPATO_RANKING":
                        print(
                            f"✨ [Ep {episodio}] ¡Héroe {nombre_campeon} empató/igualó el ranking ({pts_campeon:.1f} pts)! "
                            f"Bonus: +{bonus_ranking:.0f}",
                            flush=True,
                        )

                    entro_camp, puesto_camp = hall.registrar_si_mejora(
                        "campeon", agentes[id_campeon], pts_campeon, episodio
                    )
                    if entro_camp:
                        print(
                            f"🏆 [Ep {episodio}] ¡Nuevo CAMPEÓN Top #{puesto_camp}! "
                            f"(Héroe {nombre_campeon}, {pts_campeon:.1f} pts)",
                            flush=True,
                        )

                    media_elite = entrenar_ganador_en_solitario(
                        agentes[id_campeon],
                        hall=hall,
                        bestia_sparring=bestias[0],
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
                            f"(Héroe {nombre_campeon}, media solitario {media_elite:.1f} pts)",
                            flush=True,
                        )

                    agentes[id_campeon].guardar_memoria()
                    juego.ganador_id = None

            # Registrar métricas en los CSV (héroes y bestias) y actualizar epsilon
            victoria_bestias = (juego.ganador_bando == "bestias")
            for i, agente in enumerate(agentes):
                agente.registrar_partida(episodio, puntuacion_total[i], ganador_episodio == i)
            for b_idx, bestia in enumerate(bestias):
                bestia.registrar_partida(episodio, puntuacion_bestias[b_idx], victoria_bestias)

            niebla_info = ""
            if juego.fase_juego == 3:
                exploradas_max = max((len(s) for s in juego.exploradas_fase3), default=0)
                pct_niebla = (exploradas_max / float(juego.filas * juego.columnas)) * 100.0
                niebla_info = f" ({pct_niebla:.0f}%)"

            if juego.ganador_bando == "heroes":
                bando_txt = f"H{ganador_episodio} 🗡️"
            elif juego.ganador_bando == "bestias":
                bando_txt = "DRAGONES 🐉"
            else:
                bando_txt = "TIEMPO ⏱️"

            print(
                f"[Ep {episodio:3d}/{episodios}] F{juego.fase_juego}{niebla_info} | {bando_txt:11s} | "
                f"H0:{puntuacion_total[0]:6.0f} H1:{puntuacion_total[1]:6.0f} | "
                f"B0:{puntuacion_bestias[0]:6.0f} B1:{puntuacion_bestias[1]:6.0f} | "
                f"eps={agentes[0].epsilon:.3f}",
                flush=True,
            )

            # Guardado periódico de héroes (h0/h1) y bestias (b0/b1) cada 25 episodios
            if episodio % 25 == 0 or episodio == episodios:
                for agente in agentes + bestias:
                    agente.guardar_memoria()
                print(f"💾 [Episodio {episodio}/{episodios}] Cerebros final (h0/h1 + b0/b1) actualizados.", flush=True)

    except KeyboardInterrupt:
        print(f"\n[!] Entrenamiento interrumpido manualmente en el episodio {episodio_actual}.")

    # Guardado final garantizado (héroes h0/h1 + bestias b0/b1)
    print(f"💾 Guardando cerebros finales (h0/h1 y b0/b1) tras {episodio_actual} episodios...")
    for agente in agentes + bestias:
        agente.guardar_memoria()

    tiempo_fin = time.time()
    minutos = round((tiempo_fin - tiempo_inicio) / 60, 2)
    print(f"✅ ¡Entrenamiento completado en {minutos} minutos! Prueba la batalla con: python main.py")


if __name__ == "__main__":
    num_episodios = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    entrenar_modo_rapido(num_episodios)
