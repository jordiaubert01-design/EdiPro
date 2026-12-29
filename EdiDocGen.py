# EdiPro HTML Doc Generation
# Author: Jordi Aubert
# 2026
import base64
from airium import Airium
from PyQt6.QtCore import QBuffer, QIODevice, Qt
from PyQt6.QtGui import QPainter, QPixmap


def generate_html_report(root_node, canvas, path, status_callback=None):
    document = Airium()

    def get_level_image_b64(parent_node):
        """Capture a localized image of the children within a parent node."""
        bbox = parent_node.get_children_bounding_box()
        export_rect = bbox.adjusted(-20, -20, 20, 20)

        pixmap = QPixmap(int(export_rect.width()), int(export_rect.height()))
        pixmap.fill(Qt.GlobalColor.white)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(-export_rect.topLeft())

        level_id_map = {node.id: node for node in parent_node.children}
        canvas.draw_transitions(
            painter, level_id_map, parent_node.transitions, show_actions=True
        )
        canvas.draw_connections(painter, level_id_map, parent_node.connections)

        for child in parent_node.children:
            child.draw(painter, canvas.theme, False)
            if child.children:
                canvas.draw_miniature(painter, child)
        painter.end()

        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        pixmap.save(buffer, "PNG")
        return base64.b64encode(buffer.data().data()).decode("utf-8")

    def build_toc(node):
        """Generate the Table of Contents links."""
        with document.li():
            document.a(_t=node.label, href=f"#section-{node.id}")
            sub_processes = [child for child in node.children if child.n_type == "Process"]
            if sub_processes:
                with document.ul():
                    for child in sub_processes:
                        build_toc(child)

    def render_level_content(node, depth=0):
        """Render report content and detail tables recursively."""
        with document.div(id=f"section-{node.id}", klass="level-section"):
            title_prefix = "Root System" if node.parent is None else "Subsystem"
            document.h2(_t=f"{title_prefix}: {node.label}")

            description = node.description if node.description else "No description available."
            action = getattr(node, "action", "")
            document.p(_t=f"Description: {description}")
            if action and action.strip():
                document.p(_t="Continuous Action Logic:")
                document.p(_t=action, klass="code-text")

            if node.children:
                image_data = get_level_image_b64(node)
                with document.div(klass="diagram-wrapper"):
                    document.img(src=f"data:image/png;base64,{image_data}", alt=f"{node.label} diagram")

            ports = [child for child in node.children if child.n_type == "Port"]
            if ports:
                document.h3(_t="Interface Definition (Ports)")
                with document.table(klass="report-table"):
                    with document.tr():
                        document.th(_t="Direction")
                        document.th(_t="Port Name")
                        document.th(_t="Type")
                        document.th(_t="Value")
                        document.th(_t="Description")
                    for port in ports:
                        with document.tr():
                            document.td(_t=port.direction)
                            document.td(_t=port.label)
                            document.td(_t=getattr(port, "n_class", "N/A"))
                            document.td(_t=str(getattr(port, "value", 0)))
                            document.td(_t=port.description)

            registers = [child for child in node.children if child.n_type == "Register"]
            if registers:
                document.h3(_t="Internal Registers")
                with document.table(klass="report-table"):
                    with document.tr():
                        document.th(_t="Register Name")
                        document.th(_t="Type")
                        document.th(_t="Value")
                        document.th(_t="Description")
                    for register in registers:
                        with document.tr():
                            document.td(_t=register.label)
                            document.td(_t=getattr(register, "n_class", "N/A"))
                            document.td(_t=str(getattr(register, "value", 0)))
                            document.td(_t=register.description)

            states = [child for child in node.children if child.n_type == "State"]
            if states:
                document.h3(_t="State Machine Logic")
                with document.table(klass="report-table"):
                    with document.tr():
                        document.th(_t="State")
                        document.th(_t="Action Script")
                        document.th(_t="Initial")
                        document.th(_t="Init Action")
                        document.th(_t="Description")
                    for state in states:
                        with document.tr():
                            document.td(_t=state.label)
                            with document.td(klass="code-text"):
                                document(state.action if state.action else "")
                            document.td(_t="Yes" if state.initial else "No")
                            with document.td(klass="code-text"):
                                init_action = getattr(state, "init_action", "")
                                document(init_action if init_action else "")
                            document.td(_t=state.description)

            if node.transitions:
                document.h3(_t="Transitions")
                id_map = {child.id: child.label for child in node.children}
                with document.table(klass="report-table"):
                    with document.tr():
                        document.th(_t="Label")
                        document.th(_t="Source State")
                        document.th(_t="Target State")
                        document.th(_t="Condition")
                        document.th(_t="Action")
                    for transition in node.transitions:
                        with document.tr():
                            document.td(_t=transition.label)
                            document.td(_t=id_map.get(transition.start_id, transition.start_id))
                            document.td(_t=id_map.get(transition.end_id, transition.end_id))
                            with document.td(klass="code-text"):
                                document(transition.condition if transition.condition else "")
                            with document.td(klass="code-text"):
                                document(transition.action if transition.action else "")

            if node.connections:
                document.h3(_t="Signal Connections")

                def resolve_endpoint(endpoint_id):
                    for child in node.children:
                        if child.id == endpoint_id:
                            return child.label
                        for sub_node in child.children:
                            if sub_node.id == endpoint_id:
                                return f"{child.label}.{sub_node.label}"
                    return endpoint_id

                with document.table(klass="report-table"):
                    with document.tr():
                        document.th(_t="Source Component / Port")
                        document.th(_t="Target Component / Port")
                    for connection in node.connections:
                        with document.tr():
                            document.td(_t=resolve_endpoint(connection.start_id))
                            document.td(_t=resolve_endpoint(connection.end_id))

            document.a(_t="↑ Back to Table of Contents", href="#toc", klass="back-link")

            for child in node.children:
                if child.n_type == "Process":
                    render_level_content(child, depth + 1)

    document("<!DOCTYPE html>")
    with document.html():
        with document.head():
            document.meta(charset="utf-8")
            document.title(_t=f"EdiPro System Documentation - {root_node.label}")
            with document.style():
                document("""
                    body { font-family: 'Segoe UI', sans-serif; padding: 40px; color: #333; line-height: 1.6; }
                    #toc { background: #f8f9fa; padding: 20px; border: 1px solid #ddd; border-radius: 8px; margin-bottom: 40px; }
                    .level-section { border-top: 3px solid #3498db; margin-top: 50px; padding-top: 20px; }
                    .diagram-wrapper { text-align: center; background: white; border: 1px solid #eee; padding: 20px; margin: 20px 0; }
                    .report-table { width: 100%; border-collapse: collapse; margin: 20px 0; }
                    .report-table th, .report-table td { border: 1px solid #ddd; padding: 12px; }
                    .report-table th { background-color: #3498db; color: white; }
                    .code-text { font-family: 'Consolas', monospace; background: #f4f4f4; white-space: pre-wrap; font-size: 0.9em; }
                    .back-link { font-size: 0.8em; color: #3498db; text-decoration: none; display: block; margin-top: 10px; }
                """)

        with document.body():
            document.h1(_t=f"Edi System : {root_node.label}")
            with document.div(id="toc"):
                document.h2(_t="Table of Contents")
                with document.ul():
                    build_toc(root_node)
            render_level_content(root_node)
            document.p(_t="(c) EdiPro, 2026", klass="code-text")

    if path:
        with open(path, "w", encoding="utf-8") as output_file:
            output_file.write(str(document))
        if status_callback:
            status_callback(f"Full report saved to {path}")