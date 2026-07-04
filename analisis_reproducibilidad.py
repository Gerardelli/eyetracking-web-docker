import pandas as pd
import numpy as np

def analizar_reproducibilidad(archivo_csv):
    try:
        # Cargar los datos
        df = pd.read_csv(archivo_csv)
    except FileNotFoundError:
        print(f"Error: No se encontró el archivo {archivo_csv}. Asegúrese de que esté en la misma carpeta.")
        return

    print("==================================================")
    print(" ANÁLISIS DE REPRODUCIBILIDAD - EYE GAZE TRACKER")
    print("==================================================\n")

    # 1. Análisis del Área de Rastreo (Bounding Box)
    x_min, x_max = df['x'].min(), df['x'].max()
    y_min, y_max = df['y'].min(), df['y'].max()
    
    print("1. COBERTURA DEL ÁREA DE RASTREO (BOUNDING BOX)")
    print(f"   -> Eje X alcanzado: [{x_min}, {x_max}]")
    print(f"   -> Eje Y alcanzado: [{y_min}, {y_max}]")
    print("   *Nota: Si el Y máximo no alcanza la resolución total, indica interferencia del Viewport del navegador.\n")

    # 2. Detección de Saturación (Clamping)
    print("2. ANÁLISIS DE SATURACIÓN MATEMÁTICA (CLAMPING)")
    print("   (Mide cuántas fijaciones el modelo empujó artificialmente contra los bordes absolutos)\n")
    
    esquinas = df['esquina'].unique()
    
    for esquina in esquinas:
        datos_esquina = df[df['esquina'] == esquina]
        n_total = len(datos_esquina)
        
        # Evaluar la dispersión (Precisión)
        std_x = round(datos_esquina['x'].std(), 2)
        std_y = round(datos_esquina['y'].std(), 2)
        
        # Evaluar clamping asumiendo que los bordes son los valores max/min del dataset global
        clamped_x = len(datos_esquina[(datos_esquina['x'] == x_min) | (datos_esquina['x'] == x_max)])
        clamped_y = len(datos_esquina[(datos_esquina['y'] == y_min) | (datos_esquina['y'] == y_max)])
        
        print(f"   [{esquina.upper()}] - N={n_total} mediciones")
        print(f"   - Desviación Estándar (Dispersión): X={std_x} px, Y={std_y} px")
        print(f"   - Saturación contra borde X: {clamped_x}/{n_total} ({(clamped_x/n_total)*100:.1f}%)")
        print(f"   - Saturación contra borde Y: {clamped_y}/{n_total} ({(clamped_y/n_total)*100:.1f}%)")
        print("   ---")

    print("\n==================================================")
    print("Fin del análisis.")

if __name__ == "__main__":
    # Ejecuta el análisis asumiendo que el archivo se llama dataset_esquinas.csv
    analizar_reproducibilidad("dataset_esquinas.csv")