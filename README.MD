# 🌲 Gimnasio Nano IA: El Bosque de Supervivencia

Un entorno de aprendizaje por refuerzo (Reinforcement Learning) ligero creado en Python con **PyTorch** y **Pygame**. Simula un *Gridworld* procedural de 20×30 donde pequeñas redes neuronales (*Nano IAs*) aprenden a sobrevivir, recolectar frutas, esquivar criaturas y superar 3 fases para escapar del bosque.

## 🎮 Reglas del Entorno

* **Objetivo (Sistema de 3 Fases):** Las IAs deben llegar a la salida (puerta dorada) antes de que se acabe el tiempo (400 turnos).
  * **Fase 1 → Fase 2:** Al llegar a la salida (+100 pts), se regeneran las frutas y las puertas de entrada y salida se intercambian.
  * **Fase 2 → Fase 3:** Al llegar nuevamente (+200 pts), las puertas se intercambian otra vez y se activa la **niebla de guerra** (visión limitada a un radio de 2 casillas alrededor de cada IA). Descubrir casillas nuevas de niebla otorga `+0.5 pts` por casilla (una sola vez por jugador) y en pantalla se distingue entre zona visible, zona ya explorada y niebla virgen.
  * **Victoria (Fase 3):** Al alcanzar la salida en la fase final (+1000 pts), la IA gana la partida.
* **Dragones IA (`b0` y `b1`):** Las bestias son también agentes **Double DQN** entrenados de forma adversarial. Su única forma de ganar es **acorralar y tocar 2 veces** (fuera de zona segura) a cada héroe para eliminarlos a todos (`+150` por toque, `+400` por eliminación y `+800` por victoria del equipo dragón). Sus cerebros se guardan en `cerebro_bestia_b0_final.pth` y `cerebro_bestia_b1_final.pth`.
* **Zonas Seguras:** Las IAs quedan protegidas de los ataques si se refugian bajo la sombra de un árbol (área 3×3 alrededor de cada árbol).
* **Frutas, Navegación y Tiempo:** Comer frutas otorga `+1 HP` y `+20 pts`. Cada turno resta `-1 pt` (chocar contra paredes o árboles resta `-5 pts`), y acercarse o alejarse de la salida cuando está visible ajusta `±1.5 pts` (*Reward Shaping*), guiando a las IAs sin permitir oscilaciones.
* **Hall of Fame y Bonus de Ranking:** Se conservan automáticamente los **3 mejores Campeones** y **2 mejores Élites** en `cerebros_guardados/ranking_cerebros.json`. Las IAs conocen su puntuación actual y la brecha al récord: empatar/igualar el ranking otorga un **bonus de aprendizaje (`+150`)** y superar el récord `#1` otorga el **doble (`+300`)**, sin inflar la puntuación base del ranking.

## 📁 Estructura del Proyecto

```text
nano_ia/
├── agentes/
│   └── nano_ia.py                             # Red neuronal PyTorch y lógica de Q-Learning
├── entorno/
│   └── bosque_env.py                          # Entorno Gridworld, mecánicas y renderizado Pygame
├── cerebros_guardados/                        # Modelos entrenados (.pth) e historial (.csv)
├── main.py                                    # Demostración visual con los cerebros entrenados
├── main_entrenamiento_1_noche_y_medio_dia.py  # Script principal de entrenamiento rápido
├── main_con_ia_aprendisaje_500.py             # Entrenamiento de 500 partidas + demo visual
├── main_random_no_ia.py                       # Simulación base con movimientos aleatorios
├── graficar_progreso.py                       # Gráfica de puntuación y tasa de victorias
├── requirements.txt                           # Dependencias de Python
└── LICENSE                                    # Licencia MIT
```

## 🛠️ Requisitos

* Python 3.9 o superior
* PyTorch
* Pygame
* NumPy
* Pandas
* Matplotlib

## 🚀 Instalación y Uso

1. Clona este repositorio:
   ```bash
   git clone https://github.com/felixlares/nano_ia.git
   cd nano_ia
   ```

2. Crea y activa un entorno virtual:
   ```bash
   python -m venv venv
   # En Windows (PowerShell):
   .\venv\Scripts\Activate.ps1
   # En Linux / macOS:
   source venv/bin/activate
   ```

3. Instala las dependencias:
   ```bash
   pip install -r requirements.txt
   ```

4. Ejecuta el modo que prefieras:
   * **Ver demostración con cerebros entrenados:**
     ```bash
     python main.py
     ```
   * **Entrenar las Nano IAs:**
     ```bash
     python main_entrenamiento_1_noche_y_medio_dia.py
     ```
   * **Graficar el progreso de aprendizaje:**
     ```bash
     python graficar_progreso.py
     ```
   * **Probar simulación aleatoria (sin IA):**
     ```bash
     python main_random_no_ia.py
     ```

## 📄 Licencia

Este proyecto está distribuido bajo la **Licencia MIT**. Consulta el archivo [LICENSE](LICENSE) para más detalles.

   ```

2. Crea y activa un entorno virtual:
   ```bash
   python -m venv venv
   # En Windows (PowerShell):
   .\venv\Scripts\Activate.ps1
   # En Linux / macOS:
   source venv/bin/activate
   ```

3. Instala las dependencias:
   ```bash
   pip install -r requirements.txt
   ```

4. Ejecuta el modo que prefieras:
   * **Ver demostración con cerebros entrenados:**
     ```bash
     python main.py
     ```
   * **Entrenar las Nano IAs:**
     ```bash
     python main_entrenamiento_1_noche_y_medio_dia.py
     ```
   * **Graficar el progreso de aprendizaje:**
     ```bash
     python graficar_progreso.py
     ```
   * **Probar simulación aleatoria (sin IA):**
     ```bash
     python main_random_no_ia.py
     ```

## 📄 Licencia

Este proyecto está distribuido bajo la **Licencia MIT**. Consulta el archivo [LICENSE](LICENSE) para más detalles.