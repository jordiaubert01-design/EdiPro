import sys
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, 
                             QMessageBox, QFileDialog, QInputDialog)
from PyQt6.QtGui import QPainter, QColor, QPen, QAction
from PyQt6.QtCore import Qt, QRectF, QPointF

class Node:
    """A helper class to store rectangle data and its label."""
    def __init__(self, rect, label="New Node"):
        self.rect = rect
        self.label = label

class DrawingCanvas(QWidget):
    def __init__(self):
        super().__init__()
        # Initialize with one default node
        self.nodes = [Node(QRectF(100.25, 100.25, 120.0, 90.0), "Root")]
        self.selected_node_index = None
        self.is_dragging = False
        self.drag_offset = QPointF(0.0, 0.0)

    def add_node(self):
        new_pos = 50.0 + (len(self.nodes) * 25.0)
        new_rect = QRectF(new_pos, new_pos, 120.0, 90.0)
        self.nodes.append(Node(new_rect, f"Node {len(self.nodes) + 1}"))
        self.update()

    def delete_node(self):
        """Deletes the node that was last interacted with (selected)."""
        if self.selected_node_index is not None:
            self.nodes.pop(self.selected_node_index)
            self.selected_node_index = None
            self.update()
        else:
            QMessageBox.information(self, "Delete", "Click a node first to select it for deletion.")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(250, 250, 250))

        for i, node in enumerate(self.nodes):
            # Highlight the selected node with a thicker border
            is_selected = (i == self.selected_node_index)
            painter.setBrush(QColor(70, 130, 180))
            painter.setPen(QPen(Qt.GlobalColor.black, 2.0 if is_selected else 1.0))
            
            painter.drawRect(node.rect)
            
            # Draw the Label in the center
            painter.setPen(Qt.GlobalColor.white)
            painter.drawText(node.rect, Qt.AlignmentFlag.AlignCenter, node.label)

    def mousePressEvent(self, event):
        self.selected_node_index = None
        
        for i in reversed(range(len(self.nodes))):
            if self.nodes[i].rect.contains(event.position()):
                self.selected_node_index = i
                
                # Right Click: Edit Label
                if event.button() == Qt.MouseButton.RightButton:
                    self.edit_node_label(i)
                    return
                
                # Left Click: Start Drag
                elif event.button() == Qt.MouseButton.LeftButton:
                    self.is_dragging = True
                    self.drag_offset = event.position() - self.nodes[i].rect.topLeft()
                break
        self.update()

    def edit_node_label(self, index):
        current_text = self.nodes[index].label
        new_text, ok = QInputDialog.getText(self, "Edit Label", "Enter new name:", text=current_text)
        if ok and new_text:
            self.nodes[index].label = new_text
            self.update()

    def mouseMoveEvent(self, event):
        if self.is_dragging and self.selected_node_index is not None:
            self.nodes[self.selected_node_index].rect.moveTopLeft(event.position() - self.drag_offset)
            self.update()

    def mouseReleaseEvent(self, event):
        self.is_dragging = False

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Node Editor 2.0")
        self.resize(800, 600)

        self.canvas = DrawingCanvas()
        self.setCentralWidget(self.canvas)
        self.create_menus()

    def create_menus(self):
        menu_bar = self.menuBar()
        
        # File Menu
        file_menu = menu_bar.addMenu("&File")
        exit_act = QAction("&Exit", self)
        exit_act.triggered.connect(self.close)
        file_menu.addAction(exit_act)

        # Edit Menu
        edit_menu = menu_bar.addMenu("&Edit")
        
        new_node_act = QAction("&New Node", self)
        new_node_act.setShortcut("Ctrl+N")
        new_node_act.triggered.connect(self.canvas.add_node)
        
        delete_act = QAction("&Delete Selected", self)
        delete_act.setShortcut("Delete")
        delete_act.triggered.connect(self.canvas.delete_node)
        
        edit_menu.addAction(new_node_act)
        edit_menu.addAction(delete_act)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())