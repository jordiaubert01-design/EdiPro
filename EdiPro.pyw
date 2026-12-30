# EdiPro - Dataflow & StateMachine Diagram Editor with code generation
# Author: Jordi Aubert, 2026
VERSION = 0.99

import sys, os, math, uuid, shutil, importlib.util, datetime, csv, html, re, time
import xml.etree.ElementTree as ET
from xml.dom import minidom
import copy
import json
from urllib.parse import urlparse
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem, QHeaderView,
                             QPushButton, QMessageBox, QInputDialog, QHBoxLayout, QGridLayout, QHeaderView,
                             QFileDialog, QStatusBar, QDialog, QTabWidget, QLineEdit, QTextEdit,
                             QListWidget, QListWidgetItem, QFormLayout, QDialogButtonBox, QLabel, QSplitter, QCheckBox, QTreeView, QToolButton,
                             QComboBox)
from PyQt6.QtGui import (QCursor, QPainter, QColor, QPen, QBrush, QAction, QPainterPath, QPolygonF, QPixmap,
                            QPainterPathStroker, QFont, QStandardItemModel, QStandardItem)
from PyQt6.QtCore import Qt, QRectF, QPointF, QLine, QBuffer, QIODevice, pyqtSignal, QByteArray
from PyQt6.QtCore import QThread, QTimer
from PyQt6.QtSvg import QSvgRenderer
import edi_license
import EdiClasses as ec
import EdiDocGen
from edipro_remote import (
    RemoteClientSession,
    RemoteConflictError,
    RemoteError,
    RemoteHTTPError,
    RemoteMaster,
)

#----- ISSUES

#------ NEW FEATURES

#-----DONE
#DONE When exported to HTML, export minatures as well
#DONE In HTML export: export details in main system level
#DONE Add treeview in left sidebar showing the structure of the diagram
#DONE Accents al camp description fa petar
#DONE Crash when cut a state with transitions, because the transition is not deleted, and then when you try to edit the transition properties it crashes because the state does not exist anymore. Possible solution: when deleting a node, also delete all transitions and connections related to that node (i.e. where start_id or end_id matches the node id)
#DONE Text note color is default Windows theme, not selected Theme
#DONE When zooming, focus on pointer, not on coordinate (0,0)
#DONE Diagram Tree is not updated when diagram is updated (e.g. adding new state)
#DONE Copy as image does not crop properly the image when zoom is not 1.0
#DONE Transition condition admit multiple lines
#DONE When exiting a subsystem, zoom sould be restored to 1.0
#DONE MIN and MAX zooming levels
#DONE Panning with Ctrl+Right button, instead of left button which is used for properties
#DONE When Undo, keep current parent, so that if you are inside a subsystem, you stay inside the same subsystem after undo
#DONE Change order of items in each level, at the treeview
#DONE Random crashes when copy/paste or undo/redo, because the copied object is not a deep copy, and when you delete the original, the copied object is also deleted. Solution: use copy.deepcopy() when copying objects
#DONE Insert SGV picturs instead of hyperlinking them, so the diagram is fully portable with its images
#DONE Implement Library list, taking all .edi files in lib subfolder, so user can select library on a drop-down list
#DONE Transition creation is created with pivot point in a fixed location. should be between the 2 states
#DONE Multiple selection
#DONE Add new objects in pointer position, not on (0,0) coordinate
#DONE Let choose in themes if connections are painted as cubic Bezier curves or straight lines
#DONE initial values of ports are lost after save/load file
#DONE The path shown in top-left corner should not be affected by pan/zoom
#DONE Requirement class, as child class of Nodes, and can be nested like other nodes.
#DONE With Control pressed and left button, pan the diagram, instead of selecting objects
#DONE When entering or leaving a node, it keeps some selected elements. It shall be reset the selected_items
#DONE Add description to Transitions and Connections
#DONE Improve Treeview: add icons for each element type,
#DONE When cut+paste a State Machine, transitions are lost??? Not reproduced anymore  (critical!)
#DONE Add link between objects, similar to connections, used to send events or similar between processes (not using ports, just direct)
#DONE Links must be selected when clicking on them, and then deleted with DEL key, like transitions and connections
#DONE Links should be selected with multiselect 
#DONE Links must be selected when clicking on them, and then deleted with DEL key, like transitions and connections
#DONE Warning in console: "QPainter::end: Painter not active, aborted" appears when when resizing requirements
#DONE Align and distribute features
#DONE Improve Treeview: Filter by object type
#DONE Links must be deleted when start or end nodes are deleted, otherwise they will point to non-existing nodes
#DONE Copy+paste of links does not work, because the copied link is not a deep copy, and when you delete the original, the copied link is also deleted. Solution: use copy.deepcopy() when copying objects
#DONE Requirements Sheet, where each node can implement N requirements, and each requirement can be linked to a node, and then generate a report of all requirements and their linked nodes
#DONE Enable objects moving in steps of 10 pixels
#DONE Use Description field in SVGNode to store svg data, so that the drawing can be modified
#DONE Option to show State machines more compact, that toggles Show/Hide actions in transitions and states, to reduce clutter in complex diagrams
#DONE Improve the Path/Breadcrumb helper, by making it clickable. All parent items must be underlined, and when clicked they should navigate to that parent node
#DONE Limit Undo stack to 500 actions, to avoid memory issues
#DONE Optimization: selection, cut, paste, etc, of Links+Connections+Transitions should be done altogether using the parent class Relation

HANDLE_SIZE = 6.0
STEP_MOVE = 10
MAX_UNDO_ACTIONS = 500
REMOTE_POLL_INTERVAL = 2.0
ZOOM_MAX = 5
ZOOM_MIN = 0.25
MINIATURE_SCALE_FACTOR = 0.95
MAX_CANVAS_SIZE_X = 1600
MAX_CANVAS_SIZE_Y = 1000
MIN_OBJECT_SIZE = 25
#EDIT_MODE = ["Connection", "Link", "Transition", ""]

EXPIRATION_DATE = datetime.date(2026,12,31) # Defines expiration date, to disable Saving after that time

##### Object classes of Edi Diagrams

show_calculator = False 

class ec:

    class Attribute:
        def __init__(self, name, value=""):
            self.name = name
            self.value = value
        
    class Node:
        """Base class for all diagram components (Nodes and States)."""
        def __init__(self, rect, label, parent):
            self.id = str(uuid.uuid4())
            self.rect = rect
            self.label = label
            self.parent = parent
            self.description = ""
            self.action = ""
            self.children = []
            self.transitions = [] 
            self.connections = []
            self.links = []
            self.attributes = []
            self.linked_requirements = []
            self.calculator = "1"
            self.n_type="Node"
            self.icon="."

        def iter_relations(self, relation_type=None):
            for relation in self.transitions:
                if relation_type is None or isinstance(relation, relation_type):
                    yield relation
            for relation in self.connections:
                if relation_type is None or isinstance(relation, relation_type):
                    yield relation
            for relation in self.links:
                if relation_type is None or isinstance(relation, relation_type):
                    yield relation

        def get_handles(self, size):
            """Calculates the 4 corner handles for resizing."""
            r = self.rect
            return {
                "top_left": QRectF(r.left(), r.top(), size, size),
                "top_right": QRectF(r.right() - size, r.top(), size, size),
                "bottom_left": QRectF(r.left(), r.bottom() - size, size, size),
                "bottom_right": QRectF(r.right() - size, r.bottom() - size, size, size)
            }
            
        def draw(self, painter, theme, is_selected=False):
            # Draw Resizing Handles if selected
            if is_selected:
                painter.save()
                #painter.setBrush(theme.get_color("Global", "selection_color"))
                painter.setBrush(Qt.GlobalColor.black)
                painter.setPen(QPen(Qt.GlobalColor.transparent,1))
                for handle_rect in self.get_handles(HANDLE_SIZE).values():
                    painter.drawEllipse(handle_rect.center(), HANDLE_SIZE, HANDLE_SIZE)
                painter.restore()
                
        def get_children_bounding_box(self):
            """Calculates the bounding box of child nodes (excluding boundary ports)."""
            # Exclude Port objects so boundary ports don't distort miniature scaling
            spatial_children = [c for c in self.children if getattr(c, 'n_type', '') != "xx"]
            if not spatial_children:
                spatial_children = self.children

            if not spatial_children:
                return QRectF(0, 0, 200, 150)

            min_x = min(child.rect.left() for child in spatial_children)
            min_y = min(child.rect.top() for child in spatial_children)
            max_x = max(child.rect.right() for child in spatial_children)
            max_y = max(child.rect.bottom() for child in spatial_children)

            padding = 30
            return QRectF(min_x - padding, min_y - padding, 
                        (max_x - min_x) + (padding * 2), 
                        (max_y - min_y) + (padding * 2))  

    class Process(Node):
        """A hierarchical node representing a subsystem."""
        def __init__(self, rect, label, parent):
            super().__init__(rect, label, parent)  # Initialize base Element attributes
            self.children.append(ec.Port(QRectF(100,100,10,10),"Input1", parent, "IN"))
            self.children.append(ec.Port(QRectF(500,100,10,10),"Output1", parent, "OUT"))
            self.n_type="Process"
            self.icon="🔳"

        def draw(self, painter, theme, is_selected=False):
            painter.save()
            # 1. Draw Node Body
            painter.setBrush(theme.get_brush("Process"))
            painter.setPen(theme.get_pen("Process", is_selected))
            rounded_proc_size = theme.get_int("Process", "rounding")
            painter.drawRoundedRect(self.rect, rounded_proc_size, rounded_proc_size)
            
            # CALCULATE FORMULA
            # examples:
            # 4
            # 4+2
            # sum(CHILDREN())
            # count(CHILDREN())
            def CHILDREN(filt=""):
                if filt:
                    return [eval(o.calculator) for o in self.children if o.label==filt]
                return [eval(o.calculator) for o in self.children]
            
            try :
                result = eval(self.calculator)
            except Exception as e:
                result = "error"

            # 3. Draw Label BELOW (Simulink Style)
            label_rect = QRectF(self.rect.left(), self.rect.bottom() + 5, self.rect.width(), 20)
            if show_calculator:
                painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, self.label + " : " + str(result))
            else:
                painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, self.label)
            
            painter.drawText(self.rect.adjusted(25, 25, -25, -25), 
                            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, 
                            self.action)

            # 2. Ports (Drawn on edges)
            self.draw_ports(painter, theme)

            # Finally Draw standard Node superclass things (i.e. resizing handles)
            super().draw(painter, theme, is_selected)
            painter.restore()

        def draw_ports(self, painter, theme):
            
            """Draws small port markers on the left/right sides."""
            painter.save()
            painter.setBrush(theme.get_brush("Port"))
            painter.setPen(theme.get_pen("Port"))
            PORT_SIZE = theme.get_int("Global", "port_size")
            
            # Input Ports: divide height by port count for spacing
            count_in = len([n for n in self.children if n.n_type == "Port" and n.direction=="IN"])
            count_out = len([n for n in self.children if n.n_type == "Port" and n.direction=="OUT"])
            if count_in > 0:
                step_in = self.rect.height() / (count_in + 1)
            if count_out > 0:
                step_out = self.rect.height() / (count_out + 1)
            i = 0
            o = 0
            s = ""
            for n in self.children:
                if n.n_type == "Port" and n.direction == "IN":
                    y = self.rect.top() + (step_in * (i + 1)) - (PORT_SIZE / 2)
                    # Drawing on left edge
                    r=QRectF(self.rect.left() - (PORT_SIZE/2), y, PORT_SIZE, PORT_SIZE)
                    painter.drawRect(r)
                    painter.drawText(r,Qt.AlignmentFlag.AlignCenter, ">")

                    # drawing port name
                    x = self.rect.left()+PORT_SIZE
                    s = n.label
                    painter.drawText(int(x),int(y+PORT_SIZE),s)
                    i += 1
                    
                if n.n_type == "Port" and n.direction == "OUT":
                    y = self.rect.top() + (step_out * (o + 1)) - (PORT_SIZE / 2)
                    # Drawing on left edge
                    r=QRectF(self.rect.right() - (PORT_SIZE/2), y, PORT_SIZE, PORT_SIZE)
                    painter.drawRect(r)
                    painter.drawText(r,Qt.AlignmentFlag.AlignCenter, ">")

                    # drawing port name
                    s = n.label
                    font_metrics = painter.fontMetrics()
                    text_width = font_metrics.horizontalAdvance(s)
                    x = self.rect.right() - PORT_SIZE - text_width
                    painter.drawText(int(x),int(y+PORT_SIZE),s)
                    o += 1
                    
            painter.restore()

    class Requirement(Node):
        """A specialized Node that acts as a Requirement"""
        def __init__(self, rect, label, parent):
            super().__init__(rect, label, parent)
            self.n_type = "Requirement"
            self.icon="®️"

        def draw(self, painter, theme, is_selected=False):
            painter.save()
            painter.setBrush(theme.get_brush("Requirement"))
            painter.setPen(theme.get_pen("Requirement",is_selected))
            x, y, w, h = self.rect.x(), self.rect.y(), self.rect.width(), self.rect.height()

            # Custom shape for requirement
            #painter.drawRect(QRectF(x, y, 20, h))
            painter.drawLine(QPointF(x+20, y), QPointF(x+20, y+h))
            painter.drawRect(self.rect)

            # Draw text inside
            if w > 26:
                text_pos = QRectF(x+24, y, w-2, h)
                painter.drawText(text_pos, Qt.AlignmentFlag.AlignLeft, self.label)

            super().draw(painter, theme, is_selected)
            painter.restore()
            
    class Register(Node):
        """A specialized Node that acts as a signal port."""
        def __init__(self, rect, label, parent, value):
            super().__init__(rect, label, parent)
            self.n_type = "Register"
            self.n_class = "int" # to define class of a Register
            self.value = value
            self.rect.setWidth(40)
            self.rect.setHeight(15)
            self.icon="🗃️"

        def draw(self, painter, theme, is_selected=False):
            painter.save()
            # Custom pentagon shape for the port
            x, y, w, h = self.rect.x(), self.rect.y(), self.rect.width(), self.rect.height()
            painter.setBrush(theme.get_brush("Register"))
            painter.setPen(theme.get_pen("Register"))
            
            points = [
                    QPointF(x + w * 0.2, y),
                    QPointF(x + w * 0.8, y),
                    QPointF(x + w, y + h / 2),
                    QPointF(x + w * 0.8, y + h),
                    QPointF(x + w * 0.2, y + h),
                    QPointF(x , y + h/2)
                ]
                
            painter.drawPolygon(QPolygonF(points))
            
            # Draw text below
            painter.setPen(Qt.GlobalColor.black)
            text_pos = QRectF(x+w/2-100, y+h, 200, 20)
            painter.drawText(text_pos, Qt.AlignmentFlag.AlignCenter, f"{self.label}")

            # Override Node's handle drawing: ports cannot be resized, so we draw no handles
            if is_selected:
                painter.setPen(QPen(Qt.GlobalColor.blue, 1, Qt.PenStyle.DashLine))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(self.rect)
                
            super().draw(painter, theme, is_selected)
            painter.restore()
            
    class Port(Node):
        """A specialized Node that acts as a signal port."""
        def __init__(self, rect, label, parent, direction="IN", value="0"):
            super().__init__(rect, label, parent)
            self.n_type = "Port"
            self.value = value
            self.n_class = "int" # to define class of a Port
            self.direction = direction  # "IN" or "OUT"
            self.rect.setWidth(30)
            self.rect.setHeight(15)
            self.icon= "➡️" if direction == "IN" else "⬅️"

        def draw(self, painter, theme, is_selected=False):
            painter.save()
            # Custom pentagon shape for the port
            x, y, w, h = self.rect.x(), self.rect.y(), self.rect.width(), self.rect.height()
            painter.setBrush(theme.get_brush("Port"))
            painter.setPen(theme.get_pen("Port", is_selected))
            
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
                
            super().draw(painter, theme, is_selected)
            painter.drawPolygon(QPolygonF(points))
            
            # Draw text below
            #painter.setPen(Qt.GlobalColor.black)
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
        def __init__(self, rect, label, parent, init=False):
            super().__init__(rect, label, parent)
            self.initial = init
            self.init_action = ""
            self.n_type = "State"
            self.icon= "✴️" #🔘

        def draw(self, painter, theme, is_selected=False, show_actions=True):
            painter.save()
            painter.setBrush(theme.get_brush("State"))
            painter.setPen(theme.get_pen("State", is_selected))
            round_state = theme.get_int("State","rounding")
            painter.drawRoundedRect(self.rect, round_state, round_state)
            painter.drawLine(int(self.rect.left()),
                            int(self.rect.top())+22,
                            int(self.rect.right()),
                            int(self.rect.top())+22
                            )
            
            # Label in top-left
            painter.drawText(self.rect.adjusted(5, 5, -5, -5), 
                            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, 
                            self.label)
            if show_actions:
                painter.drawText(self.rect.adjusted(5, 25, -5, -5),
                                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                                self.action)
            
            if self.initial:
                p1 = QPointF(self.rect.x()-20, self.rect.y()-20)
                p2 = QPointF(self.rect.x()+round_state/2, self.rect.y()+round_state/2)
                p3 = QPointF(self.rect.x()-round_state/2, self.rect.y()+round_state/2)
                p4 = QPointF(self.rect.x()+round_state/2, self.rect.y()-round_state/2)
                rad=10
                painter.setPen(theme.get_pen("Transition", False))
                painter.drawEllipse(int(p1.x()-rad), int(p1.y()-rad), rad, rad)
                path = QPainterPath()
                path.moveTo(p1)
                path.lineTo(p2)
                path.lineTo(p3)
                path.moveTo(p2)
                path.lineTo(p4)
                painter.setBrush(Qt.GlobalColor.transparent)
                painter.drawPath(path)
                if show_actions:
                    painter.drawText(int(p1.x())+5,
                                    int(p1.y()),
                                    self.init_action)

            # Finally Draw standard Node superclass things (i.e. resizing handles)
            super().draw(painter, is_selected)
            painter.restore()

    class Relation:
        parent_collection = None

        def __init__(self, start_id, end_id, parent):
            self.start_id = start_id
            self.end_id = end_id
            self.description=""
            self.parent = parent
            self.icon= "-"

        def add_to_parent(self, parent=None):
            if parent is not None:
                self.parent = parent
            getattr(self.parent, self.parent_collection).append(self)

        def remove_from_parent(self):
            relation_list = getattr(self.parent, self.parent_collection)
            if self in relation_list:
                relation_list.remove(self)

    class Transition(Relation):
        parent_collection = "transitions"

        def __init__(self, start_id, end_id, label, parent, condition="condition", action="action()"):
            super().__init__(start_id, end_id, parent)
            self.pivot_point = QPointF(100,100)
            self.label = label
            self.condition = condition
            self.action = action
            self.icon= "💱"

    class Link(Relation):
        parent_collection = "links"

        def __init__(self, start_id, end_id, label, parent):
            super().__init__(start_id, end_id, parent)
            self.pivot_point = QPointF(100,100)
            self.label = label
            self.icon = "🔗"

    class Connection(Relation):
        parent_collection = "connections"

        def __init__(self, start_id, end_id, parent):
            super().__init__(start_id, end_id, parent)
            self.icon= "🔗"

    class Text(Node):
        """A component of a state machine."""
        def __init__(self, rect, label, parent):
            super().__init__(rect, label, parent)
            self.n_type = "Text"
            self.icon= "📝"

        def draw(self, painter, theme, is_selected=False):
            painter.save()

            #2. draw text label in bold
            painter.setPen(theme.get_color("Text", "label_color"))            
            r2 = self.rect.adjusted(5, 5, -5, -5)
            painter.drawText(r2, Qt.AlignmentFlag.AlignTop, self.label)

            #2. draw text description
            painter.setPen(theme.get_pen("Text"))
            r2 = self.rect.adjusted(5, 25, -5, -5)
            painter.drawText(r2, Qt.AlignmentFlag.AlignTop, self.description)
            
            #3. drawrectangle
            painter.drawRect(self.rect)
            super().draw(painter, theme, is_selected)
            painter.restore()

    class SvgNode(Node):
        """A node that renders embedded raw SVG data within its bounding box."""
        def __init__(self, rect, label, parent, filename=""):
            super().__init__(rect, label, parent)
            self.n_type = "SvgNode"
            self.icon = "🖼️"

            try:
                with open(filename, "r", encoding="utf-8") as f:
                    self.description = f.read()
            except FileNotFoundError:
                self.description = ""

            if self.description:
                renderer = QSvgRenderer(QByteArray(self.description.encode('utf-8')))
                if renderer.isValid():
                    size = renderer.defaultSize()
                    self.rect.setWidth(size.width())
                    self.rect.setHeight(size.height())

        def draw(self, painter, theme, is_selected=False):
            painter.save()
            if self.description:
                renderer = QSvgRenderer(QByteArray(self.description.encode('utf-8')))
                if renderer.isValid():
                    renderer.render(painter, self.rect)
                else:
                    painter.setBrush(QColor(200, 200, 200))
                    painter.drawRect(self.rect)
                    painter.drawText(self.rect, Qt.AlignmentFlag.AlignCenter, "Invalid SVG")
            else:
                painter.setBrush(QColor(200, 200, 200))
                painter.drawRect(self.rect)
                painter.drawText(self.rect, Qt.AlignmentFlag.AlignCenter, "No SVG Data")

            super().draw(painter, theme, is_selected)
            painter.restore()

##### Other classes

class ThemeManager:
    def __init__(self, theme_path="themes.json"):
        with open(theme_path, 'r') as f:
            self.themes = json.load(f)
        self.active_theme = list(self.themes.keys())[0] # Default to first theme

    def set_theme(self, name):
        if name in self.themes:
            self.active_theme = name

    def get_color(self, category, key):
        val = self.themes[self.active_theme][category][key]
        return QColor(*val) if isinstance(val, list) else QColor(val)

    def get_pen(self, category, is_selected=False):
        theme_data = self.themes[self.active_theme][category]
        color = self.get_color(category, "pen_color")
        if is_selected:
            width = 4.0
        else:
            width = 1.5
        return QPen(color, width)

    def get_brush(self, category):
        return QBrush(self.get_color(category, "brush_color"))
    
    def get_int(self, category, key):
        val = self.themes[self.active_theme][category][key]
        return int(val)
    
    def get_bool(self, category, key):
        val = self.themes[self.active_theme][category][key]
        return bool(val)

class Preferences:
    def __init__(self, filename="edipro.json"):
        self.filename = filename
        self.data = {
            "Theme": "Classic",
            "Coder": "EdiCoder.py",
            "Autoload": "Yes",
            "Recent": ""
        }
        self.load()

    def load(self):
        if os.path.exists(self.filename):
            try:
                with open(self.filename, 'r') as f:
                    self.data = json.load(f)
            except Exception as e:
                print(f"Error loading preferences: {e}")

    def set_recent(self, new_recent):
            self.data["Recent"] = new_recent

    def save(self):
        try:
            with open(self.filename, 'w') as f:
                json.dump(self.data, f, indent=2)
                #print("preferences saved")
        except Exception as e:
            print(f"Error saving preferences: {e}")

class AboutDialog(QDialog):
    def __init__(self):
        super().__init__(parent=None)
        self.setWindowTitle(f"About EdiPro")
        self.setMinimumWidth(500)
        self.setMinimumHeight(400)
        self.layout = QVBoxLayout(self)

        #TODO Add icon / logo in About Dialog box
        
        ver = QLabel(f"Edi Pro {VERSION} diagram editor")
        description = QLabel("\nEdit diagrams of embedded systems with flow-charts and State machines\n")
        exp = QLabel(f"License Expiration date: {EXPIRATION_DATE}\n")
        lic = QLabel("License:")
        license_edit = QTextEdit()
        license_edit.setPlainText(edi_license.LICENSE) # Preserves \n explicitly
        self.layout.addWidget(ver)
        self.layout.addWidget(description)
        self.layout.addWidget(exp)
        self.layout.addWidget(lic)
        self.layout.addWidget(license_edit)
        
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)
        self.layout.addWidget(buttons)

class TransitionPropertiesDialog(QDialog):
    def __init__(self, transition, parent=None):
        super().__init__(parent)
        self.transition = transition
        self.setWindowTitle(f"Transition Properties: {transition.label}")
        self.setMinimumWidth(300)

        layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        # --- NEW: Non-editable Source and Target IDs ---
        self.start_id_edit = QLineEdit(transition.start_id)
        self.start_id_edit.setReadOnly(False)
        self.start_id_edit.setStyleSheet("background-color: transparent; color: #6b7280; font-family: 'Consolas';")
        
        self.end_id_edit = QLineEdit(transition.end_id)
        self.end_id_edit.setReadOnly(False)
        self.end_id_edit.setStyleSheet("background-color: transparent; color: #6b7280; font-family: 'Consolas';")

        form_layout.addRow("Source State ID:", self.start_id_edit)
        form_layout.addRow("Target State ID:", self.end_id_edit)

        # Input fields
        self.label_edit = QLineEdit(transition.label)
        self.cond_edit = QTextEdit(transition.condition)
        self.cond_edit.setPlainText(transition.condition) # Preserves \n explicitly
        self.cond_edit.setFixedHeight(60)
        self.cond_edit.setFont(QFont("Courier New", 10))
        self.action_edit = QTextEdit(transition.action)
        self.action_edit.setPlainText(transition.action) # Preserves \n explicitly
        self.action_edit.setFixedHeight(60)
        self.action_edit.setFont(QFont("Courier New", 10))
        self.description_edit = QTextEdit()
        self.description_edit.setPlainText(transition.description)

        self.description_edit.setFixedHeight(60)
        self.description_edit.setFont(QFont("Courier New", 10))

        form_layout.addRow("Label:", self.label_edit)
        form_layout.addRow("Condition:", self.cond_edit)
        form_layout.addRow("Action:", self.action_edit)
        form_layout.addRow("Description:", self.description_edit)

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
            "condition": self.cond_edit.toPlainText(),
            "action": self.action_edit.toPlainText(),
            "description": self.description_edit.toPlainText(),
            "start_id": self.start_id_edit.text().strip(),
            "end_id": self.end_id_edit.text().strip(),
        }

def iter_diagram_nodes(root):
    yield root
    for child in root.children:
        yield from iter_diagram_nodes(child)


def diagram_root(node):
    while node.parent is not None:
        node = node.parent
    return node


def node_display_path(node):
    labels = []
    while node is not None:
        labels.append(node.label)
        node = node.parent
    return " / ".join(reversed(labels))


def build_requirements_report(root):
    nodes = list(iter_diagram_nodes(root))
    report = []
    for requirement in nodes:
        if requirement.n_type != "Requirement":
            continue
        implementers = [
            node_display_path(node)
            for node in nodes
            if requirement.id in getattr(node, "linked_requirements", [])
        ]
        report.append((
            requirement.id,
            requirement.label,
            requirement.description,
            implementers
        ))
    return report

class RequirementsSheetDialog(QDialog):
    def __init__(self, root, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Requirements Sheet")
        self.resize(850, 450)
        self.report = build_requirements_report(root)

        layout = QVBoxLayout(self)
        self.table = QTableWidget(len(self.report), 4)
        self.table.setHorizontalHeaderLabels(
            ["Requirement ID", "Requirement", "Description", "Implemented By"]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.table.setWordWrap(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        for row, (requirement_id, label, description, implementers) in enumerate(self.report):
            values = (
                requirement_id,
                label,
                description,
                "\n".join(implementers) if implementers else "Not implemented"
            )
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(value))
        self.table.resizeRowsToContents()
        layout.addWidget(self.table)

        if not self.report:
            layout.addWidget(QLabel("No requirements have been added to this diagram."))

        button_layout = QHBoxLayout()
        self.export_button = QPushButton("Export Report as CSV")
        self.export_button.clicked.connect(self.export_csv)
        button_layout.addWidget(self.export_button)
        button_layout.addStretch()

        self.close_buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.close_buttons.rejected.connect(self.reject)
        button_layout.addWidget(self.close_buttons)
        layout.addLayout(button_layout)

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Requirements Report", "", "CSV files (*.csv)"
        )
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"

        try:
            with open(path, "w", newline="", encoding="utf-8") as report_file:
                writer = csv.writer(report_file)
                writer.writerow(
                    ["Requirement ID", "Requirement", "Description", "Implemented By"]
                )
                for requirement_id, label, description, implementers in self.report:
                    if implementers:
                        for implementer in implementers:
                            writer.writerow(
                                [requirement_id, label, description, implementer]
                            )
                    else:
                        writer.writerow([requirement_id, label, description, ""])
        except OSError as error:
            QMessageBox.critical(
                self, "Report Export Failed", f"Could not export the report: {error}"
            )
            return

        QMessageBox.information(self, "Report Exported", f"Report saved to {path}")


class RequirementSelectionDialog(QDialog):
    def __init__(self, requirements, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Select Requirements")
        self.resize(550, 400)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Select one or more requirements to add:"))
        self.requirements_list = QListWidget()
        for requirement in requirements:
            item = QListWidgetItem(
                f"{node_display_path(requirement)} (ID: {requirement.id})"
            )
            item.setData(Qt.ItemDataRole.UserRole, requirement.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.requirements_list.addItem(item)
        layout.addWidget(self.requirements_list)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Confirm")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

    def selected_requirement_ids(self):
        return [
            self.requirements_list.item(row).data(Qt.ItemDataRole.UserRole)
            for row in range(self.requirements_list.count())
            if self.requirements_list.item(row).checkState() == Qt.CheckState.Checked
        ]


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

        # --- Non-editable Unique ID field ---
        self.id_edit = QLineEdit(node.id)
        self.id_edit.setReadOnly(True)
        # Optional: Give it a slight gray background to visually signal it's read-only
        self.id_edit.setStyleSheet("background-color: transparent; color: #6b7280; font-family: 'Consolas';")
        gen_layout.addRow("ID:", self.id_edit)

        self.label_edit = QLineEdit(node.label)
        gen_layout.addRow("Name:", self.label_edit)
        self.calc_edit = QLineEdit(node.calculator)
        if show_calculator:
            gen_layout.addRow("Calc = ", self.calc_edit)
            
        if node.n_type == "Register" or node.n_type == "Port" :
            self.value_edit = QLineEdit(str(node.value))
            gen_layout.addRow("Value:", self.value_edit)
            self.class_edit = QLineEdit(str(node.n_class))
            gen_layout.addRow("Type:", self.class_edit)
        elif node.n_type == "State":
            self.action_edit = QTextEdit()
            self.action_edit.setPlainText(node.action) # Preserves \n explicitly
            self.action_edit.setFont(QFont("Courier New", 10))
            gen_layout.addRow("Action:", self.action_edit)
            self.initial_check = QCheckBox("Initial")
            self.initial_check.setChecked(node.initial)
            gen_layout.addRow("Initial:", self.initial_check)
            self.init_action = QTextEdit(node.init_action)
            self.init_action.setPlainText(node.init_action) # Preserves \n explicitly
            self.init_action.setFont(QFont("Courier New", 10))
            self.init_action.setEnabled(node.initial)
            self.initial_check.toggled.connect(self.init_action.setEnabled)
            gen_layout.addRow("Init Action:", self.init_action)
        elif node.n_type == "Process":
            self.action_edit = QTextEdit()
            self.action_edit.setPlainText(node.action) # Preserves \n explicitly
            self.action_edit.setFont(QFont("Courier New", 10)) # <--- Add this
            gen_layout.addRow("Action:", self.action_edit)

        self.desc_edit = QTextEdit()
        self.desc_edit.setPlainText(node.description)
        if node.n_type == "SvgNode":
            self.setMinimumSize(700, 550)
            self.desc_edit.setFont(QFont("Courier New", 10))
            self.desc_edit.setMinimumHeight(300)
            self.desc_edit.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)
            self.desc_edit.setAcceptRichText(False)
            gen_layout.addRow("Description (SVG Data):", self.desc_edit)
        else:
            gen_layout.addRow("Description:", self.desc_edit)

        self.tabs.addTab(self.tab_general, "General")

        # --- Tab 2: Attributes ---
        self.tab_attributes = QWidget()
        attr_layout = QVBoxLayout(self.tab_attributes)
        self.tabs.addTab(self.tab_attributes, "Attributes")
        self.attribs_table = QTableWidget(0,2)
        self.attribs_table.setHorizontalHeaderLabels(["Name", "Value"])
        self.attribs_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        attr_layout.addWidget(self.attribs_table)
        
        # Populate Table from node.attributes [cite: 9]
        self.attribs_table.setRowCount(len(node.attributes))
        for i, attr in enumerate(node.attributes):
            self.attribs_table.setItem(i, 0, QTableWidgetItem(attr.name))
            self.attribs_table.setItem(i, 1, QTableWidgetItem(str(attr.value)))
            
        # Row Management Buttons
        btn_layout = QHBoxLayout()
        self.btn_add_attr = QPushButton("Add Attribute")
        self.btn_add_attr.clicked.connect(self.add_attribute_row)
        self.btn_remove_attr = QPushButton("Remove Selected")
        self.btn_remove_attr.clicked.connect(self.remove_attribute_row)
        
        btn_layout.addWidget(self.btn_add_attr)
        btn_layout.addWidget(self.btn_remove_attr)
        attr_layout.addLayout(btn_layout)

        # --- Tab 3: Linked Requirements ---
        self.tab_requirements = QWidget()
        requirements_layout = QVBoxLayout(self.tab_requirements)
        self.tabs.addTab(self.tab_requirements, "Requirements")

        root = diagram_root(node)
        requirements = [
            candidate for candidate in iter_diagram_nodes(root)
            if candidate.n_type == "Requirement"
        ]
        self.requirements_by_id = {requirement.id: requirement for requirement in requirements}

        self.requirements_table = QTableWidget(0, 1)
        self.requirements_table.setHorizontalHeaderLabels(["Requirements Implemented"])
        self.requirements_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        requirements_layout.addWidget(self.requirements_table)
        for requirement_id in getattr(node, "linked_requirements", []):
            requirement = self.requirements_by_id.get(requirement_id)
            label = (
                node_display_path(requirement)
                if requirement is not None
                else f"Missing requirement [{requirement_id}]"
            )
            row = self.requirements_table.rowCount()
            self.requirements_table.insertRow(row)
            item = QTableWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, requirement_id)
            self.requirements_table.setItem(row, 0, item)

        requirement_btn_layout = QHBoxLayout()
        self.btn_add_requirement = QPushButton("Add Requirement")
        self.btn_add_requirement.setEnabled(bool(requirements))
        self.btn_add_requirement.clicked.connect(self.add_linked_requirement)
        self.btn_remove_requirement = QPushButton("Remove Selected")
        self.btn_remove_requirement.clicked.connect(self.remove_linked_requirement)
        requirement_btn_layout.addWidget(self.btn_add_requirement)
        requirement_btn_layout.addWidget(self.btn_remove_requirement)
        requirements_layout.addLayout(requirement_btn_layout)
        
        # finally, add the tab widget to the dialog layout
        layout.addWidget(self.tabs)

        # Buttons
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | 
                                         QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

    def add_attribute_row(self):
        row = self.attribs_table.rowCount()
        self.attribs_table.insertRow(row)
        self.attribs_table.setItem(row, 0, QTableWidgetItem("new_attr"))
        self.attribs_table.setItem(row, 1, QTableWidgetItem(""))

    def remove_attribute_row(self):
        current_row = self.attribs_table.currentRow()
        if current_row >= 0:
            self.attribs_table.removeRow(current_row)

    def add_linked_requirement(self):
        if not self.requirements_by_id:
            return

        dialog = RequirementSelectionDialog(
            list(self.requirements_by_id.values()), self
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        linked_ids = {
            self.requirements_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
            for row in range(self.requirements_table.rowCount())
            if self.requirements_table.item(row, 0)
        }
        for requirement_id in dialog.selected_requirement_ids():
            if requirement_id in linked_ids:
                continue
            requirement = self.requirements_by_id.get(requirement_id)
            if requirement is None:
                continue
            row = self.requirements_table.rowCount()
            self.requirements_table.insertRow(row)
            item = QTableWidgetItem(node_display_path(requirement))
            item.setData(Qt.ItemDataRole.UserRole, requirement_id)
            self.requirements_table.setItem(row, 0, item)
            linked_ids.add(requirement_id)

    def remove_linked_requirement(self):
        current_row = self.requirements_table.currentRow()
        if current_row >= 0:
            self.requirements_table.removeRow(current_row)
            
    def get_data(self):
        """Returns the updated data to be applied to the node."""

        # Extract attributes from table rows
        attributes_list = []
        for row in range(self.attribs_table.rowCount()):
            name_item = self.attribs_table.item(row, 0)
            value_item = self.attribs_table.item(row, 1)
            if name_item and name_item.text().strip():
                name = name_item.text().strip()
                value = value_item.text().strip() if value_item else ""
                attributes_list.append((name, value))
                
        # Basic common data [cite: 67-71]
        data = {
            "label": self.label_edit.text(),
            "description": self.desc_edit.toPlainText(),
            "calc": self.calc_edit.text(),
            "attributes": attributes_list,
            "linked_requirements": [
                self.requirements_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
                for row in range(self.requirements_table.rowCount())
                if self.requirements_table.item(row, 0)
            ]
        }
        
        # Type-specific additions
        if self.node.n_type=="State":
            data.update({
                "action" : self.action_edit.toPlainText(),
                "initial" : self.initial_check.checkState()==Qt.CheckState.Checked,
                "init_action" : self.init_action.toPlainText()
            })
        elif self.node.n_type=="Register" or self.node.n_type=="Port" :
            data.update( {
                "value" : self.value_edit.text(),
                "class" : self.class_edit.text()
            })
        elif self.node.n_type=="Process":
            data.update({
                "action" : self.action_edit.toPlainText(),
            })
        return data
    
class DrawingCanvas(QWidget):

    structure_changed = pyqtSignal()  # <--- Signal emitted on diagram structural changes

    def __init__(self, status_callback):
        super().__init__()
        self.status_callback = status_callback
        self.theme = ThemeManager(theme_path="themes.json")
        self.move_in_steps = False
        self.compact_state_machines = False
        self.init()
        self.breadcrumb_label = QLabel(self)
        self.breadcrumb_label.setTextFormat(Qt.TextFormat.RichText)
        self.breadcrumb_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.LinksAccessibleByMouse
        )
        self.breadcrumb_label.setOpenExternalLinks(False)
        self.breadcrumb_label.setWordWrap(False)
        self.breadcrumb_label.setStyleSheet("QLabel { background: transparent; }")
        self.breadcrumb_label.linkActivated.connect(self.navigate_to_breadcrumb)
        self.breadcrumb_label.move(15, 4)
        self.update_breadcrumb()
    
    def init(self):
        self.root_container = ec.Node(QRectF(10,10,100,100), "System", None)
        #self.root_container.attributes.append(Attribute("coder","EdiCoder.py"))
        self.current_parent = self.root_container

        # Undo/Redo Stacks
        self.undo_stack = []
        self.redo_stack = []
        
        self.modified = False
        self.drag_remainder = QPointF(0.0, 0.0)
        
        #self.selected_node_index = None  #TODO Remove this one when multiple selection is working
        self.selected_indices = []       # List of selected node indices
        self.selected_relations = []
        self.selected_node_index = None
        self.last_drag_pos = QPointF(0.0, 0.0)

        self.is_selecting_box = False
        self.selection_rect_start = QPointF(0, 0)
        self.selection_rect_current = QPointF(0, 0)
        self.initial_box_indices = []
        self.initial_box_relations = []

        self.is_dragging = False
        self.is_resizing = False
        self.active_handle = None
        self.drag_offset = QPointF(0.0, 0.0)
        self.is_panning = False
        self.pan = QPointF(0.0, 0.0)
        self.pan_offset = QPointF(0.0, 0.0)
        self.last_mouse_pos = QPointF(0.0, 0.0)
        self.zoom = 1

        # Interaction States
        self.transition_mode = self.connection_mode = self.link_mode = False
        self.is_moving_pivot = False
        self.first_port = None # (node, port_index)
        self.first_node = None # (node, node_index)
        
    @property
    def active_list(self):
        return self.current_parent.children if self.current_parent else self.root_container.children

    def update_breadcrumb(self):
        nodes = []
        node = self.current_parent or self.root_container
        while node is not None:
            nodes.append(node)
            node = node.parent
        nodes.reverse()

        color = self.theme.get_color("Global", "path_color").name()
        links = [
            f'<a href="{html.escape(node.id, quote=True)}" '
            f'style="color:{color}; text-decoration:underline;">'
            f'{html.escape(node.label)}</a>'
            for node in nodes
        ]
        breadcrumb = "&gt;&gt; " + " &gt;&gt; ".join(links)
        if self.breadcrumb_label.text() != breadcrumb:
            self.breadcrumb_label.setText(breadcrumb)
            self.breadcrumb_label.adjustSize()

    def navigate_to_breadcrumb(self, node_id):
        target = next(
            (node for node in iter_diagram_nodes(self.root_container) if node.id == node_id),
            None
        )
        if target is None:
            self.status_callback("Unable to navigate to the selected breadcrumb.")
            return

        self.current_parent = target
        self.zoom = 1.0
        self.pan = QPointF(0.0, 0.0)
        self.clear_selections()
        self.status_callback(f"Navigated to: {target.label}")
        self.update_breadcrumb()
        self.update()

    def clear_selections(self):
        """Clears all node and relation selection state."""
        self.selected_indices.clear()
        self.selected_relations.clear()
        self.selected_node_index = None

    def sync_primary_selections(self):
        """Updates the primary node from the multi-selection list."""
        self.selected_node_index = self.selected_indices[-1] if self.selected_indices else None

    @property
    def selected_relation(self):
        return self.selected_relations[-1] if self.selected_relations else None

    def select_relation(self, relation, multi_select=False):
        if multi_select:
            if relation in self.selected_relations:
                self.selected_relations.remove(relation)
            else:
                self.selected_relations.append(relation)
        else:
            self.selected_relations = [relation]
            self.selected_indices.clear()
        self.sync_primary_selections()

    def set_move_in_steps(self, enabled):
        self.move_in_steps = enabled
        self.drag_remainder = QPointF(0.0, 0.0)

    def set_compact_state_machines(self, compact):
        self.compact_state_machines = compact
        self.update()

    def get_drag_delta(self, delta):
        if not self.move_in_steps:
            return delta

        self.drag_remainder += delta
        snapped_delta = QPointF(
            int(self.drag_remainder.x() / STEP_MOVE) * STEP_MOVE,
            int(self.drag_remainder.y() / STEP_MOVE) * STEP_MOVE
        )
        self.drag_remainder -= snapped_delta
        return snapped_delta

    def save_snapshot(self):
        """Captures a deep copy of the entire root container[cite: 152]."""
        # We clear the redo stack whenever a new action is performed
        self.redo_stack.clear()
        # Append the current state before the change
        self._append_history_snapshot(self.undo_stack)
        #also, mark document as modified (save pending)
        self.modified = True

    def _append_history_snapshot(self, history_stack):
        history_stack.append(copy.deepcopy(self.root_container))
        if len(history_stack) > MAX_UNDO_ACTIONS:
            del history_stack[:-MAX_UNDO_ACTIONS]
            
    def undo(self):
        if not self.undo_stack:
            self.status_callback("Nothing to undo.")
            return

        # Move current state to redo stack before restoring old state
        current_parent_id = self.current_parent.id
        self._append_history_snapshot(self.redo_stack)
        self.root_container = self.undo_stack.pop()
        
        # Restore the current_parent reference (must find the same node in the new tree)
        self.restore_parent_context(current_parent_id)
        self.update()
        self.structure_changed.emit()
        self.status_callback("Undo performed.")

    def redo(self):
        if not self.redo_stack:
            self.status_callback("Nothing to redo.")
            return

        # Move current state back to undo stack
        current_parent_id = self.current_parent.id
        self._append_history_snapshot(self.undo_stack)
        self.root_container = self.redo_stack.pop()
        
        self.restore_parent_context(current_parent_id)
        self.update()
        self.structure_changed.emit()
        self.status_callback("Redo performed.")

        
    def move_node_order(self, node=None, direction="up"):
        """Moves a node up (-1 index) or down (+1 index) one position in its parent's children list.
        
        :param node: Target Node object. If None, uses the currently selected canvas node.
        :param direction: "up" to move towards index 0, or "down" to move towards the end.
        """
        # Default to currently selected node if none is explicitly passed
        if node is None and self.selected_node_index is not None:
            node = self.active_list[self.selected_node_index]

        if not node or not node.parent:
            return

        children = node.parent.children
        if node not in children:
            return

        idx = children.index(node)

        # Move Up (towards index 0)
        if direction == "up" and idx > 0:
            self.save_snapshot()
            children[idx], children[idx - 1] = children[idx - 1], children[idx]
            
            # Update selected node index if it's currently active on canvas
            if self.selected_node_index == idx:
                self.selected_node_index = idx - 1
                
            self.status_callback(f"Moved '{node.label}' up")
            self.update()
            self.structure_changed.emit()

        # Move Down (towards last index)
        elif direction == "down" and idx < len(children) - 1:
            self.save_snapshot()
            children[idx], children[idx + 1] = children[idx + 1], children[idx]
            
            # Update selected node index if it's currently active on canvas
            if self.selected_node_index == idx:
                self.selected_node_index = idx + 1
                
            self.status_callback(f"Moved '{node.label}' down")
            self.update()
            self.structure_changed.emit()

    def restore_parent_context(self, parent_id):
        """Ensures the view stays in the same subsystem after state restoration[cite: 171]."""
        def find_node(node):
            if node.id == parent_id:
                return node
            for child in node.children:
                match = find_node(child)
                if match is not None:
                    return match
            return None

        restored_parent = find_node(self.root_container)
        if restored_parent is not None:
            self.current_parent = restored_parent
        else:
            self.current_parent = self.root_container

    def get_boundary_port_pos(self, parent_node, port_id, bbox):
        """Calculates the anchor position for a parent boundary port on the miniature box edge."""
        in_ports = [p for p in parent_node.children if getattr(p, 'n_type', '') == "Port" and getattr(p, 'direction', '') == "IN"]
        out_ports = [p for p in parent_node.children if getattr(p, 'n_type', '') == "Port" and getattr(p, 'direction', '') == "OUT"]

        # 1. Match IN ports -> anchor to left edge of miniature bounding box
        for idx, p in enumerate(in_ports):
            if p.id == port_id:
                step = bbox.height() / (len(in_ports) + 1)
                y = bbox.top() + step * (idx + 1)
                return QPointF(bbox.left(), y)

        # 2. Match OUT ports -> anchor to right edge of miniature bounding box
        for idx, p in enumerate(out_ports):
            if p.id == port_id:
                step = bbox.height() / (len(out_ports) + 1)
                y = bbox.top() + step * (idx + 1)
                return QPointF(bbox.right(), y)

        return None
    
    def get_boundary_port_pos(self, parent_node, port_id, bbox):
        """Calculates the anchor position for a parent boundary port on the miniature box edge."""
        in_ports = [p for p in parent_node.children if getattr(p, 'n_type', '') == "Port" and getattr(p, 'direction', '') == "IN"]
        out_ports = [p for p in parent_node.children if getattr(p, 'n_type', '') == "Port" and getattr(p, 'direction', '') == "OUT"]

        # 1. Match IN ports -> anchor to left edge of miniature bounding box
        for idx, p in enumerate(in_ports):
            if p.id == port_id:
                step = bbox.height() / (len(in_ports) + 1)
                y = bbox.top() + step * (idx + 1)
                return QPointF(bbox.left(), y)

        # 2. Match OUT ports -> anchor to right edge of miniature bounding box
        for idx, p in enumerate(out_ports):
            if p.id == port_id:
                step = bbox.height() / (len(out_ports) + 1)
                y = bbox.top() + step * (idx + 1)
                return QPointF(bbox.right(), y)

        return None

    def get_children_bounding_box(self):
        """Calculates the bounding box of child nodes (excluding boundary ports)."""
        # Exclude Port objects so boundary ports don't distort miniature scaling
        spatial_children = [c for c in self.children if getattr(c, 'n_type', '') != "Port"]
        if not spatial_children:
            spatial_children = self.children

        if not spatial_children:
            return QRectF(0, 0, 200, 150)

        min_x = min(child.rect.left() for child in spatial_children)
        min_y = min(child.rect.top() for child in spatial_children)
        max_x = max(child.rect.right() for child in spatial_children)
        max_y = max(child.rect.bottom() for child in spatial_children)

        padding = 30
        return QRectF(min_x - padding, min_y - padding, 
                      (max_x - min_x) + (padding * 2), 
                      (max_y - min_y) + (padding * 2))
                      
    def get_node_at_pos(self, pos):
        """Returns the node that is in 'pos' position coordinates"""
        for i, node in enumerate(self.active_list):
            if node.rect.contains(pos):
                return node
        return None
    
    def get_port_at_pos(self, pos):   # Returns the port that is in 'pos' position coordinates
        '''Gets the port and also register that is in a certain position'''
        #1: Look at Process ports (children)
        for node in self.active_list:
            count_in = len([n for n in node.children if n.n_type == "Port" and n.direction=="IN"])
            count_out = len([n for n in node.children if n.n_type == "Port" and n.direction=="OUT"])
            if count_in > 0:
                step_in = node.rect.height() / (count_in + 1)
            if count_out > 0:
                step_out = node.rect.height() / (count_out + 1)
            i = 0
            o = 0
            for n in node.children:
                if n.n_type == "Port" and n.direction == "IN":  # IN ports are in the right of the Process
                    PORT_SIZE = self.theme.get_int("Global", "port_size")
                    y = node.rect.top() + (step_in * (i + 1)) - (PORT_SIZE / 2)
                    r = QRectF(node.rect.left() - (PORT_SIZE/2), y, PORT_SIZE, PORT_SIZE)
                    if r.contains(pos):
                        return n
                    i += 1
                    
                if n.n_type == "Port" and n.direction == "OUT":   # OUT ports are in the right of the Process
                    PORT_SIZE = self.theme.get_int("Global", "port_size")
                    y = node.rect.top() + (step_out * (o + 1)) - (PORT_SIZE / 2)
                    r = QRectF(node.rect.right() - (PORT_SIZE/2), y, PORT_SIZE, PORT_SIZE)
                    if r.contains(pos):
                        return n
                    o += 1

        #2: Look at Own ports
        for node in self.active_list:
            if node.n_type in {"Port","Register"} and node.rect.contains(pos):
                return node

        return None

    def draw_diagram(self, painter, parent, is_mini):

        for i, node in enumerate(self.active_list):
            #is_selected = (i == self.selected_node_index)
            is_selected = (i in self.selected_indices or i == self.selected_node_index)
            
            if isinstance(node, ec.State):
                node.draw(
                    painter,
                    self.theme,
                    is_selected,
                    show_actions=not self.compact_state_machines
                )
            else:
                node.draw(painter, self.theme, is_selected)
            
            # 2. Draw Miniature Representation
            if node.children and not is_mini:
                self.draw_miniature(painter, node)

            # 5. Draw Resizing Handles
            if False: #is_selected:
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
        """Renders a scaled miniature version of child nodes and connections inside the parent process box."""
        if not parent_node.children:
            return

        painter.save()

        # 1. Define inner clipping boundary
        margin = 25
        inner_rect = parent_node.rect.adjusted(margin, margin, -margin, -margin)
        painter.setClipRect(inner_rect)

        # 2. Calculate children bounding box
        bbox = parent_node.get_children_bounding_box()
        children_width = bbox.width()
        children_height = bbox.height()

        if children_width > 0 and children_height > 0:
            # 3. Calculate scaling factor
            scale_x = inner_rect.width() / children_width
            scale_y = inner_rect.height() / children_height
            scale = min(scale_x, scale_y) * MINIATURE_SCALE_FACTOR

            # 4. Center miniature layout
            offset_x = (inner_rect.width() - (children_width * scale)) / 2
            offset_y = (inner_rect.height() - (children_height * scale)) / 2

            painter.translate(inner_rect.left() + offset_x, inner_rect.top() + offset_y)
            painter.scale(scale, scale)
            painter.translate(-bbox.left(), -bbox.top())

            mini_id_map = {child.id: child for child in parent_node.children}

            # 5. Render Miniature Transitions and Connections
            self.draw_transitions(painter, mini_id_map, parent_node.transitions)
            self.draw_connections(painter, mini_id_map, parent_node.connections)

            # 6. Render Process and State Nodes (excluding boundary Port nodes)
            for child in parent_node.children:
                #if getattr(child, 'n_type', '') != "Port":
                if isinstance(child, ec.State):
                    child.draw(
                        painter,
                        self.theme,
                        is_selected=False,
                        show_actions=not self.compact_state_machines
                    )
                else:
                    child.draw(painter, self.theme, is_selected=False)

        painter.restore()

    def draw_arrow(self, painter, theme, p1, p2):
        painter.drawLine(p1, p2)
        # Arrowhead math
        angle = math.atan2(p1.y() - p2.y(), p1.x() - p2.x())
        arrow_size = 10
        arrow_p1 = p2 + QPointF(arrow_size * math.cos(angle + math.pi/6), arrow_size * math.sin(angle + math.pi/6))
        arrow_p2 = p2 + QPointF(arrow_size * math.cos(angle - math.pi/6), arrow_size * math.sin(angle - math.pi/6))
        painter.setBrush(self.style.get_color("State", "brush_color"))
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

    def transition_path(self, id_map, transition):
        start_node = id_map.get(transition.start_id)
        end_node = id_map.get(transition.end_id)
        
        if (start_node and end_node):
            # 1. Start from center of origin, but calculate a dynamic curve
            p1 = start_node.rect.center()
            p2 = end_node.rect.center()
            
            # 2. Calculate Control Point (cp)
            cp = transition.pivot_point
            cp1 = cp + QPointF(-10, -10)
            cp2 = cp + QPointF(20, 10)

            # 3. NEW: Find the intersection point on the border of the target state
            # We want the intersection of the line (cp -> target_center)
            p_edge1 = self.get_rect_intersection(start_node.rect, cp)
            p_edge2 = self.get_rect_intersection(end_node.rect, cp)

            path = QPainterPath()
            path.moveTo(p_edge1)
            path.cubicTo(cp1, cp2, p_edge2)
            
            return path, cp, p_edge2    
        else:
            return None, None, None

    def transition_text_lines(self, transition, show_actions=None):
        if show_actions is None:
            show_actions = not self.compact_state_machines

        text_lines = [transition.label]
        if show_actions:
            text_lines.extend(
                f"[{line}]" for line in (transition.condition.splitlines() or [""])
            )
            text_lines.extend(transition.action.splitlines() or [""])
        return text_lines

    def transition_text_rect(self, id_map, transition):
        """Calculates the bounding rectangle of the text shown in a transition."""
        path, cp, edge = self.transition_path(id_map, transition)
        if cp is None:
            return None

        # Use font metrics to calculate precise text dimensions 
        # These constants should match the drawing offsets in draw_transitions 
        font_metrics = self.fontMetrics()
        
        text_lines = self.transition_text_lines(transition)
        max_w = max(font_metrics.horizontalAdvance(line) for line in text_lines)
        total_h = len(text_lines) * font_metrics.lineSpacing()
        
        # The text is drawn starting from 'cp' downwards 
        # We add a small margin for easier selection
        return QRectF(cp.x(), cp.y() - font_metrics.ascent(), max_w + 5, total_h + 5)
    
    def get_relation_at_pos(self, pos, id_map):
        """Returns the relation hit by the pointer, using each relation's geometry."""
        if self.current_parent is None:
            return None

        for relation in self.current_parent.iter_relations():
            if isinstance(relation, ec.Transition):
                text_rect = self.transition_text_rect(id_map, relation)
                if text_rect and text_rect.contains(pos):
                    return relation
                continue

            if isinstance(relation, ec.Connection):
                path = self.connection_path(id_map, relation)
            elif isinstance(relation, ec.Link):
                path = self.link_path(id_map, relation)
            else:
                continue

            if path is not None:
                stroker = QPainterPathStroker()
                stroker.setWidth(10)
                if stroker.createStroke(path).contains(pos):
                    return relation
        return None
    
    def calculate_child_port_edge(self, node, port_id, direction=None):
        """Calculates the attachment point on the left or right edge of a node."""
        # 1. Find the target child (Port or Register) inside node.children
        target_child = None
        for child in node.children:
            if child.id == port_id:
                target_child = child
                break

        if not target_child:
            return node.rect.center()

        # 2. Automatically detect actual direction from the port object itself
        port_direction = getattr(target_child, 'direction', direction or "IN")

        # 3. Filter boundary ports matching this direction on the process
        ports = [n for n in node.children if getattr(n, 'n_type', None) == "Port" and getattr(n, 'direction', None) == port_direction]

        # If target is a Register or non-boundary Port, use its actual rect center
        if target_child not in ports:
            return target_child.rect.center()

        # 4. Calculate exact step-based edge position matching Process.draw_ports()
        port_idx = ports.index(target_child)
        step = node.rect.height() / (len(ports) + 1)
        y = node.rect.top() + (step * (port_idx + 1))
        x = node.rect.left() if port_direction == "IN" else node.rect.right()

        return QPointF(x, y)

    def link_path(self, id_map, link):
        """Returns the path of the link, to be painted or check if it's pressed"""
        start_node = id_map.get(link.start_id)
        end_node = id_map.get(link.end_id)
        if start_node is None or end_node is None:
            return None

        start_center = start_node.rect.center()
        end_center = end_node.rect.center()
        dx = end_center.x() - start_center.x()
        dy = end_center.y() - start_center.y()
        if dx == 0 and dy == 0:
            return None

        def boundary_point(rect, center, dx, dy):
            half_width = rect.width() / 2
            half_height = rect.height() / 2
            scales = []
            if dx != 0:
                scales.append(half_width / abs(dx))
            if dy != 0:
                scales.append(half_height / abs(dy))
            scale = min(scales)
            return QPointF(center.x() + dx * scale, center.y() + dy * scale)

        start = boundary_point(start_node.rect, start_center, dx, dy)
        end = boundary_point(end_node.rect, end_center, -dx, -dy)
        path = QPainterPath()
        path.moveTo(start)
        path.lineTo(end)
        return path
    
    def connection_path(self, id_map, connection, straight=False):
        ''' Returns the path of the connection, to be painted or check if it's pressed'''

        start_node = None
        for n in connection.parent.children:
            for m in n.children:
                if m.id == connection.start_id:
                    start_node = n
                    
        end_node = None
        for n in connection.parent.children:
            for m in n.children:
                if m.id == connection.end_id:
                    end_node = n
                    
        # 2. Calculate P1 (Start Point)
        if start_node:
            # Anchor to the center of the boundary port on the subsystem frame
            p1 = self.calculate_child_port_edge(start_node, connection.start_id, "OUT")
        else:
            # Anchor to the right edge of a child node
            port = id_map.get(connection.start_id)
            if port:
                p1 = QPointF(port.rect.x()+port.rect.width(), port.rect.y()+port.rect.height()/2)
            else:
                p1 = None

        # 3. Calculate P2 (End Point)
        if end_node:
            p2 = self.calculate_child_port_edge(end_node, connection.end_id, "IN")
        else:
            # Anchor to the left edge of a child node
            port = id_map.get(connection.end_id)
            if port:
                p2 = QPointF(port.rect.x(), port.rect.y()+port.rect.height()/2)
            else:
                p2 = None

        if p1 is None or p2 is None:
            return None

        # 4. Create Cubic Bezier for S-curves
        dist = abs(p2.x() - p1.x()) * 0.5
        cp1 = QPointF(p1.x() + dist, p1.y())
        cp2 = QPointF(p2.x() - dist, p2.y())

        path = QPainterPath()
        path.moveTo(p1)
        if straight:
            path.lineTo(QPointF(p1.x() + dist, p1.y()))
            path.lineTo(QPointF(p1.x() + dist, p2.y()))
            path.lineTo(p2)
        else:
            path.cubicTo(cp1, cp2, p2)
        
        return path

    def get_port_center_by_id(self, node, port_id):
        """Helper to find the center of a specific port node."""
        for child in node.children:
            if child.id == port_id:
                return child.rect.center()
        return node.rect.center()

    def draw_transitions(self, painter, id_map, transitions, show_actions=None):
        painter.save()
        color = Qt.GlobalColor.blue
        color = self.theme.get_pen("Transition", False).color()
        
        for tr in transitions:
            path, cp, p_edge = self.transition_path(id_map, tr)
            
            if (path==None):
                print("Path is None for transition:", tr.label)
                continue
            else:
                # 4. Draw the Bezier Curve to the EDGE, not the center
                is_sel = tr in self.selected_relations
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(color, 5.0 if is_sel else 1.5))
                painter.drawPath(path)
                
                # 5. Draw Arrowhead at the EDGE
                angle = math.atan2(p_edge.y() - cp.y(), p_edge.x() - cp.x())
                sz = 12
                ap1 = p_edge - QPointF(sz * math.cos(angle - math.pi/6), sz * math.sin(angle - math.pi/6))
                ap2 = p_edge - QPointF(sz * math.cos(angle + math.pi/6), sz * math.sin(angle + math.pi/6))
                painter.setBrush(color) 
                painter.drawPolygon(QPolygonF([p_edge, ap1, ap2]))
                                
                # 6. Draw Labels
                font_metrics = painter.fontMetrics()
                text_lines = self.transition_text_lines(tr, show_actions)
                text_rect = QRectF(cp.x(), cp.y() - font_metrics.ascent(),
                                max(font_metrics.horizontalAdvance(line) for line in text_lines) + 5,
                                len(text_lines) * font_metrics.lineSpacing())
                painter.drawText(text_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                                "\n".join(text_lines))
                
        painter.restore()        

    def draw_connections(self, painter, id_map, connections):
        painter.save()
        painter.setBrush(Qt.BrushStyle.NoBrush)
        straight_conn = self.theme.get_bool("Connection", "straight")

        for conn in connections:
            path = self.connection_path(id_map, conn, straight=straight_conn)
            if path is not None:
                is_sel = conn in self.selected_relations
                painter.setPen(self.theme.get_pen("Connection", is_sel))
                painter.drawPath(path)
        painter.restore()        

    def draw_links(self, painter, id_map, links):
        painter.save()
        painter.setBrush(Qt.BrushStyle.NoBrush)

        for link in links:
            path = self.link_path(id_map, link)
            if path is not None:
                is_sel = link in self.selected_relations
                painter.setPen(self.theme.get_pen("Link", is_sel))
                painter.drawPath(path)
        painter.restore()        

    def open_transition_dialog(self, transition):
            dialog = TransitionPropertiesDialog(transition, self)
            if dialog.exec():
                data = dialog.get_data()
                transition.label = data["label"]
                transition.condition = data["condition"]
                transition.action = data["action"]
                transition.start_id = data["start_id"]
                transition.end_id = data["end_id"]
                transition.description = data["description"]

                self.status_callback(f"Updated transition: {transition.label}")
                self.update()
                self.structure_changed.emit()
            
    def open_properties_dialog(self, node):
        dialog = NodePropertiesDialog(node)
        if dialog.exec():
            data = dialog.get_data()
            if data["linked_requirements"] != getattr(node, "linked_requirements", []):
                self.save_snapshot()
            node.label = data["label"]
            node.description = data["description"]
            node.calculator = data["calc"]
            node.linked_requirements = data["linked_requirements"]
            # Update Attributes
            node.attributes = [ec.Attribute(name, value) for name, value in data["attributes"]]
            
            if node.n_type == "Process":
                node.action = data["action"]
            elif node.n_type == "State":
                node.action = data["action"]
                node.initial = data["initial"]
                node.init_action = data["init_action"]
            elif node.n_type in {"Register", "Port"}:
                node.value = data["value"]
                node.n_class = data["class"]
            self.status_callback(f"Updated properties for {node.label}")
            self.update()
            self.structure_changed.emit()

    def paintEvent(self, event):
        painter = QPainter(self)
        # QWidget painting can fail to activate during teardown/re-entrant updates. In that case, do not issue drawing calls on an inactive painter.
        if not painter.isActive():
            return
        
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), self.theme.get_color("Global", "bg_color")) # Clean white canvas

        # 1. Build a local ID map of active elements for transition lookup
        id_map = {node.id: node for node in self.active_list}

        self.update_breadcrumb()

        # --- APPLY ZOOM ---
        painter.save() # Save the state to restore it later if needed
        painter.scale(self.zoom, self.zoom)
        painter.translate(self.pan)

        #paint markers
        painter.drawLine(0,0,20,0)
        painter.drawLine(0,0,0,20)
        painter.drawLine(MAX_CANVAS_SIZE_X,0,MAX_CANVAS_SIZE_X,20)
        painter.drawLine(MAX_CANVAS_SIZE_X,0,MAX_CANVAS_SIZE_X-20,0)
        painter.drawLine(0,MAX_CANVAS_SIZE_Y,20,MAX_CANVAS_SIZE_Y)
        painter.drawLine(0,MAX_CANVAS_SIZE_Y,0,MAX_CANVAS_SIZE_Y-20)
        painter.drawLine(MAX_CANVAS_SIZE_X,MAX_CANVAS_SIZE_Y,MAX_CANVAS_SIZE_X-20,MAX_CANVAS_SIZE_Y)
        painter.drawLine(MAX_CANVAS_SIZE_X,MAX_CANVAS_SIZE_Y,MAX_CANVAS_SIZE_X,MAX_CANVAS_SIZE_Y-20)

        # Use localized lists from the current_parent node
        if self.current_parent is not None:
            self.draw_transitions(painter, id_map, self.current_parent.transitions)
            self.draw_connections(painter, id_map, self.current_parent.connections)
            self.draw_links(painter, id_map, self.current_parent.links)
        self.draw_diagram(painter, self.current_parent, False)

        # --- DRAW RUBBER-BAND SELECTION RECTANGLE ---
        if self.is_selecting_box:
            select_rect = QRectF(self.selection_rect_start, self.selection_rect_current).normalized()
            painter.save()
            
            # Soft blue fill and border
            fill_color = QColor(59, 130, 246, 40)   # Translucent soft blue
            border_color = QColor(37, 99, 235, 200) # Soft blue outline
            
            painter.setBrush(QBrush(fill_color))
            painter.setPen(QPen(border_color, 1.0, Qt.PenStyle.DashLine))
            painter.drawRect(select_rect)
            
            painter.restore()

        painter.restore() # Restores zoom/pan state

    def mousePressEvent(self, event):
        current_raw_pos = event.position()
        pos = current_raw_pos / self.zoom - self.pan
        self.last_drag_pos = pos
        self.drag_remainder = QPointF(0.0, 0.0)

        # Detect selection modifier (Shift or Ctrl)
        multi_select = bool(event.modifiers() & (Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.ControlModifier))
        id_map = {node.id: node for node in self.active_list}

        # --- 1. RESIZE HANDLES CHECK (Must run FIRST before node body check) ---
        if self.selected_node_index is not None and self.selected_node_index < len(self.active_list):
            node = self.active_list[self.selected_node_index]
            if getattr(node, 'n_type', '') != "Port":
                for name, handle_rect in node.get_handles(HANDLE_SIZE).items():
                    if handle_rect.contains(pos):
                        self.is_resizing = True
                        self.active_handle = name
                        return

        # --- 2. Transition Creation Mode ---
        if self.transition_mode:
            for node in self.active_list:
                if node.n_type == "State" and node.rect.contains(pos):
                    if not self.first_port_data:
                        self.first_port_data = node.id
                        self.status_callback(f"Source: {node.label}. Click the target state.")
                    else:
                        new_tr = ec.Transition(self.first_port_data, node.id, "transition", self.current_parent)
                        source_node = id_map.get(self.first_port_data)
                        if source_node:
                            p1 = source_node.rect.center()
                            p2 = node.rect.center()
                            new_tr.pivot_point = QPointF((p1.x() + p2.x()) / 2.0, (p1.y() + p2.y()) / 2.0)
                            
                        new_tr.add_to_parent()
                        self.status_callback(f"Transition created: {node.label}")
                        self.transition_mode = False
                        self.first_port_data = None
                    self.update()
                    self.structure_changed.emit()
                    return

        # --- 3. Connection Creation Mode ---
        if self.connection_mode:
            port = self.get_port_at_pos(pos) 
            if port:
                if not self.first_port:
                    self.first_port = port.id
                    self.status_callback(f"Source: {port.parent.label} : {port.label}. Click target port.")
                else:
                    if self.first_port == port.id:
                        self.status_callback("Cannot connect a port to itself.")
                    else:
                        new_conn = ec.Connection(self.first_port, port.id, self.current_parent)
                        new_conn.add_to_parent()
                        self.status_callback(f"Connected to {port.parent.label} Port {port.label}")
                        self.connection_mode = False
                        self.first_port = None
                self.update()
                self.structure_changed.emit()
                return

        # --- 3.1 Link Creation Mode ---
        if self.link_mode:
            node_selected = self.get_node_at_pos(pos)
            if node_selected is None:
                return
        
            if self.first_node is None:
                #first node already selected, now select the second node
                self.first_node = node_selected
                self.status_callback(f"Source: {node_selected.label}. Click target port")
            else:
                # Create a link (connection) between first_node and second_node
                second_node = node_selected
                new_link = ec.Link(self.first_node.id, second_node.id, "link", self.current_parent)
                new_link.add_to_parent()
                self.status_callback(f"Linked {self.first_node.label} to {second_node.label}")
                self.link_mode = False
                self.first_node = None
                self.update()
                self.structure_changed.emit()
                return

        # --- 4. Canvas Panning (Ctrl + Right or Left Click) ---
        # activate condition event.button() == Qt.MouseButton.RightButton if right click only
        if (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            self.is_panning = True
            self.last_mouse_pos = current_raw_pos
            return

        # --- 5. NODE SELECTION & PROPERTIES (Left & Right Click) ---
        for i in reversed(range(len(self.active_list))):
            if self.active_list[i].rect.contains(pos):
                target_node = self.active_list[i]

                # Right Click -> Select and Open Properties Dialog
                if event.button() == Qt.MouseButton.RightButton:
                    if i not in self.selected_indices:
                        self.selected_indices = [i]
                        self.selected_relations.clear()
                    self.sync_primary_selections()
                    self.open_properties_dialog(target_node)
                    self.update()
                    return

                # Left Click -> Multi / Single Select & Drag
                elif event.button() == Qt.MouseButton.LeftButton:
                    if multi_select:
                        if i in self.selected_indices:
                            self.selected_indices.remove(i)
                        else:
                            self.selected_indices.append(i)
                    else:
                        if i not in self.selected_indices:
                            self.selected_indices = [i]
                            self.selected_relations.clear()

                    self.sync_primary_selections()
                    self.is_dragging = True
                    self.update()
                    self.structure_changed.emit()
                    return

        # --- 6. RELATION SELECTION & PROPERTIES ---
        relation = self.get_relation_at_pos(pos, id_map)
        if relation:
            if (
                isinstance(relation, ec.Transition)
                and event.button() == Qt.MouseButton.RightButton
            ):
                self.select_relation(relation)
                self.open_transition_dialog(relation)
            else:
                self.select_relation(relation, multi_select)
                if (
                    isinstance(relation, ec.Transition)
                    and event.button() == Qt.MouseButton.LeftButton
                ):
                    if len(self.selected_relations) == 1 and not self.selected_indices:
                        self.is_moving_pivot = True
                    else:
                        self.is_dragging = True
            self.update()
            return

        # --- 9. BACKGROUND CLICK / START RUBBER-BAND SELECTION ---
        if not multi_select:
            self.clear_selections()

        if event.button() == Qt.MouseButton.LeftButton:
            self.is_selecting_box = True
            self.selection_rect_start = pos
            self.selection_rect_current = pos
            if multi_select:
                self.initial_box_indices = list(self.selected_indices)
                self.initial_box_relations = list(self.selected_relations)
            else:
                self.initial_box_indices = []
                self.initial_box_relations = []

        self.update()

    def mouseReleaseEvent(self, event):
        self.is_dragging = self.is_resizing = self.is_panning = self.is_moving_pivot = self.is_selecting_box = False
        self.update()

    def mouseMoveEvent(self, event):
        current_raw_pos = event.position()
        pos = current_raw_pos / self.zoom - self.pan
        delta = pos - self.last_drag_pos

        # 1. Resizing (Priority over dragging)
        if self.is_resizing and self.selected_node_index is not None and self.selected_node_index < len(self.active_list):
            target_node = self.active_list[self.selected_node_index]
            if getattr(target_node, 'n_type', '') != "Port":
                target_rect = target_node.rect
                new_left = target_rect.left()
                new_right = target_rect.right()
                new_top = target_rect.top()
                new_bottom = target_rect.bottom()
                resize_delta = self.get_drag_delta(delta)

                if "right" in self.active_handle:
                    proposed_right = (
                        target_rect.right() + resize_delta.x()
                        if self.move_in_steps else pos.x()
                    )
                    new_right = max(proposed_right, target_rect.left() + MIN_OBJECT_SIZE)
                if "left" in self.active_handle:
                    proposed_left = (
                        target_rect.left() + resize_delta.x()
                        if self.move_in_steps else pos.x()
                    )
                    new_left = min(proposed_left, target_rect.right() - MIN_OBJECT_SIZE)
                if "bottom" in self.active_handle:
                    proposed_bottom = (
                        target_rect.bottom() + resize_delta.y()
                        if self.move_in_steps else pos.y()
                    )
                    new_bottom = max(proposed_bottom, target_rect.top() + MIN_OBJECT_SIZE)
                if "top" in self.active_handle:
                    proposed_top = (
                        target_rect.top() + resize_delta.y()
                        if self.move_in_steps else pos.y()
                    )
                    new_top = min(proposed_top, target_rect.bottom() - MIN_OBJECT_SIZE)

                target_rect.setLeft(new_left)
                target_rect.setRight(new_right)
                target_rect.setTop(new_top)
                target_rect.setBottom(new_bottom)
                self.last_drag_pos = pos
                self.update()
                self.modified = True
                return

        # 2. Transition Pivot Moving
        elif self.is_moving_pivot and isinstance(self.selected_relation, ec.Transition):
            if self.move_in_steps:
                self.selected_relation.pivot_point += self.get_drag_delta(delta)
                self.last_drag_pos = pos
            else:
                self.selected_relation.pivot_point = pos
            self.modified = True
            self.update()
            return

        # 3. Group / Single Node Dragging
        elif self.is_dragging:
            drag_delta = self.get_drag_delta(delta)
            for idx in self.selected_indices:
                if idx < len(self.active_list):
                    self.active_list[idx].rect.translate(drag_delta.x(), drag_delta.y())

            for relation in self.selected_relations:
                if isinstance(relation, ec.Transition):
                    relation.pivot_point += drag_delta

            self.last_drag_pos = pos
            self.update()
            self.modified = True
            return

        # 4. Canvas Panning
        elif self.is_panning:
            raw_delta = current_raw_pos - self.last_mouse_pos
            self.pan += raw_delta / self.zoom
            self.last_mouse_pos = current_raw_pos
            self.update()
            return

        # 5. Rubber-Band Box Selection Dragging
        elif self.is_selecting_box:
            self.selection_rect_current = pos
            select_rect = QRectF(self.selection_rect_start, self.selection_rect_current).normalized()

            new_indices = set(self.initial_box_indices)
            new_relations = set(self.initial_box_relations)

            id_map = {node.id: node for node in self.active_list}

            for i, node in enumerate(self.active_list):
                if select_rect.intersects(node.rect) or select_rect.contains(node.rect):
                    new_indices.add(i)

            if self.current_parent:
                for relation in self.current_parent.iter_relations():
                    if isinstance(relation, ec.Transition):
                        text_rect = self.transition_text_rect(id_map, relation)
                        if select_rect.contains(relation.pivot_point) or (
                            text_rect and select_rect.intersects(text_rect)
                        ):
                            new_relations.add(relation)
                    elif isinstance(relation, ec.Connection):
                        path = self.connection_path(id_map, relation)
                        if path and path.intersects(select_rect):
                            new_relations.add(relation)
                    elif isinstance(relation, ec.Link):
                        path = self.link_path(id_map, relation)
                        if path and path.intersects(select_rect):
                            new_relations.add(relation)

            self.selected_indices = list(new_indices)
            self.selected_relations = list(new_relations)
            self.sync_primary_selections()

            self.update()
            return
            
    def mouseDoubleClickEvent(self, event):
        current_raw_pos = event.position()
        pos = current_raw_pos / self.zoom - self.pan

        for i in reversed(range(len(self.active_list))):
            if self.active_list[i].rect.contains(pos):
                self.current_parent = self.active_list[i]
                self.selected_node_index = None
                # @restore zoom and pan to default when entering a node
                self.zoom = 1.0
                self.pan = QPointF(0, 0)
                self.status_callback(f"Entered: {self.current_parent.label}")
                self.clear_selections()
                self.update()
                break

    def wheelEvent(self, event):
        angle = event.angleDelta().y()
        if angle > 0:
            self.zoom_at(1.1, event.position())
        elif angle < 0:
            self.zoom_at(1.0 / 1.1, event.position())
        self.status_callback(f"Zoom{self.zoom}")
        self.update()

    def add_process(self):
        self.save_snapshot() # Capture state BEFORE addition for Undo/Redo functionality
        #get current pointer position to create process at that position
        current_pos = self.mapFromGlobal(QCursor.pos()) / self.zoom 

        rect = QRectF(current_pos.x()- self.pan.x(), current_pos.y()- self.pan.y(), 120, 80)
        new_node = ec.Process(rect, f"Proc_{len(self.active_list)}", self.current_parent)
        self.active_list.append(new_node)
        self.status_callback(f"Created {new_node.label}")
        self.update()
        self.structure_changed.emit()

    def add_state(self):
        self.save_snapshot() # Capture state BEFORE addition for Undo/Redo functionality
        # Check if we are actually inside a node (the "opened" node)
        if self.current_parent is None:
            self.status_callback("Cannot add a state to the Home level. Enter a node first.")
            return

        # Create the state at a default position within the local coordinates
        current_pos = self.mapFromGlobal(QCursor.pos()) / self.zoom
        rect = QRectF(current_pos.x()- self.pan.x(), current_pos.y()- self.pan.y(), 180, 100)
        
        # Pass self.current_parent as the parent of this new state
        new_state = ec.State(rect, f"State_{len(self.active_list)}", self.current_parent)
        
        # Add to the list and update the UI
        self.current_parent.children.append(new_state)
        self.status_callback(f"Created {new_state.label} inside {self.current_parent.label}")
        self.update()
        self.structure_changed.emit()
        
    def add_textnote(self):
        self.save_snapshot() # Capture state BEFORE addition for Undo/Redo functionality
        #get current pointer position to create text note at that position
        current_pos = self.mapFromGlobal(QCursor.pos()) / self.zoom
        rect = QRectF(current_pos.x()- self.pan.x(), current_pos.y()- self.pan.y(), 120, 80)

        new_node = ec.Text(rect, f"TextNote_{len(self.active_list)}", self.current_parent)
        new_node.description = "New Text Note"
        self.active_list.append(new_node)
        self.status_callback(f"Created {new_node.label}")
        self.update()
        self.structure_changed.emit()

    def add_requirement(self):
        self.save_snapshot() # Capture state BEFORE addition for Undo/Redo functionality
        #get current pointer position to create text note at that position
        current_pos = self.mapFromGlobal(QCursor.pos()) / self.zoom
        rect = QRectF(current_pos.x()- self.pan.x(), current_pos.y()- self.pan.y(), 240, 25)

        new_node = ec.Requirement(rect, f"Requirement_{len(self.active_list)}", self.current_parent)
        self.active_list.append(new_node)
        self.status_callback(f"Created {new_node.label}")
        self.update()
        self.structure_changed.emit()

    def add_svg(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open SVG file", "", "SVG (*.svg)")
        if not path:
            return

        self.save_snapshot() # Capture state BEFORE addition for Undo/Redo functionality
        current_pos = self.mapFromGlobal(QCursor.pos()) / self.zoom
        rect = QRectF(current_pos.x()- self.pan.x(), current_pos.y()- self.pan.y(), 120, 80)
        file_name = os.path.basename(path)
        new_node = ec.SvgNode(rect, file_name, self.current_parent, path)
        self.active_list.append(new_node)
        self.status_callback(f"Created {new_node.label}")
        self.update()
        self.structure_changed.emit()

    def add_in_port(self):
        self.save_snapshot() # Capture state BEFORE addition for Undo/Redo functionality
        # Check if we are actually inside a node (the "opened" node)
        if self.current_parent is None:
            self.status_callback("Cannot add a port to the Home level. Enter a node first.")
            return
        
        # Create the port at a default position within the local coordinates
        current_pos = self.mapFromGlobal(QCursor.pos()) / self.zoom
        rect = QRectF(current_pos.x()- self.pan.x(), current_pos.y()- self.pan.y(), 180, 100)

        new_port = ec.Port(rect, f"Input{len(self.active_list)}", self.current_parent, "IN", "0")
        
        # Add to the list and update the UI
        self.current_parent.children.append(new_port)
        self.status_callback(f"Created {new_port.label} inside {self.current_parent.label}")
        self.update()
        self.structure_changed.emit()
        
    def add_out_port(self):
        self.save_snapshot() # Capture state BEFORE addition for Undo/Redo functionality
        # Check if we are actually inside a node (the "opened" node)
        if self.current_parent is None:
            self.status_callback("Cannot add a port to the Home level. Enter a node first.")
            return
        
        # Create the port at a default position within the local coordinates
        current_pos = self.mapFromGlobal(QCursor.pos()) / self.zoom
        rect = QRectF(current_pos.x()- self.pan.x(), current_pos.y()- self.pan.y(), 180, 100)

        new_port = ec.Port(rect, f"Output{len(self.active_list)}", self.current_parent, "OUT", "0")
        
        # Add to the list and update the UI
        self.current_parent.children.append(new_port)
        self.status_callback(f"Created {new_port.label} inside {self.current_parent.label}")
        self.update()
        self.structure_changed.emit()

    def add_register(self):
        self.save_snapshot() # Capture state BEFORE addition for Undo/Redo functionality
        # Check if we are actually inside a node (the "opened" node)
        if self.current_parent is None:
            self.status_callback("Cannot add a register to the Home level. Enter a node first.")
            return
        
        # Create the port at a default position within the local coordinates
        current_pos = self.mapFromGlobal(QCursor.pos()) / self.zoom
        rect = QRectF(current_pos.x()- self.pan.x(), current_pos.y()- self.pan.y(), 180, 100)

        new_reg = ec.Register(rect, f"Register{len(self.active_list)}", self.current_parent, "0")
        
        # Add to the list and update the UI
        self.current_parent.children.append(new_reg)
        self.status_callback(f"Created {new_reg.label} inside {self.current_parent.label}")
        self.update()
        self.structure_changed.emit()

    def add_transition(self):
        self.save_snapshot() # Capture state BEFORE addition for Undo/Redo functionality
        # Enters the mode to create a transition between two states
        # Ensure we are inside a node where states exist
        if self.current_parent is None:
            self.status_callback("Transitions can only be added inside a Node/Process.")
            return

        self.transition_mode = True
        self.connection_mode = False
        self.link_mode = False
        self.first_port_data = None # Reset partial selection
        self.status_callback("Transition Mode: Click the source state.")

    def add_connection(self):
        self.save_snapshot() # Capture state BEFORE addition for Undo/Redo functionality
        self.connection_mode = True
        self.link_mode = False
        self.transition_mode = False
        self.first_port_data = None
        self.status_callback("Connection Mode: Click the start port of a node.")

    def add_link(self):
        self.save_snapshot() # Capture state BEFORE addition for Undo/Redo functionality
        self.link_mode = True
        self.connection_mode = False
        self.transition_mode = False
        self.first_port_data = None # This will now store (node_id, port_idx)
        self.status_callback("Link Mode: Click the start node.")
    
    def copy_img(self):
        """Renders the current canvas view to a pixmap and copies it to the clipboard."""
        bbox = self.current_parent.get_children_bounding_box()
        margin = 10
        export_rect = bbox.adjusted(-margin, -margin, margin, margin)
        # 1. Create a QPixmap the size of the canvas
        #pixmap = QPixmap(self.size())
        pixmap = QPixmap(int(export_rect.width()), int(export_rect.height()))
        pixmap.fill(Qt.GlobalColor.white) # Ensure a clean background

        # 2. Use a QPainter to draw the current state into the pixmap
        painter = QPainter(pixmap)
        # Apply the same render hints used in paintEvent
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # 5. Shift the painter so the top-left of the bbox aligns with (0,0) of the pixmap
        painter.translate(-export_rect.topLeft())
        
        # 3. Manually call the drawing logic
        # We simulate a paint event by calling the same sub-functions
        id_map = {node.id: node for node in self.active_list}
        
        painter.save()
        painter.scale(1,1)
        self.draw_transitions(painter, id_map, self.current_parent.transitions)
        self.draw_diagram(painter, self.current_parent, False)
        self.draw_connections(painter, id_map, self.current_parent.connections)
        painter.restore()
        painter.end()

        # 4. Push to Clipboard
        clipboard = QApplication.clipboard()
        clipboard.setPixmap(pixmap)
        
        self.status_callback("Canvas copied to clipboard as image.")
        
    def copy(self):
        nodes_to_copy = [
            self.active_list[i]
            for i in self.selected_indices
            if i < len(self.active_list)
        ]

        if not nodes_to_copy and not self.selected_relations:
            self.status_callback("Nothing selected to copy.")
            return

        selection = {
            "nodes": nodes_to_copy,
            "relations": self.selected_relations
        }
        memo = {id(self.current_parent): self.current_parent} if self.current_parent else {}
        self.clipboard = copy.deepcopy(selection, memo)
        self.status_callback(f"Copied selection.")

    def paste(self):
        if not hasattr(self, 'clipboard') or not self.clipboard:
            return

        self.save_snapshot()
        memo = {}
        for item in self.clipboard.get("nodes", []):
            if item.parent is not None:
                memo[id(item.parent)] = item.parent
        for item in self.clipboard.get("relations", []):
            if item.parent is not None:
                memo[id(item.parent)] = item.parent
        clip = copy.deepcopy(self.clipboard, memo)
        id_map = {}

        # 1. Regenerate UUIDs for all nodes and child ports/states
        def regenerate_ids(node):
            old_id = node.id
            new_id = str(uuid.uuid4())
            id_map[old_id] = new_id
            node.id = new_id
            node.parent = self.current_parent
            for child in node.children:
                regenerate_ids(child)

        for node in clip.get("nodes", []):
            regenerate_ids(node)

        def repair_nested_relations(node):
            for relation in node.iter_relations():
                relation.start_id = id_map.get(relation.start_id, relation.start_id)
                relation.end_id = id_map.get(relation.end_id, relation.end_id)
                relation.parent = node
            for child in node.children:
                repair_nested_relations(child)

        def repair_linked_requirements(node):
            node.linked_requirements = [
                id_map.get(requirement_id, requirement_id)
                for requirement_id in getattr(node, "linked_requirements", [])
            ]
            for child in node.children:
                repair_linked_requirements(child)

        for node in clip.get("nodes", []):
            repair_nested_relations(node)
            repair_linked_requirements(node)

        # 2. Repair internal links and paste items
        pasted_node_indices = []
        for node in clip.get("nodes", []):
            node.rect.translate(25, 25)
            #node.label += " (copy)"
            self.active_list.append(node)
            pasted_node_indices.append(len(self.active_list) - 1)

        pasted_relations = []
        for relation in clip.get("relations", []):
            relation.start_id = id_map.get(relation.start_id, relation.start_id)
            relation.end_id = id_map.get(relation.end_id, relation.end_id)
            relation.add_to_parent(self.current_parent)
            if hasattr(relation, "pivot_point"):
                relation.pivot_point += QPointF(25, 25)
            pasted_relations.append(relation)

        # 3. Select the newly pasted group
        self.selected_indices = pasted_node_indices
        self.selected_relations = pasted_relations
        self.sync_primary_selections()

        self.update()
        self.structure_changed.emit()

    def cut(self):
        self.copy()
        self.delete()
        self.update()
        self.structure_changed.emit()

    def delete_connection_recursively(self, node, id):
        #print(f"checking {id} in {node.id}")
        for c in list(node.iter_relations(ec.Connection)):
            if c.start_id==id or c.end_id==id:
                #print(f"removed connection {c}")
                c.remove_from_parent()
        for n in node.children:
            self.delete_connection_recursively(n, id)

    def delete(self):
        has_changes = False

        # 1. Delete selected nodes (iterating in reverse so indices stay valid)
        if self.selected_indices:
            self.save_snapshot()
            has_changes = True
            for i in sorted(set(self.selected_indices), reverse=True):
                if i < len(self.active_list):
                    removed = self.active_list.pop(i)
                    removed_requirement_ids = {
                        node.id for node in iter_diagram_nodes(removed)
                        if node.n_type == "Requirement"
                    }
                    if removed_requirement_ids:
                        for node in iter_diagram_nodes(self.root_container):
                            node.linked_requirements = [
                                requirement_id
                                for requirement_id in getattr(node, "linked_requirements", [])
                                if requirement_id not in removed_requirement_ids
                            ]
                    # Clean up orphaned transitions and connections and links referencing removed node
                    if self.current_parent:
                        ids_to_delete = [removed.id] + [c.id for c in removed.children]
                        for relation in list(self.current_parent.iter_relations()):
                            endpoint_ids = (
                                {removed.id}
                                if isinstance(relation, ec.Transition)
                                else ids_to_delete
                            )
                            if (
                                relation.start_id in endpoint_ids
                                or relation.end_id in endpoint_ids
                            ):
                                relation.remove_from_parent()
            self.selected_indices.clear()

        if self.selected_relations:
            if not has_changes:
                self.save_snapshot()
                has_changes = True
            for relation in list(self.selected_relations):
                if (
                    self.current_parent
                    and relation in self.current_parent.iter_relations()
                ):
                    relation.remove_from_parent()
            self.selected_relations.clear()

        if has_changes:
            self.clear_selections()
            self.update()
            self.structure_changed.emit()

    def connection_node(self):
        if self.selected_node_index is not None:
            self.update()
            #to-do: add a new connection

    def go_back(self):
        if self.current_parent and self.current_parent is not self.root_container:
            old_name = self.current_parent.label
            self.current_parent = self.current_parent.parent
            self.selected_node_index = None
            # @restore zoom and pan to default when going back
            self.zoom = 1.0
            self.pan = QPointF(0, 0)
            self.status_callback(f"Left {old_name}")
            self.clear_selections()
            self.update()

    def zoom_at(self, factor, focus_pos=None):
        """Zooms by a given factor keeping focus_pos (screen coords) fixed in place."""
        if focus_pos is None:
            # Default to center of canvas widget if no focus position is given
            focus_pos = QPointF(self.width() / 2.0, self.height() / 2.0)

        # 1. World position under the pointer BEFORE zooming
        world_pos_before = focus_pos / self.zoom - self.pan

        # 2. Update the zoom level
        self.zoom *= factor
        self.zoom = max(self.zoom, ZOOM_MIN)
        self.zoom = min(self.zoom, ZOOM_MAX)

        # 3. Adjust pan so world_pos_before stays anchored under focus_pos
        self.pan = focus_pos / self.zoom - world_pos_before

        self.status_callback(f"Zoom: {self.zoom:.2f}")
        self.update()

class RemoteConnectWorker(QThread):
    connected = pyqtSignal(object, object)
    failed = pyqtSignal(str)

    def __init__(self, server_url, name):
        super().__init__()
        self.server_url = server_url
        self.name = name

    def run(self):
        client = None
        try:
            client = RemoteClientSession(
                self.server_url,
                timeout=65,
            )
            client.connect(self.name)
            model = client.get_model()
            self.connected.emit(client, model)
        except RemoteError as exc:
            if client is not None:
                try:
                    client.disconnect()
                except RemoteError:
                    pass
            self.failed.emit(str(exc))


class RemoteCommandWorker(QThread):
    completed = pyqtSignal(object, object, object)

    def __init__(self, client, command, expected_revision, xml=None):
        super().__init__()
        self.client = client
        self.command = command
        self.expected_revision = expected_revision
        self.xml = xml

    def run(self):
        try:
            if self.command == "poll":
                result = self.client.get_model()
            else:
                result = self.client.command(
                    self.command,
                    self.expected_revision,
                    self.xml,
                )
            self.completed.emit(self.command, result, None)
        except RemoteError as exc:
            self.completed.emit(self.command, None, exc)

class MainWindow(QMainWindow):

    # Inside MainWindow.__init__ around line 580
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"EdiPro {VERSION} Diagram Editor")
        self.resize(1100, 800)
        self.path = ""
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        # --- UI Layout with QSplitter ---
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        # Create the splitter
        self.splitter = QSplitter(Qt.Orientation.Horizontal)

        # --- 1. LEFT SIDEBAR: Diagram Tree Panel ---
        self.tree_panel = QWidget()
        self.tree_panel.setVisible(False)  # Hidden by default, toggled with Ctrl+T
        self.tree_panel.setMinimumWidth(155)
        self.tree_panel.setMaximumWidth(230)
        left_layout = QVBoxLayout(self.tree_panel)
        left_layout.setContentsMargins(6, 6, 6, 6)
        left_layout.setSpacing(5)
        left_layout.addWidget(QLabel("<b>Diagram Structure</b>"))

        tree_controls_layout = QHBoxLayout()
        tree_controls_layout.setSpacing(3)
        self.btn_tree_up = QToolButton()
        self.btn_tree_up.setText("↑")
        self.btn_tree_up.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.btn_tree_up.setToolTip("Move selected item up")
        self.btn_tree_up.setAccessibleName("Move selected item up")
        self.btn_tree_up.setAutoRaise(True)
        self.btn_tree_up.setFixedSize(28, 26)
        self.btn_tree_up.clicked.connect(self.move_tree_item_up)
        self.btn_tree_down = QToolButton()
        self.btn_tree_down.setText("↓")
        self.btn_tree_down.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.btn_tree_down.setToolTip("Move selected item down")
        self.btn_tree_down.setAccessibleName("Move selected item down")
        self.btn_tree_down.setAutoRaise(True)
        self.btn_tree_down.setFixedSize(28, 26)
        self.btn_tree_down.clicked.connect(self.move_tree_item_down)
        tree_controls_layout.addWidget(self.btn_tree_up)
        tree_controls_layout.addWidget(self.btn_tree_down)
        tree_controls_layout.addStretch()

        filt_layout = QHBoxLayout()
        filt_layout.setSpacing(4)
        self.filt_combo = QComboBox()
        self.filt_text = QLabel("Filter:")
        filt_layout.addWidget(self.filt_text)
        self.filt_combo.addItem("All items", None)
        self.filt_combo.addItem("Processes & States", "Processes&States")
        self.filt_combo.setMinimumContentsLength(10)
        self.filt_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.filt_combo.setToolTip("Filter the diagram tree")
        self.filt_combo.currentIndexChanged.connect(self.apply_tree_filter)
        filt_layout.addWidget(self.filt_combo, 1)

        self.btn_collapse_all = QToolButton()
        self.btn_collapse_all.setText("−")
        self.btn_collapse_all.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.btn_collapse_all.setToolTip("Collapse all tree items")
        self.btn_collapse_all.setAccessibleName("Collapse all tree items")
        self.btn_collapse_all.setAutoRaise(True)
        self.btn_collapse_all.setFixedSize(28, 26)
        self.btn_collapse_all.clicked.connect(self.collapse_all_tree_items)
        self.btn_expand_all = QToolButton()
        self.btn_expand_all.setText("+")
        self.btn_expand_all.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.btn_expand_all.setToolTip("Expand all tree items")
        self.btn_expand_all.setAccessibleName("Expand all tree items")
        self.btn_expand_all.setAutoRaise(True)
        self.btn_expand_all.setFixedSize(28, 26)
        self.btn_expand_all.clicked.connect(self.expand_all_tree_items)
        tree_controls_layout.addWidget(self.btn_collapse_all)
        tree_controls_layout.addWidget(self.btn_expand_all)
        left_layout.addLayout(tree_controls_layout)
        left_layout.addLayout(filt_layout)

        self.tree_view = QTreeView()
        self.tree_view.setHeaderHidden(True)
        self.tree_view.setIndentation(14)
        self.tree_view.setUniformRowHeights(True)
        self.tree_model = QStandardItemModel()
        self.tree_view.setModel(self.tree_model)
        self.tree_view.clicked.connect(self.on_tree_node_selected)
        self.tree_view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree_view.customContextMenuRequested.connect(self.on_tree_context_menu)
        left_layout.addWidget(self.tree_view)

        # --- 2. RIGHT SIDEBAR: Library Panel ---
        self.sidebar = QWidget()
        self.sidebar.setVisible(False)

        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.addWidget(QLabel("<b>Library</b>"))

        self.library_combo = QComboBox()
        self.library_combo.currentIndexChanged.connect(self.load_library)
        sidebar_layout.addWidget(self.library_combo)

        self.library_list = QListWidget()
        sidebar_layout.addWidget(self.library_list)
        
        self.btn_insert = QPushButton("Insert to Diagram")
        self.btn_insert.clicked.connect(self.insert_from_library)
        sidebar_layout.addWidget(self.btn_insert)
        
        # 2. Setup the Canvas
        self.canvas = DrawingCanvas(self.status_bar.showMessage)
        self.canvas.root_container.attributes.append(ec.Attribute("Coder","EdiCoder.py"))
        self.canvas.root_container.attributes.append(ec.Attribute("Author",os.getlogin()))
        self.canvas.structure_changed.connect(self.on_structure_changed)
        self.remote_server = None
        self.remote_client = None
        self.remote_connect_worker = None
        self.remote_command_worker = None
        self.remote_mode = False
        self.remote_revision = None
        self.remote_last_xml = None
        self.remote_command_xml = None
        self.remote_sync_busy = False
        self.remote_save_pending = False
        self.remote_last_poll = 0.0
        self.remote_timer = QTimer(self)
        self.remote_timer.setInterval(500)
        self.remote_timer.timeout.connect(self.process_remote_events)
        self.remote_timer.start()

        # Add widgets to the splitter instead of the layout directly
        self.splitter.addWidget(self.tree_panel)
        self.splitter.addWidget(self.canvas)
        self.splitter.addWidget(self.sidebar)

        # Set initial sizes (Canvas gets more space than Treeview and Library)
        self.splitter.setSizes([180, 720, 200])

        # Add the splitter to the main layout
        main_layout.addWidget(self.splitter)

        self.create_menus()
        self.populate_libraries()

        # 2. Apply the saved theme to the canvas 
        self.prefs = Preferences()
        saved_theme = self.prefs.data.get("Theme", "Classic")
        self.canvas.theme.set_theme(saved_theme)
        if (self.prefs.data.get("Autoload")=="Yes"):
            filename = self.prefs.data.get("Recent","")
            self.file_open(filename)

        # Check if there is an argument, which corresponds to file to be read
        if len(sys.argv) > 1:
            self.path = sys.argv[1]
            self.file_open()

    def create_menus(self):
        menu_bar = self.menuBar()

        # --- FILE MENU ---
        file_menu = menu_bar.addMenu("&File")
        new_action = QAction("&New", self)
        new_action.setShortcut("Ctrl+N")
        new_action.triggered.connect(self.file_new)

        open_action = QAction("&Open", self)
        open_action.setShortcut("Ctrl+O")
        open_action.triggered.connect(self.file_open)

        save_action = QAction("&Save", self)
        save_action.setShortcut("Ctrl+S")
        save_action.triggered.connect(self.file_save)
        
        save_as_action = QAction("Save as...", self)
        save_as_action.setShortcut("Ctrl+Shift+S")
        save_as_action.triggered.connect(self.file_save_as)
        self.new_action = new_action
        self.open_action = open_action
        self.save_action = save_action
        self.save_as_action = save_as_action
        
        doc_gen_action = QAction("HTML Doc generation", self)
        doc_gen_action.setShortcut("Ctrl+Shift+D")
        doc_gen_action.triggered.connect(self.doc_gen_html)

        requirements_sheet_action = QAction("Requirements Sheet...", self)
        requirements_sheet_action.triggered.connect(self.show_requirements_sheet)

        code_gen_action = QAction("Code generation", self)
        code_gen_action.setShortcut("Ctrl+Shift+C")
        code_gen_action.triggered.connect(self.code_gen)

        properties_action = QAction("Properties...", self)
        properties_action.setShortcut("Ctrl+P")
        properties_action.triggered.connect(self.properties)
        exit_action = QAction("&Exit", self)
        exit_action.triggered.connect(self.close)

        host_remote_action = QAction("Host Remote Session...", self)
        host_remote_action.triggered.connect(self.host_remote_session)
        self.host_remote_action = host_remote_action
        connect_remote_action = QAction("Connect to Server...", self)
        connect_remote_action.triggered.connect(self.connect_to_server)
        self.connect_remote_action = connect_remote_action
        disconnect_remote_action = QAction("Disconnect from Server", self)
        disconnect_remote_action.setEnabled(False)
        disconnect_remote_action.triggered.connect(self.disconnect_from_server)
        self.disconnect_remote_action = disconnect_remote_action

        file_menu.addAction(new_action)
        file_menu.addAction(open_action)
        file_menu.addAction(save_action)
        file_menu.addAction(save_as_action)
        file_menu.addAction(doc_gen_action)
        file_menu.addAction(requirements_sheet_action)
        file_menu.addAction(code_gen_action)
        file_menu.addAction(properties_action)        
        file_menu.addSeparator()
        file_menu.addAction(host_remote_action)
        file_menu.addAction(connect_remote_action)
        file_menu.addAction(disconnect_remote_action)
        file_menu.addSeparator()
        file_menu.addAction(exit_action)

        # --- EDIT MENU ---
        edit_menu = menu_bar.addMenu("&Edit")
        
        delete_act = QAction("&Delete Selected", self)
        delete_act.setShortcut("Delete")
        delete_act.triggered.connect(self.canvas.delete)
        
        back_act = QAction("&Go Back (Parent)", self)
        back_act.setShortcut("Backspace")
        back_act.triggered.connect(self.canvas.go_back)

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
        #redo_act.setDisabled(True)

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
        edit_menu.addAction(delete_act)
        edit_menu.addAction(back_act)

        # --- OBJECT MENU ---
        object_menu = menu_bar.addMenu("&Object")

        new_node_act = QAction("New &Process", self)
        new_node_act.setShortcut("P")
        new_node_act.triggered.connect(self.canvas.add_process)
        
        connect_act = QAction("New Port &Connection", self)
        connect_act.setShortcut("C")
        connect_act.triggered.connect(self.canvas.add_connection)
        
        new_state_act = QAction("New &State", self)
        new_state_act.setShortcut("S")
        new_state_act.triggered.connect(self.canvas.add_state)

        in_port_act = QAction("New &In Port", self)
        in_port_act.setShortcut("I")
        in_port_act.triggered.connect(self.canvas.add_in_port)
        
        out_port_act = QAction("New &Out Port", self)
        out_port_act.setShortcut("O")
        out_port_act.triggered.connect(self.canvas.add_out_port)

        add_reg_act = QAction("New &Register", self)
        add_reg_act.setShortcut("R")
        add_reg_act.triggered.connect(self.canvas.add_register)
        
        new_transition_act = QAction("New &Transition", self)
        new_transition_act.setShortcut("T")
        new_transition_act.triggered.connect(self.canvas.add_transition)

        new_link_act = QAction("New &Link", self)
        new_link_act.setShortcut("L")
        new_link_act.triggered.connect(self.canvas.add_link)

        new_requirement_act = QAction("New R&equirement", self)
        new_requirement_act.setShortcut("E")
        new_requirement_act.triggered.connect(self.canvas.add_requirement)

        new_text_act = QAction("New Text &Note", self)
        new_text_act.setShortcut("N")
        new_text_act.triggered.connect(self.canvas.add_textnote)

        new_svg_act = QAction("New SV&G drawing", self)
        new_svg_act.setShortcut("G")
        new_svg_act.triggered.connect(self.canvas.add_svg)

        object_menu.addAction(new_node_act)
        object_menu.addAction(connect_act)
        object_menu.addAction(in_port_act)
        object_menu.addAction(out_port_act)
        object_menu.addAction(add_reg_act)
        object_menu.addSeparator()
        object_menu.addAction(new_state_act)
        object_menu.addAction(new_transition_act)
        object_menu.addAction(new_link_act)
        object_menu.addSeparator()
        object_menu.addAction(new_requirement_act)
        object_menu.addAction(new_text_act)
        object_menu.addAction(new_svg_act)

        #align & distribute
        object_menu.addSeparator()
        align_menu = object_menu.addMenu("Align")
        align_left = QAction("Left", self)
        align_left.triggered.connect(lambda: self.align_objects("left"))
        align_right = QAction("Right", self)
        align_right.triggered.connect(lambda: self.align_objects("right"))
        align_top = QAction("Top", self)
        align_top.triggered.connect(lambda: self.align_objects("top"))
        align_bottom = QAction("Bottom", self)
        align_bottom.triggered.connect(lambda: self.align_objects("bottom"))
        distribute_menu = object_menu.addMenu("Distribute")
        distribute_horizontally = QAction("Horizontally", self)
        distribute_horizontally.triggered.connect(lambda: self.distribute_objects("horizontal"))
        distribute_vertically = QAction("Vertically", self)
        distribute_vertically.triggered.connect(lambda: self.distribute_objects("vertical"))
        align_menu.addAction(align_left)
        align_menu.addAction(align_right)
        align_menu.addAction(align_top)
        align_menu.addAction(align_bottom)
        distribute_menu.addAction(distribute_horizontally)
        distribute_menu.addAction(distribute_vertically)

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
        move_in_steps_act = QAction(f"Move Objects in {STEP_MOVE}-Pixel Steps", self, checkable=True)
        move_in_steps_act.toggled.connect(self.canvas.set_move_in_steps)
        compact_state_machines_act = QAction("Compact State Machines", self, checkable=True)
        compact_state_machines_act.setShortcut("Ctrl+Shift+C")
        compact_state_machines_act.setStatusTip("Hide action text in states and transitions")
        compact_state_machines_act.toggled.connect(self.canvas.set_compact_state_machines)

        show_library = QAction("Show &Library", self, checkable=True)
        show_library.setShortcut("Ctrl+L")
        show_library.triggered.connect(self.show_lib)
        show_calc = QAction("Show C&alc", self, checkable=True)
        show_calc.setShortcut("Ctrl+A")
        show_calc.triggered.connect(self.calc_show_action)
        show_calc.setChecked(False)  # Sidebar is visible by default
        show_tree_act = QAction("Show Diagram &Tree", self, checkable=True)
        #show_tree_act.setChecked(True)  # Tree view is visible by default
        show_tree_act.setShortcut("Ctrl+T")
        show_tree_act.triggered.connect(self.toggle_tree_view)

        edit_menu.addAction(zoom_100)
        edit_menu.addAction(zoom_up)
        edit_menu.addAction(zoom_down)
        edit_menu.addAction(move_in_steps_act)
        edit_menu.addAction(compact_state_machines_act)
        edit_menu.addAction(show_tree_act)
        edit_menu.addAction(show_library)
        edit_menu.addAction(show_calc)

        # --- VIEW MENU -> THEMES ---
        theme_menu = edit_menu.addMenu("Canvas &Themes")        
        for theme_name in self.canvas.theme.themes.keys():
            action = QAction(theme_name, self)
            # Use a lambda to pass the theme name to the handler
            action.triggered.connect(lambda checked, name=theme_name: self.change_theme(name))
            theme_menu.addAction(action)

        # --- HELP MENU ---
        help_menu = menu_bar.addMenu("&Help")
        about_act = QAction("&About", self)
        about_act.triggered.connect(self.show_license)
        help_menu.addAction(about_act)
        
    def change_theme(self, name):
        self.canvas.theme.set_theme(name)
        # Update the preference object
        self.prefs.data["Theme"] = name 
        self.status_bar.showMessage(f"Theme changed to {name}")
        self.canvas.update()
        
    def show_license(self):
        # You can load this from the .txt file
        #QMessageBox.information(self, "EdiPro License", edi_license.LICENSE)
        about = AboutDialog()
        about.exec()
        
    def calc_show_action(self, visible):
        global show_calculator
        show_calculator= visible
        self.canvas.update()

    def zoom_in(self):
        self.canvas.zoom_at(1.2)
        self.canvas.status_callback(f"Zoom{self.canvas.zoom}")
        self.canvas.update()

    def zoom_out(self):
        self.canvas.zoom_at(1.0 / 1.2)
        self.canvas.status_callback(f"Zoom{self.canvas.zoom}")
        self.canvas.update()

    def zoom_normal(self):
        self.canvas.zoom = 1.0
        self.canvas.pan = QPointF(0.0, 0.0)
        self.canvas.status_callback(f"Zoom{self.canvas.zoom}")
        self.canvas.update()

    def get_selected_tree_node(self):
        """Helper to get the Node object currently selected in the TreeView."""
        index = self.tree_view.currentIndex()
        if not index.isValid():
            return None
        item = self.tree_model.itemFromIndex(index)
        if not item:
            return None
        element = item.data(Qt.ItemDataRole.UserRole)
        return element if isinstance(element, ec.Node) else None

    def reselect_tree_node(self, target_node):
        """Finds and re-selects the item matching target_node after the tree rebuilds."""
        def find_item_recursive(parent_item):
            for row in range(parent_item.rowCount()):
                child = parent_item.child(row)
                if child.data(Qt.ItemDataRole.UserRole) == target_node:
                    return child
                found = find_item_recursive(child)
                if found:
                    return found
            return None

        root_item = self.tree_model.invisibleRootItem()
        matched_item = find_item_recursive(root_item)
        if matched_item:
            self.tree_view.setCurrentIndex(matched_item.index())

    def distribute_objects(self, distribution):
        """Distributes selected nodes evenly based on the specified distribution type."""
        if not self.canvas.selected_indices:
            self.status_bar.showMessage("No objects selected for distribution.", 3000)
            return

        selected_nodes = [self.canvas.active_list[i] for i in self.canvas.selected_indices]
        if len(selected_nodes) < 3:
            self.status_bar.showMessage("Select at least 3 objects to distribute.", 3000)
            return

        # Sort nodes based on their current positions
        if distribution == "horizontal":
            selected_nodes.sort(key=lambda n: n.rect.x())
            total_width = sum(n.rect.width() for n in selected_nodes)
            spacing = (selected_nodes[-1].rect.right() - selected_nodes[0].rect.left() - total_width) / (len(selected_nodes) - 1)
            current_x = selected_nodes[0].rect.left()
            for node in selected_nodes:
                node.rect.moveLeft(current_x)
                current_x += node.rect.width() + spacing
        elif distribution == "vertical":
            selected_nodes.sort(key=lambda n: n.rect.y())
            total_height = sum(n.rect.height() for n in selected_nodes)
            spacing = (selected_nodes[-1].rect.bottom() - selected_nodes[0].rect.top() - total_height) / (len(selected_nodes) - 1)
            current_y = selected_nodes[0].rect.top()
            for node in selected_nodes:
                node.rect.moveTop(current_y)
                current_y += node.rect.height() + spacing

        self.canvas.update()
        self.status_bar.showMessage(f"Distributed {len(selected_nodes)} objects {distribution}.", 3000)

    def align_objects(self, alignment):
        """Aligns selected nodes based on the specified alignment type."""
        if not self.canvas.selected_indices:
            self.status_bar.showMessage("No objects selected for alignment.", 3000)
            return

        selected_nodes = [self.canvas.active_list[i] for i in self.canvas.selected_indices]
        if not selected_nodes:
            return

        # Determine the reference position based on the first selected node
        ref_node = selected_nodes[0]
        ref_rect = ref_node.rect

        for node in selected_nodes[1:]:
            if alignment == "left":
                node.rect.moveLeft(ref_rect.left())
            elif alignment == "right":
                node.rect.moveRight(ref_rect.right())
            elif alignment == "top":
                node.rect.moveTop(ref_rect.top())
            elif alignment == "bottom":
                node.rect.moveBottom(ref_rect.bottom())

        self.canvas.update()
        self.status_bar.showMessage(f"Aligned {len(selected_nodes)} objects to the {alignment}.", 3000)

    def move_tree_item_up(self):
        """Moves the selected node up in its parent list and retains selection."""
        node = self.get_selected_tree_node()
        if node:
            self.canvas.move_node_order(node, "up")
            self.reselect_tree_node(node)

    def move_tree_item_down(self):
        """Moves the selected node down in its parent list and retains selection."""
        node = self.get_selected_tree_node()
        if node:
            self.canvas.move_node_order(node, "down")
            self.reselect_tree_node(node)

    def collapse_all_tree_items(self):
        """Collapses all items in the tree view."""
        self.tree_view.collapseAll()

    def expand_all_tree_items(self):
        """Expands all items in the tree view."""
        self.tree_view.expandAll()

    def show_lib(self, visible):
        self.sidebar.setVisible(visible)
        # If using a QSplitter, you may want to refresh the sizes
        if visible:
            # Restore a reasonable size if it was collapsed
            self.splitter.setSizes([180, 720, 200])

    def apply_tree_filter(self):
        """Applies the selected filter to the tree view and refreshes it."""
        self.populate_diagram_tree()

    def toggle_tree_view(self, visible):
        """Toggles visibility of the left tree sidebar and refreshes its content."""
        self.tree_panel.setVisible(visible)
        if visible:
            self.populate_diagram_tree()
            self.splitter.setSizes([180, 720, 200])

    def host_remote_session(self):
        if self.remote_server is not None or self.remote_mode:
            QMessageBox.information(self, "Remote Session", "Disconnect the current remote session first.")
            return

        host_address, accepted = QInputDialog.getText(
            self, "Host Remote Session", "Network interface and port (IP:port):", text="127.0.0.1:8085"
        )

        if not accepted:
            return

        host_address = host_address.strip()
        host, separator, port_text = host_address.rpartition(":")
        host = host.strip()
        port_text = port_text.strip()
        if not separator or not host or not port_text:
            QMessageBox.critical(
                self,
                "Remote Session",
                "Enter the IP address and port separated by ':', for example 127.0.0.1:8085.",
            )
            return

        try:
            port = int(port_text)
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            QMessageBox.critical(
                self,
                "Remote Session",
                "Port must be an integer from 1 to 65535.",
            )
            return

        QMessageBox.information(
            self,
            "Unencrypted Remote Session",
            "Remote traffic, including session tokens and diagram data, is not encrypted. "
            "Only host on a trusted network.",
        )

        try:
            server = RemoteMaster(
                host,
                port,
                self.serialize_model_xml(),
            )
            server.start()
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Remote Session", f"Could not start server: {exc}")
            return

        self.remote_server = server
        self.host_remote_action.setText("Stop Hosting Remote Session")
        self.host_remote_action.triggered.disconnect()
        self.host_remote_action.triggered.connect(self.stop_hosting_remote_session)
        self.connect_remote_action.setEnabled(False)
        self.status_bar.showMessage(
            f"Remote session listening on {host}:{server.address[1]} (HTTP)"
        )

    def stop_hosting_remote_session(self):
        if self.remote_server is None:
            return
        server = self.remote_server
        self.remote_server = None
        server.stop()
        self.host_remote_action.setText("Host Remote Session...")
        self.host_remote_action.triggered.disconnect()
        self.host_remote_action.triggered.connect(self.host_remote_session)
        self.connect_remote_action.setEnabled(True)
        self.status_bar.showMessage("Remote session stopped.")

    def connect_to_server(self):
        if self.remote_mode or self.remote_connect_worker is not None or self.remote_server:
            return
        QMessageBox.warning(
            self,
            "Unencrypted Remote Session",
            "Remote traffic, including session tokens and diagram data, is not encrypted. "
            "Only connect over a trusted network.",
        )

        server_url, accepted = QInputDialog.getText(
            self,
            "Connect to Server",
            "HTTP server address:",
            text="http://",
        )
        if not accepted or not server_url.strip():
            return
        name, accepted = QInputDialog.getText(
            self,
            "Connect to Server",
            "Client name:",
            text=os.environ.get("USER", "EdiPro"),
        )
        if not accepted or not name.strip():
            return
        worker = RemoteConnectWorker(server_url.strip(), name.strip())
        worker.connected.connect(self.on_remote_connected)
        worker.failed.connect(self.on_remote_connect_failed)
        worker.finished.connect(self.on_remote_connect_finished)
        self.remote_connect_worker = worker
        self.connect_remote_action.setEnabled(False)
        self.status_bar.showMessage("Waiting for the master to approve the connection...")
        worker.start()

    def on_remote_connect_finished(self):
        self.remote_connect_worker = None
        self.connect_remote_action.setEnabled(self.remote_server is None and not self.remote_mode)

    def on_remote_connect_failed(self, message):
        self.status_bar.showMessage(f"Remote connection failed: {message}", 8000)

    def on_remote_connected(self, client, model):
        try:
            self.load_model_xml(model["xml"])
        except (ET.ParseError, ValueError, TypeError, AttributeError) as exc:
            try:
                client.disconnect()
            except RemoteError:
                pass
            QMessageBox.critical(self, "Remote Session", f"The server sent an invalid model: {exc}")
            return

        self.remote_client = client
        self.remote_mode = True
        self.remote_revision = model["revision"]
        self.remote_last_xml = model["xml"]
        self.remote_command_xml = None
        self.remote_sync_busy = False
        self.remote_save_pending = False
        self.remote_last_poll = time.monotonic()
        self.path = ""
        self.update_window_title()
        self.canvas.modified = False
        self.canvas.setEnabled(True)
        self.new_action.setEnabled(False)
        self.open_action.setEnabled(False)
        self.save_as_action.setEnabled(False)
        self.host_remote_action.setEnabled(False)
        self.connect_remote_action.setEnabled(False)
        self.disconnect_remote_action.setEnabled(not self.remote_sync_busy)
        self.status_bar.showMessage("Connected to remote EdiPro model.")

    def disconnect_from_server(self):
        if self.remote_client is None:
            return
        client = self.remote_client
        self.remote_client = None
        self.remote_mode = False
        self.remote_revision = None
        self.remote_last_xml = None
        self.remote_command_xml = None
        self.remote_sync_busy = False
        self.remote_save_pending = False
        self.path = ""
        self.update_window_title()
        client.timeout = 3
        try:
            client.disconnect()
        except RemoteError as exc:
            self.status_bar.showMessage(f"Disconnected locally; server revocation failed: {exc}", 8000)
        self.canvas.init()
        self.canvas.update()
        self.canvas.setEnabled(True)
        self.new_action.setEnabled(True)
        self.open_action.setEnabled(True)
        self.save_as_action.setEnabled(True)
        self.host_remote_action.setEnabled(True)
        self.connect_remote_action.setEnabled(self.remote_server is None)
        self.disconnect_remote_action.setEnabled(False)
        self.populate_diagram_tree()
        self.status_bar.showMessage("Disconnected. The remote model was cleared.")

    def _drop_remote_connection(self, message):
        client = self.remote_client
        if client is not None:
            client.token = None
        self.remote_client = None
        self.remote_mode = False
        self.remote_revision = None
        self.remote_last_xml = None
        self.remote_command_xml = None
        self.remote_sync_busy = False
        self.remote_save_pending = False
        self.path = ""
        self.update_window_title()
        self.canvas.init()
        self.canvas.update()
        self.new_action.setEnabled(True)
        self.open_action.setEnabled(True)
        self.save_as_action.setEnabled(True)
        self.host_remote_action.setEnabled(True)
        self.connect_remote_action.setEnabled(self.remote_server is None)
        self.disconnect_remote_action.setEnabled(False)
        self.populate_diagram_tree()
        self.status_bar.showMessage(f"Remote connection closed: {message}", 8000)

    def process_remote_events(self):
        server = self.remote_server
        if server is not None:
            current_xml = self.serialize_model_xml()
            server.update_model(current_xml)
            for request in server.pending_connection_requests():
                answer = QMessageBox.question(
                    self,
                    "Remote Connection Request",
                    f"{request['name']} ({request['address']}) wants to connect. Approve?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                approved = answer == QMessageBox.StandardButton.Yes
                if server.approve_connection(request["request_id"], approved):
                    self.status_bar.showMessage(
                        f"Approved {request['name']}." if approved else f"Denied {request['name']}.",
                        4000,
                    )

            for request in server.pending_commands():
                self.handle_remote_command(server, request)

        if self.remote_mode and self.remote_client is not None and not self.remote_sync_busy:
            current_xml = self.serialize_model_xml()
            if current_xml != self.remote_last_xml:
                self.start_remote_command("replace_model", current_xml)
            elif time.monotonic() - self.remote_last_poll >= REMOTE_POLL_INTERVAL:
                self.start_remote_command("poll")

    def handle_remote_command(self, server, request):
        if not server.claim_command(request):
            return
        if not server.is_authorized(request["token"]):
            server.respond_to_command(request, 401, {"error": "Session was revoked."})
            return

        current_xml = self.serialize_model_xml()
        current_revision = server.update_model(current_xml)
        if request["expected_revision"] != current_revision:
            server.respond_to_command(request, 409, {
                "error": "Model revision conflict.",
                "revision": current_revision,
                "xml": current_xml,
            })
            return

        if request["command"] == "replace_model":
            try:
                self.canvas.save_snapshot()
                self.load_model_xml(
                    request["xml"],
                    modified=True,
                    reset_history=False,
                    preserve_view=True,
                )
                model_xml = self.serialize_model_xml()
                revision = server.update_model(model_xml)
            except (ET.ParseError, ValueError, TypeError, AttributeError) as exc:
                server.respond_to_command(request, 400, {"error": f"Invalid model XML: {exc}"})
                return
            server.respond_to_command(request, 200, {
                "revision": revision,
                "xml": model_xml,
            })
            self.status_bar.showMessage("Remote client updated the model.", 3000)
            return

        if request["command"] == "save":
            if datetime.date.today() > EXPIRATION_DATE:
                server.respond_to_command(request, 403, {"error": "The EdiPro license has expired."})
                return
            try:
                self.file_save()
            except OSError as exc:
                server.respond_to_command(request, 500, {"error": f"Unable to save model: {exc}"})
                return
            if not self.path:
                server.respond_to_command(request, 400, {"error": "No save path was selected."})
                return
            server.respond_to_command(request, 200, {"status": "saved", "path": self.path})

    def start_remote_command(self, command, xml=None):
        if self.remote_client is None or self.remote_sync_busy:
            return
        worker = RemoteCommandWorker(
            self.remote_client,
            command,
            self.remote_revision,
            xml,
        )
        worker.completed.connect(self.on_remote_command_completed)
        worker.finished.connect(self.on_remote_command_finished)
        self.remote_command_worker = worker
        self.remote_sync_busy = True
        self.remote_command_xml = xml
        self.disconnect_remote_action.setEnabled(False)
        worker.start()

    def on_remote_command_completed(self, command, result, error):
        if not self.remote_mode:
            return
        if error is not None:
            if isinstance(error, RemoteConflictError):
                payload = error.payload
                try:
                    self.load_model_xml(payload["xml"], preserve_view=True)
                    self.remote_revision = payload["revision"]
                    self.remote_last_xml = payload["xml"]
                    self.status_bar.showMessage("Remote model changed; local edits were discarded.", 8000)
                except (KeyError, ET.ParseError, ValueError, TypeError, AttributeError) as exc:
                    self._drop_remote_connection(f"invalid conflict response: {exc}")
            elif isinstance(error, RemoteHTTPError):
                if error.status_code == 401:
                    self._drop_remote_connection(str(error))
                else:
                    self.status_bar.showMessage(f"Remote command failed: {error}", 8000)
            else:
                self._drop_remote_connection(str(error))
            return

        if command == "poll":
            self.remote_last_poll = time.monotonic()
            if result["revision"] != self.remote_revision:
                current_xml = self.serialize_model_xml()
                if current_xml == self.remote_last_xml:
                    try:
                        self.load_model_xml(result["xml"], preserve_view=True)
                    except (ET.ParseError, ValueError, TypeError, AttributeError) as exc:
                        self._drop_remote_connection(f"invalid model from server: {exc}")
                        return
                    self.remote_revision = result["revision"]
                    self.remote_last_xml = result["xml"]
                    self.canvas.modified = False
                    self.status_bar.showMessage("Updated from the master model.", 3000)
            return

        if command == "replace_model":
            self.remote_revision = result["revision"]
            authoritative_xml = result.get("xml", self.remote_command_xml)
            current_xml = self.serialize_model_xml()
            if current_xml == self.remote_command_xml and authoritative_xml != current_xml:
                try:
                    self.load_model_xml(authoritative_xml, preserve_view=True)
                except (ET.ParseError, ValueError, TypeError, AttributeError) as exc:
                    self._drop_remote_connection(f"invalid model response: {exc}")
                    return
            self.remote_last_xml = authoritative_xml
            self.remote_last_poll = time.monotonic()
            self.canvas.modified = self.serialize_model_xml() != authoritative_xml
            self.status_bar.showMessage("Remote model synchronized.", 2000)
        elif command == "save":
            self.status_bar.showMessage("Remote model saved by the master.", 4000)

    def on_remote_command_finished(self):
        self.remote_command_worker = None
        self.remote_sync_busy = False
        self.remote_command_xml = None
        self.disconnect_remote_action.setEnabled(self.remote_mode)
        if self.remote_mode and self.remote_save_pending:
            self.remote_save_pending = False
            self.start_remote_command("save")

    def serialize_model_xml(self):
        def build(parent_element, node):
            node_element = ET.SubElement(parent_element, node.n_type, {
                "id": node.id,
                "label": node.label or "",
                "x": str(int(node.rect.x())),
                "y": str(int(node.rect.y())),
                "w": str(int(node.rect.width())),
                "h": str(int(node.rect.height())),
            })
            ET.SubElement(node_element, "Description").text = node.description
            for requirement_id in getattr(node, "linked_requirements", []):
                ET.SubElement(node_element, "LinkedRequirement", {"id": str(requirement_id)})
            for attribute in node.attributes:
                ET.SubElement(node_element, "Attribute", {
                    "name": attribute.name,
                    "value": str(attribute.value),
                })
            if node.n_type == "Process":
                ET.SubElement(node_element, "Action").text = node.action
            elif node.n_type == "State":
                ET.SubElement(node_element, "Action").text = node.action
                node_element.set("initial", "1" if node.initial else "0")
                node_element.set("init_action", node.init_action)
                ET.SubElement(node_element, "InitAction").text = node.init_action
            elif node.n_type == "Port":
                node_element.set("direction", node.direction)
                node_element.set("class", node.n_class)
                node_element.set("value", str(node.value))
            elif node.n_type == "Register":
                node_element.set("class", node.n_class)
                node_element.set("value", str(node.value))

            for child in node.children:
                build(node_element, child)
            for transition in node.transitions:
                transition_element = ET.SubElement(node_element, "Transition", {
                    "start_id": transition.start_id,
                    "end_id": transition.end_id,
                    "label": transition.label or "",
                    "x": str(int(transition.pivot_point.x())),
                    "y": str(int(transition.pivot_point.y())),
                })
                ET.SubElement(transition_element, "Condition").text = transition.condition
                ET.SubElement(transition_element, "Action").text = transition.action
                ET.SubElement(transition_element, "Description").text = transition.description
            for connection in node.connections:
                ET.SubElement(node_element, "Connection", {
                    "start_id": connection.start_id,
                    "end_id": connection.end_id,
                })
            for link in node.links:
                ET.SubElement(node_element, "Link", {
                    "start_id": link.start_id,
                    "end_id": link.end_id,
                    "label": link.label or "",
                })

        root = ET.Element("EdiDiagram")
        build(root, self.canvas.root_container)
        xml_bytes = ET.tostring(root, encoding="utf-8")
        pretty_bytes = minidom.parseString(xml_bytes).toprettyxml(
            indent="  ",
            encoding="utf-8",
        )
        return pretty_bytes.decode("utf-8")

    def load_model_xml(self, xml_data, modified=False, reset_history=True, preserve_view=False):
        if re.search(r"<!\s*(DOCTYPE|ENTITY)\b", xml_data, re.IGNORECASE):
            raise ValueError("Invalid model format: DTD and entity declarations are not supported.")
        xml_root = ET.fromstring(xml_data)
        if xml_root.tag != "EdiDiagram":
            raise ValueError("Invalid model format: expected an EdiDiagram root.")
        root_node_xml = xml_root.find("Node")
        if root_node_xml is None:
            raise ValueError("Invalid model format: no root Node was found.")
        elements = [(xml_root, 0)]
        while elements:
            element, depth = elements.pop()
            if depth > 256:
                raise ValueError("Invalid model format: diagram nesting exceeds 256 levels.")
            elements.extend((child, depth + 1) for child in element)

        view_node_id = (
            self.canvas.current_parent.id
            if preserve_view and self.canvas.current_parent is not None
            else None
        )
        view_zoom = self.canvas.zoom
        view_pan = QPointF(self.canvas.pan)
        candidate = ec.Node(QRectF(10, 10, 100, 100), "System", None)
        candidate.children = self.parse_recursive(root_node_xml, candidate)
        current_root = self.canvas.root_container
        candidate.parent = None
        for child in candidate.children:
            child.parent = current_root
        for relation in candidate.iter_relations():
            relation.parent = current_root
        current_root.__dict__.update(candidate.__dict__)
        current_root.parent = None
        restored_parent = next(
            (
                node
                for node in iter_diagram_nodes(current_root)
                if node.id == view_node_id
            ),
            None,
        ) if view_node_id is not None else None
        self.canvas.current_parent = restored_parent or current_root
        if reset_history:
            self.canvas.undo_stack.clear()
            self.canvas.redo_stack.clear()
        self.canvas.clear_selections()
        if restored_parent is not None:
            self.canvas.pan = view_pan
            self.canvas.zoom = view_zoom
        else:
            self.canvas.pan = QPointF(0, 0)
            self.canvas.zoom = 1.0
        self.canvas.modified = modified
        self.canvas.update_breadcrumb()
        self.canvas.update()
        self.populate_diagram_tree()

    def refresh_tree(self):
        self.tree_view.update()  # Ensure the tree view is updated after adding a new process

    def populate_diagram_tree(self):
        """Rebuilds the QTreeView model hierarchy from the diagram root container."""
        self.tree_model.clear()
        root_node = self.canvas.root_container

        root_item = QStandardItem(f"🔲 {root_node.label}")
        root_item.setData(root_node, Qt.ItemDataRole.UserRole)
        root_item.setEditable(False)
        self.tree_model.appendRow(root_item)

        if self.filt_combo.currentData() == "Processes&States":
            filter_list = ["Process", "State"]
        else:
            filter_list = None  # Show all types
        self._build_tree_recursive(root_node, root_item, filter_list)
        self.tree_view.expandAll()

    def _build_tree_recursive(self, parent_node, parent_item, filter=None):
        """Recursively parses processes, states, ports, registers, and transitions."""
        # 1. Parse Child Nodes (Processes, States, Ports, Registers, etc.)
        if filter is None:
            filter = ["Process", "State", "Port", "Register", "Text", "Requirement", "SvgNode"]
        for child in parent_node.children:
            if child.n_type in filter:
                icon = child.icon if hasattr(child, 'icon') and child.icon else ""
                #item_text = f"{icon}[{child.n_type}] {child.label}" if hasattr(child, 'n_type') else child.label
                item_text = f"{icon}{child.label}"  # Simplified display text
                child_item = QStandardItem(item_text)
                child_item.setData(child, Qt.ItemDataRole.UserRole)
                child_item.setEditable(False)
                parent_item.appendRow(child_item)
            else:
                child_item = parent_item  # Skip adding this child to the tree

            # Recurse for nested subsystems/states
            if hasattr(child, 'children') and child.children:
                self._build_tree_recursive(child, child_item, filter)

    def on_tree_context_menu(self, pos):
        """Opens the properties dialog when right-clicking an item in the TreeView."""
        index = self.tree_view.indexAt(pos)
        if not index.isValid():
            return

        item = self.tree_model.itemFromIndex(index)
        if not item:
            return

        element = item.data(Qt.ItemDataRole.UserRole)
        if not element:
            return

        # 1. Right-clicked a Transition
        if isinstance(element, ec.Transition):
            self.canvas.open_transition_dialog(element)

        # 2. Right-clicked a Node (Process, State, Port, Register, Root container, etc.)
        elif isinstance(element, ec.Node):
            self.canvas.open_properties_dialog(element)

    def on_tree_node_selected(self, index):
        """Navigates the canvas view context to the item clicked in the tree view."""
        item = self.tree_model.itemFromIndex(index)
        if not item:
            return

        element = item.data(Qt.ItemDataRole.UserRole)
        if not element:
            return

        # Case A: Root Container Selected
        if element == self.canvas.root_container:
            self.canvas.current_parent = element
            self.canvas.clear_selections()

        # Case B: Transition Selected
        elif isinstance(element, ec.Transition):
            if element.parent:
                self.canvas.current_parent = element.parent
            self.canvas.clear_selections()
            self.canvas.select_relation(element)

        # Case C: Process, State, Port, or Register Selected
        elif hasattr(element, 'parent') and element.parent:
            self.canvas.current_parent = element.parent
            self.canvas.clear_selections()

            if element in element.parent.children:
                self.canvas.selected_node_index = element.parent.children.index(element)

        label_name = getattr(element, 'label', 'Selected Item')
        self.status_bar.showMessage(f"Navigated to: {label_name}")
        self.canvas.update()

    def code_gen(self):
        self.file_save()
        
        # 1. Establish the default coder backup choice
        coder_file = "EdiCoder.py"
        # Calculate absolute paths relative to the diagram file location
        local_path = os.path.dirname(os.path.abspath(self.path))
        output_dir = os.path.join(local_path, "src_generated")  # <--- FIXED: Now maps to the diagram's folder!

        # 2. Scan diagram root attributes for a custom coder definition
        for attr in self.canvas.root_container.attributes:
            if attr.name.lower() == "coder":
                if attr.value.strip():
                    coder_file = attr.value.strip()
                break

        # 3. Resolve file location path safely (check diagram directory, then app directory)
        local_path = os.path.dirname(self.path) if self.path else ""
        coder_path = os.path.join(local_path, coder_file) if local_path and os.path.exists(os.path.join(local_path, coder_file)) else coder_file

        if not os.path.exists(coder_path):
            if os.path.exists(coder_file):
                coder_path = coder_file
            else:
                QMessageBox.critical(self, "Code Generation Error", 
                                     f"The specified coder script '{coder_file}' could not be located.")
                return

        # 4. Dynamically load and execute the target compiler script
        try:
            # Create a module spec from file location context path structures
            spec = importlib.util.spec_from_file_location("dynamic_coder_module", coder_path)
            custom_coder = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(custom_coder)
            
            # Check if the module exposes the standard CodeGenerator pipeline interface
            if hasattr(custom_coder, 'CodeGenerator'):
                generator = custom_coder.CodeGenerator()
                generator.generate(self.path, output_dir)
                self.status_bar.showMessage(f"Code Generation completed using '{coder_file}'. Check 'src_generated' folder.")
            else:
                QMessageBox.critical(self, "Compiler Execution Error", 
                                     f"The file '{coder_file}' does not contain a valid 'CodeGenerator' class implementation.")
        except Exception as e:
            QMessageBox.critical(self, "Dynamic Compilation Failure", f"An error occurred while executing the coder: {e}")

    def doc_gen_html(self):
        path = self.path + ".html"
        EdiDocGen.generate_html_report(
            self.canvas.root_container,
            self.canvas,
            path,
            self.status_bar.showMessage,
        )

    def show_requirements_sheet(self):
        dialog = RequirementsSheetDialog(self.canvas.root_container, self)
        dialog.exec()

    def properties(self):
        self.canvas.open_properties_dialog(self.canvas.root_container)

    def undo(self):
        self.canvas.undo()
        self.update()

    def redo(self):
        self.canvas.redo()
        self.update()
        
    def file_new(self):
        """Resets the diagram to a blank state after user confirmation."""
        if self.remote_mode:
            self.status_bar.showMessage("Create a local diagram after disconnecting from the server.", 5000)
            return
        # 1. Ask for confirmation 
        reply = QMessageBox.question(
            self, "New Diagram",
            "Are you sure you want to create a new diagram? Any unsaved changes will be lost.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            # 2. Reset the file path [cite: 172]
            self.path = "" 
            self.update_window_title()
            # 3. Call the existing init to reset the root container and lists 
            self.canvas.init()
            self.canvas.root_container.attributes.append(ec.Attribute("Coder","EdiCoder.py"))
            self.canvas.root_container.attributes.append(ec.Attribute("Author",os.getlogin()))
            
            # 4. Clear undo/redo stacks if you implemented the history feature
            if hasattr(self.canvas, 'undo_stack'):
                self.canvas.undo_stack.clear()
                self.canvas.redo_stack.clear()
            # 5. Refresh UI [cite: 109, 110]
            self.canvas.update()
            self.populate_diagram_tree()
            self.status_bar.showMessage("New diagram created.", 3000)

    def file_save_as(self):
        if self.remote_mode:
            self.status_bar.showMessage("The master controls the remote model's save location.", 5000)
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save Diagram", "", "XML Edi Pro File (*.xdi)")
        if path:
            self.path = path
            self.file_save()
        
    def file_save(self):
        if self.remote_mode:
            if self.remote_sync_busy:
                self.remote_save_pending = True
                self.status_bar.showMessage("Save queued until synchronization completes.", 4000)
            else:
                current_xml = self.serialize_model_xml()
                if current_xml != self.remote_last_xml:
                    self.remote_save_pending = True
                    self.start_remote_command("replace_model", current_xml)
                else:
                    self.start_remote_command("save")
            return
        
        if datetime.date.today() > EXPIRATION_DATE:
            #sorry, but license is expired
            QMessageBox.information(self, "EdiPro License", f"Sorry, but license is expired since {EXPIRATION_DATE}")
            return
        
        if self.path == "":
            self.file_save_as()
            return
        
        # keep current file and rename as .bak
        if os.path.exists(self.path):
            shutil.copy(self.path, self.path + ".backup")

        # save the new diagram
        pretty_bytes = self.serialize_model_xml().encode("utf-8")
        with open(self.path, "wb") as f:
            f.write(pretty_bytes)
        self.status_bar.showMessage(f"Diagram saved to {self.path}", 3000)
        self.canvas.modified = False
        self.update_window_title()

    def parse_recursive(self, el, p=None):
        # PARSE CURRENT NODE
        if p is None:
            p = ec.Node(QRectF(0, 0, 0, 0), "LibraryRoot", None)

        # Restore common attributes
        p.id = el.get("id", str(uuid.uuid4()))
        p.label = el.get("label")
        description_tag = el.find("Description")
        p.description = description_tag.text if description_tag is not None else el.get("description", "")
        p.linked_requirements = [
            requirement_el.get("id")
            for requirement_el in el.findall("LinkedRequirement")
            if requirement_el.get("id")
        ]
        
        # Load attributes
        p.attributes = []
        for attr_el in el.findall("Attribute"):
            name = attr_el.get("name")
            value = attr_el.get("value", "")
            p.attributes.append(ec.Attribute(name, value))

        # PARSE CHILDREN
        nodes = []
        tag_map = {
            "Node": ec.Node,
            "Process": ec.Process,
            "State": ec.State,
            "Requirement": ec.Requirement,
            "Port": ec.Port,
            "Text": ec.Text,
            "SvgNode": ec.SvgNode,
            "Register": ec.Register
        }

        for tag, cls in tag_map.items():
            for n_el in el.findall(tag):
                r = QRectF(float(n_el.get("x", 0)), float(n_el.get("y", 0)), 
                           float(n_el.get("w", 100)), float(n_el.get("h", 100)))
                
                if tag == "Node":
                    node = ec.Node(r, n_el.get("label"), parent=p)
                elif tag == "Text":
                    node = ec.Text(r, n_el.get("label"), parent=p)
                elif tag == "Process":
                    node = ec.Process(r, n_el.get("label"), parent=p)
                    action_tag = n_el.find("Action")
                    node.action = action_tag.text if action_tag is not None and action_tag.text is not None else ""
                elif tag == "Requirement":
                    node = ec.Requirement(r, n_el.get("label"), parent=p)
                elif tag == "State":
                    node = ec.State(r, n_el.get("label"), parent=p)
                    action_tag = n_el.find("Action")
                    node.action = action_tag.text if action_tag is not None and action_tag.text is not None else ""
                    node.initial = True if n_el.get("initial") == "1" else False
                    init_action_tag = n_el.find("InitAction")
                    if init_action_tag is None:
                        init_action_tag = n_el.get("init_action")
                    node.init_action = init_action_tag.text if hasattr(init_action_tag, 'text') and init_action_tag.text is not None else (init_action_tag if isinstance(init_action_tag, str) else "")
                elif tag == "Port":
                    node = ec.Port(r, n_el.get("label"), parent=p)
                    node.direction = n_el.get("direction", "IN")
                    node.n_class = n_el.get("class", "")
                    node.value = n_el.get("value", "")
                elif tag == "Register":
                    node = ec.Register(r, n_el.get("label"), parent=p, value=n_el.get("value", 0))
                    node.n_class = n_el.get("class", "int")
                elif tag == "SvgNode":
                    node = ec.SvgNode(r, n_el.get("label"), parent=p)

                # RECURSION
                node.children = self.parse_recursive(n_el, node)
                if tag == "SvgNode":
                    svg_data_tag = n_el.find("SvgData")
                    if svg_data_tag is not None and svg_data_tag.text:
                        node.description = svg_data_tag.text
                    else:
                        # Backward compatibility for SVGs stored by filename.
                        filename = n_el.get("filename", "")
                        if filename and os.path.exists(filename):
                            with open(filename, "r", encoding="utf-8") as f:
                                node.description = f.read()
                # Add the node to the parent's children list
                nodes.append(node)

        # LOAD TRANSITIONS BELONGING TO CURRENT LEVEL (p)
        for tr_el in el.findall("Transition"):
            condition_el = tr_el.find("Condition")
            action_el = tr_el.find("Action")
            description_tag = tr_el.find("Description", "")
            tr = ec.Transition(
                tr_el.get("start_id"), 
                tr_el.get("end_id"),
                tr_el.get("label"),
                p,
                condition_el.text if condition_el is not None and condition_el.text is not None else tr_el.get("condition", ""),
                action_el.text if action_el is not None and action_el.text is not None else tr_el.get("action", "")
            )
            tr.description = description_tag.text if description_tag is not None and description_tag.text is not None else ""
            x = float(tr_el.get("x", 100))
            y = float(tr_el.get("y", 100))
            tr.pivot_point = QPointF(x, y)
            tr.add_to_parent()

        # LOAD CONNECTIONS
        for con_el in el.findall("Connection"):
            con = ec.Connection(con_el.get("start_id"), con_el.get("end_id"), p)
            con.add_to_parent()

        # LOAD LINKS
        for link_el in el.findall("Link"):
            link = ec.Link(link_el.get("start_id"), link_el.get("end_id"), link_el.get("label"), p)
            link.add_to_parent()

        return nodes

    def file_open(self, path=None):
        if self.remote_mode:
            self.status_bar.showMessage("Disconnect from the server before opening a local model.", 5000)
            return
        # Si el 'path' és un booleà (enviat pel signal del QAction), el ignorem
        if isinstance(path, bool): path = None
        
        if path:
            selected_path = path
        else:
            selected_path, _ = QFileDialog.getOpenFileName(self, "Load Diagram", "", "XML EdiPro File (*.xdi)")

        if not selected_path: return
        
        try:
            with open(selected_path, encoding="utf-8") as model_file:
                self.load_model_xml(model_file.read())
            self.path = selected_path
            self.update_window_title()
            self.status_bar.showMessage(f"File {self.path} loaded successfully", 3000)

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not load XML: {e}")

    def update_window_title(self):
        title = f"EdiPro {VERSION} Diagram Editor"
        if self.remote_mode and self.remote_client is not None:
            title += f" - {urlparse(self.remote_client.server_url).netloc}"
        elif self.path:
            title += f" - {os.path.basename(self.path)}"
        self.setWindowTitle(title)
            
    def populate_libraries(self):
        """Finds available XDI libraries and loads the first one by default."""
        libs_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "libs")
        paths = [
            os.path.join(libs_dir, filename)
            for filename in sorted(os.listdir(libs_dir))
            if filename.lower().endswith(".xdi")
        ] if os.path.isdir(libs_dir) else []

        self.library_combo.blockSignals(True)
        self.library_combo.clear()
        for path in paths:
            self.library_combo.addItem(os.path.splitext(os.path.basename(path))[0], path)
        self.library_combo.setEnabled(bool(paths))
        self.library_combo.blockSignals(False)

        if paths:
            self.load_library()
        else:
            self.library_items = []
            self.library_list.clear()
            self.status_bar.showMessage("No library files found in ./libs.")

    def load_library(self, index=None):
        """Loads the selected XDI library into the sidebar."""
        path = self.library_combo.currentData()
        self.library_items = []
        self.library_list.clear()
        if not path:
            return

        if not os.path.exists(path):
            self.status_bar.showMessage(f"Library file not found: {path}")
            return

        try:
            tree = ET.parse(path)
            xml_root = tree.getroot()
            root_node_xml = xml_root.find("Node")
            
            if root_node_xml is not None:
                # We reuse a generic parser similar to file_open but without assigning 
                # the result directly to the canvas
                self.library_items = self.parse_recursive(root_node_xml)
                
                for item in self.library_items:
                    self.library_list.addItem(item.label)
        except Exception as e:
            self.status_bar.showMessage(f"Error loading library: {e}")

    def insert_from_library(self):
        """Copies a library item and re-maps all internal IDs to maintain connectivity."""
        selected_idx = self.library_list.currentRow()
        if selected_idx < 0:
            return

        self.canvas.save_snapshot()
        
        # 1. Deep copy the template
        template_node = copy.deepcopy(self.library_items[selected_idx])
        
        # 2. Create an ID Map to fix internal wiring
        id_map = {}

        def generate_new_ids(node):
            old_id = node.id
            new_id = str(uuid.uuid4())
            id_map[old_id] = new_id
            node.id = new_id
            for child in node.children:
                generate_new_ids(child)

        generate_new_ids(template_node)

        # 3. Update Transitions and Connections with the NEW IDs
        def update_internal_refs(node):
            for relation in node.iter_relations():
                relation.start_id = id_map.get(relation.start_id, relation.start_id)
                relation.end_id = id_map.get(relation.end_id, relation.end_id)
                
            for child in node.children:
                update_internal_refs(child)

        update_internal_refs(template_node)

        # 4. Finalize placement
        template_node.rect.moveTopLeft(QPointF(50, 50))
        template_node.parent = self.canvas.current_parent
        self.canvas.active_list.append(template_node)
        self.canvas.update()
        self.populate_diagram_tree()
        self.status_bar.showMessage(f"Inserted {template_node.label}")

    def on_structure_changed(self):
        """Refreshes the left tree view if it is currently visible."""
        if self.tree_panel.isVisible():
            self.populate_diagram_tree()

    def closeEvent(self, event):
        """Overrides the default close event to check for unsaved changes."""

        if (
            self.remote_connect_worker is not None
            and self.remote_connect_worker.isRunning()
        ) or (
            self.remote_command_worker is not None
            and self.remote_command_worker.isRunning()
        ):
            self.status_bar.showMessage("Wait for the remote operation to finish before closing.", 5000)
            event.ignore()
            return

        self.prefs.set_recent(self.path)
        self.prefs.save()

        if self.remote_mode:
            self.disconnect_from_server()
            if self.remote_server is not None:
                self.stop_hosting_remote_session()
            event.accept()
            return

        if self.canvas.modified == False:
            if self.remote_server is not None:
                self.stop_hosting_remote_session()
            event.accept()  # Close without saving
            return
        
        reply = QMessageBox.question(
            self, 
            'Confirm Exit',
            "Are you sure you want to quit? Any unsaved changes will be lost.",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save
        )

        if reply == QMessageBox.StandardButton.Save:
            self.file_save()
            if self.remote_server is not None:
                self.stop_hosting_remote_session()
            event.accept()  # Close the window
        elif reply == QMessageBox.StandardButton.Discard:
            if self.remote_server is not None:
                self.stop_hosting_remote_session()
            event.accept()  # Close without saving
        else:
            event.ignore()  # Keep the window open

# Main       
if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.showMaximized() # or window.show()
    sys.exit(app.exec())
