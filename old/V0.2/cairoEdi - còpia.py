import sys
import xml.etree.ElementTree as ET
from xml.dom import minidom
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QPushButton, QMessageBox, QInputDialog, QHBoxLayout, 
                             QFileDialog, QStatusBar, QDialog, QTabWidget, QLineEdit, QTextEdit,
                             QListWidget, QFormLayout, QDialogButtonBox, QLabel)
from PyQt6.QtGui import QPainter, QColor, QPen, QAction
from PyQt6.QtCore import Qt, QRectF, QPointF, QLine
import copy

#TODO Show Ports in/out in the sub-diagram
#TODO Create connections (doesnt work) between nodes
#TODO Create transitions between states
#TODO Copy as image to clipboard (current diagram)

VERSION = 0.1
HANDLE_SIZE = 6.0
PORT_SIZE = 10.0
ROUNDED_STATE_SIZE = 10

class Node:
    """Base class for all diagram components (Nodes and States)."""
    def __init__(self, rect, label="New Element", parent=None):
        self.rect = rect
        self.label = label
        self.parent = parent
        self.description = "Default description"
        self.children = []
        self.type="Node"

    def get_handles(self, size):
        """Calculates the 4 corner handles for resizing."""
        r = self.rect
        return {
            "top_left": QRectF(r.left(), r.top(), size, size),
            "top_right": QRectF(r.right() - size, r.top(), size, size),
            "bottom_left": QRectF(r.left(), r.bottom() - size, size, size),
            "bottom_right": QRectF(r.right() - size, r.bottom() - size, size, size)
        }
    
    def draw(self, painter, is_selected=False):
        #painter.drawRect(self.rect)
        #painter.drawText(self.rect, Qt.AlignmentFlag.AlignCenter, self.label)
        # Draw Resizing Handles if selected
        if is_selected:
            painter.setBrush(Qt.GlobalColor.black)
            for handle_rect in self.get_handles(HANDLE_SIZE).values():
                painter.drawEllipse(handle_rect.center(), HANDLE_SIZE, HANDLE_SIZE)

    def get_children_bounding_box(self):
        #TODO Calculate bounding box of all children elements
        return QRectF(0,0,0,0)

class Process(Node):
    """A hierarchical node representing a subsystem."""
    def __init__(self, rect, label="New Node", parent=None):
        super().__init__(rect, label, parent)  # Initialize base Element attributes
        self.input_ports = ["Input 1"]
        self.output_ports = ["Output 1"]
        self.type="Process"
    
    def draw(self, painter, is_selected=False):
        # 1. Draw Node Body
        painter.setBrush(QColor(245, 245, 245))
        painter.setPen(QPen(Qt.GlobalColor.black, 2.0 if is_selected else 1.0))
        painter.drawRect(self.rect)
        
        # 3. Draw Label BELOW (Simulink Style)
        painter.setPen(Qt.GlobalColor.black)
        label_rect = QRectF(self.rect.left(), self.rect.bottom() + 5, self.rect.width(), 20)
        painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, self.label)

        # 2. Ports (Drawn on edges)
        self.draw_ports(painter)
        
        # Finally Draw standard Node superclass things (i.e. resizing handles)
        super().draw(painter, is_selected)

    def draw_ports(self, painter):
        
        """Draws small port markers on the left/right sides."""
        painter.save()
        painter.setBrush(Qt.GlobalColor.white)
        painter.setPen(QPen(Qt.GlobalColor.black, 1))
        
        # Input Ports: divide height by port count for spacing
        count = len(self.input_ports)
        if count > 0:
            step = self.rect.height() / (count + 1)
            for j in range(count):
                y = self.rect.top() + (step * (j + 1)) - (PORT_SIZE / 2)
                # Drawing on left edge
                painter.drawRect(QRectF(self.rect.left() - (PORT_SIZE/2), y, PORT_SIZE, PORT_SIZE))
                # drawing port name
                x = self.rect.left()+PORT_SIZE
                s = self.input_ports[j]
                painter.drawText(int(x),int(y+PORT_SIZE),s)

        # Output Ports: divide height by port count for spacing
        count = len(self.output_ports)
        if count > 0:
            step = self.rect.height() / (count + 1)
            for j in range(count):
                y = self.rect.top() + (step * (j + 1)) - (PORT_SIZE / 2)
                # Drawing on right edge
                painter.drawRect(QRectF(self.rect.right() - (PORT_SIZE/2), y, PORT_SIZE, PORT_SIZE))
                # drawing port name
                s = self.output_ports[j]
                font_metrics = painter.fontMetrics()
                text_width = font_metrics.horizontalAdvance(s)
                x = self.rect.right() - PORT_SIZE - text_width
                painter.drawText(int(x),int(y+PORT_SIZE),s)
                
        painter.restore()

class State(Node):
    """A component of a state machine."""
    def __init__(self, rect, label="New State", parent=None):
        super().__init__(rect, label, parent)
        self.action = "do_action()\nMultiline()"
        self.type = "State"

    def draw(self, painter, is_selected=False):
        painter.setBrush(Qt.GlobalColor.yellow)
        painter.drawRoundedRect(self.rect, ROUNDED_STATE_SIZE, ROUNDED_STATE_SIZE)
        painter.drawLine(int(self.rect.left()),
                         int(self.rect.top())+22,
                         int(self.rect.right()),
                         int(self.rect.top())+22
                         )
        
        # Label in top-left
        painter.setPen(Qt.GlobalColor.black)
        painter.setPen(QPen(Qt.GlobalColor.black, 2.0 if is_selected else 1.0))
        painter.drawText(self.rect.adjusted(5, 5, -5, -5), 
                         Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, 
                         self.label)
        painter.drawText(self.rect.adjusted(5, 25, -5, -5), 
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, 
                         self.action)
        
        # Finally Draw standard Node superclass things (i.e. resizing handles)
        super().draw(painter, is_selected)

class Port(Node):
    """A component of a state machine."""
    def __init__(self, rect, label="New State", parent=None):
        super().__init__(rect, label, parent)
        self.action = "do_action()\nMultiline()"
        self.type = "Port"
        self.subtype = ""

    def draw(self, painter, is_selected=False):
        painter.setBrush(Qt.GlobalColor.yellow)
        painter.drawRect(self.rect)
        #TODO: draw port as an arrow left/right depending on subtype "INPUT" or "OUTPUT"
        

class Text(Node):
    """A component of a state machine."""
    def __init__(self, rect, label="New State", parent=None):
        super().__init__(rect, label, parent)
        #TODO adjust rect dimensions to text dimensions
        self.type = "Text"

    def draw(self, painter, is_selected=False):
        painter.drawText(self.rect, Qt.AlignmentFlag.AlignCenter, self.description)
        super().draw(painter, is_selected)

class Connection:
    def __init__(self, start_node, start_port_idx, end_node, end_port_idx):
        self.start_node = start_node
        self.start_port_idx = start_port_idx
        self.end_node = end_node
        self.end_port_idx = end_port_idx

class Transition:
    def __init__(self, state_start, state_finish):
        self.start = None
        self.finish = None
        
class PropertiesDialog(QDialog):
    def __init__(self, node, parent=None):
        super().__init__(parent)
        self.node = node
        self.setWindowTitle(f"Properties: {node.label}")
        self.setMinimumWidth(350)

        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()

        # --- Tab 1: General Info ---
        self.tab_general = QWidget()
        gen_layout = QFormLayout(self.tab_general)
        self.label_edit = QLineEdit(node.label)
        self.desc_edit = QTextEdit(node.description)
        gen_layout.addRow("Label:", self.label_edit)
        if node.type == "State":
                self.action_edit = QTextEdit(node.action)
                gen_layout.addRow("Action:", self.action_edit)

        gen_layout.addRow("Description:", self.desc_edit)

        self.tabs.addTab(self.tab_general, "General")
        print(node.type)
        
        if node.type == "Process":
            # --- Tab 2: Ports ---
            #TODO Separate Remove Input Port / Output Port
            self.tab_ports = QWidget()
            port_layout = QVBoxLayout(self.tab_ports)
            self.in_port_list = QListWidget()
            self.out_port_list = QListWidget()
            self.in_port_list.addItems(node.input_ports)
            self.out_port_list.addItems(node.output_ports)
            
            # Port controls
            port_controls = QHBoxLayout()
            self.btn_add_input_port = QPushButton("+ Add Input Port")
            self.btn_add_output_port = QPushButton("+ Add Output Port")
            self.btn_del_port = QPushButton("- Remove Selected")
            self.btn_add_input_port.clicked.connect(self.add_input_port)
            self.btn_add_output_port.clicked.connect(self.add_output_port)
            self.btn_del_port.clicked.connect(self.remove_port)
            
            port_controls.addWidget(self.btn_add_input_port)
            port_controls.addWidget(self.btn_add_output_port)
            port_controls.addWidget(self.btn_del_port)
            port_layout.addWidget(QLabel("Input Ports"))
            port_layout.addWidget(self.in_port_list)
            port_layout.addWidget(QLabel("Output Ports"))
            port_layout.addWidget(self.out_port_list)
            port_layout.addLayout(port_controls)
            self.tabs.addTab(self.tab_ports, "Ports")
            

        # --- Tab 3: Appearance ---
        #TODO Separate Remove Input Port / Output Port
        self.tab_appearance = QWidget()
        self.tabs.addTab(self.tab_appearance, "Appearance")
        
        layout.addWidget(self.tabs)

        # Buttons
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | 
                                         QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

    def add_input_port(self):
        text, ok = QInputDialog.getText(self, "New Port", "Port Name:")
        if ok and text:
            self.in_port_list.addItem(text)

    def add_output_port(self):
        text, ok = QInputDialog.getText(self, "New Port", "Port Name:")
        if ok and text:
            self.out_port_list.addItem(text)

    def remove_port(self):
        for item in self.in_port_list.selectedItems():
            self.in_port_list.takeItem(self.in_port_list.row(item))

    def get_data(self):
        """Returns the updated data to be applied to the node."""
        if self.node.type=="Process":
            input_ports = [self.in_port_list.item(i).text() for i in range(self.in_port_list.count())]
            output_ports = [self.out_port_list.item(i).text() for i in range(self.out_port_list.count())]
            return {
                "label": self.label_edit.text(),
                "description": self.desc_edit.toPlainText(),
                "input_ports": input_ports,
                "output_ports": output_ports
            }
        elif self.node.type=="State":
            return {
                "label": self.label_edit.text(),
                "description": self.desc_edit.toPlainText(),
                "action": self.action_edit.toPlainText()
            }
        else:
            return {
                "label": self.label_edit.text(),
                "description": self.desc_edit.toPlainText(),
            }
        
class DrawingCanvas(QWidget):
    def __init__(self, status_callback):
        super().__init__()
        self.status_callback = status_callback
        self.root_nodes = [Process(QRectF(100, 100, 140, 100), "System_Main")]
        self.current_parent = None 
        self.selected_node_index = None
        self.is_dragging = False
        self.is_resizing = False
        self.active_handle = None
        self.drag_offset = QPointF(0.0, 0.0)
        # Interaction States
        self.connection_mode = False
        self.first_port_data = None # (node, port_index)
        self.zoom = 1
        
    @property
    def active_list(self):
        return self.current_parent.children if self.current_parent else self.root_nodes

    def get_port_at_pos(self, pos):
        """Checks if the mouse is over any port in the current view."""
        for node in self.active_list:
            # check input ports first
            count = len(node.input_ports)
            step = node.rect.height() / (count + 1)
            for i in range(count):
                y = node.rect.top() + (step * (i + 1))
                # Check right-side port area
                #to-do: revisar que el rect estigui realment on toca, perque no s'entera quan fas click
                port_rect = QRectF(node.rect.left() - PORT_SIZE, y - PORT_SIZE, PORT_SIZE, PORT_SIZE)
                if port_rect.contains(pos):
                    return (node, i)
            # check output ports second
            count = len(node.output_ports)
            step = node.rect.height() / (count + 1)
            for i in range(count):
                y = node.rect.top() + (step * (i + 1))
                # Check right-side port area
                port_rect = QRectF(node.rect.left() - PORT_SIZE, y - PORT_SIZE, PORT_SIZE, PORT_SIZE)
                if port_rect.contains(pos):
                    return (node, i)
        return None
    
    def draw_diagram(self, painter, parent, is_mini):

        for i, node in enumerate(self.active_list):
        #for i, node in enumerate(parent.children):
            is_selected = (i == self.selected_node_index)
            
            node.draw(painter, is_selected)
            
            # 2. Draw Miniature Representation
            if node.children and not is_mini:
                self.draw_miniature(painter, node)

            
            # 5. Draw Resizing Handles
            if is_selected:
                painter.setBrush(Qt.GlobalColor.black)
                painter.setPen(QPen(Qt.GlobalColor.transparent,1))
                for handle_rect in node.get_handles(HANDLE_SIZE).values():
                    painter.drawEllipse(handle_rect.center(), HANDLE_SIZE, HANDLE_SIZE)
            
    def draw_miniature(self, painter, parent_node):
        """Renders a scaled version of child nodes and their names inside the parent."""
        painter.save()
        
        # 1. Define the available inner area (with margins)
        margin = 25
        inner_rect = parent_node.rect.adjusted(margin, margin, -margin, -margin)
        painter.setClipRect(inner_rect)

        min_x = min_y = 100000000
        max_x = max_y = 0

        # 2. Calculate the bounding box of all children to determine the map
        min_x = min(child.rect.left() for child in parent_node.children)
        min_y = min(child.rect.top() for child in parent_node.children)
        max_x = max(child.rect.right() for child in parent_node.children)
        max_y = max(child.rect.bottom() + 25 for child in parent_node.children)

        children_width = max_x - min_x
        children_height = max_y - min_y

        if children_width > 0 and children_height > 0:
            # 3. Calculate the best scale factor
            scale_x = inner_rect.width() / children_width
            scale_y = inner_rect.height() / children_height
            scale = min(scale_x, scale_y) * 0.9  # Buffer to prevent touching edges

            # 4. Center the content
            offset_x = (inner_rect.width() - (children_width * scale)) / 2
            offset_y = (inner_rect.height() - (children_height * scale)) / 2
            
            painter.translate(inner_rect.left() + offset_x, inner_rect.top() + offset_y)
            painter.scale(scale, scale)
            painter.translate(-min_x, -min_y) 

            # 5. Draw Miniature Nodes
            for i, child in enumerate(parent_node.children):
                is_selected = (i == self.selected_node_index)
                # Draw children nodes in miniature, always unselected
                child.draw(painter, False)
    
        painter.restore()
        
    def draw_arrow(self, painter, p1, p2):
        painter.drawLine(p1, p2)
        # Arrowhead math
        angle = math.atan2(p1.y() - p2.y(), p1.x() - p2.x())
        arrow_size = 10
        arrow_p1 = p2 + QPointF(arrow_size * math.cos(angle + math.pi/6), arrow_size * math.sin(angle + math.pi/6))
        arrow_p2 = p2 + QPointF(arrow_size * math.cos(angle - math.pi/6), arrow_size * math.sin(angle - math.pi/6))
        painter.setBrush(Qt.GlobalColor.black)
        painter.drawPolygon(QPolygonF([p2, arrow_p1, arrow_p2]))
        
    def mousePressEvent(self, event):
        pos = event.position() / self.zoom
        
        # --- Handle Resizing (Check handles of the currently selected state/node) ---
        if self.selected_node_index is not None:
            node = self.active_list[self.selected_node_index]
            for name, handle_rect in node.get_handles(HANDLE_SIZE).items():
                if handle_rect.contains(pos):
                    self.is_resizing = True
                    self.active_handle = name
                    return

        # --- Handle Selection ---
        self.selected_state_index = None
        self.selected_node_index = None

        # 2. Check for Nodes
        for i in reversed(range(len(self.active_list))):
            if self.active_list[i].rect.contains(pos):
                self.selected_node_index = i
                if event.button() == Qt.MouseButton.RightButton:
                    self.open_properties_dialog(self.active_list[i])
                elif event.button() == Qt.MouseButton.LeftButton:
                    self.is_dragging = True
                    self.drag_offset = pos - self.active_list[i].rect.topLeft()
                self.update()
                return
        
        self.update()

    def open_properties_dialog(self, process):
        dialog = PropertiesDialog(process)
        if dialog.exec():
            data = dialog.get_data()
            process.label = data["label"]
            process.description = data["description"]
            if type(process)=="Process":
                process.input_ports = data["input_ports"]
                process.output_ports = data["output_ports"]
            self.status_callback(f"Updated properties for {process.label}")
            self.update()
                
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(255, 255, 255)) # Clean white canvas

        # Path/Breadcrumb helper
        curr = self.current_parent
        path=""
        while curr:
            path = curr.label + ">>" + path
            curr = curr.parent
        painter.setPen(Qt.GlobalColor.lightGray)
        painter.drawText(15, 25, f">> {path}")

        # --- APPLY ZOOM ---
        painter.save() # Save the state to restore it later if needed
        painter.scale(self.zoom, self.zoom)
        
        # NOW actually paint elements in current selected level
        self.draw_diagram(painter, self.current_parent, False)
        
        painter.restore()

    def mouseMoveEvent(self, event):
        pos = event.position() / self.zoom
        
        # Determine target rectangle
        target_rect = None
        if self.selected_state_index is not None:
            target_rect = self.current_parent.states[self.selected_state_index].rect
        elif self.selected_node_index is not None:
            target_rect = self.active_list[self.selected_node_index].rect

        if not target_rect:
            return

        # Handle Resizing
        if self.is_resizing:
            if "right" in self.active_handle: target_rect.setRight(pos.x())
            if "left" in self.active_handle: target_rect.setLeft(pos.x())
            if "bottom" in self.active_handle: target_rect.setBottom(pos.y())
            if "top" in self.active_handle: target_rect.setTop(pos.y())
            self.update()

        # Handle Dragging
        elif self.is_dragging:
            target_rect.moveTopLeft(pos - self.drag_offset)
            self.update()
            
    def mouseReleaseEvent(self, event):
        self.is_dragging = self.is_resizing = False

    def mouseDoubleClickEvent(self, event):
        for i in reversed(range(len(self.active_list))):
            if self.active_list[i].rect.contains(event.position()):
                self.current_parent = self.active_list[i]
                self.selected_node_index = None
                self.status_callback(f"Entered: {self.current_parent.label}")
                self.update()
                break

    def wheelEvent(self, event):
        angle = event.angleDelta().y()
        if angle > 0:
            self.zoom *= 1.1
        else:
            self.zoom /= 1.1
        self.status_callback(f"Zoom{self.zoom}")
        self.update()

    def add_process(self):
        rect = QRectF(100, 100, 120, 80)
        new_node = Process(rect, f"Proc_{len(self.active_list)}", self.current_parent)
        self.active_list.append(new_node)
        self.status_callback(f"Created {new_node.label}")
        self.update()

    def add_textnote(self):
        rect = QRectF(100, 100, 120, 80)
        new_node = Text(rect, f"Proc_{len(self.active_list)}", self.current_parent)
        self.active_list.append(new_node)
        self.status_callback(f"Created {new_node.label}")
        self.update()

    def add_state(self):
        # Check if we are actually inside a node (the "opened" node)
        if self.current_parent is None:
            self.status_callback("Cannot add a state to the Home level. Enter a node first.")
            return
        
        # Create the state at a default position within the local coordinates
        rect = QRectF(50, 50, 180, 100)
        
        # Pass self.current_parent as the parent of this new state
        new_state = State(rect, f"State_{len(self.active_list)}", self.current_parent)
        
        # Add to the list and update the UI
        self.current_parent.children.append(new_state)
        self.status_callback(f"Created {new_state.label} inside {self.current_parent.label}")
        self.update()
    
    def add_transition(self):
        #TODO create transition
        self.update()

    def copy(self):
        self.clipboard = copy.deepcopy(self.active_list[self.selected_node_index])
        print(f"copied: {self.active_list[self.selected_node_index].label}")
        self.update()

    def paste(self):
        new_node = copy.deepcopy(self.clipboard)
        #TODO paste to a different location
#         new_node.rect.left = new_node.rect.left + 25 / self.zoom
#         new_node.rect.top = new_node.rect.top + 25 / self.zoom
        new_node.selected = False
        new_node.label = new_node.label + " (copy)"
        self.active_list.append(new_node)
        self.update()

    def cut(self):
        self.copy()
        self.delete_node()
        self.update()

    def undo(self):
        #TODO Undo
        self.update()

    def redo(self):
        #TODO Redo
        self.update()

    def delete_node(self):
        if self.selected_node_index is not None:
            removed = self.active_list.pop(self.selected_node_index)
            self.selected_node_index = None
            self.status_callback(f"Deleted {removed.label} Node")
            self.update()
        elif self.selected_state_index is not None:
            removed = self.active_state_list.pop(self.selected_state_index)
            self.selected_state_index = None
            self.status_callback(f"Deleted {removed.label} State")
            self.update()

    def connection_node(self):
        if self.selected_node_index is not None:
            self.update()
            #to-do: add a new connection

    def go_back(self):
        if self.current_parent:
            old_name = self.current_parent.label
            self.current_parent = self.current_parent.parent
            self.selected_node_index = None
            self.selected_state_index = None
            self.status_callback(f"Left {old_name}")
            self.update()

class MainWindow(QMainWindow):
        
    def __init__(self):
        super().__init__()
        self.setWindowTitle("EdiPro Diagram Editor")
        self.resize(1100, 800)
        
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        
        self.canvas = DrawingCanvas(self.status_bar.showMessage)
        
        layout = QVBoxLayout()
        #self.btn_up = QPushButton("↑ Parent Layer")
        #self.btn_up.setFixedHeight(30)
        #self.btn_up.clicked.connect(self.canvas.go_back)
        #layout.addWidget(self.btn_up)
        
        layout.addWidget(self.canvas)

        cw = QWidget()
        cw.setLayout(layout)
        self.setCentralWidget(cw)
        self.create_menus()

    def zoom_in(self):
        self.canvas.zoom *= 1.2
        self.canvas.status_callback(f"Zoom{self.canvas.zoom}")
        self.canvas.update()

    def zoom_out(self):
        self.canvas.zoom /= 1.2
        self.canvas.status_callback(f"Zoom{self.canvas.zoom}")
        self.canvas.update()

    def zoom_normal(self):
        self.canvas.zoom = 1.0
        self.canvas.status_callback(f"Zoom{self.canvas.zoom}")
        self.canvas.update()
    
    def create_menus(self):
        menu_bar = self.menuBar()

        # --- FILE MENU ---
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
        
        new_node_act = QAction("New &Process", self)
        new_node_act.setShortcut("P")
        new_node_act.triggered.connect(self.canvas.add_process)
        
        delete_act = QAction("&Delete Selected", self)
        delete_act.setShortcut("Delete")
        delete_act.triggered.connect(self.canvas.delete_node)
        
        connect_act = QAction("&Add Connection", self)
        connect_act.setShortcut("C")
        connect_act.triggered.connect(self.start_connection)
        
        back_act = QAction("&Go Back (Parent)", self)
        back_act.setShortcut("Backspace")
        back_act.triggered.connect(self.canvas.go_back)
    
        new_fsm_act = QAction("New &State", self)
        new_fsm_act.setShortcut("S")
        new_fsm_act.triggered.connect(self.canvas.add_state)

        new_transition_act = QAction("New &Transition", self)
        new_transition_act.setShortcut("T")
        new_transition_act.triggered.connect(self.canvas.add_transition)

        new_text_act = QAction("New Text &Note", self)
        new_text_act.setShortcut("N")
        new_text_act.triggered.connect(self.canvas.add_textnote)

        copy_act = QAction("Copy", self)
        copy_act.setShortcut("Ctrl+C")
        copy_act.triggered.connect(self.canvas.copy)

        paste_act = QAction("Paste", self)
        paste_act.setShortcut("Ctrl+V")
        paste_act.triggered.connect(self.canvas.paste)

        cut_act = QAction("Cut", self)
        cut_act.setShortcut("Ctrl+X")
        cut_act.triggered.connect(self.canvas.cut)

        undo_act = QAction("Undo", self)
        undo_act.setShortcut("Ctrl+Z")
        undo_act.triggered.connect(self.canvas.undo)

        redo_act = QAction("Redo", self)
        redo_act.setShortcut("Ctrl+Y")
        redo_act.triggered.connect(self.canvas.redo)

        edit_menu.addAction(undo_act)
        edit_menu.addAction(redo_act)
        edit_menu.addSeparator()
        edit_menu.addAction(cut_act)
        edit_menu.addAction(copy_act)
        edit_menu.addAction(paste_act)
        edit_menu.addSeparator()
        edit_menu.addAction(new_node_act)
        edit_menu.addAction(connect_act)
        edit_menu.addSeparator()
        edit_menu.addAction(new_fsm_act)
        edit_menu.addAction(new_transition_act)
        edit_menu.addSeparator()
        edit_menu.addAction(new_text_act)
        edit_menu.addSeparator()
        edit_menu.addAction(delete_act)
        edit_menu.addAction(back_act)

        # --- VIEW MENU ---
        edit_menu = menu_bar.addMenu("&View")
        zoom_100 = QAction("&Normal Size", self)
        zoom_100.setShortcut("Ctrl+0")
        zoom_100.triggered.connect(self.zoom_normal)
        zoom_up = QAction("&Zoom +", self)
        zoom_up.setShortcut("Ctrl++")
        zoom_up.triggered.connect(self.zoom_in)
        zoom_down = QAction("&Zoom -", self)
        zoom_down.setShortcut("Ctrl+-")
        zoom_down.triggered.connect(self.zoom_out)
        edit_menu.addAction(zoom_100)
        edit_menu.addAction(zoom_up)
        edit_menu.addAction(zoom_down)

        # --- HELP MENU ---
        help_menu = menu_bar.addMenu("&Help")
        about_act = QAction("&About", self)
        about_act.triggered.connect(lambda: QMessageBox.about(self, f"Edi Pro {VERSION}", 
            "Edi Pro diagram editor. \nEdit diagrams of embedded systems with flow-charts and \nState machines."))
        help_menu.addAction(about_act)
        
    def start_connection(self):
        self.canvas.connection_mode = True
        self.canvas.first_port_data = None
        self.status_bar.showMessage("Connection Mode: Click the start port of a node.")
            
            
    def file_save(self):
        #path, _ = QFileDialog.getSaveFileName(self, "Save Diagram", "", "XML (*.xml)")
        path = "diagram.xml"
        
        if not path: return
        
        def build(el, nodes):
            for n in nodes:
                if n.type=="Process":
                    in_port_data = ",".join(n.input_ports)
                    out_port_data  = ",".join(n.output_ports)
                    n_el = ET.SubElement(el, "Process", {
                                         "label": n.label,
                                         "x": str(n.rect.x()), 
                                         "y": str(n.rect.y()),
                                         "w": str(n.rect.width()),
                                         "h": str(n.rect.height()),
                                         "inputs" : in_port_data,
                                         "outputs" : out_port_data
                                         })
                elif n.type=="State":
                    n_el = ET.SubElement(el, "State", {
                                         "label": n.label,
                                         "x": str(n.rect.x()), 
                                         "y": str(n.rect.y()),
                                         "w": str(n.rect.width()),
                                         "h": str(n.rect.height()),
                                         "action" : n.action,
                                         })
                elif n.type=="Text":
                    n_el = ET.SubElement(el, "Text", {
                                         "label": n.label,
                                         "x": str(n.rect.x()), 
                                         "y": str(n.rect.y()),
                                         "w": str(n.rect.width()),
                                         "h": str(n.rect.height())
                                         })
                else:
                    n_el = ET.SubElement(el, "Node", {
                                         "label": n.label,
                                         "x": str(n.rect.x()), 
                                         "y": str(n.rect.y()),
                                         "w": str(n.rect.width()),
                                         "h": str(n.rect.height())
                                         })

                # Recursively build children sub-diagrams
                if n.children:
                    build(n_el, n.children)

        #start building from root nodes
        root = ET.Element("Diagram")
        build(root, self.canvas.root_nodes)
        with open(path, "w") as f:
            f.write(minidom.parseString(ET.tostring(root)).toprettyxml(indent="  "))
        self.status_bar.showMessage(f"Diagram saved to {path}", 3000)
        
    def file_open(self):
        # path, _ = QFileDialog.getOpenFileName(self, "Open Diagram", "", "XML (*.xml)")
        path = "diagram.xml"
        
        if not path: return
        try:
            tree = ET.parse(path)
            
            def parse(el, p=None):
                nodes = []
                # 1. Process all Process elements in the current XML level
                for n_el in el.findall("Process"):
                    r = QRectF(float(n_el.get("x")), float(n_el.get("y")), 
                               float(n_el.get("w")), float(n_el.get("h")))
                    node = Process(r, n_el.get("label"), p)
                    node.description = n_el.get("desc", "")
                    
                    # 2. Restore input/output ports
                    in_port_str = n_el.get("inputs", "")
                    node.input_ports = in_port_str.split(",") if in_port_str else []

                    out_port_str = n_el.get("outputs", "")
                    node.output_ports = out_port_str.split(",") if out_port_str else []
                        
                    # 4. Recurse to find children (sub-diagrams)
                    node.children = parse(n_el, node)
                    nodes.append(node)
                    
                # 1. Process all State elements in the current XML level
                for n_el in el.findall("State"):
                    r = QRectF(float(n_el.get("x")), float(n_el.get("y")), 
                               float(n_el.get("w")), float(n_el.get("h")))
                    node = State(r, n_el.get("label"), p)
                    node.description = n_el.get("desc", "")
                    node.action = n_el.get("action", "")
                                            
                    # 4. Recurse to find children (sub-diagrams)
                    node.children = parse(n_el, node)
                    nodes.append(node)

                return nodes

            # Reset the canvas with the newly parsed root nodes
            self.canvas.root_nodes = parse(tree.getroot())
            self.canvas.current_parent = None
            self.status_bar.showMessage("Diagram and States loaded successfully", 3000)
            self.canvas.update()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not load XML: {e}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
    