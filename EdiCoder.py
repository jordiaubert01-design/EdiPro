"""EdiPro diagram C code generator.

Reads an EdiPro XML diagram and generates C source code for its processes,
ports, connections, and state machines. 
Set the diagram's Target attribute to

Options:
* In your system attributes, set Target="Arduino" to generate an .ino file (Arduino IDE compatible).
Otherwise, an ANSI C .c file is generated.

Usage:
    python EdiCoder.py [diagram.xdi]
or
    import module and use CodeGenerator().generate("diagram.xdi", "output_dir")

Generated files are written to the src_generated directory.

"""

import os
import xml.etree.ElementTree as ET
import re
import sys
from datetime import datetime

#----- ISSUES
#TODO Wires are created as doubles. They shall be the destination port type

#------ NEW FEATURES
#TODO Generate Loop() and setup() functions for Arduino compatibility, based on a parameter defined by user

#----- DONE

def sanitize_name(name):
    """Converts a label into a valid C identifier (e.g., 'My State 1' -> 'My_State_1')."""
    if not name:
        return "unnamed"
    return re.sub(r'\W|^(?=\d)', '_', name)

class CodeGenerator:
    def __init__(self):
        self.prototypes = []
        self.enums = []
        self.states = []
        self.globals = []
        self.process_implementations = []
        self.wire_vars = {} # Maps Port ID to a global wire variable name

    def print_header(self, root_node, f, filename):
        f.write(f"/* Auto-generated C Code from EdiPro Diagram {filename} */\n")
        f.write(f"/* Generation Date: {datetime.today().strftime('%Y-%m-%d')} */\n")
        for attrib in root_node.findall("Attribute"):
            if not attrib.get("name").startswith("#"):
                f.write(f"/* {attrib.get('name')} : {attrib.get('value')} */\n")

        f.write("\n")
        #f.write("#include <stdio.h>\n")
        #f.write("#include <stdbool.h>\n")
        #f.write("#include <string.h>\n")
        for attrib in root_node.findall("Attribute"):
            if attrib.get("name").startswith("#"):
                f.write(f"{attrib.get('name')} {attrib.get('value')}\n")

        f.write("\n#define TIME_QUANTA 10\n\n")

    def print_state_enums(self, f):
        """Prints the collected state enumerations into the file stream."""
        if self.enums:
            f.write("\n".join(self.enums) + "\n\n")
        else:
            f.write("/* No state enums defined */\n\n")

    def print_states(self, f):
        """Prints the collected global state instance variables into the file stream."""
        if self.states:
            f.write("\n".join(self.states) + "\n\n")
        else:
            f.write("/* No state variables defined */\n\n")

    def traverse_and_compile(self, node):
        """Recursively compiles implementation blocks bottom-up to maintain dependency order."""
        for child_proc in node.findall("Process"):
            # Deep first traversal
            self.traverse_and_compile(child_proc)
            
            # Generate the function string array and append it
            impl_txt = self.process_node_func(child_proc)
            self.process_implementations.append("\n".join(impl_txt))

    def attribute(self, node, attr):
        for child in node:
            if child.get("name") == attr:
                return child.get("value")
        return None

    def generate(self, xml_file, output_dir="."):
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        tree = ET.parse(xml_file)
        root_node = tree.getroot().find("Node")

        if root_node is None:
            print("Error: Could not find Root Node in XML.")
            return

        #check if Target is Arduino, else is standard C
        target = "arduino" if self.attribute(root_node, "Target") == "Arduino" else "ansi_C"
        extension = ".ino" if target=="arduino" else ".c"

        output_file = root_node.get("label", "output")
        file_path = os.path.join(output_dir, f"{output_file}{extension}")

        # Reset generation containers to avoid data leaks across multi-saves
        self.prototypes.clear()
        self.enums.clear()
        self.states.clear()
        self.globals.clear()
        self.process_implementations.clear()
        self.wire_vars.clear()

        # Pass 1: Scan all connections to create global "Wire" variables [cite: 55]
        self.identify_wires(tree.getroot())

        # Pass 2: Process the diagram hierarchy to populate code generation arrays
        self.traverse_and_compile(root_node)
        root_main_body = self.process_node(root_node)

        # Pass 3: Assemble and write the final C file
        with open(file_path, 'w') as f:
            self.print_header(root_node, f, file_path)

            f.write("/* --- State Enums --- */\n")
            self.print_state_enums(f)

            f.write("/* --- State Variables --- */\n")
            self.print_states(f)

            f.write("/* --- Global Variables --- */\n")
            f.write("\n".join(self.globals) + "\n\n")
            for io in root_node.findall("Port"):
                p_typ = io.get("class", "double")
                p_lab = sanitize_name(io.get("label"))
                p_val = io.get("value", "0")
                f.write(f"{p_typ} {p_lab} = {p_val}; // Top-level Port Component\n")

            f.write("\n")
            f.write("/* --- Function Prototypes --- */\n")
            f.write("\n".join(self.prototypes) + "\n\n")

            f.write("/* --- Process Implementations --- */\n")
            f.write("\n\n".join(self.process_implementations) + "\n\n")

            # Create the main program entry
            root_node_label = root_node.get("label", "Root")
            f.write(f"/* --- Main Program : {root_node_label} --- */\n")
            #f.write("int main(void) {\n")
            f.write(f"int {root_node_label}(void) \n")
            f.write("{\n")
            f.write("    // Initialization logic\n\n")
            f.write("    while(1) {\n")
            
            # Print steps of the system execution loop [cite: 73]
            for line in root_main_body:
                f.write(f"    {line}\n")
                
            f.write(f"        Sleep(TIME_QUANTA); // Windows API compatible capital-S Sleep\n")
            f.write("    }\n")
            f.write("    return 0;\n")
            f.write("}\n")
            
        print(f"Successfully generated: {output_file}")
        
    def identify_wires(self, root_el):
        """Finds all Connection tags and defines global variables for them."""
        for conn in root_el.iter("Connection"):
            s_id = conn.get("start_id")
            e_id = conn.get("end_id")
            
            wire_name = f"wire_{sanitize_name(s_id[:8])}_{sanitize_name(e_id[:8])}"
            self.globals.append(f"double {wire_name} = 0.0; // Inter-process connection variable")
            
            self.wire_vars[s_id] = wire_name
            self.wire_vars[e_id] = wire_name

    def process_node_func(self, node):
        name = sanitize_name(node.get("label", "Process"))
        func_name = f"{name}_step"
        self.prototypes.append(f"void {func_name}(void);")

        body = [f"void {func_name}(void) {{"]
        body.extend(self.process_node(node))
        body.append("}\n")

        return body
        
    def process_fsm_recursive(self, container_node, prefix_name, indent="    "):
        """Recursively parses state components to construct hierarchical switch-case structures."""
        states = container_node.findall("State")
        transitions = container_node.findall("Transition")
        
        if not states:
            return []
            
        enum_name = f"{prefix_name}_State_t"
        state_names = []
        state_map = {}
        init_state = None
        
        # Collect unique state designations within this nested context layer
        for s in states:
            s_label = f"{prefix_name}_{sanitize_name(s.get('label'))}"
            s_id = s.get("id")
            state_names.append(s_label)
            state_map[s_id] = s_label
            
            if s.get("initial") == "1":
                init_state = s_label
        
        if not init_state:
            init_state = state_names[0]
            # --- NEW: Extract and format the Init Action code  ---
            init_action = s.get("init_action", "")
            if init_action and init_action.strip():
                if not init_action.endswith(';'): 
                    init_action += ';'
                # Store it to be executed when the object is instantiated
                ctor_actions.append(f"// Init Action for {s_label}")
                ctor_actions.append(f"{init_action.strip()}")

        # Append instances globally to avoid procedural definition errors
        self.enums.append(f"typedef enum {{ {', '.join(state_names)} }} {enum_name};")
        self.states.append(f"{enum_name} {prefix_name}_current_state = {init_state};")
        
        fsm_lines = []
        fsm_lines.append(f"{indent}switch({prefix_name}_current_state) {{")
        
        for s in states:
            s_label = state_map[s.get("id")]
            s_id = s.get("id")
            
            fsm_lines.append(f"{indent}    case {s_label}:")
            
            # Execute State actions
            action_tag = s.find("Action")
            action_text = action_tag.text if action_tag is not None else ""
            if action_text and action_text.strip():
                for line in action_text.strip().split('\n'):
                    fsm_lines.append(f"{indent}        {line.strip()};")
            
            # RECURSIVE CHECK: Check if this specific state maps an internal sub-FSM layer
            nested_states = s.findall("State")
            if nested_states:
                fsm_lines.append(f"{indent}        /* --- Inner Nested State Machine Logic --- */")
                nested_code = self.process_fsm_recursive(s, s_label, indent + "        ")
                fsm_lines.extend(nested_code)
                
            # Process outbound transition checks
            out_trans = [t for t in transitions if t.get("start_id") == s_id]
            for t in out_trans:
                cond_tag = t.find("Condition")
                cond = cond_tag.text if cond_tag is not None and cond_tag.text is not None else t.get("condition", "1")
                
                act_tag = t.find("Action")
                t_action = act_tag.text if act_tag is not None and act_tag.text is not None else t.get("action", "")

                target_id = t.get("end_id")
                target_label = state_map.get(target_id)
                
                if target_label:
                    fsm_lines.append(f"{indent}        if ({cond}) {{")
                    if t_action and t_action != "action()":
                        if not t_action.endswith(';'): t_action += ';'
                        fsm_lines.append(f"{indent}            {t_action}")
                    fsm_lines.append(f"{indent}            {prefix_name}_current_state = {target_label};")
                    fsm_lines.append(f"{indent}            T = 0;")
                    fsm_lines.append(f"{indent}        }}")
                    
            fsm_lines.append(f"{indent}        break;")
            
        fsm_lines.append(f"{indent}}}")
        return fsm_lines

    def process_node(self, node):
        name = sanitize_name(node.get("label", "Process"))
        
        states = node.findall("State")
        sub_procs = node.findall("Process")
        ports = node.findall("Port")
        
        body = []
        
        # READ PHASE: Read data FROM global wires INTO local input ports [cite: 133]
        for p in ports:
            if p.get("direction") == "IN" and p.get("id") in self.wire_vars:
                wire_var = self.wire_vars[p.get("id")]
                p_label = sanitize_name(p.get("label"))
                p_type = p.get("class")
                body.append(f"    {p_type} {p_label} = {wire_var}; // Update local input variable from routing network")
            elif p.get("direction") == "OUT" and p.get("id") in self.wire_vars:
                p_label = sanitize_name(p.get("label"))
                p_type = p.get("class")
                body.append(f"    {p_type} {p_label}; // declare local output variable")

        # Process Code Action Logic [cite: 138-139]
        action_tag = node.find("Action")
        proc_action_text = action_tag.text if action_tag is not None else ""
        if proc_action_text and proc_action_text.strip():
            body.append("\n    /* Continuous Process Logic */")
            for line in proc_action_text.strip().split('\n'):
                for p in ports:
                    p_orig = p.get("label")
                    line = line.replace(p_orig, f"{sanitize_name(p_orig)}")
                body.append(f"    {line.strip()};")
            body.append("")
            
        # Run nested process pipelines [cite: 147-148]
        for p in sub_procs:
            p_name = sanitize_name(p.get("label", "Process"))
            body.append(f"    {p_name}_step();")
            
        if sub_procs and states:
            body.append("")
            
        # Finite State Machine Evaluation Loop via new recursive pipeline
        if states:
            body.append(f"    static int T = 0;\n")
            fsm_code = self.process_fsm_recursive(node, name, "    ")
            body.extend(fsm_code)
            body.append("    T += TIME_QUANTA;")
        
        # WRITE PHASE: Output internal computed local data BACK OUT onto global wire traces [cite: 175-177]
        for p in ports:
            if p.get("direction") == "OUT" and p.get("id") in self.wire_vars:
                wire_var = self.wire_vars[p.get("id")]
                p_label = sanitize_name(p.get("label"))
                body.append(f"    {wire_var} = {p_label}; // Update local input variable from routing network")

        return body


if __name__ == "__main__":
    generator = CodeGenerator()
    if len(sys.argv) > 1:
        input_xml = sys.argv[1]
    else:
        input_xml = "diagram.xdi"
    generator.generate(input_xml, "src_generated")
