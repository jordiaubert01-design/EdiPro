import os
import re
import sys
import xml.etree.ElementTree as ET


class CodeGenerator:
    def __init__(self):
        pass

    def sanitize_name(self, name: str) -> str:
        """Converts a label or UUID into a valid Python identifier."""
        if not name:
            return "unnamed"
        return re.sub(r"\W|^(?=\d)", "_", name)

    def get_process_func_name(self, proc: dict) -> str:
        """Generates a unique process function name appending the node ID."""
        label_clean = self.sanitize_name(proc["label"].lower())
        id_clean = self.sanitize_name(proc["id"])
        return f"process_{label_clean}_{id_clean}"

    def generate(self, xml_file: str, output_dir: str):
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        generated_code = self.convert_xdi_to_python(xml_file)
        output_filepath = os.path.join(output_dir, "generated_code.py")
        with open(output_filepath, "w", encoding="utf-8") as f:
            f.write(generated_code)
        print(f"Generated code saved to: {output_filepath}")

    def convert_xdi_to_python(
        self, xdi_filepath: str, output_filepath: str = None
    ) -> str:
        tree = ET.parse(xdi_filepath)
        root = tree.getroot()

        # 1. Extract imports from <Attribute name="import" value="..." />
        imports = ["import sys"]
        for attr in root.findall(".//Attribute[@name='import']"):
            val = attr.attrib.get("value")
            if val:
                if not val.startswith("import ") and not val.startswith(
                    "from "
                ):
                    imports.append(f"import {val}")
                else:
                    imports.append(val)

        # 2. Extract processes, process actions, states, ports, registers, and state actions
        processes = {}
        ports = {}  # port_id -> {label, direction, process_id, process_label}

        for proc in root.findall(".//Process"):
            proc_id = proc.attrib["id"]
            proc_label = proc.attrib["label"]

            # Parse Process-level Action
            proc_action = ""
            proc_act_elem = proc.find("Action")
            if proc_act_elem is not None and proc_act_elem.text:
                proc_action = proc_act_elem.text.strip()

            # Parse Ports
            proc_ports = []
            for port in proc.findall("Port"):
                p_id = port.attrib["id"]
                p_info = {
                    "id": p_id,
                    "label": port.attrib["label"],
                    "direction": port.attrib["direction"],
                    "process_id": proc_id,
                    "process_label": proc_label,
                }
                ports[p_id] = p_info
                proc_ports.append(p_info)

            # Parse Registers
            proc_registers = []
            for reg in proc.findall("Register"):
                reg_info = {
                    "id": reg.attrib["id"],
                    "label": reg.attrib["label"],
                    "value": reg.attrib.get("value", "0"),
                    "class": reg.attrib.get("class", ""),
                    "description": reg.findtext("Description", ""),
                }
                proc_registers.append(reg_info)

            # Parse State actions and init_actions
            init_actions = []
            state_actions = []
            for state in proc.findall("State"):
                init_act = state.attrib.get("init_action", "").strip()
                init_elem = state.find("InitAction")
                if init_elem is not None and init_elem.text:
                    init_act = init_elem.text.strip()
                if init_act:
                    init_actions.append(init_act)

                act_elem = state.find("Action")
                if act_elem is not None and act_elem.text:
                    state_actions.append(act_elem.text.strip())

            processes[proc_id] = {
                "id": proc_id,
                "label": proc_label,
                "ports": proc_ports,
                "registers": proc_registers,
                "proc_action": proc_action,
                "init_actions": init_actions,
                "state_actions": state_actions,
                "in_degree": 0,
            }

        # 3. Parse Connections & Build Dependency Graph
        connections = []
        graph = {proc_id: [] for proc_id in processes}

        for conn in root.findall(".//Connection"):
            start_id = conn.attrib["start_id"]
            end_id = conn.attrib["end_id"]
            connections.append((start_id, end_id))

            if start_id in ports and end_id in ports:
                src_proc = ports[start_id]["process_id"]
                dst_proc = ports[end_id]["process_id"]
                graph[src_proc].append((dst_proc, start_id, end_id))
                processes[dst_proc]["in_degree"] += 1

        # 4. Topological sort to determine process execution order
        queue = [
            proc_id
            for proc_id, data in processes.items()
            if data["in_degree"] == 0
        ]
        execution_order = []

        while queue:
            curr = queue.pop(0)
            execution_order.append(curr)
            for dst_proc, _, _ in graph[curr]:
                processes[dst_proc]["in_degree"] -= 1
                if processes[dst_proc]["in_degree"] == 0:
                    queue.append(dst_proc)

        # 5. Assemble Python Code
        code = []
        code.append(
            "# =========================================================="
        )
        code.append("# Auto-generated Python script from Edi Diagram (.xdi)")
        code.append(
            "# ==========================================================\n"
        )

        # Add imports
        for imp in dict.fromkeys(imports):
            code.append(imp)

        # Global initialization (e.g. VideoCapture)
        code.append("\n# --- Global Initialization ---")
        has_global_init = False
        for proc_id in execution_order:
            proc = processes[proc_id]
            for init_act in proc["init_actions"]:
                code.append(init_act)
                has_global_init = True

        if not has_global_init:
            code.append("# No global initialization statements")

        # Process Functions (with unique Node ID)
        code.append("\n# --- Process Functions ---")
        for proc_id in execution_order:
            proc = processes[proc_id]
            func_name = self.get_process_func_name(proc)

            in_ports = [
                p["label"] for p in proc["ports"] if p["direction"] == "IN"
            ]
            out_ports = [
                p["label"] for p in proc["ports"] if p["direction"] == "OUT"
            ]

            args_str = ", ".join(in_ports)
            code.append(f"def {func_name}({args_str}):")

            body_added = False

            # Declare Registers
            if proc["registers"]:
                code.append("    # Registers")
                for reg in proc["registers"]:
                    val_str = reg["value"]
                    try:
                        val_num = (
                            float(val_str)
                            if "." in val_str
                            else int(val_str)
                        )
                        val_repr = str(val_num)
                    except ValueError:
                        val_repr = repr(val_str) if val_str else "None"
                    code.append(f"    {reg['label']} = {val_repr}")
                body_added = True

            # Process-level Action Execution
            if proc["proc_action"]:
                code.append("    # Process Action")
                for line in proc["proc_action"].splitlines():
                    code.append(f"    {line}")
                body_added = True

            # State-level Actions Execution
            if proc["state_actions"]:
                code.append("    # State Actions")
                for act in proc["state_actions"]:
                    for line in act.splitlines():
                        code.append(f"    {line}")
                body_added = True

            if not body_added:
                code.append("    pass")

            # Return values for output ports
            if out_ports:
                ret_str = ", ".join(out_ports)
                code.append(f"    return {ret_str}")

            code.append("")

        # Main Execution Loop
        code.append("# --- Execution Loop ---")
        code.append("def main():")
        code.append("    while True:")

        port_var_map = {}

        for proc_id in execution_order:
            proc = processes[proc_id]
            func_name = self.get_process_func_name(proc)

            in_ports = [p for p in proc["ports"] if p["direction"] == "IN"]
            out_ports = [p for p in proc["ports"] if p["direction"] == "OUT"]

            arg_vars = []
            for p in in_ports:
                p_id = p["id"]
                var_name = port_var_map.get(p_id, p["label"])
                arg_vars.append(var_name)

            args_call = ", ".join(arg_vars)

            if out_ports:
                out_var_names = []
                for p in out_ports:
                    var_name = f"{proc['label'].lower()}_{p['label'].lower()}"
                    out_var_names.append(var_name)
                    port_var_map[p["id"]] = var_name

                out_call = ", ".join(out_var_names)
                code.append(f"        {out_call} = {func_name}({args_call})")

                for dst_proc, start_port_id, end_port_id in graph[proc_id]:
                    port_var_map[end_port_id] = port_var_map[start_port_id]
            else:
                code.append(f"        {func_name}({args_call})")

        code.append(
            "\n        if 'cv2' in sys.modules and cv2.waitKey(1) & 0xFF == ord('q'):"
        )
        code.append("            break")

        code.append("\n    if 'cap' in globals():")
        code.append("        cap.release()")
        code.append("    if 'cv2' in sys.modules:")
        code.append("        cv2.destroyAllWindows()")

        code.append("\nif __name__ == '__main__':")
        code.append("    main()")

        generated_code = "\n".join(code)

        if output_filepath:
            with open(output_filepath, "w", encoding="utf-8") as f:
                f.write(generated_code)

        return generated_code


if __name__ == "__main__":
    generator = CodeGenerator()
    input_xml = sys.argv[1] if len(sys.argv) > 1 else "diagram.xdi"
    generator.generate(input_xml, "src_generated")