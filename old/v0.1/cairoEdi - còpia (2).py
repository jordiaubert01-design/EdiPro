import sys
import xml.etree.ElementTree as ET
from xml.dom import minidom
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QPushButton, QMessageBox, QInputDialog, QHBoxLayout, QFileDialog)
from PyQt6.QtGui import QPainter, QColor, QPen, QAction
from PyQt6.QtCore import Qt, QRectF, QPointF

class Node:
    """A hierarchical node containing its own list of children."""
    def __init__(self, rect, label="New Node", parent=None):
        self.rect = rect
        self.label = label
        self.parent = parent
        self.children = [] 

class DrawingCanvas(QWidget):
    def __init__(self):
        super().__init__()
        # Root level nodes
        self.root_nodes = [Node(QRectF(100, 100, 120, 90), "Root Node")]
        self.current_parent = None 
        
        self.selected_node_index = None
        self.is_dragging = False
        self.drag_offset = QPointF(0.0, 0.0)

    @property
    def active_list(self):
        return self.current_parent.children if self.current_parent else self.root_nodes

    def add_node(self):
        new_pos = 50.0 + (len(self.active_list) * 25.0)
        new_rect = QRectF(new_pos, new_pos, 120.0, 90.0)
        self.active_list.append(Node(new_rect, f"Node {len(self.active_list) + 1}", self.current_parent))
        self.update()

    def delete_node(self):
        if self.selected_node_index is not None:
            self.active_list.pop(self.selected_node_index)
            self.selected_node_index = None
            self.update()

    def go_back(self):
        if self.current_parent:
            self.current_parent = self.current_parent.parent
            self.selected_node_index = None
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(245, 245, 245))

        # Context Header
        path = self.current_parent.label if self.current_parent else "Home (Root)"
        painter.setPen(Qt.GlobalColor.darkGray)
        painter.drawText(15, 25, f"Viewing: {path}")

        for i, node in enumerate(self.active_list):
            is_selected = (i == self.selected_node_index)
            painter.setBrush(QColor(70, 130, 180))
            painter.setPen(QPen(Qt.GlobalColor.black, 2.0 if is_selected else 1.0))
            
            painter.drawRect(node.rect)
            
            painter.setPen(Qt.GlobalColor.white)
            display_text = f"{node.label}\n[{len(node.children)}]"
            painter.drawText(node.rect, Qt.AlignmentFlag.AlignCenter, display_text)

    def mousePressEvent(self, event):
        self.selected_node_index = None
        for i in reversed(range(len(self.active_list))):
            if self.active_list[i].rect.contains(event.position()):
                self.selected_node_index = i
                if event.button() == Qt.MouseButton.RightButton:
                    self.edit_node_label(i)
                elif event.button() == Qt.MouseButton.LeftButton:
                    self.is_dragging = True
                    self.drag_offset = event.position() - self.active_list[i].rect.topLeft()
                break
        self.update()

    def mouseDoubleClickEvent(self, event):
        for i in reversed(range(len(self.active_list))):
            if self.active_list[i].rect.contains(event.position()):
                self.current_parent = self.active_list[i]
                self.selected_node_index = None
                self.update()
                break

    def edit_node_label(self, index):
        current_text = self.active_list[index].label
        new_text, ok = QInputDialog.getText(self, "Edit Label", "New Label:", text=current_text)
        if ok and new_text:
            self.active_list[index].label = new_text
            self.update()

    def mouseMoveEvent(self, event):
        if self.is_dragging and self.selected_node_index is not None:
            self.active_list[self.selected_node_index].rect.moveTopLeft(event.position() - self.drag_offset)
            self.update()

    def mouseReleaseEvent(self, event):
        self.is_dragging = False

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Hierarchical Node Editor Pro")
        self.resize(900, 700)

        layout = QVBoxLayout()
        self.canvas = DrawingCanvas()
        
        self.btn_back = QPushButton("↑ Step Out to Parent")
        self.btn_back.setFixedHeight(30)
        self.btn_back.clicked.connect(self.canvas.go_back)
        
        layout.addWidget(self.btn_back)
        layout.addWidget(self.canvas)

        central_widget = QWidget()
        central_widget.setLayout(layout)
        self.setCentralWidget(central_widget)
        
        self.create_menus()

    def create_menus(self):
        menu_bar = self.menuBar()

        # --- RESTORED FILE MENU ---
        file_menu = menu_bar.addMenu("&File")

        open_action = QAction("&Open", self)
        open_action.setShortcut("Ctrl+O")
        open_action.triggered.connect(self.file_open)
        file_menu.addAction(open_action)

        save_action = QAction("&Save", self)
        save_action.setShortcut("Ctrl+S")
        save_action.triggered.connect(self.file_save)
        file_menu.addAction(save_action)

        file_menu.addSeparator()

        exit_action = QAction("&Exit", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # --- EDIT MENU ---
        edit_menu = menu_bar.addMenu("&Edit")
        
        new_node_act = QAction("&New Node", self)
        new_node_act.setShortcut("N")
        new_node_act.triggered.connect(self.canvas.add_node)
        
        delete_act = QAction("&Delete Selected", self)
        delete_act.setShortcut("Delete")
        delete_act.triggered.connect(self.canvas.delete_node)
        
        edit_menu.addAction(new_node_act)
        edit_menu.addAction(delete_act)

        # --- HELP MENU ---
        help_menu = menu_bar.addMenu("&Help")
        about_act = QAction("&About", self)
        about_act.triggered.connect(lambda: QMessageBox.about(self, "Hierarchy Editor", 
            "Double-click nodes to enter them.\nRight-click to rename.\nBackspace/Button to go up."))
        help_menu.addAction(about_act)

    def file_save(self):    
        #file_path, _ = QFileDialog.getSaveFileName(self, "Save Diagram", "", "XML Files (*.xml)")
        file_path = "diagram.xml"
        if not file_path:
            return

        root_element = ET.Element("Diagram")

        def build_xml(parent_element, nodes):
            for node in nodes:
                node_el = ET.SubElement(parent_element, "Node", {
                    "label": node.label,
                    "x": str(node.rect.x()),
                    "y": str(node.rect.y()),
                    "w": str(node.rect.width()),
                    "h": str(node.rect.height())
                })
                if node.children:
                    build_xml(node_el, node.children)

        build_xml(root_element, self.canvas.root_nodes)
        
        # Pretty print and save
        xml_str = minidom.parseString(ET.tostring(root_element)).toprettyxml(indent="   ")
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(xml_str)

    def file_open(self):
        #file_path, _ = QFileDialog.getOpenFileName(self, "Open Diagram", "", "XML Files (*.xml)")
        file_path = "diagram.xml"
        if not file_path:
            return

        try:
            tree = ET.parse(file_path)
            root_el = tree.getroot()

            def parse_xml(element, parent_node=None):
                node_list = []
                for node_el in element.findall("Node"):
                    rect = QRectF(
                        float(node_el.get("x")), float(node_el.get("y")),
                        float(node_el.get("w")), float(node_el.get("h"))
                    )
                    new_node = Node(rect, node_el.get("label"), parent_node)
                    new_node.children = parse_xml(node_el, new_node)
                    node_list.append(new_node)
                return node_list

            self.canvas.root_nodes = parse_xml(root_el)
            self.canvas.current_parent = None
            self.canvas.update()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load XML: {e}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())