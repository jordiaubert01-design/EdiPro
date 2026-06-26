import xml.etree.ElementTree as ET
import re
import sys
from datetime import datetime

def sanitize_name(name):
    """Converts a label into a valid C++ identifier (e.g., 'My State 1' -> 'My_State_1')."""
    if not name:
        return "unnamed"
    return re.sub(r'\W|^(?=\d)', '_', name)

class CodeGenerator:
    def __init__(self):
        self.globals = []
        self.classes = []   # Stores the complete generated C++ class definitions
        self.wire_vars = {} # Maps Port ID to global wire variable designations

    def print_header(self, root_node, f, filename):
        f.write(f"/* Auto-generated C++ Code from EdiPro Diagram {filename} */\n")
        f.write(f"/* Generation Date: {datetime.today().strftime('%Y-%m-%d')} */\n")
        for attrib in root_node.findall("Attribute"):
            if not attrib.get("name").startswith("#"):
                f.write(f"/* {attrib.get('name')} : {attrib.get('value')} */\n")

        f.write("\n")
        f.write("#include <iostream>\n")
        f.write("#include <queue>\n")
        f.write("#include <string>\n")
        for attrib in root_node.findall("Attribute"):
            if attrib.get("name").startswith("#"):
                f.write(f"#include \"{attrib.get('value')}\"\n")

        f.write("\n#define TIME_QUANTA 10\n\n")

    def compile_hierarchy(self, node):
        """Recursively compiles all nested architectural processes into C++ classes bottom-up."""
        for child_proc in node.findall("Process"):
            # Deep first traversal to maintain definition dependency order
            self.compile_hierarchy(child_proc)
        
        # Compile this process context block into a functional class structure
        class_lines = self.process_node_class(node)
        self.classes.append("\n".join(class_lines))

    def generate(self, xml_file, output_file):
        tree = ET.parse(xml_file)
        root_node = tree.getroot().find("Node")
        
        if root_node is None:
            print("Error: Could not find Root Node in XML.")
            return
        
        # Reset generation containers to avoid data leak structures
        self.globals.clear()
        self.classes.clear()
        self.wire_vars.clear()

        # Pass 1: Scan cross-connections to build global variables/queues
        self.identify_wires(tree.getroot())

        # Pass 2: Process the component layout to create clean C++ definitions
        self.compile_hierarchy(root_node)

        # Pass 3: Assemble and write the final structured C++ file
        with open(output_file, 'w') as f:
            self.print_header(root_node, f, output_file)

            f.write("/* --- Global Routing / Wire Network Variables --- */\n")
            f.write("\n".join(self.globals) + "\n\n")

            f.write("/* --- Encapsulated Subsystem Classes --- */\n")
            f.write("\n\n".join(self.classes) + "\n\n")

            # Create primary system orchestration entry point
            root_node_label = sanitize_name(root_node.get("label", "Root"))
            f.write(f"/* --- Main Program Entry : {root_node_label} --- */\n")
            f.write(f"int {root_node_label}(void) {{\n")
            f.write(f"    // Instantiate the primary root subsystem class context\n")
            f.write(f"    {root_node_label} system_instance;\n\n")
            f.write("    while(1) {\n")
            f.write("        system_instance.step();\n")
            f.write(f"        // System tick spacing implementation layer\n")
            f.write(f"        #ifdef _WIN32\n")
            f.write(f"        Sleep(TIME_QUANTA);\n")
            f.write(f"        #endif\n")
            f.write("    }\n")
            f.write("    return 0;\n")
            f.write("}\n")
            
        print(f"Successfully generated C++ application: {output_file}")
        
    def identify_wires(self, root_el):
        """Finds all Connection tags and configures data channel designations."""
        for conn in root_el.iter("Connection"):
            s_id = conn.get("start_id")
            e_id = conn.get("end_id")
            
            wire_name = f"wire_{sanitize_name(s_id[:8])}_{sanitize_name(e_id[:8])}"
            self.globals.append(f"double {wire_name} = 0.0; // Dynamic data routing channel")
            
            self.wire_vars[s_id] = wire_name
            self.wire_vars[e_id] = wire_name

    def process_node_class(self, node):
        """Wraps the compiled port, logic, and state definitions into an OO C++ class."""
        name = sanitize_name(node.get("label", "Process"))
        class_decls = []
        
        # Build functional body first because it registers the context parameters inside class_decls
        body_lines = self.process_node(node, class_decls)
        
        lines = [f"class {name} {{", "private:"]
        # Add encapsulated private configurations
        for decl in class_decls:
            lines.append(f"    {decl}")
            
        lines.append("\npublic:")
        # Class Constructor block
        lines.append(f"    {name}() {{}}")
        
        # Public execution sequence method
        lines.append("    void step() {")
        for line in body_lines:
            lines.append(f"    {line}")
        lines.append("    }")
        lines.append("};")
        
        return lines

    def process_fsm_recursive(self, container_node, prefix_name, class_decls, indent="    "):
        """Recursively parses state components to construct hierarchical class-nested switch-case layers."""
        states = container_node.findall("State")
        transitions = container_node.findall("Transition")
        
        if not states:
            return []
            
        enum_name = f"{prefix_name}_State_t"
        state_names = []
        state_map = {}
        init_state = None
        
        for s in states:
            s_label = f"{prefix_name}_{sanitize_name(s.get('label'))}"
            s_id = s.get("id")
            state_names.append(s_label)
            state_map[s_id] = s_label
            
            if s.get("initial") == "1":
                init_state = s_label
        
        if not init_state:
            init_state = state_names[0]
            
        # Append instances directly to private class definitions instead of global spaces
        class_decls.append(f"enum {enum_name} {{ {', '.join(state_names)} }};")
        class_decls.append(f"{enum_name} {prefix_name}_current_state = {init_state};")
        
        fsm_lines = []
        fsm_lines.append(f"{indent}switch({prefix_name}_current_state) {{")
        
        for s in states:
            s_label = state_map[s.get("id")]
            s_id = s.get("id")
            
            fsm_lines.append(f"{indent}    case {s_label}:")
            
            # State Actions
            action_tag = s.find("Action")
            action_text = action_tag.text if action_tag is not None else ""
            if action_text and action_text.strip():
                for line in action_text.strip().split('\n'):
                    fsm_lines.append(f"{indent}        {line.strip()}")
            
            # RECURSIVE CHECK: Handle nested sub-FSM configurations inside this specific state
            nested_states = s.findall("State")
            if nested_states:
                fsm_lines.append(f"{indent}        /* --- Inner Nested State Machine Logic --- */")
                class_decls.append(f"int {s_label}_T = 0; // Localized sub-state machine timer")
                nested_code = self.process_fsm_recursive(s, s_label, class_decls, indent + "        ")
                fsm_lines.extend(nested_code)
                fsm_lines.append(f"{indent}        {s_label}_T += TIME_QUANTA;")
                
            # Process outbound transition checks
            out_trans = [t for t in transitions if t.get("start_id") == s_id]
            for t in out_trans:
                cond = t.get("condition", "1")
                t_action = t.get("action", "")
                target_id = t.get("end_id")
                target_label = state_map.get(target_id)
                
                if cond == "[cond]" or not cond.strip():
                    cond = "1 /* unconditional transition */"
                    
                # Scoped timer translation layer: replace instances of 'T' with the relevant context variable name
                cond = re.sub(r'\bT\b', f'{prefix_name}_T', cond)
                t_action = re.sub(r'\bT\b', f'{prefix_name}_T', t_action)
                    
                if target_label:
                    fsm_lines.append(f"{indent}        if ({cond}) {{")
                    if t_action and t_action != "action()":
                        if not t_action.endswith(';'): t_action += ';'
                        fsm_lines.append(f"{indent}            {t_action}")
                    fsm_lines.append(f"{indent}            {prefix_name}_current_state = {target_label};")
                    fsm_lines.append(f"{indent}            {prefix_name}_T = 0;")
                    fsm_lines.append(f"{indent}        }}")
                    
            fsm_lines.append(f"{indent}        break;")
            
        fsm_lines.append(f"{indent}}}")
        return fsm_lines

    def process_node(self, node, class_decls):
        name = sanitize_name(node.get("label", "Process"))
        
        states = node.findall("State")
        sub_procs = node.findall("Process")
        ports = node.findall("Port")
        
        # Register ports into the private class member definition stack
        for p in ports:
            p_typ = p.get("class", "double")
            p_lab = sanitize_name(p.get("label"))
            p_val = p.get("value", "0")
            class_decls.append(f"{p_typ} {p_lab} = {p_val};")
            
        # Nest sub-process contexts as localized member instance configurations
        for p in sub_procs:
            p_name = sanitize_name(p.get("label", "Process"))
            class_decls.append(f"{p_name} {p_name}_inst;")
        
        body = []
        
        # READ PHASE: Pull operational tracking numbers via the designated RTOS queues
        for p in ports:
            if p.get("direction") == "IN" and p.get("id") in self.wire_vars:
                wire_var = self.wire_vars[p.get("id")]
                p_label = sanitize_name(p.get("label"))
                body.append(f"    xQueueReceive(my_queue, (void *)&{p_label}, portMAX_DELAY); // Pull context data to private member")

        # Process Action Strings
        action_tag = node.find("Action")
        proc_action_text = action_tag.text if action_tag is not None else ""
        if proc_action_text and proc_action_text.strip():
            body.append("\n    /* Continuous Process Logic */")
            for line in proc_action_text.strip().split('\n'):
                for p in ports:
                    p_orig = p.get("label")
                    line = line.replace(p_orig, f"{sanitize_name(p_orig)}")
                body.append(f"    {line.strip()}")
            body.append("")
            
        # Run nested process executions object-orientedly
        for p in sub_procs:
            p_name = sanitize_name(p.get("label", "Process"))
            body.append(f"    {p_name}_inst.step();")
            
        if sub_procs and states:
            body.append("")
            
        # Finite State Machine Processing loop via new recursive logic
        if states:
            class_decls.append(f"int {name}_T = 0; // Localized execution phase layer timer")
            fsm_code = self.process_fsm_recursive(node, name, class_decls, "    ")
            body.extend(fsm_code)
            body.append(f"    {name}_T += TIME_QUANTA;")
        
        # WRITE PHASE: Publish internal calculations back out onto output traces
        for p in ports:
            if p.get("direction") == "OUT" and p.get("id") in self.wire_vars:
                wire_var = self.wire_vars[p.get("id")]
                p_label = sanitize_name(p.get("label"))
                body.append(f"    xQueueSend(my_queue, (const void *)&{p_label}, portMAX_DELAY); // Publish private calculations to tracking queue")

        return body


if __name__ == "__main__":
    generator = CodeGenerator()
    if len(sys.argv) > 1:
        input_xml = sys.argv[1]
    else:
        input_xml = "diagram.xdi"
    generator.generate(input_xml, "main.cpp")
