import argparse
import os
import pygame
from entorno.bosque_env import BosqueEnv
from agentes.nano_ia import (
    AgenteIA,
    AgenteBestia,
    AgenteIACom,
    AgenteBestiaCom,
    AgenteIAV3,
    AgenteBestiaV3,
    GestorHallOfFame,
    NUM_SENALES,
)


ATAJOS_HEROE = {
    "top1": "cerebro_campeon_top1.pth",
    "top2": "cerebro_campeon_top2.pth",
    "top3": "cerebro_campeon_top3.pth",
    "campeon1": "cerebro_campeon_top1.pth",
    "campeon2": "cerebro_campeon_top2.pth",
    "campeon3": "cerebro_campeon_top3.pth",
    "elite1": "cerebro_elite_top1.pth",
    "elite2": "cerebro_elite_top2.pth",
    "h0": "cerebro_heroe_h0_final.pth",
    "h1": "cerebro_heroe_h1_final.pth",
}

ATAJOS_BESTIA = {
    "b0": "cerebro_bestia_b0_final.pth",
    "b1": "cerebro_bestia_b1_final.pth",
}


def resolver_cerebro(especificacion, rol, id_slot):
    """Traduce un atajo ('final', 'top1', 'elite1', 'random' o nombre .pth) al archivo real."""
    val = (especificacion or "final").strip()
    clave = val.lower()

    if clave in ("random", "azar", "aleatorio"):
        return None, "random"

    if clave == "final":
        if rol == "heroe":
            return f"cerebro_heroe_{id_slot}_final.pth", f"{id_slot}_final"
        return f"cerebro_bestia_{id_slot}_final.pth", f"{id_slot}_final"

    if rol == "heroe" and clave in ATAJOS_HEROE:
        return ATAJOS_HEROE[clave], clave
    if rol == "bestia" and clave in ATAJOS_BESTIA:
        return ATAJOS_BESTIA[clave], clave

    nombre = val if val.endswith(".pth") else f"{val}.pth"
    return nombre, os.path.splitext(os.path.basename(nombre))[0]


def listar_cerebros_disponibles(carpeta="cerebros_guardados"):
    """Muestra el Hall of Fame actual y todos los archivos .pth disponibles."""
    hall = GestorHallOfFame(carpeta_modelos=carpeta)
    print("\n=== 🏆 HALL OF FAME (ranking_cerebros.json) ===")
    for cat, titulo, prefijo_atajo in (
        ("campeon", "Top 3 Campeones", "top"),
        ("elite", "Top 2 Élites", "elite"),
    ):
        lista = hall.ranking.get(cat, [])
        print(f"\n{titulo}:")
        if not lista:
            print("  (aún sin registros)")
        for e in lista:
            puesto = e["puesto"]
            print(
                f"  [{prefijo_atajo}{puesto}] {e['archivo']} | "
                f"Agente: {e['agente']} | Ep: {e['episodio']} | Pts: {e['puntuacion']}"
            )

    print(f"\n=== 💾 ARCHIVOS .pth EN {carpeta}/ ===")
    if os.path.isdir(carpeta):
        archivos = sorted(f for f in os.listdir(carpeta) if f.endswith(".pth"))
        if not archivos:
            print("  (ningún archivo .pth encontrado aún)")
        for a in archivos:
            print(f"  - {a}")
    print("\nAtajos rápidos: final, top1, top2, top3, elite1, elite2, h0, h1, b0, b1, random\n")


def seleccionar_por_menu(carpeta="cerebros_guardados"):
    """Menú interactivo en consola para escoger los cerebros de h0, h1, b0 y b1."""
    hall = GestorHallOfFame(carpeta_modelos=carpeta)
    archivos = sorted(f for f in os.listdir(carpeta) if f.endswith(".pth")) if os.path.isdir(carpeta) else []

    opciones_heroes = [f for f in archivos if "bestia" not in f]
    opciones_bestias = [f for f in archivos if "bestia" in f]

    puntajes = {}
    for cat in ("campeon", "elite"):
        for e in hall.ranking.get(cat, []):
            puntajes[e["archivo"]] = f"({e['agente']}, ep {e['episodio']}, {e['puntuacion']} pts)"

    def elegir(nombre_slot, opciones, por_defecto):
        print(f"\nSelecciona cerebro para {nombre_slot} (Enter = {por_defecto}):")
        print("  0. [random] Movimientos aleatorios (sin cerebro)")
        for idx, arch in enumerate(opciones, start=1):
            extra = f" {puntajes[arch]}" if arch in puntajes else ""
            print(f"  {idx}. {arch}{extra}")
        resp = input("  Opción o nombre/atajo: ").strip()
        if not resp:
            return por_defecto
        if resp == "0":
            return "random"
        if resp.isdigit():
            i = int(resp)
            if 1 <= i <= len(opciones):
                return opciones[i - 1]
        return resp

    print("\n=== 🎮 SELECTOR DE CEREBROS - EL BOSQUE ===")
    sel_h0 = elegir("Héroe h0 (Verde)", opciones_heroes, "final")
    sel_h1 = elegir("Héroe h1 (Azul)", opciones_heroes, "final")
    sel_b0 = elegir("Dragón b0 (Carmesí)", opciones_bestias, "final")
    sel_b1 = elegir("Dragón b1 (Obsidiana)", opciones_bestias, "final")
    return sel_h0, sel_h1, sel_b0, sel_b1


def demo_visual(sel_h0="final", sel_h1="final", sel_b0="final", sel_b1="final", comunicacion=False, modo_v3=False):
    """Ejecuta una partida visual adversarial: Héroes (h0/h1) vs Dragones IA (b0/b1)."""
    num_jugadores = 2
    usar_com = comunicacion or modo_v3
    carpeta = "cerebros_guardados_v3" if modo_v3 else ("cerebros_guardados_com" if usar_com else "cerebros_guardados")
    juego = BosqueEnv(num_jugadores, comunicacion=usar_com, modo_cooperativo=usar_com, modo_mision=modo_v3)
    if modo_v3:
        agentes = [AgenteIAV3(id_agente=i, carpeta_modelos=carpeta) for i in range(num_jugadores)]
        bestias = [AgenteBestiaV3(id_bestia=i, carpeta_modelos=carpeta) for i in range(num_jugadores)]
    elif usar_com:
        agentes = [AgenteIACom(id_agente=i, carpeta_modelos=carpeta) for i in range(num_jugadores)]
        bestias = [AgenteBestiaCom(id_bestia=i, carpeta_modelos=carpeta) for i in range(num_jugadores)]
    else:
        agentes = [AgenteIA(id_agente=i) for i in range(num_jugadores)]
        bestias = [AgenteBestia(id_bestia=i) for i in range(num_jugadores)]
    comunicacion = usar_com
    hall = GestorHallOfFame(carpeta_modelos=agentes[0].carpeta_modelos)
    _, record_top1 = hall.obtener_meta_ranking("campeon")

    selecciones_h = [sel_h0, sel_h1]
    selecciones_b = [sel_b0, sel_b1]
    etiquetas_h, etiquetas_b = [], []

    for i, agente in enumerate(agentes):
        archivo, etiq = resolver_cerebro(selecciones_h[i], "heroe", agente.id_agente)
        etiquetas_h.append(etiq)
        if archivo is None:
            agente.epsilon = 1.0
            if comunicacion:
                agente.epsilon_senal = 1.0
            print(f"[*] {agente.id_agente}: modo aleatorio (random)")
        else:
            agente.cargar_memoria(archivo, modo_exhibicion=True)
            agente.epsilon = 0.0
            if comunicacion:
                agente.epsilon_senal = 0.0

    for i, bestia in enumerate(bestias):
        archivo, etiq = resolver_cerebro(selecciones_b[i], "bestia", bestia.id_agente)
        etiquetas_b.append(etiq)
        if archivo is None:
            bestia.epsilon = 1.0
            if comunicacion:
                bestia.epsilon_senal = 1.0
            print(f"[*] {bestia.id_agente}: modo aleatorio (random)")
        else:
            bestia.cargar_memoria(archivo, modo_exhibicion=True)
            bestia.epsilon = 0.0
            if comunicacion:
                bestia.epsilon_senal = 0.0

    modo_txt = " [MOTOR V3 TÁCTICO 🔥]" if modo_v3 else (" [COMUNICACIÓN EMERGENTE 🗣️]" if comunicacion else "")
    print(
        f"[*] Duelo cargado{modo_txt} -> H0:{etiquetas_h[0]} | H1:{etiquetas_h[1]} "
        f"VS B0:{etiquetas_b[0]} | B1:{etiquetas_b[1]}"
    )
    if record_top1 > 0:
        print(f"[*] Récord actual del ranking (meta para héroes): {record_top1:.1f} pts")
    if comunicacion:
        print("[*] Voces de hormiga activas para H0 y H1 (Dragones en silencio). Pulsa [M] para silenciar.")
    print("[*] Cierra la ventana de Pygame cuando quieras salir del programa.")

    estados = juego.reset(meta_ranking=record_top1)
    estados_bestias = juego.obtener_estados_bestias()
    juego.render()
    titulo_pref = "El Bosque [V3 Táctico]" if modo_v3 else ("El Bosque [COM]" if comunicacion else "El Bosque")
    pygame.display.set_caption(
        f"{titulo_pref} | H0:{etiquetas_h[0]} H1:{etiquetas_h[1]} vs B0:{etiquetas_b[0]} B1:{etiquetas_b[1]}"
    )

    while True:
        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                pygame.quit()
                return
            elif evento.type == pygame.KEYDOWN and evento.key == pygame.K_m:
                silenciado = juego.alternar_silencio()
                print(f"[*] Audio de héroes: {'SILENCIADO' if silenciado else 'ACTIVO'}")

        acciones = []
        senales = [] if comunicacion else None
        for i, agente in enumerate(agentes):
            if juego.jugadores[i]["hp"] > 0:
                if comunicacion:
                    acc_m, sen_m = agente.tomar_decision(estados[i])
                    acciones.append(acc_m)
                    senales.append(sen_m)
                else:
                    acciones.append(agente.tomar_decision(estados[i]))
            elif modo_v3 and juego.jugadores[i].get("paralizado"):
                _, sen_m = agente.tomar_decision(estados[i])
                acciones.append(4)
                senales.append(sen_m)
            else:
                acciones.append(4)
                if comunicacion:
                    senales.append(0)

        acciones_bestias = []
        senales_bestias = [] if comunicacion else None
        for b_idx, bestia in enumerate(bestias):
            if comunicacion:
                acc_b, sen_b = bestia.tomar_decision(estados_bestias[b_idx])
                acciones_bestias.append(acc_b)
                senales_bestias.append(sen_b)
            else:
                acciones_bestias.append(bestia.tomar_decision(estados_bestias[b_idx]))

        estados, _, terminado = juego.step(
            acciones,
            acciones_bestias=acciones_bestias,
            senales=senales,
            senales_bestias=senales_bestias,
        )
        estados_bestias = juego.obtener_estados_bestias()
        juego.render()

        if terminado:
            if juego.ganador_bando == "heroes":
                print(f"🏆 ¡Héroe h{juego.ganador_id} ({etiquetas_h[juego.ganador_id]}) escapó del bosque! Reiniciando en 3s...")
            elif juego.ganador_bando == "bestias":
                print("🐉 ¡Los Dragones IA (b0 y b1) acorralaron y eliminaron a los héroes! Reiniciando en 3s...")
            else:
                print("⏱️ ¡Tiempo agotado! Reiniciando mapa en 3s...")
            pygame.time.delay(3000)
            estados = juego.reset(meta_ranking=record_top1)
            estados_bestias = juego.obtener_estados_bestias()


def main():
    parser = argparse.ArgumentParser(
        description="Demostración visual de Gimnasio Nano IA (Héroes h0/h1 vs Dragones b0/b1)."
    )
    parser.add_argument("--h0", default="final", help="Cerebro para Héroe h0 (final, top1..3, elite1..2, random o .pth)")
    parser.add_argument("--h1", default="final", help="Cerebro para Héroe h1 (final, top1..3, elite1..2, random o .pth)")
    parser.add_argument("--b0", default="final", help="Cerebro para Dragón b0 (final, b0, b1, random o .pth)")
    parser.add_argument("--b1", default="final", help="Cerebro para Dragón b1 (final, b0, b1, random o .pth)")
    parser.add_argument("--listar", action="store_true", help="Lista el ranking y los cerebros .pth disponibles")
    parser.add_argument("--menu", action="store_true", help="Abre un menú interactivo en consola para elegir cerebros")
    parser.add_argument(
        "--com",
        "--comunicacion",
        dest="comunicacion",
        action="store_true",
        help="Activa el modo Comunicación Emergente (cerebros_guardados_com/ + ondas sonoras)",
    )
    parser.add_argument(
        "--v3",
        dest="modo_v3",
        action="store_true",
        help="Activa Motor v3 Táctico (Tareas, Fuego de dragón, Parálisis/Rescate y Lenguaje)",
    )
    args = parser.parse_args()

    carpeta = "cerebros_guardados_v3" if args.modo_v3 else ("cerebros_guardados_com" if args.comunicacion else "cerebros_guardados")

    if args.listar:
        listar_cerebros_disponibles(carpeta=carpeta)
        return

    if args.menu:
        sel_h0, sel_h1, sel_b0, sel_b1 = seleccionar_por_menu(carpeta=carpeta)
        demo_visual(sel_h0, sel_h1, sel_b0, sel_b1, comunicacion=args.comunicacion, modo_v3=args.modo_v3)
        return

    demo_visual(args.h0, args.h1, args.b0, args.b1, comunicacion=args.comunicacion, modo_v3=args.modo_v3)


if __name__ == "__main__":
    main()
