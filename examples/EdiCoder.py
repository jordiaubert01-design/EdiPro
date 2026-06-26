import xml.etree.ElementTree as ET
import re
import sys
from datetime import datetime

def sanitize_name(name):
    """Converts a label into a valid C identifier (e.g., 'My State 1' -> 'My_State_1')."""
    if not name:
        return "unnamed"
    return re.sub(r'\W|^(?=\d)', '_', name)

class CodeGenerator:
    def __init__(self):
        self.prototypes = []
        self.enums = []
        self.globals = []
        self.states = []
        self.functions = []
        self.wire_vars = {} # Maps Port ID to a global wire variable name

    def generate(self, xml_file, output_file):
        tree = ET.parse(xml_file)
        # The XML starts with <EdiDiagram> containing a <Node label="Root"> [cite: 252]
        root_node = tree.getroot().find("Node") 
        
        if root_node is None:
            print("Error: Could not find Root Node in XML.")
            return
        
        # Pass 1: Scan all connections to create global "Wire" variables 
        self.identify_wires(tree.getroot())

        # Recursively parse all nodes starting from the Root
        self.process_node(root_node)

        # Assemble the final C code
        with open(output_file, 'w') as f:
            f.write(f"/* Auto-generated C Code from EdiPro Diagram {xml_file} */\n")
            f.write(f"/* Generation Date: {datetime.today().strftime('%Y-%m-%d')} */\n")
            f.write("#include <stdio.h>\n")
            f.write("#include <stdbool.h>\n")
            f.write("#include <windows.h>\n")
            for attrib in root_node.findall("Attribute") :
                if attrib.get("name")=="include" :
                    f.write(f"#include \"{attrib.get('value')}\"\n")
                else:
                    f.write(f"/* {attrib.get('name')} : {attrib.get('value')} */\n")

            f.write("\n#define TIME_QUANTA 10\n\n")

            f.write("/* --- State Enums --- */\n")
            f.write("\n".join(self.enums) + "\n\n")

            f.write("/* --- State Variables --- */\n")
            f.write("\n".join(self.states) + "\n\n")

            f.write("/* --- Global Wire Variables --- */\n")
            f.write("\n".join(self.globals) + "\n\n")

            f.write("/* --- Function Prototypes --- */\n")
            f.write("\n".join(self.prototypes) + "\n\n")

            f.write("/* --- Process Implementations --- */\n")
            f.write("\n".join(self.functions) + "\n\n")

            # Create the main loop
            root_func_name = sanitize_name(root_node.get("label", "Root")) + "_step"
            f.write("/* --- Main Program --- */\n")
            f.write("int main(void) {\n")
            f.write("    // Initialization logic here\n\n")
            f.write("    while(1) {\n")
            f.write(f"        {root_func_name}();\n")
            f.write(f"        sleep(TIME_QUANTA);\n")
            f.write("    }\n")
            f.write("    return 0;\n")
            f.write("}\n")
            
        print(f"Successfully generated: {output_file}")
        
    def identify_wires(self, root_el):
        """Finds all Connection tags and defines global variables for them."""
        for conn in root_el.iter("Connection"):
            s_id = conn.get("start_id")
            e_id = conn.get("end_id")
            
            # Create a unique wire name based on IDs
            wire_name = f"wire_{sanitize_name(s_id[:8])}_{sanitize_name(e_id[:8])}"
            
            # For simplicity, we default wires to 'double' or 'string' based on port class [cite: 51]
            # In a real scenario, we would look up the actual Port element's class attribute
            self.globals.append(f"double {wire_name} = 0.0; // Connection variable")
            
            self.wire_vars[s_id] = wire_name
            self.wire_vars[e_id] = wire_name

    def process_node(self, node):
        name = sanitize_name(node.get("label", "Process"))
        func_name = f"{name}_step"
        
        # Gather all child elements for this specific node 
        states = node.findall("State")
        sub_procs = node.findall("Process")
        transitions = node.findall("Transition")
        ports = node.findall("Port")
        
        # 1. Depth-First Recursion: Process children first so prototypes order correctly
        for p in sub_procs:
            self.process_node(p)
            
        self.prototypes.append(f"void {func_name}(void);")
        
        # 2. Generate State Enums and Global Context Variables
        state_map = {}
        if states:
            enum_name = f"{name}_State_t"
            state_names = []
            init_state = None
            
            for s in states:
                s_label = sanitize_name(s.get("label"))
                s_id = s.get("id")
                state_names.append(s_label)
                state_map[s_id] = s_label
                
                # Identify the initial state 
                if s.get("initial") == "1":
                    init_state = s_label
            
            if not init_state: 
                init_state = state_names[0] # Fallback
            
            self.enums.append(f"typedef enum {{ {', '.join(state_names)} }} {enum_name};")
            self.states.append(f"{enum_name} {name}_current_state = {init_state};")
        
        # 3. Build the Process Function Body
        body = [f"void {func_name}(void) {{"]
        
        # 1. READ PHASE: Refresh Input Ports from Wires [cite: 32]
        for p in ports:
            p_value = "0"
            if p.get("direction") == "IN" and p.get("id") in self.wire_vars:
                p_value = self.wire_vars[p.get("id")]
            elif p.get("direction") == "OUT" and p.get("id") in self.wire_vars:
                p_value = p.get("value", "0")
            p_label = sanitize_name(p.get("label"))
            p_type = p.get("class", "int")
            body.append(f"    {p_type} {p_label} = {p_value};")

        # A. Call action first
        action_tag = node.find("Action")
        proc_action_text = action_tag.text if action_tag is not None else ""
        if proc_action_text and proc_action_text.strip():
            body.append("\n    /* Continuous Process Logic */")
            for line in proc_action_text.strip().split('\n'):
                # Replace port labels with namespaced C variables
                for p in ports:
                    p_orig = p.get("label")
                    line = line.replace(p_orig, f"{sanitize_name(p_orig)}")
                body.append(f"    {line.strip()};")
            body.append("")
            
        # B. Call nested sub-processes
        for p in sub_procs:
            p_name = sanitize_name(p.get("label", "Process"))
            body.append(f"    {p_name}_step();")
            
        if sub_procs and states:
            body.append("") # Spacing
            
        # C. Implement the State Machine
        if states:
            body.append(f"    static int T = 0;\n")
            body.append(f"    switch({name}_current_state) {{")
            for s in states:
                s_label = sanitize_name(s.get("label"))
                s_id = s.get("id")
                
                action_tag = s.find("Action")
                action_text = action_tag.text if action_tag is not None else ""
                
                body.append(f"        case {s_label}:")
                
                # Execute State Action [cite: 247-248]
                if action_text and action_text.strip():
                    for line in action_text.strip().split('\n'):
                        body.append(f"            {line};")
                        
                # Evaluate Outgoing Transitions [cite: 250-251]
                out_trans = [t for t in transitions if t.get("start_id") == s_id]
                for t in out_trans:
                    cond = t.get("condition", "1")
                    t_action = t.get("action", "")
                    target_id = t.get("end_id")
                    target_label = state_map.get(target_id)
                    
                    # Clean up default labels from your editor [cite: 44]
                    if cond == "[cond]" or not cond.strip(): 
                        cond = "1 /* unconditional transition */"
                        
                    if target_label:
                        body.append(f"            if ({cond}) {{")
                        if t_action and t_action != "action()":
                            # Ensure the action ends with a semicolon
                            if not t_action.endswith(';'): t_action += ';'
                            body.append(f"                {t_action}")
                        body.append(f"                {name}_current_state = {target_label};")
                        body.append(f"                T = 0;")
                        body.append(f"            }}")
                        
                body.append(f"            break;")
            body.append("    }")
            body.append("    T += TIME_QUANTA;")
        
        # 3. WRITE PHASE: Push Output Ports to Wires [cite: 33]
        for p in ports:
            if p.get("direction") == "OUT" and p.get("id") in self.wire_vars:
                wire = self.wire_vars[p.get("id")]
                p_label = sanitize_name(p.get("label"))
                if p.get("class") == "string":
                    body.append(f"    strcpy({wire}, {name}_{p_label});")
                else:
                    body.append(f"    {wire} = {p_label};")

        body.append("}\n")
        self.functions.append("\n".join(body))

if __name__ == "__main__":
    generator = CodeGenerator()
    if len(sys.argv) > 1:
        input_xml = sys.argv[1]
    else:
        input_xml = "diagram.xdi"
    generator.generate(input_xml, "main.c")
