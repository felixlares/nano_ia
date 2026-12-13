# 🌲 Gimnasio Nano IA: El Bosque de Supervivencia

Un entorno de aprendizaje por refuerzo (Reinforcement Learning) ligero creado en Python con **PyTorch** y **Pygame**. Simula un *Gridworld* procedural de 20×30 donde pequeñas redes neuronales (*Nano IAs*) aprenden a sobrevivir, recolectar frutas, esquivar criaturas y superar 3 fases para escapar del bosque.

## 🎮 Reglas del Entorno

* **Objetivo de los Héroes (`h0` y `h1` — Sistema de 3 Fases):** Los héroes (`cerebro_heroe_h0_final.pth`, `cerebro_heroe_h1_final.pth`) deben llegar a la salida (portal dorado) antes de que se acabe el tiempo (400 turnos).
  * **Fase 1 → Fase 2:** Al llegar a la salida (+100 pts), se regeneran las frutas y las puertas de entrada y salida se intercambian.
  * **Fase 2 → Fase 3:** Al llegar nuevamente (+200 pts), las puertas se intercambian otra vez y se activa la **niebla de guerra** (visión limitada a un radio de 2 casillas alrededor de cada IA). Descubrir casillas nuevas de niebla otorga `+0.5 pts` por casilla (una sola vez por jugador) y en pantalla se distingue entre zona visible, zona ya explorada y niebla virgen.
  * **Victoria (Fase 3):** Al alcanzar la salida en la fase final (+1000 pts), la IA gana la partida.
* **Dragones IA (`b0` y `b1`):** Las bestias son también agentes **Double DQN** entrenados de forma adversarial. Su única forma de ganar es **acorralar y tocar 2 veces** (fuera de zona segura) a cada héroe para eliminarlos a todos (`+150` por toque, `+400` por eliminación y `+800` por victoria del equipo dragón). Sus cerebros se guardan en `cerebro_bestia_b0_final.pth` y `cerebro_bestia_b1_final.pth`.
* **Zonas Seguras:** Las IAs quedan protegidas de los ataques si se refugian bajo la sombra de un árbol (área 3×3 alrededor de cada árbol).
* **Frutas, Navegación y Tiempo:** Comer frutas otorga `+1 HP` y `+20 pts`. Cada turno resta `-1 pt` (chocar contra paredes o árboles resta `-5 pts`), y acercarse o alejarse de la salida cuando está visible ajusta `±1.5 pts` (*Reward Shaping*), guiando a las IAs sin permitir oscilaciones.
* **Hall of Fame y Bonus de Ranking:** Se conservan automáticamente los **3 mejores Campeones** y **2 mejores Élites** en `cerebros_guardados/ranking_cerebros.json`. Las IAs conocen su puntuación actual y la brecha al récord: empatar/igualar el ranking otorga un **bonus de aprendizaje (`+150`)** y superar el récord `#1` otorga el **doble (`+300`)**, sin inflar la puntuación base del ranking.
* **Memoria Episódica de 400 Movimientos:** Tanto los héroes (`h0`, `h1`) como los dragones (`b0`, `b1`) recuerdan los hasta 400 movimientos de cada partida (mapa de visitas, recencia y últimas acciones) para aprender navegación y coordinación de forma emergente.

## 📁 Estructura del Proyecto

```text
nano_ia/
├── agentes/
│   └── nano_ia.py                             # Double DQN (Héroes y Dragones), memoria 400 pasos y Hall of Fame
├── entorno/
│   ├── bosque_env.py                          # Entorno Gridworld, mecánicas adversariales y renderizado Pygame
│   └── sprites_bosque.py                      # Sprites pixel-art 16-bit procedurales (héroes, dragones, bosque)
├── cerebros_guardados/                        # Modelos entrenados (.pth), ranking_cerebros.json e historiales (.csv)
├── docs/                                      # Prototipo Web / PWA móvil listo para GitHub Pages
├── exportar_cerebros_web.py                   # Exporta los .pth a binario Int16 para el navegador móvil
├── main.py                                    # Demostración visual con selector de cerebros (--menu, --listar, --h0/--b0)
├── main_entrenamiento_1_noche_y_medio_dia.py  # Entrenamiento adversarial rápido (Héroes vs Dragones)
├── main_con_ia_aprendisaje_500.py             # Entrenamiento de 500 partidas + demo visual
├── main_random_no_ia.py                       # Simulación base con movimientos aleatorios
├── graficar_progreso.py                       # Gráfica de puntuación y tasa de victorias (h0, h1, b0, b1)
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
   * **Ver demostración con cerebros entrenados (y comparar modelos):**
     ```bash
     python main.py                                                # Usa los 4 *_final.pth
     python main.py --listar                                       # Muestra el Hall of Fame y los .pth disponibles
     python main.py --menu                                         # Menú interactivo para elegir h0, h1, b0 y b1
     python main.py --h0 top1 --h1 elite1                          # Compara Campeón Top #1 vs Élite Top #1
     python main.py --h0 top1 --h1 final --b0 final --b1 random    # Combina héroes y dragones (atajos: final, top1..3, elite1..2, h0, h1, b0, b1, random)
     ```
   * **Entrenar las Nano IAs (Héroes `h0`/`h1` vs Dragones `b0`/`b1`):**
     ```bash
     python main_entrenamiento_1_noche_y_medio_dia.py 100          # Número de episodios configurable (50 por defecto)
     ```
   * **Graficar el progreso de aprendizaje (`h0`, `h1`, `b0` o `b1`):**
     ```bash
     python graficar_progreso.py h0
     python graficar_progreso.py b0
     ```
   * **Probar simulación aleatoria (sin IA):**
     ```bash
     python main_random_no_ia.py
     ```
   * **Actualizar y publicar la versión móvil (Web / PWA en GitHub Pages):**
     ```bash
     # 1. Exportar tus nuevos cerebros .pth a docs/cerebros/ (tras cada entrenamiento):
     python exportar_cerebros_web.py
     # 2. Probar localmente en navegador/celular en tu red:
     python -m http.server 8000 --directory docs
     ```
     Luego haz `git push` y en GitHub ve a **Settings → Pages → Deploy from a branch → `main` / `/docs`**. Quedará accesible desde cualquier celular en `https://felixlares.github.io/nano_ia/`.

## 📄 Licencia

Este proyecto está distribuido bajo la **Licencia MIT**. Consulta el archivo [LICENSE](LICENSE) para más detalles.