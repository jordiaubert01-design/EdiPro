import os
import xml.etree.ElementTree as ET
import re
import sys
from datetime import datetime


def sanitize_name(name):
    """Converts a label into a valid SCL identifier (e.g., 'My State 1' -> 'My_State_1')."""
    if not name:
        return "unnamed"
    return re.sub(r'\W|^(?=\d)', '_', name)


def map_type(c_type):
    """Maps standard C/generic types to Siemens SCL data types."""
    if not c_type:
        return "REAL"
    t = c_type.lower().strip()
    if t in ["double", "float", "real"]:
        return "REAL"
    elif t in ["int", "int_32", "dint", "integer"]:
        return "INT"
    elif t in ["bool", "boolean"]:
        return "BOOL"
    elif t in ["string"]:
        return "STRING"
    return "REAL"


def translate_expr(expr):
    """Translates C-style expressions to Siemens SCL expression syntax."""
    if not expr or not expr.strip():
        return "TRUE"
    expr = expr.strip()
    # Relational operators
    expr = re.sub(r'!=', '<>', expr)
    expr = re.sub(r'==', '=', expr)
    # Logical operators
    expr = re.sub(r'\b&&\b', 'AND', expr)
    expr = re.sub(r'\b\|\|\b', 'OR', expr)
    expr = re.sub(r'!(?=[a-zA-Z_\(])', 'NOT ', expr)
    # Boolean literals
    expr = re.sub(r'\btrue\b', 'TRUE', expr)
    expr = re.sub(r'\bfalse\b', 'FALSE', expr)
    return expr


def translate_stmt(stmt):
    """Translates C-style action statements into valid SCL statements."""
    if not stmt or not stmt.strip():
        return []
    out = []
    for line in stmt.strip().split('\n'):
        line = line.strip()
        if not line:
            continue
        if line.endswith(';'):
            line = line[:-1].strip()

        # Convert C assignment (=) to SCL assignment (:=)
        if '=' in line and not any(op in line for op in ['<=', '>=', '<>', '==']):
            parts = line.split('=', 1)
            lhs = parts[0].strip()
            rhs = translate_expr(parts[1].strip())
            out.append(f"{lhs} := {rhs};")
        else:
            out.append(f"{translate_expr(line)};")
    return out


class CodeGenerator:
    def __init__(self):
        self.globals = []  # Tuples of (name, scl_type, init_value)
        self.process_implementations = []
        self.wire_vars = {}  # Maps Port ID to global wire variable name

    def print_header(self, root_node, f, filename):
        f.write(f"// ========================================================\n")
        f.write(f"// Auto-generated SCL Code from EdiPro Diagram {filename}\n")
        f.write(f"// Target System: Siemens S7-1200 / S7-1500 / S7-300 / S7-400\n")
        f.write(f"// Generation Date: {datetime.today().strftime('%Y-%m-%d')}\n")
        for attrib in root_node.findall("Attribute"):
            if not attrib.get("name").startswith("#"):
                f.write(f"// {attrib.get('name')} : {attrib.get('value')}\n")
        f.write(f"// ========================================================\n\n")

    def print_global_db(self, f):
        """Generates the Siemens Global Data Block (DB) holding all global wires and states."""
        f.write('DATA_BLOCK "EdiPro_Globals"\n')
        f.write('{ S7_Optimized_Access := \'TRUE\' }\n')
        f.write('VERSION : 0.1\n')
        f.write('   VAR\n')
        f.write('      T : DINT := 0; // System Timer Quanta\n')
        for name, scl_type, val in self.globals:
            f.write(f'      {name} : {scl_type} := {val};\n')
        f.write('   END_VAR\n')
        f.write('BEGIN\n')
        f.write('END_DATA_BLOCK\n\n')

    def traverse_and_compile(self, node):
        """Recursively compiles process functions bottom-up to maintain dependency order."""
        for child_proc in node.findall("Process"):
            self.traverse_and_compile(child_proc)
            impl_txt = self.process_node_func(child_proc)
            self.process_implementations.append("\n".join(impl_txt))

    def generate(self, xml_file, output_dir="."):
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        tree = ET.parse(xml_file)
        root_node = tree.getroot().find("Node")

        if root_node is None:
            print("Error: Could not find Root Node in XML.")
            return

        output_label = root_node.get("label", "output")
        output_file = output_label + ".scl"
        file_path = os.path.join(output_dir, output_file)

        # Reset containers
        self.globals.clear()
        self.process_implementations.clear()
        self.wire_vars.clear()

        # Pass 1: Scan all connections to create global "Wire" variables
        self.identify_wires(tree.getroot())

        # Pass 2: Process diagram hierarchy
        self.traverse_and_compile(root_node)
        root_main_body = self.process_node(root_node)

        # Pass 3: Assemble and write the final SCL file
        with open(file_path, 'w', encoding='utf-8') as f:
            self.print_header(root_node, f, file_path)

            # Write top-level ports to global DB
            for io in root_node.findall("Port"):
                p_typ = map_type(io.get("class", "double"))
                p_lab = sanitize_name(io.get("label"))
                p_val = io.get("value", "0.0")
                self.globals.append((p_lab, p_typ, p_val))

            # Print Global Data Block
            self.print_global_db(f)

            # Print Process Function Implementations
            f.write("// --- Process Functions ---\n\n")
            f.write("\n\n".join(self.process_implementations) + "\n\n")

            # Create Main Program Sweep (OB1 equivalent)
            root_node_label = sanitize_name(root_node.get("label", "Main"))
            f.write(f"// --- Main Program Sweep (OB1 / Main Block) : {root_node_label} ---\n")
            f.write(f'ORGANIZATION_BLOCK "OB1_{root_node_label}"\n')
            f.write('TITLE = "Main System Processing Cycle"\n')
            f.write('{ S7_Optimized_Access := \'TRUE\' }\n')
            f.write('VERSION : 0.1\n')
            f.write('BEGIN\n')

            for line in root_main_body:
                f.write(f"    {line}\n")

            f.write('END_ORGANIZATION_BLOCK\n')

        print(f"Successfully generated SCL code: {output_file}")

    def identify_wires(self, root_el):
        """Finds all Connection tags and defines global variables for them."""
        for conn in root_el.iter("Connection"):
            s_id = conn.get("start_id")
            e_id = conn.get("end_id")

            wire_name = f"wire_{sanitize_name(s_id[:8])}_{sanitize_name(e_id[:8])}"
            self.globals.append((wire_name, "REAL", "0.0"))

            self.wire_vars[s_id] = wire_name
            self.wire_vars[e_id] = wire_name

    def process_node_func(self, node):
        name = sanitize_name(node.get("label", "Process"))
        func_name = f"{name}_Step"

        ports = node.findall("Port")
        registers = node.findall("Register")

        temp_vars = []
        for p in ports:
            p_lab = sanitize_name(p.get("label"))
            p_type = map_type(p.get("class", "double"))
            temp_vars.append(f"      {p_lab} : {p_type};")
        for r in registers:
            r_lab = sanitize_name(r.get("label"))
            r_type = map_type(r.get("class", "double"))
            temp_vars.append(f"      {r_lab} : {r_type};")

        body = [
            f'FUNCTION "{func_name}" : VOID',
            f'TITLE = "{name} Process Function"',
            '{ S7_Optimized_Access := \'TRUE\' }',
            'VERSION : 0.1'
        ]

        if temp_vars:
            body.append('   VAR_TEMP')
            body.extend(temp_vars)
            body.append('   END_VAR')

        body.append('BEGIN')
        body.extend(self.process_node(node))
        body.append('END_FUNCTION')

        return body

    def process_fsm_recursive(self, container_node, prefix_name, indent="    "):
        """Recursively converts FSM states and transitions into SCL CASE statements."""
        states = container_node.findall("State")
        transitions = container_node.findall("Transition")

        if not states:
            return []

        state_map = {}
        init_state_val = 1

        for idx, s in enumerate(states, start=1):
            s_label = f"{prefix_name}_{sanitize_name(s.get('label'))}"
            s_id = s.get("id")
            state_map[s_id] = (idx, s_label)

            if s.get("initial") == "1":
                init_state_val = idx

        state_var_name = f"{prefix_name}_current_state"
        self.globals.append((state_var_name, "INT", str(init_state_val)))

        fsm_lines = [f'{indent}CASE "EdiPro_Globals".{state_var_name} OF']

        for idx, s in enumerate(states, start=1):
            s_idx, s_label = state_map[s.get("id")]
            s_id = s.get("id")

            fsm_lines.append(f'{indent}    {s_idx}: // State: {s_label}')

            # Execute State actions
            action_tag = s.find("Action")
            action_text = action_tag.text if action_tag is not None else ""
            if action_text and action_text.strip():
                for stmt in translate_stmt(action_text):
                    fsm_lines.append(f'{indent}        {stmt}')

            # Nested FSMs
            nested_states = s.findall("State")
            if nested_states:
                fsm_lines.append(f'{indent}        // --- Inner Nested State Machine Logic ---')
                nested_code = self.process_fsm_recursive(s, s_label, indent + "        ")
                fsm_lines.extend(nested_code)

            # Transitions
            out_trans = [t for t in transitions if t.get("start_id") == s_id]
            for t in out_trans:
                cond = t.get("condition", "TRUE")
                if cond == "[cond]" or not cond.strip():
                    cond = "TRUE"
                cond = translate_expr(cond)

                t_action = t.get("action", "")
                target_id = t.get("end_id")
                target_info = state_map.get(target_id)

                if target_info:
                    target_idx, target_label = target_info
                    fsm_lines.append(f'{indent}        IF {cond} THEN')
                    if t_action and t_action != "action()":
                        for stmt in translate_stmt(t_action):
                            fsm_lines.append(f'{indent}            {stmt}')
                    fsm_lines.append(f'{indent}            "EdiPro_Globals".{state_var_name} := {target_idx}; // -> {target_label}')
                    fsm_lines.append(f'{indent}            "EdiPro_Globals".T := 0;')
                    fsm_lines.append(f'{indent}        END_IF;')

        fsm_lines.append(f'{indent}END_CASE;')
        return fsm_lines

    def process_node(self, node):
        name = sanitize_name(node.get("label", "Process"))
        states = node.findall("State")
        sub_procs = node.findall("Process")
        ports = node.findall("Port")

        body = []

        # READ PHASE: Read global wire inputs into local variables
        for p in ports:
            p_label = sanitize_name(p.get("label"))
            if p.get("direction") == "IN" and p.get("id") in self.wire_vars:
                wire_var = self.wire_vars[p.get("id")]
                body.append(f'    {p_label} := "EdiPro_Globals".{wire_var}; // Read input from wire')

        # Continuous Action Logic
        action_tag = node.find("Action")
        proc_action_text = action_tag.text if action_tag is not None else ""
        if proc_action_text and proc_action_text.strip():
            body.append("\n    // Continuous Process Logic")
            for stmt in translate_stmt(proc_action_text):
                body.append(f"    {stmt}")
            body.append("")

        # Run nested process pipelines
        for p in sub_procs:
            p_name = sanitize_name(p.get("label", "Process"))
            body.append(f'    "{p_name}_Step"();')

        if sub_procs and states:
            body.append("")

        # State Machine Evaluation Loop
        if states:
            fsm_code = self.process_fsm_recursive(node, name, "    ")
            body.extend(fsm_code)
            body.append('    "EdiPro_Globals".T := "EdiPro_Globals".T + 10;')

        # WRITE PHASE: Write local computed output values back out to global wires
        for p in ports:
            if p.get("direction") == "OUT" and p.get("id") in self.wire_vars:
                wire_var = self.wire_vars[p.get("id")]
                p_label = sanitize_name(p.get("label"))
                body.append(f'    "EdiPro_Globals".{wire_var} := {p_label}; // Write output to wire')

        return body


if __name__ == "__main__":
    generator = CodeGenerator()
    if len(sys.argv) > 1:
        input_xml = sys.argv[1]
    else:
        input_xml = "diagram.xdi"
    generator.generate(input_xml, "src_generated")