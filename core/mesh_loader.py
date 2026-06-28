# core/mesh_loader.py
import os
import trimesh
import numpy as np

def cargar_y_curar_malla(ruta_archivo: str) -> trimesh.Trimesh:
    """
    Carga y normaliza archivos 3D (OBJ, GLB, PLY).
    Soporta y unifica de forma transparente mallas complejas y nubes de puntos.
    """
    if not os.path.exists(ruta_archivo):
        raise FileNotFoundError(f"Archivo no encontrado: {ruta_archivo}")

    # Trimesh infiere el formato de forma nativa desde el archivo
    geometria_cruda = trimesh.load(ruta_archivo)
    
    # Procesar estructuras jerárquicas de escena
    if isinstance(geometria_cruda, trimesh.Scene):
        if len(geometria_cruda.geometry) == 0:
            raise ValueError(f"La escena en '{os.path.basename(ruta_archivo)}' está vacía.")
            
        # Clasificar según la presencia de polígonos
        tiene_caras = any(hasattr(g, 'faces') and g.faces is not None and len(g.faces) > 0 
                          for g in geometria_cruda.geometry.values())
        
        if tiene_caras:
            # Fusionar sub-mallas aplicando sus matrices de transformación
            geometria_normalizada = geometria_cruda.dump(concatenate=True)
        else:
            # Concatenar arrays de vértices si es una escena de nubes de puntos
            vertices_fusionados = []
            for node_name in geometria_cruda.graph.nodes_geometry:
                transformacion, geometry_name = list(geometria_cruda.graph.get(node_name))[:2]
                geo = geometria_cruda.geometry[geometry_name]
                pts = geo.vertices.copy()
                if transformacion is not None:
                    pts = trimesh.transformations.transform_points(pts, transformacion)
                vertices_fusionados.append(pts)
            
            geometria_normalizada = trimesh.PointCloud(vertices=np.vstack(vertices_fusionados))
    else:
        geometria_normalizada = geometria_cruda

    if geometria_normalizada.vertices is None or len(geometria_normalizada.vertices) == 0:
        raise ValueError(f"El archivo '{os.path.basename(ruta_archivo)}' no contiene vértices válidos.")

    # Soldar vértices duplicados si es una malla poligonal continua
    if hasattr(geometria_normalizada, 'faces') and geometria_normalizada.faces is not None and len(geometria_normalizada.faces) > 0:
        geometria_normalizada.merge_vertices()
        
    return geometria_normalizada