"""
EdiCoderMindmap.py - Diagram to Mermaid Mindmap Generator for EdiPro
Converts .xdi diagrams into interactive and text-based Mermaid Mindmaps.
"""

import os
import re
import sys
import xml.etree.ElementTree as ET

class CodeGenerator:
    def __init__(self, type = "mindmap"):
        self.type = type
        self.node_counter = 0

    def next_id(self, prefix: str = "node") -> str:
        """Generates a clean, unique Mermaid-safe identifier."""
        self.node_counter += 1
        return f"{prefix}_{self.node_counter}"

    def clean_text(self, text: str) -> str:
        """Sanitizes strings for safe inclusion in Mermaid node labels."""
        if not text:
            return ""
        # Remove XML entities, replace double quotes, and flatten linebreaks
        cleaned = text.replace('"', "'").replace("\r\n", " ").replace("\n", " ").strip()
        # Escape brackets that could conflict with Mermaid shape delimiters
        cleaned = re.sub(r"[<>]", "", cleaned)
        return cleaned

    def build_mindmap_recursive(
        self,
        element: ET.Element,
        id_to_label: dict,
        indent_level: int = 1,
    ) -> list:
        """Recursively walks the XDI XML tree and returns indented Mermaid mindmap lines."""
        lines = []
        indent = "  " * indent_level

        # 1. Sub-Processes (Subsystems)
        for proc in element.findall("Process"):
            p_id = self.next_id("proc")
            label = self.clean_text(proc.get("label", "Process"))
            lines.append(f'{indent}🔳 {label}')

            # Parse states local to this process
            local_id_map = {
                s.get("id"): self.clean_text(s.get("label", "State"))
                for s in proc.findall("State")
            }

            # Recurse children inside this process
            lines.extend(
                self.build_mindmap_recursive(proc, local_id_map, indent_level + 1)
            )

        # 2. States (State Machines)
        for state in element.findall("State"):
            s_uid = state.get("id", "")
            s_label = self.clean_text(state.get("label", "State"))
            is_initial = state.get("initial") == "1"
            tag = " [Initial]" if is_initial else ""

            s_id = self.next_id("state")
            lines.append(f'{indent}✴️ {s_label}{tag}')

            # Recurse nested states if hierarchical state machine
            nested_id_map = {
                s.get("id"): self.clean_text(s.get("label", "State"))
                for s in state.findall("State")
            }
            lines.extend(
                self.build_mindmap_recursive(state, nested_id_map, indent_level + 1)
            )

        # 3. Ports
        for port in element.findall("Port"):
            break
            p_label = self.clean_text(port.get("label", "Port"))
            direction = port.get("direction", "IN")
            p_class = port.get("class", "data")
            icon = "➡️" if direction == "IN" else "⬅️"
            pt_id = self.next_id("port")
            lines.append(
                f'{indent}{pt_id}["{icon} Port: {p_label} ({direction}, {p_class})"]'
            )

        # 4. Registers
        for reg in element.findall("Register"):
            break
            r_label = self.clean_text(reg.get("label", "Reg"))
            val = reg.get("value", "0")
            r_id = self.next_id("reg")
            lines.append(f'{indent}{r_id}["🗃️ Reg: {r_label} = {val}"]')

        # 5. Requirements
        for req in element.findall("Requirement"):
            req_label = self.clean_text(req.get("label", "Requirement"))
            req_id = self.next_id("req")
            lines.append(f'{indent}®️ {req_label}')
            lines.extend(
                self.build_mindmap_recursive(req, nested_id_map, indent_level + 1)
            )

        # 6. Text Notes
        for note in element.findall("Text"):
            break
            desc = note.find("Description")
            note_text = (
                self.clean_text(desc.text)
                if desc is not None and desc.text
                else self.clean_text(note.get("label", "Note"))
            )
            t_id = self.next_id("note")
            lines.append(f'{indent}{t_id}["📝 Note: {note_text}"]')

        # 7. SVG Nodes
        for svg in element.findall("SvgNode"):
            break
            svg_label = self.clean_text(svg.get("label", "SVG Drawing"))
            svg_id = self.next_id("svg")
            lines.append(f'{indent}{svg_id}["🖼️ Graphic: {svg_label}"]')

        return lines

    def convert_xdi_to_mermaid(self, xdi_filepath: str) -> str:
        """Parses an .xdi file and generates the Mermaid mindmap text."""
        tree = ET.parse(xdi_filepath)
        root_el = tree.getroot()
        root_node = root_el.find("Node")

        if root_node is None:
            raise ValueError("Invalid XDI format: No root <Node> found.")

        self.node_counter = 0
        root_label = self.clean_text(root_node.get("label", "System"))

        mermaid_lines = ["```mermaid", self.type, f'  root(("🔲 Root: {root_label}"))']

        # Pre-map IDs for top-level states and transitions
        top_id_map = {
            s.get("id"): self.clean_text(s.get("label", "State"))
            for s in root_node.findall("State")
        }

        # Build recursive structure
        content = self.build_mindmap_recursive(root_node, top_id_map, indent_level=2)
        mermaid_lines.extend(content)

        mermaid_lines.append("```")

        return "\n".join(mermaid_lines)

    def generate_html_viewer(self, mermaid_code: str, title: str = "Diagram Mindmap") -> str:
        """Embeds the Mermaid syntax in a standalone, zoomable HTML file."""
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>{title}</title>
  <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
  <style>
    body {{
      margin: 0;
      padding: 20px;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      background-color: #0f172a;
      color: #f8fafc;
      overflow: auto;
    }}
    h1 {{
      font-size: 1.25rem;
      font-weight: 600;
      margin-bottom: 12px;
      color: #38bdf8;
    }}
    .mermaid {{
      display: flex;
      justify-content: center;
      background-color: #1e293b;
      padding: 24px;
      border-radius: 8px;
      box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
    }}
  </style>
</head>
<body>
  <h1>Diagram Structure: {title}</h1>
  <div class="mermaid">
{mermaid_code}
  </div>
  <script>
    mermaid.initialize({{
      startOnLoad: true,
      theme: 'dark',
      mindmap: {{
        useMaxWidth: false
      }}
    }});
  </script>
</body>
</html>"""

    def generate(self, xml_file: str, output_dir: str):
        """Standard EdiPro compiler entry point."""
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        mermaid_code = self.convert_xdi_to_mermaid(xml_file)

        # 1. Output pure Mermaid source (.md)
        mmd_path = os.path.join(output_dir, "diagram_mindmap.md")
        with open(mmd_path, "w", encoding="utf-8") as f:
            f.write(mermaid_code)
        print(f"Generated Mermaid Mindmap source: {mmd_path}")

        # 2. Output standalone HTML viewer (.html)
        doc_title = os.path.splitext(os.path.basename(xml_file))[0]
        html_content = self.generate_html_viewer(mermaid_code, title=doc_title)
        html_path = os.path.join(output_dir, "diagram_mindmap.html")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html_content)
        print(f"Generated standalone Mindmap HTML viewer: {html_path}")

if __name__ == "__main__":
    type1 = "ishikawa-beta"
    type2 = "treemap-beta"
    type3 = "treeView-beta"
    generator = CodeGenerator(type3)
    input_file = sys.argv[1] if len(sys.argv) > 1 else "diagram.xdi"
    output_directory = sys.argv[2] if len(sys.argv) > 2 else "src_generated"
    generator.generate(input_file, output_directory)
