import os
import re
import xml.etree.ElementTree as ET
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTextBrowser, 
                             QLineEdit, QPushButton, QLabel, QMessageBox)
from PyQt6.QtCore import QThread, pyqtSignal
from google import genai
from google.genai import types

class genai_fake:
    
    class Client:
        def __init__(self, api_key):
            self.api_key = api_key

        class models:
            @staticmethod
            def generate_content(model, contents, config):
                # This is a placeholder for the actual API call.
                # In practice, you would use the real genai.Client and its methods.
                return type('Response', (object,), {'text': f"Simulated response for prompt: {contents}"})()

class GeminiWorker(QThread):
    response_received = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(self, prompt, xml_context="", api_key=None):
        super().__init__()
        self.prompt = prompt
        self.xml_context = xml_context
        self.api_key = api_key  # <--- Now strictly uses the passed API key

    def run(self):
        try:
            if not self.api_key:
                self.error_occurred.emit("Gemini API Key is missing.")
                return

            client = genai.Client(api_key=self.api_key)
            
            sys_instruct = (
                "You are an AI assistant for the EdiPro diagram editor. "
                "You help users build state machines and dataflow diagrams. "
                "If asked to generate components, output valid EdiPro .xdi XML inside an ```xml block. "
                "Do NOT include the <EdiDiagram> root, just generate the requested <Process>, <State>, <Port>, etc. nodes."
            )

            full_prompt = f"Current Canvas Context:\n{self.xml_context}\n\nUser: {self.prompt}"

            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=full_prompt,
                config={
                    "temperature": 0.7,
                    "max_output_tokens": 500
                }
            )

            self.response_received.emit(response.text)

        except Exception as e:
            self.error_occurred.emit(str(e))

class GeminiPanel(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.last_generated_xml = None
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)

        title = QLabel("<b>✨ Gemini AI Builder</b>")
        layout.addWidget(title)

        # Chat history display
        self.chat_display = QTextBrowser()
        self.chat_display.setOpenExternalLinks(True)
        layout.addWidget(self.chat_display)

        # Hidden button that appears when Gemini generates XML
        self.btn_apply = QPushButton("✨ Apply XML to Diagram")
        self.btn_apply.setStyleSheet("background-color: #2563eb; color: white; font-weight: bold; padding: 6px; border-radius: 4px;")
        self.btn_apply.setVisible(False)
        self.btn_apply.clicked.connect(self.apply_xml_to_diagram)
        layout.addWidget(self.btn_apply)

        # Input Area
        input_layout = QHBoxLayout()
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("E.g., Create a process with 2 states...")
        self.input_field.returnPressed.connect(self.send_message)
        
        self.btn_send = QPushButton("Send")
        self.btn_send.clicked.connect(self.send_message)

        input_layout.addWidget(self.input_field)
        input_layout.addWidget(self.btn_send)
        layout.addLayout(input_layout)

    def get_context(self):
        """Generates a lightweight XML map of the current canvas so Gemini knows what exists."""
        context = ["<CurrentDiagram>"]
        for child in self.main_window.canvas.active_list:
            context.append(f"  <{child.n_type} id='{child.id}' label='{child.label}'/>")
        context.append("</CurrentDiagram>")
        return "\n".join(context)

    def send_message(self):
        api_key = "AlzaSyBa4TRc2ZZji7-acshysgPI-s-MgLjjW44"
        prompt = self.input_field.text().strip()
        if not prompt:
            return

        self.chat_display.append(f"<b style='color:#2563eb;'>You:</b> {prompt}<br>")
        self.input_field.clear()
        self.btn_send.setEnabled(False)

        # Start background thread, passing the explicit API key
        xml_context = self.get_context()
        self.worker = GeminiWorker(prompt, xml_context, api_key=api_key)
        self.worker.response_received.connect(self.on_response)
        self.worker.error_occurred.connect(self.on_error)
        self.worker.start()

    def on_response(self, response_text):
        self.btn_send.setEnabled(True)
        
        # Detect XML blocks in the response
        xml_match = re.search(r"```xml\s*(.*?)\s*```", response_text, re.DOTALL)
        if xml_match:
            self.last_generated_xml = xml_match.group(1)
            self.btn_apply.setVisible(True)
        else:
            self.btn_apply.setVisible(False)

        formatted_text = response_text.replace("\n", "<br>")
        self.chat_display.append(f"<b>Gemini:</b> {formatted_text}<hr>")

    def on_error(self, error_msg):
        self.btn_send.setEnabled(True)
        self.chat_display.append(f"<font color='red'><b>Error:</b> {error_msg}</font><hr>")

    def apply_xml_to_diagram(self):
        if not self.last_generated_xml:
            return

        try:
            # Wrap the raw nodes in a TempRoot so ElementTree can parse multiple sibling elements
            wrapped_xml = f"<TempRoot>{self.last_generated_xml}</TempRoot>"
            temp_root = ET.fromstring(wrapped_xml)

            self.main_window.canvas.save_snapshot()
            
            # Use EdiPro's native recursive parser to convert XML directly into objects
            new_children = self.main_window.parse_recursive(temp_root, self.main_window.canvas.current_parent)
            
            # Translate them slightly so they spawn visibly in the center
            for child in new_children:
                if hasattr(child, 'rect'):
                    child.rect.translate(150, 150)
            
            self.main_window.canvas.active_list.extend(new_children)
            self.main_window.canvas.update()
            self.main_window.populate_diagram_tree()
            
            self.btn_apply.setVisible(False)
            self.chat_display.append("<i>Components successfully added to the canvas!</i><hr>")
        except Exception as e:
            QMessageBox.critical(self, "XML Application Error", f"Could not parse Gemini XML:\n{e}")



if __name__ == "__main__":
    import sys
    from PyQt6.QtWidgets import QApplication, QMainWindow

    class MainWindow(QMainWindow):
        def __init__(self):
            super().__init__()
            self.canvas = type('Canvas', (object,), {'active_list': [], 'save_snapshot': lambda: None, 'update': lambda: None, 'current_parent': None})()
            self.prefs = type('Prefs', (object,), {'data': {}, 'save': lambda: None})()
            self.parse_recursive = lambda xml_element, parent: []  # Placeholder for actual parsing logic
            self.populate_diagram_tree = lambda: None  # Placeholder for actual tree population logic

            self.gemini_panel = GeminiPanel(self)
            self.setCentralWidget(self.gemini_panel)
            self.setWindowTitle("EdiPro with Gemini AI Builder")
            self.resize(800, 600)

    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
