# src/backend.py
import pandas as pd
import numpy as np

class SimRaceAnalyzer:
    """
    Motor de análisis de telemetría.
    Compara vuelta de Usuario vs Referencia alineadas por distancia.
    """
    
    def __init__(self, user_df: pd.DataFrame, ref_df: pd.DataFrame):
        # 1. Validación básica: Aseguramos que tenemos datos
        if user_df.empty or ref_df.empty:
            raise ValueError("Los DataFrames de telemetría están vacíos.")

        # 2. Ordenar por distancia: Crucial para la alineación espacial
        self.user_df = user_df.sort_values('LapDist').reset_index(drop=True)
        self.ref_df = ref_df.sort_values('LapDist').reset_index(drop=True)
        
        # 3. Configuración de sensibilidad (Umbrales)
        self.STEERING_THRESHOLD = 0.10  # 10% de volante = "Curva"
        self.BRAKE_THRESHOLD = 0.05     # 5% de pedal = "Frenando"

    def detect_corners(self):
        """
        Analiza la telemetría de REFERENCIA para encontrar dónde están las curvas.
        Retorna: Lista de tuplas (start_dist, end_dist)
        """
        # Convertimos ángulo a absoluto (no nos importa si es izquierda o derecha)
        abs_steer = self.ref_df['SteeringWheelAngle'].abs()
        
        # Filtro booleano: ¿Estamos girando?
        is_turning = abs_steer > self.STEERING_THRESHOLD
        
        corners = []
        in_corner = False
        start_dist = 0
        
        # Recorremos la vuelta metro a metro
        # NOTA: iterrows es lento en Big Data, pero para 1 vuelta (5k filas) es aceptable y legible
        for i, row in self.ref_df.iterrows():
            turning_now = is_turning[i]
            current_dist = row['LapDist']
            
            # Detectar INICIO de curva (Transición Recta -> Giro)
            if turning_now and not in_corner:
                in_corner = True
                # "Buffer": Empezamos a analizar 50m antes para capturar la frenada
                start_dist = max(0, current_dist - 50)
                
            # Detectar FIN de curva (Transición Giro -> Recta)
            elif not turning_now and in_corner:
                in_corner = False
                end_dist = current_dist
                
                # Filtrar ruido: Si la "curva" duró menos de 20 metros, fue una corrección, no una curva real
                if (end_dist - start_dist) > 20:
                    corners.append((start_dist, end_dist))
                    
        return corners

    def analyze_segment(self, start_dist, end_dist):
        """Extrae métricas de un trozo de pista para ambos conductores."""
        
        # Slice (Corte) de los datos en ese rango de metros
        u_segment = self.user_df[(self.user_df['LapDist'] >= start_dist) & (self.user_df['LapDist'] <= end_dist)]
        r_segment = self.ref_df[(self.ref_df['LapDist'] >= start_dist) & (self.ref_df['LapDist'] <= end_dist)]
        
        if u_segment.empty or r_segment.empty:
            return None

        # --- Métrica 1: Velocidad Mínima (Apex Speed) ---
        u_min_speed = u_segment['Speed'].min()
        r_min_speed = r_segment['Speed'].min()

        # --- Métrica 2: Punto de Frenado (Brake Point) ---
        # Buscamos la primera vez que se toca el freno en este segmento
        u_brake_idx = u_segment[u_segment['Brake'] > self.BRAKE_THRESHOLD].index
        r_brake_idx = r_segment[r_segment['Brake'] > self.BRAKE_THRESHOLD].index
        
        u_brake_dist = u_segment.loc[u_brake_idx[0], 'LapDist'] if not u_brake_idx.empty else None
        r_brake_dist = r_segment.loc[r_brake_idx[0], 'LapDist'] if not r_brake_idx.empty else None

        return {
            "user_apex": u_min_speed,
            "ref_apex": r_min_speed,
            "user_brake": u_brake_dist,
            "ref_brake": r_brake_dist
        }

    def generate_report(self):
        """Orquesta todo el proceso y devuelve textos."""
        corners = self.detect_corners()
        report = []
        
        report.append(f"🏁 ANÁLISIS COMPLETADO: {len(corners)} curvas detectadas.\n")

        for i, (start, end) in enumerate(corners):
            metrics = self.analyze_segment(start, end)
            if not metrics:
                continue
                
            # --- Lógica de Consejos (Translator) ---
            tips = []
            
            # 1. Analizar Frenada
            if metrics['user_brake'] and metrics['ref_brake']:
                delta_brake = metrics['user_brake'] - metrics['ref_brake']
                # Negativo = Frenó antes (Early). Positivo = Frenó después (Late).
                if delta_brake < -20:
                    tips.append(f"⚠️ Frenaste demasiado pronto ({abs(int(delta_brake))}m antes).")
                elif delta_brake > 20:
                    tips.append(f"🛑 Te pasaste en la frenada ({int(delta_brake)}m tarde).")
            
            # 2. Analizar Velocidad
            # Convertimos m/s a km/h para el humano
            u_kmh = metrics['user_apex'] * 3.6
            r_kmh = metrics['ref_apex'] * 3.6
            delta_speed = u_kmh - r_kmh
            
            if delta_speed < -5:
                tips.append(f"🐢 Lento en el vértice ({int(u_kmh)} vs {int(r_kmh)} km/h). Suelta freno antes.")
            
            # Solo agregamos la curva al reporte si hay algo que decir
            if tips:
                report.append(f"CURVA {i+1} (Metros {int(start)}-{int(end)}):")
                for tip in tips:
                    report.append(f"  └ {tip}")
                report.append("") # Línea vacía separadora

        return "\n".join(report)

# --- BLOQUE DE PRUEBA INTEGRADO ---
if __name__ == "__main__":
    # Importación "trucada" para que funcione al ejecutar este archivo directamente
    import sys
    import os
    # Añadimos el directorio padre al path para poder importar 'loader'
    sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
    
    from src.loader import TelemetryLoader

    print("🧠 [BACKEND] Iniciando prueba de lógica...")
    
    # 1. Cargamos datos Mock (Usuario y Referencia idénticos o variados)
    loader = TelemetryLoader()
    df_user = loader.load(mock_mode=True)
    
    # Truco: Creamos una referencia "Pro" artificialmente mejorando los datos del usuario
    df_ref = df_user.copy()
    df_ref['Speed'] = df_ref['Speed'] * 1.1 # El Pro es 10% más rápido
    # Modificamos la distancia de frenado del Pro para probar la detección
    # (Esto es difícil de simular simplemente escalando, pero servirá para el test de crash)

    # 2. Iniciamos Motor
    analyzer = SimRaceAnalyzer(df_user, df_ref)
    
    # 3. Generamos Reporte
    print(analyzer.generate_report())