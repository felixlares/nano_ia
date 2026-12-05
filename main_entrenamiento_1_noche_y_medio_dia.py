import time
from entorno.bosque_env import BosqueEnv
from agentes.nano_ia import AgenteIA

def entrenar_ganador_en_solitario(agente_ganador, mostrar_juego=False):
    """El premio del campeón: 100 partidas sin límite de movimientos visible."""
    # Creamos un mundo solo para 1 jugador
    juego_solo = BosqueEnv(num_jugadores=1)
    # Le damos un límite masivo solo como seguro de vida para el procesador
    juego_solo.max_pasos = 9999 
    
    for partida_extra in range(100):
        estados = juego_solo.reset()
        terminado = False
        
        while not terminado:
            # El agente toma decisión (estado[0] porque ahora está solo)
            accion = agente_ganador.tomar_decision(estados[0])
            
            siguientes_estados, recompensas, terminado = juego_solo.step([accion])
            
            # Aprende de sus acciones a solas
            agente_ganador.aprender(estados[0], accion, recompensas[0], siguientes_estados[0], terminado)
            estados = siguientes_estados
            if mostrar_juego:
                juego_solo.render()

def entrenar_modo_rapido(episodios=500, mostrar_juego=False):
    num_jugadores = 2
    juego = BosqueEnv(num_jugadores)
    agentes = [AgenteIA(id_agente=i, reiniciar_historial=True) for i in range(num_jugadores)]
    
    print(f"🚀 Iniciando entrenamiento ultrarrápido de {episodios} episodios...")
    tiempo_inicio = time.time()

    for episodio in range(1, episodios + 1):
        estados = juego.reset()
        terminado = False
        pasos = 0
        limite_pasos = 400
        ganador_episodio = None
        
        # --- 1. Variables para acumular la puntuación de la partida ---
        puntuacion_total = [0] * num_jugadores
        
        while not terminado and pasos < limite_pasos:
            estaban_vivos = [juego.jugadores[i]["hp"] > 0 for i in range(num_jugadores)]
            acciones = []
            for i, agente in enumerate(agentes):
                if estaban_vivos[i]:
                    acciones.append(agente.tomar_decision(estados[i]))
                else:
                    acciones.append(4) # Si murió, se queda quieto
            
            siguientes_estados, recompensas, terminado = juego.step(acciones)
            
            for i, agente in enumerate(agentes):
                # --- 2. Sumamos los puntos obtenidos en este frame ---
                puntuacion_total[i] += recompensas[i]
                
                # Aprender también del paso en el que el agente muere
                if estaban_vivos[i]:
                    terminado_agente = terminado or (juego.jugadores[i]["hp"] <= 0)
                    agente.aprender(estados[i], acciones[i], recompensas[i], siguientes_estados[i], terminado_agente)
            
            estados = siguientes_estados
            pasos += 1

            if mostrar_juego:
                juego.render()

            # --- NUEVO: VERIFICAR SI ALGUIEN GANÓ PARA DARLE EL PREMIO ---
            if terminado and hasattr(juego, 'ganador_id') and juego.ganador_id is not None:
                id_campeon = juego.ganador_id
                ganador_episodio = id_campeon
                
                # 1. GUARDAR EL CEREBRO BASE (Antes del entrenamiento especial)
                print(f"💾 Guardando cerebro Campeón Base del Agente {id_campeon}...")
                agentes[id_campeon].guardar_memoria(f"cerebro_agente{id_campeon}_CAMPEON_ep{episodio}.pth")

                # 2. ENTRENAMIENTO DE ÉLITE
                print(f"🏆 ¡Agente {id_campeon} sobrevivió a las 3 fases! Entrando a entrenamiento de élite (100 partidas)...")
                entrenar_ganador_en_solitario(agentes[id_campeon], mostrar_juego=mostrar_juego)
                
                # 3. GUARDAR EL CEREBRO MUTADO (Después del entrenamiento especial)
                print(f"💾 Guardando cerebro Élite (Post-Entrenamiento) del Agente {id_campeon}...")
                agentes[id_campeon].guardar_memoria(f"cerebro_agente{id_campeon}_ELITE_ep{episodio}.pth")

                # 4. LIMPIEZA: Reiniciamos el ganador para que no haya errores en el siguiente bucle
                juego.ganador_id = None

        # --- 3. CORRECCIÓN: Guardar métricas en el CSV ---
        for i, agente in enumerate(agentes):
            victoria = (ganador_episodio == i)
            
            # Esto guarda la línea en el CSV y reduce el epsilon automáticamente
            agente.registrar_partida(episodio, puntuacion_total[i], victoria)

        if episodio % 50 == 0 or episodio == episodios:
            print(
                f"[Episodio {episodio}/{episodios}] "
                f"Agente 0: {puntuacion_total[0]} pts (eps={agentes[0].epsilon:.3f}) | "
                f"Agente 1: {puntuacion_total[1]} pts (eps={agentes[1].epsilon:.3f})"
            )

        if episodio % 1000 == 0:
            print(f"💾 [Episodio {episodio}] Guardando cerebros de seguridad...")
            for i, agente in enumerate(agentes):
                nombre_archivo = f"cerebro_agente{i}_ep{episodio}.pth"
                agente.guardar_memoria(nombre_archivo)

    # ==========================================
    # NUEVO: GUARDADO FINAL OBLIGATORIO
    # (Alineado con el 'for', se ejecuta al terminar el bucle)
    # ==========================================
    print(f"💾 Guardando cerebros definitivos tras {episodios} episodios...")
    for i, agente in enumerate(agentes):
        nombre_archivo = f"cerebro_agente{i}_final.pth"
        agente.guardar_memoria(nombre_archivo)
                
    tiempo_fin = time.time()
    minutos = round((tiempo_fin - tiempo_inicio) / 60, 2)
    print(f"✅ ¡Entrenamiento completado en {minutos} minutos!")

if __name__ == "__main__":
    # Ejecutamos 20,000 partidas seguidas
    entrenar_modo_rapido(100)