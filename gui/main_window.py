# gui/main_window.py
import os
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QComboBox, 
    QLabel, QPushButton, QListWidget, QGroupBox, QCheckBox, QScrollArea, QDoubleSpinBox, QMessageBox
)
from PyQt6.QtCore import Qt, pyqtSignal

class DropZone(QLabel):
    def __init__(self, check_and_load_callback):
        super().__init__()
        self.check_and_load = check_and_load_callback
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setText("📥 ARRASTRA Y SUELTA TUS ARCHIVOS AQUÍ\nFormatos soportados: .glb, .obj, .ply")
        self.setStyleSheet("""
            QLabel {
                border: 2px dashed #3b82f6; border-radius: 4px; background-color: #1a1a1f;
                color: #8a99ad; font-size: 13px; letter-spacing: 1px; padding: 35px;
            }
            QLabel:hover { background-color: #1f242e; color: #3b82f6; border-color: #3b82f6; }
        """)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls(): event.acceptProposedAction()

    def dropEvent(self, event):
        rutas = [url.toLocalFile() for url in event.mimeData().urls()]
        if rutas: self.check_and_load(rutas)


class MainWindow(QMainWindow):
    archivos_detectados_signal = pyqtSignal(list)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("MeshInspect 3D")
        self.resize(900, 720)
        self.setMinimumSize(500, 500)

        self.centro = QWidget()
        layout_principal = QVBoxLayout(self.centro)

        # SECCIÓN 1: ENTRADA DE DATASET (Numeraciones eliminadas)
        panel_carga = QGroupBox("ENTRADA DE DATASET")
        layout_carga = QVBoxLayout()
        self.drop_zone = DropZone(self.filtrar_e_ingresar_archivos)
        layout_carga.addWidget(self.drop_zone)
        self.lista_archivos = QListWidget()
        self.lista_archivos.setMinimumHeight(120)
        layout_carga.addWidget(self.lista_archivos)
        
        layout_botones_lista = QHBoxLayout()
        self.btn_buscar = QPushButton("BUSCAR ARCHIVOS...")
        self.btn_limpiar = QPushButton("LIMPIAR DATASET")
        layout_botones_lista.addWidget(self.btn_buscar)
        layout_botones_lista.addWidget(self.btn_limpiar)
        layout_carga.addLayout(layout_botones_lista)
        panel_carga.setLayout(layout_carga)
        layout_principal.addWidget(panel_carga)

        # SECCIÓN 2: PARÁMETROS METROLÓGICOS (Numeraciones eliminadas)
        panel_config = QGroupBox("PARÁMETROS METROLÓGICOS")
        layout_config = QVBoxLayout()

        layout_gt = QHBoxLayout()
        layout_gt.addWidget(QLabel("GROUND TRUTH (GT):"))
        self.combo_gt = QComboBox()
        self.combo_gt.currentIndexChanged.connect(self.actualizar_estado_por_gt)
        layout_gt.addWidget(self.combo_gt)
        layout_config.addLayout(layout_gt)

        contenedor_columnas = QWidget()
        layout_columnas = QHBoxLayout(contenedor_columnas)
        layout_columnas.setContentsMargins(0, 5, 0, 0)

        # Distribución de Métricas por Columnas
        columna_izquierda = QWidget()
        layout_izq = QVBoxLayout(columna_izquierda)
        layout_izq.setContentsMargins(0, 0, 10, 0)

        self.checkboxes_dict = {}

        self.sub_dim = QGroupBox("DIMENSIONES Y DENSIDAD")
        lay_dim = QVBoxLayout(self.sub_dim)
        for m in ["Recuento de vértices", "Recuento de polígonos (Caras)", "Área superficial", "Volumen", "Relación de aspecto", "Densidad de vértices"]:
            cb = QCheckBox(m.upper())
            cb.setChecked(True)
            lay_dim.addWidget(cb)
            self.checkboxes_dict[m] = cb
        layout_izq.addWidget(self.sub_dim)

        self.sub_malla = QGroupBox("TOPOLOGÍA Y CALIDAD DE MALLA")
        lay_malla = QVBoxLayout(self.sub_malla)
        for m in ["Estanqueidad de la malla", "Bordes no múltiples", "Consistencia de normales", "Varianza de longitud de aristas", "Regularidad arquitectónica (vMF)"]:
            cb = QCheckBox(m.upper())
            cb.setChecked(True)
            lay_malla.addWidget(cb)
            self.checkboxes_dict[m] = cb
        layout_izq.addWidget(self.sub_malla)

        self.sub_comp = QGroupBox("COMPLEJIDAD Y RESOLUCIÓN")
        lay_comp = QVBoxLayout(self.sub_comp)
        for m in ["Complejidad geométrica", "Nivel de detalle (LOD)"]:
            cb = QCheckBox(m.upper())
            cb.setChecked(True)
            lay_comp.addWidget(cb)
            self.checkboxes_dict[m] = cb
        layout_izq.addWidget(self.sub_comp)
        layout_izq.addStretch()

        columna_derecha = QWidget()
        layout_der = QVBoxLayout(columna_derecha)
        layout_der.setContentsMargins(10, 0, 0, 0)

        self.sub_prec = QGroupBox("PRECISIÓN GEOMÉTRICA (REQUIERE GT)")
        lay_prec = QVBoxLayout(self.sub_prec)
        cb_dist = QCheckBox("DISTANCIAS (HAUSDORFF, RMSE, MAE)")
        cb_dist.setChecked(False)
        cb_dist.setEnabled(False)
        lay_prec.addWidget(cb_dist)
        self.checkboxes_dict["Distancias (Hausdorff, RMSE, MAE)"] = cb_dist
        layout_der.addWidget(self.sub_prec)

        self.sub_cob = QGroupBox("COMPLETITUD DE FORMA (REQUIERE GT)")
        lay_cob = QVBoxLayout(self.sub_cob)
        cb_cob = QCheckBox("COBERTURA SUPERFICIAL (%)")
        cb_cob.setChecked(False)
        cb_cob.setEnabled(False)
        lay_cob.addWidget(cb_cob)
        self.checkboxes_dict["Cobertura superficial"] = cb_cob

        layout_spin = QHBoxLayout()
        self.lbl_spin = QLabel("UMBRAL TOLERANCIA (τ):")
        self.lbl_spin.setStyleSheet("font-size: 10px; color: #6b7280;")
        self.spin_umbral = QDoubleSpinBox()
        self.spin_umbral.setRange(0.0001, 1.0000)
        self.spin_umbral.setDecimals(4)
        self.spin_umbral.setValue(0.0100)
        self.spin_umbral.setSingleStep(0.0010)
        
        layout_spin.addWidget(self.lbl_spin)
        layout_spin.addWidget(self.spin_umbral)
        lay_cob.addLayout(layout_spin)
        layout_der.addWidget(self.sub_cob)
        layout_der.addStretch()

        layout_columnas.addWidget(columna_izquierda, stretch=1)
        layout_columnas.addWidget(columna_derecha, stretch=1)
        layout_config.addWidget(contenedor_columnas)
        panel_config.setLayout(layout_config)
        layout_principal.addWidget(panel_config)

        self.btn_evaluar = QPushButton("EJECUTAR EVALUACIÓN DE MÉTRICAS")
        self.btn_evaluar.setObjectName("BotonMaestro")
        layout_principal.addWidget(self.btn_evaluar)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(self.centro)
        scroll_area.setStyleSheet("QScrollArea { border: none; background-color: #101012; }")
        self.setCentralWidget(scroll_area)
        self.limpiar_interfaz_visual()

    def filtrar_e_ingresar_archivos(self, rutas: list):
        """Valida que los archivos pertenezcan estrictamente al estándar metrológico."""
        validos = []
        invalidos = []
        for r in rutas:
            ext = os.path.splitext(r)[1].lower()
            if ext in [".glb", ".obj", ".ply"]:
                validos.append(r)
            else:
                invalidos.append(os.path.basename(r))
                
        if invalidos:
            QMessageBox.warning(
                self, 
                "Formato no compatible", 
                "Archivos omitidos por extensión no soportada:\n\n" + "\n".join(invalidos) + 
                "\n\nExtensiones permitidas: .glb, .obj, .ply"
            )
        if validos:
            self.archivos_detectados_signal.emit(validos)

    def agregar_nombre_archivo_a_lista(self, nombre): 
        self.lista_archivos.addItem(nombre)
    
    def actualizar_desplegable_gt(self, items):
        self.combo_gt.blockSignals(True)
        self.combo_gt.clear()
        self.combo_gt.addItem("-", None)
        for n, r in items: self.combo_gt.addItem(n, r)
        self.combo_gt.blockSignals(False)
        self.actualizar_estado_por_gt()

    def actualizar_estado_por_gt(self):
        """Habilita y marca las métricas de comparación si se selecciona un GT."""
        tiene_gt_valido = self.combo_gt.currentIndex() > 0
        for clave in ["Distancias (Hausdorff, RMSE, MAE)", "Cobertura superficial"]:
            cb = self.checkboxes_dict.get(clave)
            if cb:
                cb.setEnabled(tiene_gt_valido)
                cb.setChecked(tiene_gt_valido)

    def limpiar_interfaz_visual(self):
        self.lista_archivos.clear()
        self.combo_gt.blockSignals(True)
        self.combo_gt.clear()
        self.combo_gt.addItem("-", None)
        self.combo_gt.blockSignals(False)
        self.actualizar_estado_por_gt()