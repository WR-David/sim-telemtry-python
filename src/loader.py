import pandas as pd
import numpy as np
import os

class TelemetryLoader:
    """
    Cargador de telemetría.
    NOTA: Actualmente operando en MOCK MODE (Simulación) hasta integrar parser binario nativo.
    """
    
    def __init__(self, file_path: str = None):
        self.file_path = file_path

    def load(self, mock_mode: bool = True) -> pd.DataFrame:
        """
        Carga la telemetría.
        Por ahora forzamos mock_mode=True para avanzar en el desarrollo.
        """
        # En el futuro aquí irá el parser binario nativo src/ibt.py
        if self.file_path:
            print(f"⚠️ [PENDIENTE] La lectura real de '{os.path.basename(self.file_path)}' se implementará en Sprint 4.")
            print("🔄 Usando datos simulados de alta fidelidad por ahora.")
        
        return self._generate_mock_data()

    def _generate_mock_data(self) -> pd.DataFrame:
        """Genera datos matemáticamente perfectos para probar el algoritmo."""
        # 2000 metros de pista
        dist = np.linspace(0, 2000, 2000)
        
        # Generamos una "Vuelta" con ruido realista
        data = {
            'LapDist': dist,
            # Velocidad: Ondas seno para simular acelerar/frenar + ruido
            'Speed': (np.sin(dist / 100) * 50 + 150 + np.random.normal(0, 2, 2000)) / 3.6, # m/s
            'Brake': np.where(np.sin(dist / 100 + 1) < -0.8, 0.8, 0), # Frenar en valles
            'Throttle': np.where(np.sin(dist / 100) > 0, 1, 0),
            'SteeringWheelAngle': np.sin(dist / 50) * 0.5 # Curvas
        }
        
        df = pd.DataFrame(data)
        # Limpieza básica
        df['Speed'] = df['Speed'].clip(lower=0)
        return df

if __name__ == "__main__":
    loader = TelemetryLoader("test.ibt")
    df = loader.load()
    print(f"✅ Loader listo. DataFrame shape: {df.shape}")
    print(df.head())