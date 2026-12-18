"""
Entrenamiento Motor v3 ("El Bosque Táctico") — Double DQN de Doble Cabeza (RIAL):
  - Fase 1: Puerta trancada 🔒 hasta completar 1 tarea aleatoria (5 Frutas, Switch o 2 Gemas).
  - Fase 2: Puerta aparece aleatoria + 2 tareas aleatorias distintas antes de desbloquear.
  - Fase 3: Niebla de guerra 5x5 con portal aleatorio.
  - Dragones con Aliento de Fuego 🔥 (acción 5, empuja 2 casillas para sacar de sombras o del portal).
  - Héroes a 0 HP quedan PARALIZADOS ❄️ (solo pueden hablar α/β/γ; su compañero puede rescatarlos).
  - Warm-start automático desde `cerebros_guardados_com/` hacia `cerebros_guardados_v3/`.

Uso:
  python entrenar_v3.py 200              # Warm-start desde cerebros_guardados_com/
  python entrenar_v3.py 300 --continuar  # Continúa entrenando los cerebros v3
  python entrenar_v3.py 300 --desde-cero # Entrena desde pesos nuevos
  python entrenar_v3.py 50 --visual      # Muestra la simulación en Pygame
"""

import argparse
import os
import time

from entorno.bosque_env import BosqueEnv
from agentes.nano_ia import (
    AgenteIAV3,
    AgenteBestiaV3,
    GestorHallOfFame,
    NUM_SENALES,
)


CARPETA_COM = "cerebros_guardados_com"
CARPETA_BASE = "cerebros_guardados"
CARPETA_V3 = "cerebros_guardados_v3"


def _elegir_ruta_origen(candidatos):
    for carpeta, nombre in candidatos:
        ruta = os.path.join(carpeta, nombre)
        if os.path.exists(ruta):
            return ruta
    return None


def _formato_uso_senales(conteos, simbolos=("·", "α", "β", "γ")):
    total = max(1, sum(conteos))
    p1 = (conteos[1] / total) * 100.0
    p2 = (conteos[2] / total) * 100.0
    p3 = (conteos[3] / total) * 100.0
    return f"{simbolos[1]}:{p1:4.1f}% {simbolos[2]}:{p2:4.1f}% {simbolos[3]}:{p3:4.1f}%"


def entrenar_v3(episodios=150, desde_cero=False, continuar=False, mostrar_juego=False):
    num_jugadores = 2
    juego = BosqueEnv(num_jugadores, comunicacion=True, modo_cooperativo=True, modo_mision=True)

    reiniciar_hist = not continuar
    agentes = [
        AgenteIAV3(id_agente=i, reiniciar_historial=reiniciar_hist, carpeta_modelos=CARPETA_V3)
        for i in range(num_jugadores)
    ]
    bestias = [
        AgenteBestiaV3(id_bestia=i, reiniciar_historial=reiniciar_hist, carpeta_modelos=CARPETA_V3)
        for i in range(num_jugadores)
    ]
    hall = GestorHallOfFame(carpeta_modelos=CARPETA_V3, max_campeones=3, max_elites=2)

    for agente in agentes + bestias:
        agente.respaldar_memoria()

    if continuar:
        print(f"[*] Continuando entrenamiento v3 desde {CARPETA_V3}/...", flush=True)
        for agente in agentes + bestias:
            if agente.cargar_memoria(modo_exhibicion=False):
                agente.epsilon = 0.25
                agente.epsilon_senal = 0.40
    elif not desde_cero:
        print(f"[*] Aplicando warm-start v3 desde {CARPETA_COM}/ (o {CARPETA_BASE}/)...", flush=True)
        rutas_h = [
            _elegir_ruta_origen([
                (CARPETA_COM, "cerebro_campeon_top1.pth"),
                (CARPETA_COM, "cerebro_heroe_h0_final.pth"),
                (CARPETA_BASE, "cerebro_campeon_top1.pth"),
            ]),
            _elegir_ruta_origen([
                (CARPETA_COM, "cerebro_elite_top1.pth"),
                (CARPETA_COM, "cerebro_campeon_top2.pth"),
                (CARPETA_COM, "cerebro_heroe_h1_final.pth"),
                (CARPETA_BASE, "cerebro_campeon_top2.pth"),
            ]),
        ]
        rutas_b = [
            _elegir_ruta_origen([
                (CARPETA_COM, "cerebro_bestia_b0_final.pth"),
                (CARPETA_BASE, "cerebro_bestia_b0_final.pth"),
            ]),
            _elegir_ruta_origen([
                (CARPETA_COM, "cerebro_bestia_b1_final.pth"),
                (CARPETA_COM, "cerebro_bestia_b0_final.pth"),
                (CARPETA_BASE, "cerebro_bestia_b1_final.pth"),
            ]),
        ]
        for idx, agente in enumerate(agentes):
            agente.heredar_cerebro_previo(rutas_h[idx], epsilon_mov_inicial=0.42, epsilon_sen_inicial=0.65)
        for idx, bestia in enumerate(bestias):
            bestia.heredar_cerebro_previo(rutas_b[idx], epsilon_mov_inicial=0.45, epsilon_sen_inicial=0.65)
    else:
        print("[*] Iniciando entrenamiento Motor v3 desde cero...", flush=True)

    for agente in agentes + bestias:
        agente.configurar_decaimiento(episodios)

    print(
        f"🔥 Iniciando entrenamiento Motor v3 ({episodios} episodios) | "
        f"Tareas + Fuego + Parálisis/Rescate + Lenguaje | Carpeta: {CARPETA_V3}/",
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
            fuegos_lanzados = 0
            rescates_ep = 0

            while not terminado and pasos < limite_pasos:
                estaban_activos = [juego.jugadores[i]["hp"] > 0 for i in range(num_jugadores)]
                estaban_paralizados = [
                    juego.jugadores[i]["hp"] <= 0 and bool(juego.jugadores[i].get("paralizado"))
                    for i in range(num_jugadores)
                ]
                acciones = []
                senales = []
                for i, agente in enumerate(agentes):
                    if estaban_activos[i]:
                        acc_m, sen_m = agente.tomar_decision(estados[i])
                        acciones.append(acc_m)
                        senales.append(sen_m)
                        conteo_sen_h[sen_m] += 1
                    elif estaban_paralizados[i]:
                        # Paralizado: no se mueve, pero decide señal α/β/γ para pedir ayuda
                        _, sen_m = agente.tomar_decision(estados[i])
                        acciones.append(4)
                        senales.append(sen_m)
                        conteo_sen_h[sen_m] += 1
                    else:
                        acciones.append(4)
                        senales.append(0)

                acciones_bestias = []
                senales_bestias = []
                for b_idx, bestia in enumerate(bestias):
                    acc_b, sen_b = bestia.tomar_decision(estados_bestias[b_idx])
                    if acc_b == 5:
                        fuegos_lanzados += 1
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

                if "rescate" in juego.eventos_ultimo_paso:
                    rescates_ep += 1

                if terminado and juego.ganador_bando == "heroes":
                    ganador_episodio = juego.ganador_id

                recompensas_aprendizaje = list(recompensas)
                if terminado and ganador_episodio is not None:
                    for i in range(num_jugadores):
                        if estaban_activos[i]:
                            pts_final = puntuacion_total[i] + recompensas[i]
                            cat = "campeon" if i == ganador_episodio else "elite"
                            bonus_rk, _ = hall.calcular_bonus_ranking(cat, pts_final)
                            recompensas_aprendizaje[i] += bonus_rk

                for i, agente in enumerate(agentes):
                    if estaban_activos[i] or estaban_paralizados[i]:
                        agente.aprender(
                            estados[i],
                            acciones[i],
                            senales[i],
                            recompensas_aprendizaje[i],
                            siguientes_estados[i],
                            terminado,
                        )
                        puntuacion_total[i] += recompensas[i]

                for b_idx, bestia in enumerate(bestias):
                    bestia.aprender(
                        estados_bestias[b_idx],
                        acciones_bestias[b_idx],
                        senales_bestias[b_idx],
                        recompensas_bestias[b_idx],
                        siguientes_estados_bestias[b_idx],
                        terminado,
                    )
                    puntuacion_bestias[b_idx] += recompensas_bestias[b_idx]

                estados = siguientes_estados
                estados_bestias = siguientes_estados_bestias
                pasos += 1
                if mostrar_juego:
                    juego.render()

            for i, agente in enumerate(agentes):
                agente.registrar_partida(episodio, puntuacion_total[i], ganador_episodio == i)

            gano_bestia = juego.ganador_bando == "bestias"
            for b_idx, bestia in enumerate(bestias):
                bestia.registrar_partida(episodio, puntuacion_bestias[b_idx], gano_bestia)

            if ganador_episodio is not None:
                hall.registrar_si_mejora("campeon", agentes[ganador_episodio], puntuacion_total[ganador_episodio], episodio)
                for i, agente in enumerate(agentes):
                    if i != ganador_episodio and juego.jugadores[i]["hp"] > 0:
                        hall.registrar_si_mejora("elite", agente, puntuacion_total[i], episodio)

            if episodio % 25 == 0 or episodio == 1 or episodio == episodios:
                elapsed = time.time() - tiempo_inicio
                res_txt = (
                    f"H{ganador_episodio} GANÓ"
                    if ganador_episodio is not None
                    else ("DRAGONES" if gano_bestia else "TIEMPO")
                )
                print(
                    f"Ep {episodio:4d}/{episodios} | Fase {juego.fase_juego} | {res_txt:8s} | "
                    f"H:[{puntuacion_total[0]:6.0f},{puntuacion_total[1]:6.0f}] "
                    f"B:[{puntuacion_bestias[0]:6.0f},{puntuacion_bestias[1]:6.0f}] | "
                    f"🔥:{fuegos_lanzados:2d} ❄️Resc:{rescates_ep} | "
                    f"H({_formato_uso_senales(conteo_sen_h)}) | {elapsed:5.1f}s",
                    flush=True,
                )

            if episodio % 50 == 0:
                for agente in agentes + bestias:
                    agente.guardar_memoria()

    except KeyboardInterrupt:
        print(f"\n[!] Entrenamiento v3 detenido en episodio {episodio_actual}. Guardando cerebros...", flush=True)

    for agente in agentes + bestias:
        agente.guardar_memoria()
    print(f"[*] Entrenamiento v3 finalizado ({episodio_actual} eps). Cerebros guardados en {CARPETA_V3}/", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Entrenamiento Motor v3 (Tareas + Fuego + Parálisis + Lenguaje)")
    parser.add_argument("episodios", nargs="?", type=int, default=150, help="Número de episodios (defecto: 150)")
    parser.add_argument("--continuar", action="store_true", help="Continuar cerebros existentes en cerebros_guardados_v3/")
    parser.add_argument("--desde-cero", action="store_true", help="Entrenar desde pesos aleatorios nuevos")
    parser.add_argument("--visual", action="store_true", help="Mostrar simulación en Pygame durante el entrenamiento")
    args = parser.parse_args()

    entrenar_v3(
        episodios=args.episodios,
        desde_cero=args.desde_cero,
        continuar=args.continuar,
        mostrar_juego=args.visual,
    )


if __name__ == "__main__":
    main()
