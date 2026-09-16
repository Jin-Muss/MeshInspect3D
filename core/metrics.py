# core/metrics.py
import numpy as np
import trimesh
from scipy.spatial import cKDTree
from scipy.special import iv

def obtener_centroide_seguro(mesh) -> np.ndarray:
    """Calcula el centroide evitando valores indeterminados NaN o Inf."""
    try:
        if hasattr(mesh, 'centroid') and mesh.centroid is not None:
            c = np.asarray(mesh.centroid)
            if not np.any(np.isnan(c)) and not np.any(np.isinf(c)):
                return c
        return np.nanmean(mesh.vertices, axis=0)
    except Exception:
        return np.nanmean(mesh.vertices, axis=0)

def obtener_extents_seguro(mesh) -> np.ndarray:
    """Extrae las dimensiones máximas límites de la geometría."""
    try:
        if hasattr(mesh, 'bounds') and mesh.bounds is not None:
            b = mesh.bounds
            return b[1] - b[0]
        v = np.asarray(mesh.vertices)
        return np.nanmax(v, axis=0) - np.nanmin(v, axis=0)
    except Exception:
        v = np.asarray(mesh.vertices)
        return np.nanmax(v, axis=0) - np.nanmin(v, axis=0)

def obtener_puntos_malla_o_nube(mesh, num_puntos: int) -> np.ndarray:
    """Muestrea puntos superficiales: usa áreas para mallas e índices para nubes."""
    vertices = np.asarray(mesh.vertices)
    if len(vertices) == 0:
        raise ValueError("Array de vértices vacío.")
        
    es_nube = not hasattr(mesh, 'faces') or mesh.faces is None or len(mesh.faces) == 0
    
    if es_nube:
        n = len(vertices)
        np.random.seed(42)
        indices = np.random.choice(n, num_puntos, replace=(n < num_puntos))
        return vertices[indices]
    else:
        np.random.seed(42)
        if mesh.area == 0:
            n = len(vertices)
            indices = np.random.choice(n, num_puntos, replace=(n < num_puntos))
            return vertices[indices]
        puntos, _ = trimesh.sample.sample_surface(mesh, num_puntos)
        return puntos

def calcular_regularidad_vmf(mesh, max_samples: int = 15000) -> float:
    """
    Mide la regularidad geométrica mediante una mezcla de von Mises-Fisher (vMF) sobre normales de caras.
    Banerjee et al. (2005) / Taghia et al. (2014).
    """
    if not hasattr(mesh, 'faces') or mesh.faces is None or len(mesh.faces) < 10:
        return 0.0

    normals = mesh.face_normals
    norms = np.linalg.norm(normals, axis=1)
    valid_normals = normals[norms > 1e-6]

    if len(valid_normals) < 10:
        return 0.0

    # Submuestreo defensivo para mantener la fluidez en mallas densas
    if len(valid_normals) > max_samples:
        np.random.seed(42)
        idx_sample = np.random.choice(len(valid_normals), max_samples, replace=False)
        valid_normals = valid_normals[idx_sample]

    X = valid_normals / np.linalg.norm(valid_normals, axis=1, keepdims=True)
    N, d = X.shape

    def bessel_ratio(kappa: float, d: int = 3) -> float:
        if kappa < 1e-10:
            return 0.0
        if d == 3:
            return (1.0 / np.tanh(kappa)) - (1.0 / kappa)
        p = d / 2
        return iv(p, kappa) / (iv(p - 1, kappa) + 1e-300)

    def invert_bessel_ratio(r_bar: float, d: int = 3) -> float:
        if r_bar < 1e-6:
            return 0.0
        if r_bar > 1.0 - 1e-6:
            return 1e4

        kappa = r_bar * (d - r_bar**2) / (1.0 - r_bar**2 + 1e-10)

        for _ in range(5):
            a = bessel_ratio(kappa, d)
            if abs(a - r_bar) < 1e-8:
                break
            da = 1.0 - a**2 - ((d - 1) / (kappa + 1e-10)) * a
            if abs(da) < 1e-10:
                break
            kappa = kappa - (a - r_bar) / (da + 1e-10)
            kappa = max(kappa, 1e-6)

        return float(kappa)

    def log_vmf_density(X, mu, kappa, d=3):
        if kappa < 1e-10:
            return np.full(len(X), -np.log(4 * np.pi))
        log_c = (
            np.log(kappa + 1e-300)
            - np.log(4 * np.pi)
            - np.log(np.sinh(kappa) + 1e-300)
        )
        return log_c + kappa * (X @ mu)

    def fit_movmf(X, K, max_iter=50, tol=1e-4):
        N, d = X.shape
        idx = np.random.choice(N, K, replace=False)
        mus = X[idx] / np.linalg.norm(X[idx], axis=1, keepdims=True)
        kappas = np.ones(K)
        pis = np.ones(K) / K
        log_likelihood_prev = -np.inf

        for _ in range(max_iter):
            log_r = np.zeros((N, K))
            for k in range(K):
                log_r[:, k] = np.log(pis[k] + 1e-300) + log_vmf_density(X, mus[k], kappas[k], d)

            log_r -= log_r.max(axis=1, keepdims=True)
            r = np.exp(log_r)
            r /= r.sum(axis=1, keepdims=True) + 1e-300

            log_likelihood = np.sum(np.log(r.sum(axis=1) + 1e-300))
            N_k = r.sum(axis=0)
            pis = N_k / N

            for k in range(K):
                if N_k[k] < 1e-10:
                    mus[k] = X[np.random.choice(N)]
                    kappas[k] = 1.0
                    continue

                weighted_sum = r[:, k] @ X
                norm = np.linalg.norm(weighted_sum)
                mus[k] = weighted_sum / (norm + 1e-300)
                r_bar = norm / N_k[k]
                kappas[k] = invert_bessel_ratio(min(r_bar, 0.999))

            if abs(log_likelihood - log_likelihood_prev) < tol:
                break
            log_likelihood_prev = log_likelihood

        return mus, kappas, pis, log_likelihood

    def compute_bic(ll, K, N, d=3):
        n_params = K * (d + 1)
        return -2 * ll + n_params * np.log(N)

    best = None
    best_bic = np.inf
    K_range = range(2, min(7, N // 5) + 1)

    for K in K_range:
        np.random.seed(42)
        mus, kappas, pis, ll = fit_movmf(X, K)
        bic = compute_bic(ll, K, N)
        if bic < best_bic:
            best_bic = bic
            best = (K, mus, kappas, pis, ll)

    if best is None:
        return 0.5

    _, _, kappas, pis, _ = best
    mean_kappa = float(np.dot(pis, kappas))
    score = 1.0 - (1.0 / (1.0 + np.log1p(mean_kappa)))
    return score

def extraer_geometria_modular(mesh: trimesh.Trimesh, nombre_modelo: str, metricas_activas: dict) -> dict:
    """Calcula métricas intrínsecas asignando N/A si el formato carece de topología sólida."""
    resultado = {"Modelo": nombre_modelo}
    v_count = len(mesh.vertices)
    es_nube = not hasattr(mesh, 'faces') or mesh.faces is None or len(mesh.faces) == 0
    f_count = 0 if es_nube else len(mesh.faces)

    if metricas_activas.get("Recuento de vértices", True):
        resultado["Recuento de vértices"] = v_count

    if metricas_activas.get("Recuento de polígonos (Caras)", True):
        resultado["Recuento de polígonos (Caras)"] = "N/A" if es_nube else f_count

    area = None
    if not es_nube and (metricas_activas.get("Área superficial", True) or 
                        metricas_activas.get("Densidad de vértices", True) or 
                        metricas_activas.get("Nivel de detalle (LOD)", True)):
        area = mesh.area

    if metricas_activas.get("Área superficial", True):
        resultado["Área superficial"] = "N/A" if es_nube else round(area, 4)

    if metricas_activas.get("Volumen", True):
        try:
            resultado["Volumen"] = "N/A" if es_nube else round(mesh.bounding_box.volume, 4)
        except Exception:
            resultado["Volumen"] = "N/A"

    if metricas_activas.get("Relación de aspecto", True):
        extents = obtener_extents_seguro(mesh)
        min_ext = np.min(extents)
        resultado["Relación de aspecto"] = round(np.max(extents) / min_ext, 4) if min_ext > 0 else 0.0

    if metricas_activas.get("Densidad de vértices", True):
        resultado["Densidad de vértices"] = "N/A" if (es_nube or area == 0) else round(v_count / area, 4)

    if metricas_activas.get("Estanqueidad de la malla", True):
        if es_nube:
            resultado["Estanqueidad de la malla"] = "N/A"
        else:
            if len(mesh.edges) > 0:
                edges_sorted = np.sort(mesh.edges, axis=1)
                _, counts = np.unique(edges_sorted, axis=0, return_counts=True)
                resultado["Estanqueidad de la malla"] = round(1.0 - (np.sum(counts == 1) / len(counts)), 4)
            else:
                resultado["Estanqueidad de la malla"] = 1.0 if mesh.is_watertight else 0.0

    if metricas_activas.get("Bordes no múltiples", True):
        if es_nube:
            resultado["Bordes no múltiples"] = "N/A"
        else:
            if len(mesh.edges) > 0:
                edges_sorted = np.sort(mesh.edges, axis=1)
                _, counts = np.unique(edges_sorted, axis=0, return_counts=True)
                resultado["Bordes no múltiples"] = int(np.sum(counts > 2))
            else:
                resultado["Bordes no múltiples"] = 0

    if metricas_activas.get("Consistencia de normales", True):
        if es_nube or len(mesh.face_adjacency) == 0:
            resultado["Consistencia de normales"] = "N/A"
        else:
            normals = mesh.face_normals
            n1 = normals[mesh.face_adjacency[:, 0]]
            n2 = normals[mesh.face_adjacency[:, 1]]
            resultado["Consistencia de normales"] = round(np.mean(np.sum(n1 * n2, axis=1)), 4)

    if metricas_activas.get("Varianza de longitud de aristas", True):
        resultado["Varianza de longitud de aristas"] = "N/A" if (es_nube or len(mesh.edges) == 0) else round(np.var(mesh.edges_unique_length), 4)

    if metricas_activas.get("Regularidad arquitectónica (vMF)", True):
        if es_nube:
            resultado["Regularidad arquitectónica (vMF)"] = "N/A"
        else:
            try:
                resultado["Regularidad arquitectónica (vMF)"] = round(calcular_regularidad_vmf(mesh), 4)
            except Exception:
                resultado["Regularidad arquitectónica (vMF)"] = "N/A"

    if metricas_activas.get("Complejidad geométrica", True):
        resultado["Complejidad geométrica"] = 1.0 if v_count < 50000 else max(0.1, 1.0 - (np.log10(v_count) - 4) * 0.165)

    if metricas_activas.get("Nivel de detalle (LOD)", True):
        if es_nube or area == 0:
            resultado["Nivel de detalle (LOD)"] = "N/A"
        else:
            vertex_density = v_count / area
            detail_level = 0.0 if v_count < 10000 else (0.000157 if v_count < 50000 else 1.0 - np.exp(-vertex_density / 1300000.0))
            resultado["Nivel de detalle (LOD)"] = round(detail_level, 4)

    return resultado

def calcular_distancias_normalizadas(mesh_eval: trimesh.Trimesh, mesh_ref: trimesh.Trimesh, 
                                    num_puntos: int = 100000, umbral_cobertura: float = 0.01,
                                    calcular_dist: bool = True, calcular_cob: bool = True) -> dict:
    """Calcula distancias espaciales cruzadas combinadas y simétricas vía cKDTree."""
    resultado = {}
    
    # Normalizar espacialmente la referencia (GT)
    mesh_ref_norm = mesh_ref.copy()
    mesh_ref_norm.apply_translation(-obtener_centroide_seguro(mesh_ref_norm))
    extents_ref = obtener_extents_seguro(mesh_ref_norm)
    max_extent_ref = np.max(extents_ref) if len(extents_ref) > 0 else 1.0
    mesh_ref_norm.apply_scale(1.0 / (max_extent_ref if max_extent_ref > 0 else 1.0))
    puntos_ref = obtener_puntos_malla_o_nube(mesh_ref_norm, num_puntos)
    tree_ref = cKDTree(puntos_ref)

    # Normalizar espacialmente el modelo bajo evaluación
    mesh_eval_norm = mesh_eval.copy()
    mesh_eval_norm.apply_translation(-obtener_centroide_seguro(mesh_eval_norm))
    extents_eval = obtener_extents_seguro(mesh_eval_norm)
    max_extent_eval = np.max(extents_eval) if len(extents_eval) > 0 else 1.0
    mesh_eval_norm.apply_scale(1.0 / (max_extent_eval if max_extent_eval > 0 else 1.0))
    puntos_eval = obtener_puntos_malla_o_nube(mesh_eval_norm, num_puntos)
    tree_eval = cKDTree(puntos_eval)

    # Consultas cruzadas de vecinos más cercanos
    dist_eval_a_ref, _ = tree_ref.query(puntos_eval)
    dist_ref_a_eval, _ = tree_eval.query(puntos_ref)

    if calcular_dist:
        hausdorff = max(np.max(dist_eval_a_ref), np.max(dist_ref_a_eval))
        total_puntos = len(dist_eval_a_ref) + len(dist_ref_a_eval)
        suma_cuadrados = np.sum(dist_eval_a_ref**2) + np.sum(dist_ref_a_eval**2)
        rmse_simetrico = np.sqrt(suma_cuadrados / total_puntos)
        mae_simetrico = (np.sum(dist_eval_a_ref) + np.sum(dist_ref_a_eval)) / total_puntos
        
        resultado["RMSE (Error General)"] = round(rmse_simetrico, 6)
        resultado["Distancia de Hausdorff"] = round(hausdorff, 6)
        resultado["MAE (Error Promedio Medio)"] = round(mae_simetrico, 6)

    if calcular_cob:
        puntos_cubiertos = np.sum(dist_ref_a_eval <= umbral_cobertura)
        resultado["Cobertura superficial (%)"] = round((puntos_cubiertos / len(puntos_ref)) * 100.0, 2)

    return resultado