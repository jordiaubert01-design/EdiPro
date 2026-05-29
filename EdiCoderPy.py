import xml.etree.ElementTree as ET
import re
import sys

def sanitize_name(name):
    """Converts a label into a valid C identifier."""
    if not name:
        return "unnamed"
    return re.sub(r'\W|^(?=\d)', '_', name)

class CodeGenerator:
    def __init__(self):
        self.prototypes = []
        self.enums = []
        self.globals = []
        self.functions = []
        self.wire_vars = {} # Maps Port ID to a global wire variable name

    def generate(self, xml_file, output_file):
        tree = ET.parse(xml_file)
        root_node = tree.getroot().find("Node") 
        
        if root_node is None:
            print("Error: Could not find Root Node in XML.")
            return
        
        self.identify_wires(tree.getroot())
        self.process_node(root_node)

        with open(output_file, 'w') as f:
            f.write("/* Auto-generated C Code from EdiPro Diagram */\n")
            f.write("#include <stdio.h>\n#include <stdbool.h>\n#include <string.h>\n\n")

            f.write("/* --- Global Variables & State Variables --- */\n")
            f.write("\n".join(self.globals) + "\n\n")

            f.write("/* --- State Enums --- */\n")
            f.write("\n".join(self.enums) + "\n\n")

            f.write("/* --- Function Prototypes --- */\n")
            f.write("\n".join(self.prototypes) + "\n\n")

            f.write("/* --- Process Implementations --- */\n")
            f.write("\n".join(self.functions) + "\n\n")

            root_func_name = sanitize_name(root_node.get("label", "Root")) + "_step"
            f.write("int main(void) {\n    while(1) {\n")
            f.write(f"        {root_func_name}();\n")
            f.write("    }\n    return 0;\n}\n")
            
        print(f"Successfully generated: {output_file}")
        
    def identify_wires(self, root_el):
        for conn in root_el.iter("Connection"):
            s_id = conn.get("start_id")
            e_id = conn.get("end_id")
            wire_name = f"wire_{sanitize_name(s_id[:8])}_{sanitize_name(e_id[:8])}"
            self.globals.append(f"double {wire_name} = 0.0; // Wire for connections")
            self.wire_vars[s_id] = wire_name
            self.wire_vars[e_id] = wire_name

    def process_node(self, node):
        name = sanitize_name(node.get("label", "Process"))
        func_name = f"{name}_step"
        
        states = node.findall("State")
        sub_procs = node.findall("Process")
        transitions = node.findall("Transition")
        ports = node.findall("Port")

        # --- NEW: Extract Process-level Action ---
        # In EdiPro, Process actions are stored in an <Action> child 
        proc_action_tag = node.find("Action")
        proc_action_text = proc_action_tag.text if proc_action_tag is not None else ""

        # Depth-First Recursion
        for p in sub_procs:
            self.process_node(p)
            
        self.prototypes.append(f"void {func_name}(void);")
        
        # Generate State Enums
        state_map = {}
        if states:
            enum_name = f"{name}_State_t"
            state_names = [sanitize_name(s.get("label")) for s in states]
            init_state = next((sanitize_name(s.get("label")) for s in states if s.get("initial") == "1"), state_names[0])
            self.enums.append(f"typedef enum {{ {', '.join(state_names)} }} {enum_name};")
            self.globals.append(f"{enum_name} {name}_current_state = {init_state};")
            for s in states: state_map[s.get("id")] = sanitize_name(s.get("label"))

        body = [f"void {func_name}(void) {{"]
        
        # 1. READ PHASE: Refresh local variables/ports from Wires [cite: 32]
        for p in ports:
            p_label = sanitize_name(p.get("label"))
            # Ensure local variables for ports exist (simplified as doubles for this example)
            self.globals.append(f"double {name}_{p_label} = 0.0;")
            if p.get("direction") == "IN" and p.get("id") in self.wire_vars:
                body.append(f"    {name}_{p_label} = {self.wire_vars[p.get('id')]};")

        # --- NEW: 2. PROCESS ACTION PHASE ---
        # This code runs continuously every time the process step is called
        if proc_action_text and proc_action_text.strip():
            body.append("    /* Continuous Process Logic */")
            for line in proc_action_text.strip().split('\n'):
                # We replace port labels with C-namespaced variables
                for p in ports:
                    line = line.replace(p.get("label"), f"{name}_{sanitize_name(p.get('label'))}")
                body.append(f"    {line.strip()}")
            body.append("")

        # 3. SUB-PROCESS CALLS
        for p in sub_procs:
            body.append(f"    {sanitize_name(p.get('label'))}_step();")
            
        # 4. STATE MACHINE LOGIC [cite: 247, 248, 250, 251]
        if states:
            body.append(f"    switch({name}_current_state) {{")
            for s in states:
                s_label = sanitize_name(s.get("label"))
                body.append(f"        case {s_label}:")
                # State Action
                s_action = s.find("Action").text if s.find("Action") is not None else ""
                if s_action:
                    for line in s_action.strip().split('\n'):
                        body.append(f"            {line.strip()}")
                # Transitions
                for t in [t for t in transitions if t.get("start_id") == s.get("id")]:
                    cond = t.get("condition", "1").replace("[cond]", "1")
                    target = state_map.get(t.get("end_id"))
                    if target:
                        body.append(f"            if ({cond}) {{ {name}_current_state = {target}; }}")
                body.append(f"            break;")
            body.append("    }")
        
        # 5. WRITE PHASE: Update Wires from Output Ports [cite: 33]
        for p in ports:
            if p.get("direction") == "OUT" and p.get("id") in self.wire_vars:
                p_label = sanitize_name(p.get("label"))
                body.append(f"    {self.wire_vars[p.get('id')]} = {name}_{p_label};")

        body.append("}\n")
        self.functions.append("\n".join(body))

if __name__ == "__main__":
    CodeGenerator().generate(sys.argv[1] if len(sys.argv) > 1 else "diagram.xdi", "main.c")
    