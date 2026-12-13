import os
import sys
import pandas as pd
import matplotlib.pyplot as plt


def graficar_historial(id_agente="h0"):
    id_str = str(id_agente).lower()
    if id_str.startswith("b"):
        archivo = f"cerebros_guardados/historial_bestia_{id_str}.csv"
        titulo = f"Progreso de Aprendizaje - Dragón {id_str.upper()}"
    else:
        etiqueta = id_str if id_str.startswith("h") else f"h{id_str}"
        archivo = f"cerebros_guardados/historial_heroe_{etiqueta}.csv"
        titulo = f"Progreso de Aprendizaje - Héroe {etiqueta.upper()}"

    if not os.path.exists(archivo):
        print(f"[!] Error: No se encontró el archivo {archivo}")
        return

    print(f"Leyendo datos de {archivo}...")
    df = pd.read_csv(archivo)

    fig, ax1 = plt.subplots(figsize=(10, 6))
    ventana = min(100, max(1, len(df) // 5))
    eje_x = df["Partida"] if df["Partida"].is_monotonic_increasing else range(1, len(df) + 1)

    # --- EJE PRINCIPAL (Puntuaciones) ---
    color_pts = "tab:blue"
    ax1.set_xlabel("Partida (Episodio)")
    ax1.set_ylabel("Puntuación Total", color=color_pts)
    df["Media_Puntos"] = df["Puntuacion_Total"].rolling(window=ventana, min_periods=1).mean()
    ax1.plot(eje_x, df["Media_Puntos"], color=color_pts, linewidth=2, label=f"Tendencia Puntos (Media {ventana})")
    ax1.tick_params(axis="y", labelcolor=color_pts)

    # --- EJE SECUNDARIO (Victorias) ---
    ax2 = ax1.twinx()
    color_vic = "tab:green"
    ax2.set_ylabel("Tasa de Victorias (%)", color=color_vic)
    df["Porcentaje_Victoria"] = df["Victoria"].astype(int) * 100
    df["Media_Victoria"] = df["Porcentaje_Victoria"].rolling(window=ventana, min_periods=1).mean()
    ax2.plot(eje_x, df["Media_Victoria"], color=color_vic, linewidth=2.5, linestyle="-.", label=f"% Victorias (Media {ventana})")
    ax2.tick_params(axis="y", labelcolor=color_vic)

    ax1.legend(loc="upper left")
    ax2.legend(loc="upper right")
    plt.title(titulo)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    # Uso: python graficar_progreso.py h0  (o h1, b0, b1)
    objetivo = sys.argv[1] if len(sys.argv) > 1 else "h0"
    graficar_historial(objetivo)
