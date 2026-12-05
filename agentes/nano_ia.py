import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim # NUEVO: El optimizador matemático
import random
import csv # Añadimos la librería para manejar archivos CSV
import os


class RedNeuronalNano(nn.Module):
    def __init__(self, filas=30, columnas=20):
        super(RedNeuronalNano, self).__init__()
        
        # 1. Definir el tamaño de los datos de entrada
        self.tamano_mapa = filas * columnas  # 30 * 20 = 600
        total_entradas = self.tamano_mapa + 2 # +2 por las variables de HP y Frutas
        
        # 2. Construir las capas de la Red ("El Cerebro")
        self.capa_entrada = nn.Linear(total_entradas, 128)
        self.capa_oculta = nn.Linear(128, 64)
        self.capa_salida = nn.Linear(64, 5) # 5 acciones: Arriba, Abajo, Izq, Der, Quieto

    def forward(self, estado_mapa, estado_stats):
        """Esta función empuja los datos a través de la red neuronal."""
        
        # Aplanar la matriz 2D del mapa en una lista lineal de 600 números
        mapa_aplanado = estado_mapa.view(-1, self.tamano_mapa)
        
        # Concatenar (unir) el mapa con los stats del jugador
        entrada_total = torch.cat((mapa_aplanado, estado_stats), dim=1)
        
        # Pasar por las capas usando ReLU (filtra los valores negativos)
        x = F.relu(self.capa_entrada(entrada_total))
        x = F.relu(self.capa_oculta(x))
        
        # La salida final no lleva ReLU porque las acciones pueden tener puntaje negativo
        acciones = self.capa_salida(x)
        return acciones

class AgenteIA:
    def __init__(self, id_agente, reiniciar_historial=False):
        self.id_agente = id_agente # Para saber quién es quién
        self.red = RedNeuronalNano()

        # --- CARPETA DE GUARDADO ---
        self.carpeta_modelos = "cerebros_guardados"
        os.makedirs(self.carpeta_modelos, exist_ok=True) # Crea la carpeta si no existe

        # --- PARÁMETROS DE APRENDIZAJE ---
        # Sistema Epsilon-Greedy (Exploración vs Explotación)
        self.epsilon = 1.0       # Comienza en 100% (movimientos totalmente aleatorios)
        self.epsilon_minimo = 0.05 # Nunca bajará del 5% de aleatoriedad
        self.decaimiento = 0.995   # En cada partida, se vuelve un poco menos aleatorio
        self.gamma = 0.9 # Importancia del futuro (0=Cortoplacista, 1=Estratega a largo plazo)

        self.tasa_aprendizaje = 0.001
        self.optimizador = optim.Adam(self.red.parameters(), lr=self.tasa_aprendizaje) # El motor que ajusta los pesos
        self.criterio = nn.MSELoss() # Mide el Error Cuadrático Medio

        # Archivos de guardado
        self.archivo_historial = f"{self.carpeta_modelos}/historial_agente_{self.id_agente}.csv"

        # Crear (o reiniciar) el CSV con sus encabezados
        if reiniciar_historial or not os.path.exists(self.archivo_historial):
            self.iniciar_nuevo_historial()

    def iniciar_nuevo_historial(self):
        """Crea o limpia el archivo CSV del agente para una nueva sesión de entrenamiento."""
        with open(self.archivo_historial, mode='w', newline='') as archivo:
            writer = csv.writer(archivo)
            writer.writerow(["Partida", "Puntuacion_Total", "Victoria", "Epsilon"])


    def tomar_decision(self, estado):
        # 1. EXPLORACIÓN: La IA decide presionar botones al azar para descubrir qué pasa
        if random.random() < self.epsilon:
            return random.randint(0, 4)
        
        # 2. EXPLOTACIÓN: La IA usa su Red Neuronal para tomar la decisión matemática
        # Convertimos nuestro estado de Python a "Tensores" que PyTorch puede leer
        mapa_tensor = torch.FloatTensor(estado["mapa"]).unsqueeze(0)
        stats_tensor = torch.FloatTensor([[estado["hp"], estado["frutas"]]])
        
        # Apagamos el cálculo de gradientes temporalmente porque solo queremos predecir
        with torch.no_grad():
            valores_acciones = self.red(mapa_tensor, stats_tensor)
        
        # Extraemos el índice (0, 1, 2, 3 o 4) que obtuvo la puntuación más alta
        accion_elegida = torch.argmax(valores_acciones).item()
        return accion_elegida

    def guardar_memoria(self, nombre_archivo=None):
        if nombre_archivo is None:
            nombre_archivo = f"cerebro_agente{self.id_agente}_final.pth"
            
        ruta_completa = os.path.join(self.carpeta_modelos, nombre_archivo)
        torch.save(self.red.state_dict(), ruta_completa)
        # print(f"[*] Memoria del Agente {self.id_agente} guardada exitosamente.")

    def cargar_memoria(self, nombre_archivo=None, modo_exhibicion=True):
        if nombre_archivo is None:
            nombre_archivo = f"cerebro_agente{self.id_agente}_final.pth"
            #  nombre_archivo = f"cerebro_agente{self.id_agente}_ELITE_ep11.pth"
            #  nombre_archivo = f"cerebro_agente{self.id_agente}_CAMPEON_ep11.pth"
            
        ruta_completa = os.path.join(self.carpeta_modelos, nombre_archivo)
        if os.path.exists(ruta_completa):
            self.red.load_state_dict(torch.load(ruta_completa, weights_only=True))
            if modo_exhibicion:
                self.epsilon = 0.0 # Modo exhibición
            print(f"[*] Cerebro cargado: {ruta_completa}")
        else:
            print(f"[!] ERROR: No se encontró {ruta_completa}")

    def aprender(self, estado, accion, recompensa, estado_siguiente, terminado):
        """
        Aquí ocurre la magia. Aplicamos la fórmula matemática de Q-Learning.
        """
        # 1. Convertir los datos a Tensores de PyTorch
        mapa_actual = torch.FloatTensor(estado["mapa"]).unsqueeze(0)
        stats_actual = torch.FloatTensor([[estado["hp"], estado["frutas"]]])
        
        mapa_sig = torch.FloatTensor(estado_siguiente["mapa"]).unsqueeze(0)
        stats_sig = torch.FloatTensor([[estado_siguiente["hp"], estado_siguiente["frutas"]]])
        
        recompensa_tensor = torch.tensor(recompensa, dtype=torch.float32)

        # 2. ¿Qué tan buena creía la red que era esta acción?
        prediccion_actual = self.red(mapa_actual, stats_actual)[0][accion]

        # 3. ¿Qué tan bueno es realmente el estado futuro al que llegamos?
        with torch.no_grad():
            valor_futuro_maximo = torch.max(self.red(mapa_sig, stats_sig))

        # 4. Calcular el "Valor Objetivo" matemático
        if terminado:
            valor_objetivo = recompensa_tensor # Si se acabó, no hay futuro
        else:
            valor_objetivo = recompensa_tensor + (self.gamma * valor_futuro_maximo)

        # 5. Retropropagación (Ajustar los cables del cerebro)
        error = self.criterio(prediccion_actual, valor_objetivo) # Medir equivocación
        self.optimizador.zero_grad() # Limpiar memoria del motor
        error.backward()             # Calcular ajustes
        self.optimizador.step()      # Aplicar ajustes
        
    def reducir_epsilon(self):
        """Llamado al final de cada partida para reducir la aleatoriedad"""
        if self.epsilon > self.epsilon_minimo:
            self.epsilon *= self.decaimiento

    def registrar_partida(self, numero_partida, puntuacion_total, victoria):
        """Guarda las métricas en el archivo CSV y ajusta el epsilon."""
        # Escribir en el CSV
        with open(self.archivo_historial, mode='a', newline='') as archivo:
            writer = csv.writer(archivo)
            writer.writerow([numero_partida, puntuacion_total, victoria, round(self.epsilon, 3)])
        
        # Reducir la aleatoriedad para la siguiente partida
        self.reducir_epsilon()