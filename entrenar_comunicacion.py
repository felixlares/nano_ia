"""
Entrenamiento de Comunicación Emergente (RIAL - Double DQN de Doble Cabeza)
para El Bosque:
  - Héroes cooperativos (h0, h1) con canal privado de 3 señales (α, β, γ) + Silencio.
  - Dragones coordinados (b0, b1) con su propio canal privado de 3 señales.
  - Guarda todo en `cerebros_guardados_com/` sin tocar tus cerebros base de `cerebros_guardados/`.

Uso:
  python entrenar_comunicacion.py 200              # Warm-start desde cerebros_guardados/
  python entrenar_comunicacion.py 300 --continuar  # Continúa entrenando los cerebros con comunicación
  python entrenar_comunicacion.py 300 --desde-cero # Entrena desde pesos nuevos
  python entrenar_comunicacion.py 50 --visual      # Muestra la simulación en Pygame
"""

import argparse
import os
import time

from entorno.bosque_env import BosqueEnv
from agentes.nano_ia import (
    AgenteIACom,
    AgenteBestiaCom,
    GestorHallOfFame,
    NUM_SENALES,
)


CARPETA_BASE = "cerebros_guardados"
CARPETA_COM = "cerebros_guardados_com"


def _elegir_ruta_base(candidatos):
    for nombre in candidatos:
        ruta = os.path.join(CARPETA_BASE, nombre)
        if os.path.exists(ruta):
            return ruta
    return None


def _formato_uso_senales(conteos, simbolos=("·", "α", "β", "γ")):
    total = max(1, sum(conteos))
    p1 = (conteos[1] / total) * 100.0
    p2 = (conteos[2] / total) * 100.0
    p3 = (conteos[3] / total) * 100.0
    return f"{simbolos[1]}:{p1:4.1f}% {simbolos[2]}:{p2:4.1f}% {simbolos[3]}:{p3:4.1f}%"


def entrenar_comunicacion(episodios=100, desde_cero=False, continuar=False, mostrar_juego=False):
    num_jugadores = 2
    juego = BosqueEnv(num_jugadores, comunicacion=True, modo_cooperativo=True)

    reiniciar_hist = not continuar
    agentes = [
        AgenteIACom(id_agente=i, reiniciar_historial=reiniciar_hist, carpeta_modelos=CARPETA_COM)
        for i in range(num_jugadores)
    ]
    bestias = [
        AgenteBestiaCom(id_bestia=i, reiniciar_historial=reiniciar_hist, carpeta_modelos=CARPETA_COM)
        for i in range(num_jugadores)
    ]
    hall = GestorHallOfFame(carpeta_modelos=CARPETA_COM, max_campeones=3, max_elites=2)

    # Respaldar cerebros previos de comunicación antes de sobrescribir
    for agente in agentes + bestias:
        agente.respaldar_memoria()

    # Inicialización: continuar, warm-start desde cerebros base o desde cero
    if continuar:
        print(f"[*] Continuando entrenamiento previo desde {CARPETA_COM}/...", flush=True)
        for agente in agentes + bestias:
            if agente.cargar_memoria(modo_exhibicion=False):
                agente.epsilon = 0.25
                agente.epsilon_senal = 0.45
    elif not desde_cero:
        print(f"[*] Aplicando warm-start desde {CARPETA_BASE}/ (si existen cerebros compatibles)...", flush=True)
        rutas_h = [
            _elegir_ruta_base(["cerebro_campeon_top1.pth", "cerebro_heroe_h0_final.pth"]),
            _elegir_ruta_base(["cerebro_campeon_top2.pth", "cerebro_campeon_top1.pth", "cerebro_heroe_h1_final.pth"]),
        ]
        rutas_b = [
            _elegir_ruta_base(["cerebro_bestia_b0_final.pth"]),
            _elegir_ruta_base(["cerebro_bestia_b1_final.pth", "cerebro_bestia_b0_final.pth"]),
        ]
        for idx, agente in enumerate(agentes):
            agente.heredar_cerebro_base(rutas_h[idx], epsilon_mov_inicial=0.35, epsilon_sen_inicial=1.0)
        for idx, bestia in enumerate(bestias):
            bestia.heredar_cerebro_base(rutas_b[idx], epsilon_mov_inicial=0.35, epsilon_sen_inicial=1.0)
    else:
        print("[*] Iniciando entrenamiento de comunicación emergente desde cero...", flush=True)

    for agente in agentes + bestias:
        agente.configurar_decaimiento(episodios)

    print(
        f"🗣️ Iniciando entrenamiento con Comunicación Emergente ({episodios} episodios) | "
        f"Héroes cooperativos vs Dragones | Carpeta: {CARPETA_COM}/",
        flush=True,
    )
    print(
        f"   eps_mov={agentes[0].epsilon:.2f} (decay={agentes[0].decaimiento:.4f}) | "
        f"eps_sen={agentes[0].epsilon_senal:.2f} (decay={agentes[0].decaimiento_senal:.4f})",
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
            conteo_sen_h = [0] * NUM_SENALES
            conteo_sen_b = [0] * NUM_SENALES

            while not terminado and pasos < limite_pasos:
                estaban_vivos = [juego.jugadores[i]["hp"] > 0 for i in range(num_jugadores)]
                acciones = []
                senales = []
                for i, agente in enumerate(agentes):
                    if estaban_vivos[i]:
                        acc_m, sen_m = agente.tomar_decision(estados[i])
                        acciones.append(acc_m)
                        senales.append(sen_m)
                        conteo_sen_h[sen_m] += 1
                    else:
                        acciones.append(4)
                        senales.append(0)

                acciones_bestias = []
                senales_bestias = []
                for b_idx, bestia in enumerate(bestias):
                    acc_b, sen_b = bestia.tomar_decision(estados_bestias[b_idx])
                    acciones_bestias.append(acc_b)
                    senales_bestias.append(sen_b)
                    conteo_sen_b[sen_b] += 1

                siguientes_estados, recompensas, terminado = juego.step(
                    acciones,
                    acciones_bestias=acciones_bestias,
                    senales=senales,
                    senales_bestias=senales_bestias,
                )
                siguientes_estados_bestias = juego.obtener_estados_bestias()
                recompensas_bestias = juego.ultimas_recompensas_bestias

                for i in range(num_jugadores):
                    puntuacion_total[i] += recompensas[i]
                for b_idx in range(num_jugadores):
                    puntuacion_bestias[b_idx] += recompensas_bestias[b_idx]

                id_campeon = juego.ganador_id if (terminado and juego.ganador_id is not None) else None
                bonus_ranking = 0.0
                tipo_bonus = None
                if id_campeon is not None:
                    bonus_ranking, tipo_bonus = hall.calcular_bonus_ranking("campeon", puntuacion_total[id_campeon])

                # Aprender: Héroes (doble cabeza: movimiento + señal)
                for i, agente in enumerate(agentes):
                    if estaban_vivos[i]:
                        terminado_agente = terminado or (juego.jugadores[i]["hp"] <= 0)
                        # En modo cooperativo el compañero vivo también recibe parte del bonus de récord
                        bonus_i = 0.0
                        if id_campeon is not None:
                            bonus_i = bonus_ranking if i == id_campeon else (bonus_ranking * 0.5)
                        recompensa_aprender = recompensas[i] + bonus_i
                        agente.aprender(
                            estados[i],
                            acciones[i],
                            senales[i],
                            recompensa_aprender,
                            siguientes_estados[i],
                            terminado_agente,
                        )

                # Aprender: Dragones IA (doble cabeza: movimiento + señal)
                for b_idx, bestia in enumerate(bestias):
                    bestia.aprender(
                        estados_bestias[b_idx],
                        acciones_bestias[b_idx],
                        senales_bestias[b_idx],
                        recompensas_bestias[b_idx],
                        siguientes_estados_bestias[b_idx],
                        terminado,
                    )

                estados = siguientes_estados
                estados_bestias = siguientes_estados_bestias
                pasos += 1

                if mostrar_juego:
                    juego.render()

                if id_campeon is not None:
                    ganador_episodio = id_campeon
                    nombre_campeon = agentes[id_campeon].id_agente
                    pts_campeon = puntuacion_total[id_campeon]
                    ambos_vivos = all(j["hp"] > 0 for j in juego.jugadores)

                    if tipo_bonus == "SUPERO_RECORD":
                        print(
                            f"🔥 [Ep {episodio}] ¡Equipo Héroe ({nombre_campeon}) SUPERÓ récord "
                            f"({pts_campeon:.1f} > {record_actual:.1f})! Bonus: +{bonus_ranking:.0f}",
                            flush=True,
                        )
                    elif tipo_bonus == "EMPATO_RANKING":
                        print(
                            f"✨ [Ep {episodio}] ¡Héroe {nombre_campeon} igualó ranking ({pts_campeon:.1f} pts)!",
                            flush=True,
                        )

                    entro_camp, puesto_camp = hall.registrar_si_mejora(
                        "campeon", agentes[id_campeon], pts_campeon, episodio
                    )
                    if entro_camp:
                        extra_coop = " [AMBOS VIVOS 🤝]" if ambos_vivos else ""
                        print(
                            f"🏆 [Ep {episodio}] ¡Nuevo CAMPEÓN COM Top #{puesto_camp}! "
                            f"({nombre_campeon}, {pts_campeon:.1f} pts){extra_coop}",
                            flush=True,
                        )

                    # Si ambos héroes sobrevivieron juntos, también evaluamos al compañero en 'elite'
                    if ambos_vivos:
                        media_equipo = sum(puntuacion_total) / float(num_jugadores)
                        otro_idx = 1 - id_campeon
                        entro_el, puesto_el = hall.registrar_si_mejora(
                            "elite", agentes[otro_idx], media_equipo, episodio
                        )
                        if entro_el:
                            print(
                                f"⭐ [Ep {episodio}] ¡Nuevo ÉLITE COOP Top #{puesto_el}! "
                                f"({agentes[otro_idx].id_agente}, media equipo {media_equipo:.1f} pts)",
                                flush=True,
                            )

                    agentes[id_campeon].guardar_memoria()
                    juego.ganador_id = None

            victoria_heroes = (juego.ganador_bando == "heroes")
            victoria_bestias = (juego.ganador_bando == "bestias")
            for i, agente in enumerate(agentes):
                agente.registrar_partida(episodio, puntuacion_total[i], victoria_heroes)
            for b_idx, bestia in enumerate(bestias):
                bestia.registrar_partida(episodio, puntuacion_bestias[b_idx], victoria_bestias)

            niebla_info = ""
            if juego.fase_juego == 3:
                exploradas_max = max((len(s) for s in juego.exploradas_fase3), default=0)
                pct_niebla = (exploradas_max / float(juego.filas * juego.columnas)) * 100.0
                niebla_info = f"({pct_niebla:2.0f}%)"

            if victoria_heroes:
                vivos_txt = "🤝" if all(j["hp"] > 0 for j in juego.jugadores) else "🗡️"
                bando_txt = f"H{ganador_episodio} {vivos_txt}"
            elif victoria_bestias:
                bando_txt = "DRAGONES 🐉"
            else:
                bando_txt = "TIEMPO ⏱️"

            print(
                f"[Ep {episodio:3d}/{episodios}] F{juego.fase_juego}{niebla_info:5s} | {bando_txt:11s} | "
                f"H0:{puntuacion_total[0]:6.0f} H1:{puntuacion_total[1]:6.0f} | "
                f"B0:{puntuacion_bestias[0]:6.0f} B1:{puntuacion_bestias[1]:6.0f} | "
                f"H[{_formato_uso_senales(conteo_sen_h)}] | "
                f"eM={agentes[0].epsilon:.2f} eS={agentes[0].epsilon_senal:.2f}",
                flush=True,
            )

            if episodio % 25 == 0 or episodio == episodios:
                for agente in agentes + bestias:
                    agente.guardar_memoria()
                print(
                    f"💾 [Ep {episodio}/{episodios}] Cerebros guardados en {CARPETA_COM}/ "
                    f"| Dragones[{_formato_uso_senales(conteo_sen_b, ('·', 'Ω', 'Ψ', 'Δ'))}]",
                    flush=True,
                )

    except KeyboardInterrupt:
        print(f"\n[!] Entrenamiento interrumpido manualmente en el episodio {episodio_actual}.")

    print(f"💾 Guardando cerebros finales en {CARPETA_COM}/ tras {episodio_actual} episodios...")
    for agente in agentes + bestias:
        agente.guardar_memoria()

    minutos = round((time.time() - tiempo_inicio) / 60.0, 2)
    print(f"✅ ¡Entrenamiento completado en {minutos} min!")
    print("   ▶ Ver batalla con ondas sonoras:  python main.py --com")
    print("   ▶ Decodificar el mini-lenguaje:   python analizar_lenguaje.py")


def main():
    parser = argparse.ArgumentParser(
        description="Entrena Nano IAs con Comunicación Emergente (Héroes cooperativos vs Dragones)."
    )
    parser.add_argument("episodios", nargs="?", type=int, default=100, help="Número de episodios (defecto: 100)")
    parser.add_argument("--desde-cero", action="store_true", help="Ignora los cerebros base y entrena desde cero")
    parser.add_argument("--continuar", action="store_true", help="Continúa entrenando desde cerebros_guardados_com/")
    parser.add_argument("--visual", action="store_true", help="Muestra las partidas en Pygame durante el entrenamiento")
    args = parser.parse_args()

    entrenar_comunicacion(
        episodios=args.episodios,
        desde_cero=args.desde_cero,
        continuar=args.continuar,
        mostrar_juego=args.visual,
    )


if __name__ == "__main__":
    main()
