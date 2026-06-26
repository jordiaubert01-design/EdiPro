import sys
import math
import xml.etree.ElementTree as ET
from xml.dom import minidom
import copy
import uuid
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QPushButton, QMessageBox, QInputDialog, QHBoxLayout, QGridLayout,
                             QFileDialog, QStatusBar, QDialog, QTabWidget, QLineEdit, QTextEdit,
                             QListWidget, QFormLayout, QDialogButtonBox, QLabel)
from PyQt6.QtGui import QPainter, QColor, QPen, QAction, QPainterPath, QPolygonF, QPixmap
from PyQt6.QtCore import Qt, QRectF, QPointF, QLine
from PyQt6.QtSvg import QSvgRenderer

#------ NEW FEATURES
#TODO: Transitions as bezier curves, not lines
#TODO: Transitions pivot point can be moved
#TODO: Undo/Redo functionality
#TODO: Library as side
#TODO: With mouse drag on canvas, it shall move the window

#----- ISSUES
#TODO When copy+paste, the IDs remain the same, and therefore the new transitions/connections are confused between old and new instance
#TODO Copy as image shall calculate first the used area, not whole canvas area
#TODO Connection is created in a wrong port Y position
#TODO Ports are not updated correctly in the dialog


VERSION = 0.1
HANDLE_SIZE = 6.0
PORT_SIZE = 12.0
ROUNDED_STATE_SIZE = 10
ROUNDED_PROC_SIZE = 3

class Node:
    """Base class for all diagram components (Nodes and States)."""
    def __init__(self, rect, label="New Element", parent=None):
        self.id = str(uuid.uuid4())
        self.rect = rect
        self.label = label
        self.parent = parent
        self.description = "Default description"
        self.children = []
        self.n_type="Node"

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
        # Draw Resizing Handles if selected
        if is_selected:
            painter.save()
            painter.setBrush(Qt.GlobalColor.black)
            for handle_rect in self.get_handles(HANDLE_SIZE).values():
                painter.drawEllipse(handle_rect.center(), HANDLE_SIZE, HANDLE_SIZE)
            painter.restore()
            
    def get_children_bounding_box(self):
        #TODO Calculate bounding box of all children elements
        return QRectF(0,0,0,0)

class SvgNode(Node):
    """A node that renders an SVG file within its bounding box."""
    def __init__(self, rect, filename, label="SVG Node", parent=None):
        super().__init__(rect, label, parent)
        self.n_type = "SvgNode"
        self.filename = filename
        renderer = QSvgRenderer(self.filename)
#         self.rect.setWidth(renderer.defaultSize().width())
#         self.rect.setHeight(renderer.defaultSize().height())
        self.description = f"SVG: {filename}"

    def draw(self, painter, is_selected=False):
        painter.save()
        renderer = QSvgRenderer(self.filename)
        # 1. Render the SVG into the node's rectangle
        if renderer.isValid():
            # This automatically scales the SVG to fit the rect
            renderer.render(painter, self.rect)
        else:
            # Fallback if file is missing or invalid
            painter.setBrush(QColor(200, 200, 200))
            painter.drawRect(self.rect)
            painter.drawText(self.rect, Qt.AlignmentFlag.AlignCenter, "Invalid SVG")

        # 2. Draw Label below (consistent with Process style)
        painter.setPen(Qt.GlobalColor.black)
        label_rect = QRectF(self.rect.left(), self.rect.bottom() + 5, self.rect.width(), 20)
#         painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, self.label)

        # 3. Draw selection handles from parent class
        super().draw(painter, is_selected)
        painter.restore()
        
class Process(Node):
    """A hierarchical node representing a subsystem."""
    def __init__(self, rect, label="New Node", parent=None):
        super().__init__(rect, label, parent)  # Initialize base Element attributes
        self.children.append(Port(QRectF(100,100,10,10),"Input1","IN",parent))
        self.children.append(Port(QRectF(500,100,10,10),"Output1","OUT",parent))
        self.n_type="Process"
    
    def draw(self, painter, is_selected=False):
        painter.save()
        # 1. Draw Node Body
        painter.setBrush(QColor(245, 245, 245))
        painter.setPen(QPen(Qt.GlobalColor.black, 2.0 if is_selected else 1.0))
        painter.drawRoundedRect(self.rect, ROUNDED_PROC_SIZE, ROUNDED_PROC_SIZE)
        
        # 3. Draw Label BELOW (Simulink Style)
        painter.setPen(Qt.GlobalColor.black)
        label_rect = QRectF(self.rect.left(), self.rect.bottom() + 5, self.rect.width(), 20)
        painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, self.label)

        # 2. Ports (Drawn on edges)
        self.draw_ports(painter)
        
        # Finally Draw standard Node superclass things (i.e. resizing handles)
        super().draw(painter, is_selected)
        painter.restore()

    def draw_ports(self, painter):
        
        """Draws small port markers on the left/right sides."""
        painter.save()
        painter.setBrush(Qt.GlobalColor.white)
        painter.setPen(QPen(Qt.GlobalColor.black, 1))
        
        # Input Ports: divide height by port count for spacing
        count_in = len([n for n in self.children if n.n_type == "Port" and n.direction=="IN"])
        count_out = len([n for n in self.children if n.n_type == "Port" and n.direction=="OUT"])
        if count_in > 0:
            step_in = self.rect.height() / (count_in + 1)
        if count_out > 0:
            step_out = self.rect.height() / (count_out + 1)
        i = 0
        o = 0
        for n in self.children:
            if n.n_type == "Port" and n.direction == "IN":
                y = self.rect.top() + (step_in * (i + 1)) - (PORT_SIZE / 2)
                # Drawing on left edge
                r=QRectF(self.rect.left() - (PORT_SIZE/2), y, PORT_SIZE, PORT_SIZE)
                painter.drawRect(r)
                painter.drawText(r,Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter, ">")

                # drawing port name
                x = self.rect.left()+PORT_SIZE
#                 s = self.input_ports[j].label
                s = n.label
                painter.drawText(int(x),int(y+PORT_SIZE),s)
                i += 1
                
            if n.n_type == "Port" and n.direction == "OUT":
                y = self.rect.top() + (step_out * (o + 1)) - (PORT_SIZE / 2)
                # Drawing on left edge
                r=QRectF(self.rect.right() - (PORT_SIZE/2), y, PORT_SIZE, PORT_SIZE)
                painter.drawRect(r)
                painter.drawText(r,Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter, ">")

                # drawing port name
                font_metrics = painter.fontMetrics()
                text_width = font_metrics.horizontalAdvance(s)
                x = self.rect.right() - PORT_SIZE - text_width
                s = n.label
                painter.drawText(int(x),int(y+PORT_SIZE),s)
                o += 1
                
        painter.restore()

class Port(Node):
    """A specialized Node that acts as a signal port."""
    def __init__(self, rect, label="Port", direction="IN", parent=None):
        super().__init__(rect, label, parent)
        self.n_type = "Port"
        self.direction = direction  # "IN" or "OUT"
        self.rect.setWidth(30)
        self.rect.setHeight(15)

    def draw(self, painter, is_selected=False):
        painter.save()
        # Custom pentagon shape for the port
        x, y, w, h = self.rect.x(), self.rect.y(), self.rect.width(), self.rect.height()
#         painter.setBrush(QColor("#1a5a7a"))
#         painter.setPen(QPen(Qt.GlobalColor.black, 1.5))
        
        if self.direction == "IN":
            points = [
                QPointF(x, y), QPointF(x + w * 0.8, y),
                QPointF(x + w, y + h / 2),
                QPointF(x + w * 0.8, y + h), QPointF(x, y + h)
            ]
        else: # OUT
            points = [
                QPointF(x + w * 0.2, y), QPointF(x + w, y),
                QPointF(x + w, y + h), QPointF(x + w * 0.2, y + h),
                QPointF(x, y + h / 2)
            ]
            
        painter.drawPolygon(QPolygonF(points))
        
        # Draw text below
        painter.setPen(Qt.GlobalColor.black)
        text_pos = QRectF(x+w/2-100, y+10, 200, 20)
        painter.drawText(text_pos, Qt.AlignmentFlag.AlignCenter, self.label)
        
        # Override Node's handle drawing: ports cannot be resized, so we draw no handles
        if is_selected:
            painter.setPen(QPen(Qt.GlobalColor.blue, 1, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(self.rect)
            
        painter.restore()
        
class State(Node):
    """A component of a state machine."""
    def __init__(self, rect, label="New State", parent=None):
        super().__init__(rect, label, parent)
        self.action = "do_action()\nMultiline()"
        self.n_type = "State"

    def draw(self, painter, is_selected=False):
        painter.save()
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
        painter.restore()

class Port_not_used(Node):
    """A component of a state machine."""
    def __init__(self, rect, label="New State", parent=None):
        super().__init__(rect, label, parent)
        self.action = "do_action()\nMultiline()"
        self.n_type = "Port"
        self.subtype = ""

    def draw(self, painter, is_selected=False):
        painter.save()
        painter.setBrush(Qt.GlobalColor.yellow)
        painter.drawRect(self.rect)
        #TODO: draw port as an arrow left/right depending on subtype "INPUT" or "OUTPUT"
        painter.restore()

class Transition:
    def __init__(self, start_id, end_id, label="New transition", condition="[cond]", action="/action()"):
        self.start_id = start_id
        self.end_id = end_id
        self.pivot_point = QPointF(100,100)
        self.label = "tr1"
        self.condition = "[cond]"
        self.action = "/action()"

class Connection:
    def __init__(self, start_node_id, start_port_idx, end_node_id, end_port_idx):
        self.start_node_id = start_node_id
        self.start_port_idx = start_port_idx
        self.end_node_id = end_node_id
        self.end_port_idx = end_port_idx
        
class Text(Node):
    """A component of a state machine."""
    def __init__(self, rect, label="New Note", parent=None):
        super().__init__(rect, label, parent)
        #TODO adjust rect dimensions to text dimensions
        self.n_type = "Text"

    def draw(self, painter, is_selected=False):
        painter.drawText(self.rect, Qt.AlignmentFlag.AlignCenter, self.description)
        super().draw(painter, is_selected)



class TransitionPropertiesDialog(QDialog):
    def __init__(self, transition, parent=None):
        super().__init__(parent)
        self.transition = transition
        self.setWindowTitle(f"Transition Properties: {transition.label}")
        self.setMinimumWidth(300)

        layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        # Input fields
        self.label_edit = QLineEdit(transition.label)
        self.cond_edit = QLineEdit(transition.condition)
        self.action_edit = QTextEdit(transition.action)
        self.action_edit.setFixedHeight(60)

        form_layout.addRow("Label:", self.label_edit)
        form_layout.addRow("Condition:", self.cond_edit)
        form_layout.addRow("Action:", self.action_edit)

        layout.addLayout(form_layout)

        # Standard Buttons
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | 
                                         QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

    def get_data(self):
        """Returns the updated strings for the transition."""
        return {
            "label": self.label_edit.text(),
            "condition": self.cond_edit.text(),
            "action": self.action_edit.toPlainText()
        }

class NodePropertiesDialog(QDialog):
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
        if node.n_type == "State":
                self.action_edit = QTextEdit(node.action)
                gen_layout.addRow("Action:", self.action_edit)

        gen_layout.addRow("Description:", self.desc_edit)

        self.tabs.addTab(self.tab_general, "General")
        
        if node.n_type == "Process":
            # --- Tab 2: Ports ---
            #TODO Separate Remove Input Port / Output Port
            self.tab_ports = QWidget()
            port_layout = QVBoxLayout(self.tab_ports)
            self.in_port_list = QListWidget()
            self.out_port_list = QListWidget()
            self.in_port_list.addItems(node.input_ports)
#             self.out_port_list.addItems(node.output_ports)
            
            # Port controls
            port_controls = QHBoxLayout()
            in_controls = QGridLayout()
            out_controls = QGridLayout()
            self.btn_add_input_port = QPushButton("+ Add Input Port")
            self.btn_add_output_port = QPushButton("+ Add Output Port")
            self.btn_del_in_port = QPushButton("- Remove Selected")
            self.btn_del_out_port = QPushButton("- Remove Selected")
            self.btn_edit_in_port = QPushButton("Edit Selected")
            self.btn_edit_out_port = QPushButton("Edit Selected")
            self.btn_add_input_port.clicked.connect(self.add_input_port)
            self.btn_add_output_port.clicked.connect(self.add_output_port)
            self.btn_del_in_port.clicked.connect(self.remove_in_port)
            self.btn_del_out_port.clicked.connect(self.remove_out_port)
            self.btn_edit_in_port.clicked.connect(self.edit_input_port)
            self.btn_edit_out_port.clicked.connect(self.edit_output_port)

            in_controls.addWidget(QLabel("Input Ports"))
            in_controls.addWidget(self.in_port_list)
            in_controls.addWidget(self.btn_add_input_port)
            in_controls.addWidget(self.btn_edit_in_port)
            in_controls.addWidget(self.btn_del_in_port)
            
            out_controls.addWidget(QLabel("Output Ports"))
            out_controls.addWidget(self.out_port_list)
            out_controls.addWidget(self.btn_add_output_port)
            out_controls.addWidget(self.btn_edit_out_port)
            out_controls.addWidget(self.btn_del_out_port)

            port_controls.addLayout(in_controls)
            port_controls.addLayout(out_controls)
            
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

    def edit_input_port(self):
        txt = self.in_port_list.selectedItems()[0].text()
#         txt="xxx"
        txt, ok = QInputDialog.getText(self, "Edit Value", "Port Name:", text=txt, )
        if ok and txt:
            self.in_port_list.selectedItems()[0].setText(txt)
            
    def edit_output_port(self):
        text, ok = QInputDialog.getText(self, "New Port", "Port Name:")
        if ok and text:
            for item in self.out_port_list.selectedItems():
                self.out_port_list[i] = text
            
    def add_input_port(self):
        text, ok = QInputDialog.getText(self, "New Port", "Port Name:")
        if ok and text:
            self.in_port_list.addItem(text)

    def add_output_port(self):
        text, ok = QInputDialog.getText(self, "New Port", "Port Name:")
        if ok and text:
            self.out_port_list.addItem(text)

    def remove_in_port(self):
        for item in self.in_port_list.selectedItems():
            self.in_port_list.takeItem(self.in_port_list.row(item))

    def remove_out_port(self):
        for item in self.out_port_list.selectedItems():
            self.out_port_list.takeItem(self.out_port_list.row(item))

    def get_data(self):
        """Returns the updated data to be applied to the node."""
        if self.node.n_type=="Process":
            input_ports = [self.in_port_list.item(i).text() for i in range(self.in_port_list.count())]
            output_ports = [self.out_port_list.item(i).text() for i in range(self.out_port_list.count())]
            return {
                "label": self.label_edit.text(),
                "description": self.desc_edit.toPlainText(),
                "input_ports": input_ports,
                "output_ports": output_ports
            }
        elif self.node.n_type=="State":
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
        self.transitions = [] # Global or per-node list
        self.connections = [] # Global or per-node list
        self.first_state_data = None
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
        self.transition_mode = False
        self.first_port_data = None # (node, port_index)
        self.zoom = 1
        
    @property
    def active_list(self):
        return self.current_parent.children if self.current_parent else self.root_nodes

    def get_port_at_pos(self, pos):
        for node in self.active_list:
            count_in = len([n for n in node.children if n.n_type == "Port" and n.direction=="IN"])
            count_out = len([n for n in node.children if n.n_type == "Port" and n.direction=="OUT"])
            print(f"searching ports in node {node.label}: {count_in} + {count_out}")
            if count_in > 0:
                step_in = node.rect.height() / (count_in + 1)
            if count_out > 0:
                step_out = node.rect.height() / (count_out + 1)
            i = 0
            o = 0
            for n in node.children:
                if n.n_type == "Port" and n.direction == "IN":  # IN ports are in the right of the Process
                    y = node.rect.top() + (step_in * (i + 1)) - (PORT_SIZE / 2)
                    r=QRectF(node.rect.left() - (PORT_SIZE/2), y, PORT_SIZE, PORT_SIZE)
                    if r.contains(pos):
                        print(f"port {n.label} clicked")
                        return (node, i, "IN")
                    else:
                        print(f"port {n.label} NOT clicked")
                    i += 1
                    
                if n.n_type == "Port" and n.direction == "OUT":   # OUT ports are in the right of the Process
                    y = node.rect.top() + (step_out * (o + 1)) - (PORT_SIZE / 2)
                    r=QRectF(node.rect.right() - (PORT_SIZE/2), y, PORT_SIZE, PORT_SIZE)
                    if r.contains(pos):
                        print(f"port {n.label} clicked at r={r}, pos={pos}")
                        return (node, i, "OUT")
                    else:
                        print(f"port {n.label} NOT clicked at r={r}, pos={pos}")
                    o += 1

        return None

    def get_state_at_pos(self, pos):
        for node in self.active_list:
            if node.n_type == "State" and node.rect.contains(pos):
                return node
        return None
    
    def get_transition_at_pos(self, pos, id_map):
        """Checks if the mouse is clicking near a transition line."""
        from PyQt6.QtGui import QPainterPath, QPainterPathStroker
        
        for tr in self.transitions:
            start_node = id_map.get(tr.start_id)
            end_node = id_map.get(tr.end_id)
            if not (start_node and end_node): continue

            # Recreate the path used for drawing
            path = QPainterPath()
            p1, p2 = start_node.rect.center(), end_node.rect.center()
            mid = (p1 + p2) / 2
            dx, dy = p2.x() - p1.x(), p2.y() - p1.y()
            length = math.sqrt(dx**2 + dy**2)
            dist = 40
            cp = QPointF(mid.x() - dy/length * dist, mid.y() + dx/length * dist) if length > 0 else mid
            path.moveTo(p1)
            path.quadTo(cp, p2)

            # Create a 10-pixel wide 'hit area' around the path
            stroker = QPainterPathStroker()
            stroker.setWidth(10)
            hit_path = stroker.createStroke(path)
            
            if hit_path.contains(pos):
                return tr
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
                painter.save()
                painter.setBrush(Qt.GlobalColor.black)
                painter.setPen(QPen(Qt.GlobalColor.transparent,1))
                for handle_rect in node.get_handles(HANDLE_SIZE).values():
                    painter.drawEllipse(handle_rect.center(), HANDLE_SIZE, HANDLE_SIZE)
                painter.restore()
                
        # 3. Draw Ports In/Out
        painter.save()
        painter.setPen(QPen(Qt.GlobalColor.blue, 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        
        painter.restore()
        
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
                if child.n_type != "Port":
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

    def get_rect_intersection(self, rect, p_from):
        """Calculates the intersection point of a line from p_from to rect.center() and the rect border."""
        center = rect.center()
        dx = center.x() - p_from.x()
        dy = center.y() - p_from.y()

        if dx == 0 and dy == 0:
            return center

        # Calculate ratios for horizontal and vertical intersections
        # We use adjusted width/height to account for the exact border
        w = rect.width() / 2
        h = rect.height() / 2

        # Avoid division by zero
        scale_x = abs(w / dx) if dx != 0 else float('inf')
        scale_y = abs(h / dy) if dy != 0 else float('inf')

        # The smaller scale factor tells us which side it hits first
        scale = min(scale_x, scale_y)

        return QPointF(center.x() - dx * scale, center.y() - dy * scale)

    def draw_transitions(self, painter, id_map):
        painter.save()
        for tr in self.transitions:
            start_node = id_map.get(tr.start_id)
            end_node = id_map.get(tr.end_id)
            
            if start_node and end_node:
                # 1. Start from center of origin, but calculate a dynamic curve
                p1 = start_node.rect.center()
                target_center = end_node.rect.center()
                
                # 2. Calculate Control Point (cp)
                mid = (p1 + target_center) / 2
                dx, dy = target_center.x() - p1.x(), target_center.y() - p1.y()
                length = math.sqrt(dx**2 + dy**2)
                dist = 40 
                cp = QPointF(mid.x() - dy/length * dist, mid.y() + dx/length * dist) if length > 0 else mid
#                 cp = tr.pivot_point

                # 3. NEW: Find the intersection point on the border of the target state
                # We want the intersection of the line (cp -> target_center)
                p_edge = self.get_rect_intersection(end_node.rect, cp)

                # 4. Draw the Bezier Curve to the EDGE, not the center
                is_sel = (tr == getattr(self, 'selected_transition', None))
                color = Qt.GlobalColor.blue
                
                path = QPainterPath()
                path.moveTo(p1)
#                 path.quadTo(cp, p_edge) # End curve at the edge
                path.lineTo(cp)
                path.lineTo(p_edge)
                
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(color, 3.0 if is_sel else 1.5))
                painter.drawPath(path)
                
                # 5. Draw Arrowhead at the EDGE
                angle = math.atan2(p_edge.y() - cp.y(), p_edge.x() - cp.x())
                sz = 12
                ap1 = p_edge - QPointF(sz * math.cos(angle - math.pi/6), sz * math.sin(angle - math.pi/6))
                ap2 = p_edge - QPointF(sz * math.cos(angle + math.pi/6), sz * math.sin(angle + math.pi/6))
                
                painter.setBrush(color) 
                painter.drawPolygon(QPolygonF([p_edge, ap1, ap2]))
                
                if is_sel:
                    painter.drawEllipse(cp, 10,10)
                    
                # 6. Draw Labels
                painter.drawText(cp, f"{tr.label} : {tr.condition} \n {tr.action}")
        painter.restore()        

    def draw_connections(self, painter, id_map):
        painter.setPen(QPen(Qt.GlobalColor.darkGreen, 1.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)

        for conn in self.connections:
            start_node = id_map.get(conn.start_node_id)
            end_node = id_map.get(conn.end_node_id)
            
            if start_node and end_node:
                # Calculate coordinates for start port (assumed Output on right)
                # count_in = len([n for n in node.children if n.n_type == "Port" and n.direction=="IN"])
                # count_out = len([n for n in node.children if n.n_type == "Port" and n.direction=="OUT"])
                count_out = len([n for n in start_node.children if n.n_type == "Port" and n.direction=="OUT"])
                s_step = start_node.rect.height() / count_out
                p1 = QPointF(start_node.rect.right(), 
                             start_node.rect.top() + (s_step * (conn.start_port_idx + 1)))

                # Calculate coordinates for end port (assumed Input on left)
                count_in = len([n for n in start_node.children if n.n_type == "Port" and n.direction=="IN"])
                e_step = end_node.rect.height() / count_in
                p2 = QPointF(end_node.rect.left(), 
                             end_node.rect.top() + (e_step * (conn.end_port_idx + 1)))

                # Horizontal Tangent Logic:
                # Control points are shifted horizontally from the ports
                dist = abs(p2.x() - p1.x()) * 0.5
                cp1 = QPointF(p1.x() + dist, p1.y())
                cp2 = QPointF(p2.x() - dist, p2.y())

                path = QPainterPath()
                path.moveTo(p1)
                path.cubicTo(cp1, cp2, p2) # Cubic Bezier for S-curves
                painter.drawPath(path)
            
    def open_transition_dialog(self, transition):
            dialog = TransitionPropertiesDialog(transition, self)
            if dialog.exec():
                data = dialog.get_data()
                transition.label = data["label"]
                transition.condition = data["condition"]
                transition.action = data["action"]
                self.status_callback(f"Updated transition: {transition.label}")
                self.update()
            
    def open_properties_dialog(self, process):
        dialog = NodePropertiesDialog(process)
        if dialog.exec():
            data = dialog.get_data()
            process.label = data["label"]
            process.description = data["description"]
            if process.n_type=="Process":
                #TODO ISSUE: When executing properties dialog, does not recognize this is a Process
                process.input_ports = data["input_ports"]
                process.output_ports = data["output_ports"]
            self.status_callback(f"Updated properties for {process.label}")
            self.update()
                
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(255, 255, 255)) # Clean white canvas

        # 1. Build a local ID map of active elements for transition lookup
        id_map = {node.id: node for node in self.active_list}

        # --- APPLY ZOOM ---
        painter.save() # Save the state to restore it later if needed
        painter.scale(self.zoom, self.zoom)
        
        # 2. Draw Transitions BEFORE Nodes (so they appear behind them)
        self.draw_transitions(painter, id_map)
        
        # NOW actually paint elements in current selected level
        self.draw_diagram(painter, self.current_parent, False)

        self.draw_connections(painter, id_map)
        
        painter.restore()
        
        # Path/Breadcrumb helper
        curr = self.current_parent
        path=""
        while curr:
            path = curr.label + ">>" + path
            curr = curr.parent
        painter.setPen(Qt.GlobalColor.gray)
        painter.drawText(15, 25, f">> {path}")
        
    def mousePressEvent(self, event):
        pos = event.position() / self.zoom
        id_map = {node.id: node for node in self.active_list}
        
        # --- Transition Mode Logic ---
        if self.transition_mode: # Using your existing flag for simplicity
            for node in self.active_list:
                if node.n_type == "State" and node.rect.contains(pos):
                    if not self.first_port_data:
                        # First click: Store the start state ID
                        self.first_port_data = node.id
                        self.status_callback(f"Source: {node.label}. Click the target state.")
                    else:
                        # Second click: Create the Transition
                        if self.first_port_data != node.id:
                            new_tr = Transition(self.first_port_data, node.id)
                            self.transitions.append(new_tr)
                            self.status_callback(f"Transition created: {node.label}")
                        
                        # Reset mode
                        self.transition_mode = False
                        self.first_port_data = None
                    self.update()
                    return
        
        # --- Connection Mode Logic ---
        if self.connection_mode:
            port_data = self.get_port_at_pos(pos) 
            if port_data:
                # port_data is (node, index, type) from the revised get_port_at_pos
                node, idx, p_type = port_data
                
                if not self.first_port_data:
                    # First click: Store the start node ID and the specific port index
                    self.first_port_data = (node.id, idx)
                    self.status_callback(f"Source: {node.label} Port {idx} ({p_type}). Click target port.")
                else:
                    # Second click: Complete the connection
                    start_id, start_idx = self.first_port_data
                    
                    # Prevent connecting a port to itself
                    if start_id == node.id and start_idx == idx:
                        self.status_callback("Cannot connect a port to itself.")
                    else:
                        # Create the connection object
                        new_conn = Connection(start_id, start_idx, node.id, idx)
                                                    
                        self.connections.append(new_conn)
                        self.status_callback(f"Connected {node.label} Port {idx}")
                        
                        # Reset mode
                        self.connection_mode = False
                        self.first_port_data = None
                
                self.update()
                return # Important: exit so we don't trigger node selection logic

        # --- Handle Resizing (Check handles of the currently selected state/node) ---
        if self.selected_node_index is not None:
            node = self.active_list[self.selected_node_index]
            for name, handle_rect in node.get_handles(HANDLE_SIZE).items():
                if handle_rect.contains(pos):
                    self.is_resizing = True
                    self.active_handle = name
                    return

        # Check for Transition Selection
        self.selected_transition = self.get_transition_at_pos(pos, id_map)
        if self.selected_transition:
            self.selected_node_index = None # Deselect nodes
            self.status_callback(f"Selected Transition: {self.selected_transition.label}")
            self.update()
            if event.button() == Qt.MouseButton.RightButton:
                tr = self.get_transition_at_pos(pos, id_map)
                if tr:
                    self.open_transition_dialog(tr)
            return
        
        # --- Handle Selection ---
        self.selected_state_index = None
        self.selected_node_index = None

        # 2. Check for Nodes
        for i in reversed(range(len(self.active_list))):
            if self.active_list[i].rect.contains(pos):
                self.selected_node_index = i
                self.status_callback(f"selected item {self.active_list[i].label}")
                if event.button() == Qt.MouseButton.RightButton:
                    self.open_properties_dialog(self.active_list[i])
                elif event.button() == Qt.MouseButton.LeftButton:
                    self.is_dragging = True
                    self.drag_offset = pos - self.active_list[i].rect.topLeft()
                self.update()
                return
            
#         # 2. Check for Ports
#         for i in reversed(range(len(self.current_parent.input_ports))):
#             if self.current_parent.input_ports[i].rect.contains(pos):
#                 self.selected_node_index = i
#                 self.status_callback(f"selected item {self.current_parent.input_ports[i].label}")
#                 if event.button() == Qt.MouseButton.RightButton:
#                     #self.open_properties_dialog(self.active_list[i])
#                     break
#                 elif event.button() == Qt.MouseButton.LeftButton:
#                     self.is_dragging = True
#                     self.drag_offset = pos - self.current_parent.input_ports[i].rect.topLeft()
#                 self.update()
#                 return
        
        self.update()
        
    def mouseReleaseEvent(self, event):
        self.is_dragging = self.is_resizing = False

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
            target_node = self.active_list[self.selected_node_index]
            if target_node.n_type == "Port":
                return # Block resizing for ports
            else:
                if "right" in self.active_handle: target_rect.setRight(pos.x())
                if "left" in self.active_handle: target_rect.setLeft(pos.x())
                if "bottom" in self.active_handle: target_rect.setBottom(pos.y())
                if "top" in self.active_handle: target_rect.setTop(pos.y())
                self.update()

        # Handle Dragging
        elif self.is_dragging:
            target_rect.moveTopLeft(pos - self.drag_offset)
            self.update()
            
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
        new_node = Text(rect, f"TextNote_{len(self.active_list)}", self.current_parent)
        self.active_list.append(new_node)
        self.status_callback(f"Created {new_node.label}")
        self.update()

    def add_svg(self):
        rect = QRectF(100, 100, 120, 80)
        new_node = SvgNode(rect, "gear.svg")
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
        # Enters the mode to create a transition between two states
        # Ensure we are inside a node where states exist
        if self.current_parent is None:
            self.status_callback("Transitions can only be added inside a Node/Process.")
            return

        self.transition_mode = True
        self.connection_mode = False
        self.first_port_data = None # Reset partial selection
        self.status_callback("Transition Mode: Click the source state.")
        
    def start_connection(self):
        self.canvas.connection_mode = True
        self.canvas.transition_mode = False
        self.canvas.first_port_data = None # This will now store (node_id, port_idx)
        self.status_bar.showMessage("Connection Mode: Click the start port.")
    
    def copy(self):
        self.clipboard = copy.deepcopy(self.active_list[self.selected_node_index])
        self.status_callback(f"copied: {self.active_list[self.selected_node_index].label}")
        self.update()

    def copy_img(self):
        """Renders the current canvas view to a pixmap and copies it to the clipboard."""
        # 1. Create a QPixmap the size of the canvas
        pixmap = QPixmap(self.size())
        pixmap.fill(Qt.GlobalColor.white) # Ensure a clean background

        # 2. Use a QPainter to draw the current state into the pixmap
        painter = QPainter(pixmap)
        # Apply the same render hints used in paintEvent
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # 3. Manually call the drawing logic
        # We simulate a paint event by calling the same sub-functions
        id_map = {node.id: node for node in self.active_list}
        
        painter.save()
        painter.scale(self.zoom, self.zoom)
        self.draw_transitions(painter, id_map)
        self.draw_diagram(painter, self.current_parent, False)
        self.draw_connections(painter, id_map)
        painter.restore()
        
        painter.end()

        # 4. Push to Clipboard
        clipboard = QApplication.clipboard()
        clipboard.setPixmap(pixmap)
        
        self.status_callback("Canvas copied to clipboard as image.")
        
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
            removed = self.active_list[self.selected_node_index]
            if removed.n_type == "Port":
                self.status_callback("System Ports cannot be deleted.")
                return
            else:
                removed = self.active_list.pop(self.selected_node_index)
                self.selected_node_index = None
                self.status_callback(f"Deleted {removed.label} Node")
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

        # --- UI Layout with Sidebar ---
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        # Sidebar for Library
        self.sidebar = QWidget()
        self.sidebar.setFixedWidth(200)
        sidebar_layout = QVBoxLayout(self.sidebar)
        
        sidebar_layout.addWidget(QLabel("<b>Library</b>"))
        self.library_list = QListWidget()
        sidebar_layout.addWidget(self.library_list)
        
        self.btn_insert = QPushButton("Insert to Diagram")
        self.btn_insert.clicked.connect(self.insert_from_library)
        sidebar_layout.addWidget(self.btn_insert)
        
        # Canvas
        self.canvas = DrawingCanvas(self.status_bar.showMessage)
        
        main_layout.addWidget(self.canvas)
        main_layout.addWidget(self.sidebar)

        self.create_menus()
        self.load_library() # Load library.xml on startup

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
        connect_act.triggered.connect(self.add_connection)
        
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

        new_svg_act = QAction("New SVG drawing", self)
        new_svg_act.setShortcut("G")
        new_svg_act.triggered.connect(self.canvas.add_svg)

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

        copy_img_act = QAction("Copy as Image", self)
        copy_img_act.setShortcut("Ctrl+I")
        copy_img_act.triggered.connect(self.canvas.copy_img)

        edit_menu.addAction(undo_act)
        edit_menu.addAction(redo_act)
        edit_menu.addSeparator()
        edit_menu.addAction(cut_act)
        edit_menu.addAction(copy_act)
        edit_menu.addAction(paste_act)
        edit_menu.addAction(copy_img_act)
        edit_menu.addSeparator()
        edit_menu.addAction(new_node_act)
        edit_menu.addAction(connect_act)
        edit_menu.addSeparator()
        edit_menu.addAction(new_fsm_act)
        edit_menu.addAction(new_transition_act)
        edit_menu.addSeparator()
        edit_menu.addAction(new_text_act)
        edit_menu.addAction(new_svg_act)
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
        show_library = QAction("Show &Library", self)
        show_library.setShortcut("Ctrl+L")
#         show_library.triggered.connect(self.show_lib)
        
        edit_menu.addAction(zoom_100)
        edit_menu.addAction(zoom_up)
        edit_menu.addAction(zoom_down)
        edit_menu.addAction(show_library)

        # --- HELP MENU ---
        help_menu = menu_bar.addMenu("&Help")
        about_act = QAction("&About", self)
        about_act.triggered.connect(lambda: QMessageBox.about(self, f"Edi Pro {VERSION}", 
            "Edi Pro diagram editor. \nEdit diagrams of embedded systems with flow-charts and \nState machines."))
        help_menu.addAction(about_act)
        
    def add_connection(self):
        self.canvas.connection_mode = True
        self.canvas.first_port_data = None
        self.status_bar.showMessage("Connection Mode: Click the start port of a node.")
            
    def file_save(self):
        #path, _ = QFileDialog.getSaveFileName(self, "Save Diagram", "", "XML (*.xml)")
        path = "diagram.xml"
        
        if not path: return
        
        def build(el, nodes):
            for n in nodes:
                if n.n_type=="Process":
                    n_el = ET.SubElement(el, "Process", {
                                         "id": n.id,
                                         "label": n.label,
                                         "description": n.description,
                                         "x": str(int(n.rect.x())), 
                                         "y": str(int(n.rect.y())),
                                         "w": str(int(n.rect.width())),
                                         "h": str(int(n.rect.height())),
                                         })
                elif n.n_type=="State":
                    n_el = ET.SubElement(el, "State", {
                                         "id": n.id,
                                         "label": n.label,
                                         "description": n.description,
                                         "x": str(int(n.rect.x())), 
                                         "y": str(int(n.rect.y())),
                                         "w": str(int(n.rect.width())),
                                         "h": str(int(n.rect.height())),
                                         "action" : n.action,
                                         })
                elif n.n_type=="Port":
                    n_el = ET.SubElement(el, "Port", {
                                         "id": n.id,
                                         "label": n.label,
                                         "direction": n.direction,
                                         "description": n.description,
                                         "x": str(int(n.rect.x())), 
                                         "y": str(int(n.rect.y())),
                                         "w": str(int(n.rect.width())),
                                         "h": str(int(n.rect.height()))
                                         })
                elif n.n_type=="Text":
                    n_el = ET.SubElement(el, "Text", {
                                         "id": n.id,
                                         "label": n.label,
                                         "description": n.description,
                                         "x": str(int(n.rect.x())), 
                                         "y": str(int(n.rect.y())),
                                         "w": str(int(n.rect.width())),
                                         "h": str(int(n.rect.height()))
                                         })

                elif n.n_type=="SvgNode":
                    n_el = ET.SubElement(el, "SvgNode", {
                                         "id": n.id,
                                         "label": n.label,
                                         "filename": n.filename,
                                         "x": str(int(n.rect.x())), 
                                         "y": str(int(n.rect.y())),
                                         "w": str(int(n.rect.width())),
                                         "h": str(int(n.rect.height()))
                                         })

                # Recursively build children sub-diagrams
                if n.children:
                    build(n_el, n.children)

        #start building from root nodes
        root = ET.Element("EdiDiagram")
        build(root, self.canvas.root_nodes)

        # 2. Save Transitions
        transitions_el = ET.SubElement(root, "Transitions")
        for tr in self.canvas.transitions:
            ET.SubElement(transitions_el, "Transition", {
                "start_id": tr.start_id,
                "end_id": tr.end_id,
                "label": tr.label,
                "condition": tr.condition,
                "action": tr.action
            })

        # 2. Save Connections
        connections_el = ET.SubElement(root, "Connections")
        for con in self.canvas.connections:
            ET.SubElement(connections_el, "Connection", {
                "start_node_id": con.start_node_id,
                "start_port_idx": con.start_port_idx,
                "end_node_id": con.end_node_id,
                "end_port_idx": con.end_port_idx
            })

        with open(path, "w") as f:
            f.write(minidom.parseString(ET.tostring(root)).toprettyxml(indent="  "))
        self.status_bar.showMessage(f"Diagram saved to {path}", 3000)
        
    def file_open(self):
        # path, _ = QFileDialog.getOpenFileName(self, "Open Diagram", "", "XML (*.xml)")
        path = "diagram.xml"
        
        if not path: return
        
        try:
            tree = ET.parse(path)
            root_node = tree.getroot()
            id_map = {} # Dictionary to store node references
            
            def parse(el, p=None):
                nodes = []
                # 1. Process all Process elements in the current XML level
                for n_el in el.findall("Process"):
                    r = QRectF(float(n_el.get("x")), float(n_el.get("y")), 
                               float(n_el.get("w")), float(n_el.get("h")))
                    node = Process(r, n_el.get("label"), p)
                    node.description = n_el.get("description", "")
                    node.id = n_el.get("id", "")

                    # 4. Recurse to find children (sub-diagrams)
                    node.children = parse(n_el, node)
                    nodes.append(node)
                    
                # 1. Process all State elements in the current XML level
                for n_el in el.findall("State"):
                    r = QRectF(float(n_el.get("x")), float(n_el.get("y")), 
                               float(n_el.get("w")), float(n_el.get("h")))
                    node = State(r, n_el.get("label"), p)
                    node.id = n_el.get("id", "")
                    node.description = n_el.get("description", "")
                    node.action = n_el.get("action", "")
                                            
                    # 4. Recurse to find children (sub-diagrams)
                    node.children = parse(n_el, node)
                    nodes.append(node)

                # 1. Process all State elements in the current XML level
                for n_el in el.findall("Port"):
                    r = QRectF(float(n_el.get("x")), float(n_el.get("y")), 
                               float(n_el.get("w")), float(n_el.get("h")))
                    node = Port(r, n_el.get("label"), p)
                    node.id = n_el.get("id", "")
                    node.description = n_el.get("description", "")
                    node.direction = n_el.get("direction", "")
                    nodes.append(node)

                # 1. Process all State elements in the current XML level
                for n_el in el.findall("Text"):
                    r = QRectF(float(n_el.get("x")), float(n_el.get("y")), 
                               float(n_el.get("w")), float(n_el.get("h")))
                    node = Text(r, n_el.get("label"), p)
                    node.description = n_el.get("description", n_el.get("description"))
                                            
                    # 4. Recurse to find children (sub-diagrams)
                    node.children = parse(n_el, node)
                    nodes.append(node)
                    
                # 1. Process all State elements in the current XML level
                for n_el in el.findall("SvgNode"):
                    r = QRectF(float(n_el.get("x")), float(n_el.get("y")), 
                               float(n_el.get("w")), float(n_el.get("h")))
                    filename = n_el.get("filename", n_el.get("filename"))
                    node = SvgNode(r, filename, n_el.get("label"), p)
                                            
                    # 4. Recurse to find children (sub-diagrams)
                    node.children = parse(n_el, node)
                    nodes.append(node)

                return nodes

            # Reset the canvas with the newly parsed root nodes
            self.canvas.root_nodes = parse(root_node)
            self.canvas.current_parent = None

            # Restore Transitions
            self.canvas.transitions = []
            trans_el = root_node.find("Transitions")
            if trans_el is not None:
                for tr_el in trans_el.findall("Transition"):
                    new_tr = Transition(
                        tr_el.get("start_id"),
                        tr_el.get("end_id"),
                        tr_el.get("label"),
                        tr_el.get("condition"),
                        tr_el.get("action")
                    )

                    self.canvas.transitions.append(new_tr)
                    
            self.status_bar.showMessage(f"File {path} loaded successfully", 3000)
            self.canvas.update()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not load XML: {e}")

    # Add these methods to MainWindow
    def load_library(self):
        """Loads processes from library.xml into the sidebar."""
        path = "library.xml"
        try:
            tree = ET.parse(path)
            root_xml = tree.getroot()
            
            # We use a temporary parsing function similar to your file_open
            self.library_items = []

            def parse_lib(el):
                nodes = []
                for n_el in el.findall("Process"):
                    r = QRectF(0, 0, float(n_el.get("w")), float(n_el.get("h")))
                    node = Process(r, n_el.get("label"))
                    node.description = n_el.get("description", "")
                    # Recursively parse children to ensure sub-elements are included
                    node.children = parse_lib(n_el)
                    nodes.append(node)
                return nodes

            self.library_items = parse_lib(root_xml)
            
            # Populate the list widget
            self.library_list.clear()
            for item in self.library_items:
                self.library_list.addItem(item.label)
                
        except Exception as e:
            self.status_bar.showMessage(f"Library not found or error: {e}")

    def insert_from_library(self):
        """Copies the selected library process into the current diagram level."""
        selected_idx = self.library_list.currentRow()
        if selected_idx >= 0:
            # 1. Deep copy the template from the library
            new_process = copy.deepcopy(self.library_items[selected_idx])
            
            # 2. Assign a new unique ID to avoid conflicts with existing transitions
            new_process.id = str(uuid.uuid4())
            
            # 3. Position it at a default location in the current view
            new_process.rect.moveTopLeft(QPointF(50, 50))
            new_process.parent = self.canvas.current_parent

            # Safety: Regenerating IDs for Sub-elements
            def refresh_ids(node):
                node.id = str(uuid.uuid4())
                for child in node.children:
                    refresh_ids(child)

            refresh_ids(new_process)

            # 4. Add to active list
            self.canvas.active_list.append(new_process)
            self.canvas.update()
            self.status_bar.showMessage(f"Inserted {new_process.label} from library.")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.showMaximized()
#     window.show()
    sys.exit(app.exec())
    