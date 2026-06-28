# controllers/app_controller.py
import os
from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import QMessageBox, QFileDialog

from core.mesh_loader import cargar_y_curar_malla
from core.metrics import extraer_geometria_modular, calcular_distancias_normalizadas
from gui.results_window import ResultsWindow
from utils.exporter import exportar_resultado_a_csv

class EvaluationWorker(QThread):
    progreso_signal = pyqtSignal(str)
    finalizado_signal = pyqtSignal(list, list)
    error_critico_signal = pyqtSignal(str)

    def __init__(self, rutas_archivos, ruta_gt, config_metricas, umbral_cobertura):
        super().__init__()
        self.rutas_archivos = rutas_archivos
        self.ruta_gt = ruta_gt 
        self.config_metricas = config_metricas
        self.umbral_cobertura = umbral_cobertura

    def run(self):
        try:
            resultados_geometria = []
            resultados_distancia = []
            
            calcular_dist = self.config_metricas.get("Distancias (Hausdorff, RMSE, MAE)", False)
            calcular_cob = self.config_metricas.get("Cobertura superficial", False)
            requiere_comparacion = (calcular_dist or calcular_cob) and self.ruta_gt is not None

            # Procesar el modelo de referencia si está seleccionado
            mesh_gt = None
            if self.ruta_gt:
                self.progreso_signal.emit("PREPARANDO GROUND TRUTH...")
                mesh_gt = cargar_y_curar_malla(self.ruta_gt)
                nombre_gt = os.path.basename(self.ruta_gt) + " (GT)"
                
                if len(mesh_gt.vertices) == 0:
                    raise ValueError(f"El Ground Truth '{nombre_gt}' está vacío.")

                resultados_geometria.append(extraer_geometria_modular(mesh_gt, nombre_gt, self.config_metricas))
                
                if requiere_comparacion:
                    dist_gt = {"Modelo": nombre_gt}
                    if calcular_cob: dist_gt["Cobertura superficial (%)"] = 100.0
                    if calcular_dist:
                        dist_gt["RMSE (Error General)"] = 0.0
                        dist_gt["Distancia de Hausdorff"] = 0.0
                        dist_gt["MAE (Error Promedio Medio)"] = 0.0
                    resultados_distancia.append(dist_gt)

            # Evaluar secuencialmente el lote mixto multiformato
            for i, ruta in enumerate(self.rutas_archivos):
                nombre_modelo = os.path.basename(ruta)
                if self.ruta_gt and ruta == self.ruta_gt: 
                    continue
                    
                self.progreso_signal.emit(f"PROCESANDO ({i+1}/{len(self.rutas_archivos)}): {nombre_modelo.upper()}...")
                mesh_eval = cargar_y_curar_malla(ruta)
                
                if len(mesh_eval.vertices) == 0:
                    raise ValueError(f"El archivo '{nombre_modelo}' está vacío o corrupto.")

                resultados_geometria.append(extraer_geometria_modular(mesh_eval, nombre_modelo, self.config_metricas))
                
                if requiere_comparacion and mesh_gt is not None:
                    dist_metrics = calcular_distancias_normalizadas(
                        mesh_eval, mesh_gt, 
                        umbral_cobertura=self.umbral_cobertura,
                        calcular_dist=calcular_dist,
                        calcular_cob=calcular_cob
                    )
                    dist_metrics["Modelo"] = nombre_modelo
                    resultados_distancia.append(dist_metrics)

            self.progreso_signal.emit("CÓMPUTO COMPLETADO")
            self.finalizado_signal.emit(resultados_geometria, resultados_distancia)

        except Exception as e:
            self.error_critico_signal.emit(str(e))


class AppController:
    def __init__(self, window):
        self.window = window
        self.rutas_archivos = []
        self.worker = None

        self.window.archivos_detectados_signal.connect(self.procesar_e_ingresar_archivos)
        self.window.btn_limpiar.clicked.connect(self.ejecutar_limpieza)
        self.window.btn_evaluar.clicked.connect(self.recolectar_configuracion_y_lanzar)
        self.window.btn_buscar.clicked.connect(self.abrir_explorador_archivos)

    def abrir_explorador_archivos(self):
        archivos, _ = QFileDialog.getOpenFileNames(
            self.window, 
            "Seleccionar dataset geométrico mixto", 
            "", 
            "Modelos 3D (*.glb *.obj *.ply)"
        )
        if archivos: self.window.filtrar_e_ingresar_archivos(archivos)

    def procesar_e_ingresar_archivos(self, rutas: list):
        for ruta in rutas:
            ruta_absoluta = os.path.abspath(ruta)
            if ruta_absoluta not in self.rutas_archivos:
                self.rutas_archivos.append(ruta_absoluta)
                self.window.agregar_nombre_archivo_a_lista(os.path.basename(ruta_absoluta))
        self.sincronizar_gt_dropdown()

    def ejecutar_limpieza(self):
        self.rutas_archivos.clear()
        self.window.limpiar_interfaz_visual()

    def sincronizar_gt_dropdown(self):
        datos_para_combo = []
        for ruta in self.rutas_archivos:
            datos_para_combo.append((os.path.basename(ruta), ruta))
        self.window.actualizar_desplegable_gt(datos_para_combo)

    def obtener_ruta_gt_seleccionada(self) -> str:
        indice = self.window.combo_gt.currentIndex()
        if indice <= 0 or self.window.combo_gt.itemText(indice) == "-": 
            return None
        return self.window.combo_gt.itemData(indice)

    def recolectar_configuracion_y_lanzar(self):
        if not self.rutas_archivos:
            QMessageBox.warning(self.window, "Faltan Datos", "Por favor, carga al menos un archivo para evaluar.")
            return

        config_metricas = {nombre: cb.isChecked() for nombre, cb in self.window.checkboxes_dict.items()}

        if not any(config_metricas.values()):
            QMessageBox.warning(self.window, "Configuración Vacía", "Debes seleccionar al menos una métrica.")
            return

        ruta_gt = self.obtener_ruta_gt_seleccionada()
        calcular_dist = config_metricas.get("Distancias (Hausdorff, RMSE, MAE)", False)
        calcular_cob = config_metricas.get("Cobertura superficial", False)
        
        if (calcular_dist or calcular_cob) and not ruta_gt:
            QMessageBox.warning(self.window, "Falta Ground Truth", "Se han solicitado métricas de la derecha sin especificar el Ground Truth (GT).")
            return

        self.window.btn_evaluar.setEnabled(False)
        self.window.btn_limpiar.setEnabled(False)
        self.window.btn_buscar.setEnabled(False)
        
        self.worker = EvaluationWorker(self.rutas_archivos, ruta_gt, config_metricas, self.window.spin_umbral.value())
        self.worker.progreso_signal.connect(self.actualizar_estado_boton)
        self.worker.finalizado_signal.connect(self.al_terminar_calculos)
        self.worker.error_critico_signal.connect(self.al_fallar_calculo)
        self.worker.start()

    def actualizar_estado_boton(self, mensaje): self.window.btn_evaluar.setText(f"⏳ {mensaje}")
    def al_fallar_calculo(self, error_msg):
        QMessageBox.critical(self.window, "Error de Cómputo", f"Fallo en el motor:\n\n{error_msg}")
        self.restaurar_botones_ui()

    def al_terminar_calculos(self, geo_results, dist_results):
        self.restaurar_botones_ui()
        self.ventana_resultados = ResultsWindow(geo_results, dist_results, exportar_resultado_a_csv)
        self.ventana_resultados.show()

    def restaurar_botones_ui(self):
        self.window.btn_evaluar.setEnabled(True)
        self.window.btn_evaluar.setText("EJECUTAR EVALUACIÓN DE MÉTRICAS")
        self.window.btn_limpiar.setEnabled(True)
        self.window.btn_buscar.setEnabled(True)