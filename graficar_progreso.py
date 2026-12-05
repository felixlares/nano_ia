import pandas as pd
import matplotlib.pyplot as plt
import os

def graficar_historial(id_agente=0):
    archivo = f"cerebros_guardados/historial_agente_{id_agente}.csv"
    
    if not os.path.exists(archivo):
        print(f"[!] Error: No se encontró el archivo {archivo}")
        return

    # Leer el CSV
    print(f"Leyendo datos del {archivo}...")
    df = pd.read_csv(archivo)

    # Crear la figura y el eje principal
    fig, ax1 = plt.subplots(figsize=(10, 6))
    ventana = min(100, max(1, len(df) // 5)) # Ventana adaptativa al tamaño del historial
    eje_x = df['Partida'] if df['Partida'].is_monotonic_increasing else range(1, len(df) + 1)

    # --- EJE PRINCIPAL (Puntuaciones) ---
    color_pts = 'tab:blue'
    ax1.set_xlabel('Partida (Episodio)')
    ax1.set_ylabel('Puntuación Total', color=color_pts)

    # Calculamos la media móvil de los puntos
    df['Media_Puntos'] = df['Puntuacion_Total'].rolling(window=ventana, min_periods=1).mean()
    ax1.plot(eje_x, df['Media_Puntos'], color=color_pts, linewidth=2, label=f'Tendencia Puntos (Media {ventana})')
    ax1.tick_params(axis='y', labelcolor=color_pts)

    
    # # Dibujar la puntuación cruda (ruidosa y semi-transparente)
    # ax1.plot(df['Partida'], df['Puntuacion_Total'], color=color_pts, alpha=0.15, label='Puntuación por partida')
    
    # # Dibujar la Media Móvil (La verdadera curva de aprendizaje)
    # ventana = 100
    # df['Media_Movil'] = df['Puntuacion_Total'].rolling(window=ventana).mean()
    # ax1.plot(df['Partida'], df['Media_Movil'], color=color_pts, linewidth=2.5, label=f'Tendencia (Media {ventana})')
    
    # ax1.tick_params(axis='y', labelcolor=color_pts)
    # ax1.legend(loc='upper left')

    # # --- EJE SECUNDARIO (Epsilon) ---
    # # Creamos un segundo eje Y a la derecha para ver cómo bajó la aleatoriedad
    # ax2 = ax1.twinx()  
    # color_eps = 'tab:red'
    # ax2.set_ylabel('Epsilon (Aleatoriedad)', color=color_eps)  
    # ax2.plot(df['Partida'], df['Epsilon'], color=color_eps, linestyle='--', linewidth=2, label='Epsilon')
    # ax2.tick_params(axis='y', labelcolor=color_eps)
    # ax2.legend(loc='upper right')

    # # Formato final
    # plt.title(f'Curva de Aprendizaje - Agente {id_agente}')
    # plt.grid(True, alpha=0.3)
    # plt.tight_layout()
    
    # # Mostrar la gráfica en una ventana
    # plt.show()

    # --- EJE SECUNDARIO (Victorias) ---
    ax2 = ax1.twinx()  
    color_vic = 'tab:green'
    ax2.set_ylabel('Tasa de Victorias (%)', color=color_vic)  
    
    # Convertimos los booleanos (True/False) a números (100/0) para sacar el porcentaje
    df['Porcentaje_Victoria'] = df['Victoria'].astype(int) * 100
    df['Media_Victoria'] = df['Porcentaje_Victoria'].rolling(window=ventana, min_periods=1).mean()
    
    ax2.plot(eje_x, df['Media_Victoria'], color=color_vic, linewidth=2.5, linestyle='-.', label=f'% Victorias (Media {ventana})')
    ax2.tick_params(axis='y', labelcolor=color_vic)

    # Ajustes finales
    ax1.legend(loc='upper left')
    ax2.legend(loc='upper right')
    plt.title(f'Progreso de Aprendizaje - Agente {id_agente}')
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.show()

if __name__ == "__main__":
    # Cambia a 1 si quieres ver la gráfica del segundo jugador
    graficar_historial(id_agente=0)