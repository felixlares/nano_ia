import random
import pygame
from entorno.bosque_env import BosqueEnv

# Inicializamos el mapa para 2 jugadores
num_jugadores = 2
juego = BosqueEnv(num_jugadores)
juego.reset()

print("Iniciando simulación... Las IAs se moverán aleatoriamente.")

while True:
    # 1. Simular la decisión de las Nano IAs
    # Por ahora, cada jugador elige un número al azar (0=Arriba, 1=Abajo, 2=Izq, 3=Der, 4=Quieto)
    acciones_ia = []
    for _ in range(num_jugadores):
        acciones_ia.append(random.randint(0, 4))
    
    # 2. Ejecutar las acciones en el entorno
    estado, recompensas, terminado = juego.step(acciones_ia)
    
    # 3. Dibujar el resultado
    juego.render()

    if terminado:
        print("El juego ha terminado. Reiniciando mapa en 3 segundos...")
        pygame.time.delay(3000)
        juego.reset()
        juego.juego_terminado = False