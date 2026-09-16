# gui/results_window.py
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QTableWidget, QTableWidgetItem, QPushButton, QFileDialog, QMessageBox
from PyQt6.QtCore import Qt

class ResultsWindow(QWidget):
    ORDEN_GEOMETRIA = [
        "Modelo", "Recuento de vértices", "Recuento de polígonos (Caras)",
        "Área superficial", "Volumen", "Relación de aspecto", "Densidad de vértices",
        "Estanqueidad de la malla", "Bordes no múltiples", "Consistencia de normales",  
        "Varianza de longitud de aristas", "Regularidad arquitectónica (vMF)",
        "Complejidad geométrica", "Nivel de detalle (LOD)"
    ]
    
    ORDEN_DISTANCIAS = [
        "Modelo", "RMSE (Error General)", "Distancia de Hausdorff", "MAE (Error Promedio Medio)", "Cobertura superficial (%)"
    ]

    def __init__(self, geo_data: list, dist_data: list, on_export_callback):
        super().__init__()
        self.geo_data = geo_data
        self.dist_data = dist_data
        self.exportar_callback = on_export_callback

        self.setWindowTitle("Panel de Métricas")
        self.resize(1200, 450)
        self.setWindowFlags(Qt.WindowType.Window)

        layout_principal = QVBoxLayout(self)
        self.tabs = QTabWidget()
        
        self.tab_geo = QWidget()
        self.layout_geo = QVBoxLayout(self.tab_geo)
        self.tabla_geo = QTableWidget()
        self._poblar_tabla(self.tabla_geo, self.geo_data, self.ORDEN_GEOMETRIA)
        self.layout_geo.addWidget(self.tabla_geo)
        self.tabs.addTab(self.tab_geo, "📐 Geometría y Topología")

        self.tab_dist = QWidget()
        self.layout_dist = QVBoxLayout(self.tab_dist)
        self.tabla_dist = QTableWidget()
        self._poblar_tabla(self.tabla_dist, self.dist_data, self.ORDEN_DISTANCIAS)
        self.layout_dist.addWidget(self.tabla_dist)
        self.tabs.addTab(self.tab_dist, "🎯 Distancias Cruzadas (vs GT)")

        layout_principal.addWidget(self.tabs)

        layout_acciones = QHBoxLayout()
        layout_acciones.addStretch()
        
        self.btn_exportar_geo = QPushButton("💾 Exportar Geometría (.csv)")
        self.btn_exportar_geo.clicked.connect(lambda: self._solicitar_exportacion("geometria"))
        
        self.btn_exportar_dist = QPushButton("💾 Exportar Distancias (.csv)")
        self.btn_exportar_dist.clicked.connect(lambda: self._solicitar_exportacion("distancias"))
        
        layout_acciones.addWidget(self.btn_exportar_geo)
        layout_acciones.addWidget(self.btn_exportar_dist)
        layout_principal.addLayout(layout_acciones)

    def _poblar_tabla(self, tabla_widget: QTableWidget, datos: list, orden_columnas: list):
        if not datos:
            tabla_widget.setColumnCount(1); tabla_widget.setRowCount(1)
            tabla_widget.setItem(0, 0, QTableWidgetItem("Métrica no solicitada o sin GT."))
            return

        columnas_visibles = [col for col in orden_columnas if col in datos[0]]
        tabla_widget.setColumnCount(len(columnas_visibles))
        tabla_widget.setHorizontalHeaderLabels(columnas_visibles)
        tabla_widget.setRowCount(len(datos))

        for fila_idx, registro in enumerate(datos):
            for col_idx, columna_nombre in enumerate(columnas_visibles):
                valor = registro.get(columna_nombre, "")
                
                if isinstance(valor, float):
                    item = QTableWidgetItem(f"{valor:.4f}")  
                else:
                    item = QTableWidgetItem(str(valor))
                
                # CORRECCIÓN DE ALINEACIÓN: "Modelo" a la izquierda, números y "N/A" a la derecha
                if columna_nombre == "Modelo":
                    item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                else:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    
                tabla_widget.setItem(fila_idx, col_idx, item)

        tabla_widget.resizeColumnsToContents()

    def _solicitar_exportacion(self, tipo: str):
        nombre_sugerido = f"metricas_{tipo}.csv"
        ruta_guardado, _ = QFileDialog.getSaveFileName(self, "Guardar Reporte CSV", nombre_sugerido, "Archivos CSV (*.csv)")
        
        if ruta_guardado:
            datos_a_guardar, orden_estricto = (self.geo_data, self.ORDEN_GEOMETRIA) if tipo == "geometria" else (self.dist_data, self.ORDEN_DISTANCIAS)
            exito = self.exportar_callback(datos_a_guardar, ruta_guardado, orden_estricto)
            if exito: QMessageBox.information(self, "Éxito", "Archivo exportado correctamente.")
            else: QMessageBox.critical(self, "Error", "No se pudo guardar el archivo.")