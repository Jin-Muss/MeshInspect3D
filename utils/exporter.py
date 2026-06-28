# utils/exporter.py
import csv

def exportar_resultado_a_csv(datos: list, ruta_destino: str, columnas_ordenadas: list = None) -> bool:
    """
    Guarda los reportes en disco fijando los decimales a 4 posiciones fijas.
    """
    if not datos:
        return False
        
    try:
        if columnas_ordenadas is not None:
            columnas = [col for col in columnas_ordenadas if col in datos[0]]
        else:
            columnas = list(datos[0].keys())
        
        with open(ruta_destino, mode='w', newline='', encoding='utf-8') as archivo:
            escritor = csv.DictWriter(archivo, fieldnames=columnas, extrasaction='ignore')
            escritor.writeheader()
            
            datos_formateados = []
            for registro in datos:
                registro_formateado = {}
                for k, v in registro.items():
                    if isinstance(v, float):
                        registro_formateado[k] = f"{v:.4f}"
                    else:
                        registro_formateado[k] = v
                datos_formateados.append(registro_formateado)
                
            escritor.writerows(datos_formateados)
        return True
    except Exception as e:
        print(f"Error al exportar CSV: {e}")
        return False