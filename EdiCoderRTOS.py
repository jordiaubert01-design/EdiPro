from platform import node
import xml.etree.ElementTree as ET
import re
import sys
import os
from datetime import datetime

#TODO Add transition description in comments

def sanitize_name(name):
    """Converts a label into a valid C++ identifier (e.g., 'My Process' -> 'My_Process')."""
    if not name:
        return "unnamed"
    return re.sub(r'\W|^(?=\d)', '_', name)

class CodeGenerator:
    def __init__(self):
        self.enums = []
        self.states = []
        self.wire_vars = {}     # Maps Port ID -> global QueueHandle_t variable name
        self.wire_types = {}    # Maps Wire Name -> C++ data type (class)
        self.queue_definitions = []
        self.queue_initializations = []

    def identify_wires(self, root_el):
        """Finds all Connection tags and defines global FreeRTOS QueueHandle_t variables."""
        # First, map port IDs to their data types for accurate queue element sizing
        port_types = {}
        for port in root_el.iter("Port"):
            port_types[port.get("id")] = port.get("class", "double")

        for conn in root_el.iter("Connection"):
            s_id = conn.get("start_id")
            e_id = conn.get("end_id")
            
            wire_name = f"queue_{sanitize_name(s_id[:8])}_{sanitize_name(e_id[:8])}"
            data_type = port_types.get(s_id, port_types.get(e_id, "double"))
            
            if wire_name not in self.wire_types:
                self.wire_types[wire_name] = data_type
                self.queue_definitions.append(f"QueueHandle_t {wire_name} = NULL; // Inter-process FreeRTOS channel")
                self.queue_initializations.append(f"    {wire_name} = xQueueCreate(5, sizeof({data_type}));")
            
            self.wire_vars[s_id] = wire_name
            self.wire_vars[e_id] = wire_name

    def process_fsm_recursive(self, container_node, prefix_name, class_decls, ctor_actions, indent="    "):
        """Recursively parses state components and extracts initial state initialization scripts."""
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
                # ---Extract and format the Init Action code  ---
                init_action = s.get("init_action", "")
                if init_action and init_action.strip():
                    if not init_action.endswith(';'): 
                        init_action += ';'
                    # Store it to be executed when the object is instantiated
                    ctor_actions.append(f"// Init Action for {s_label}")
                    ctor_actions.append(f"{init_action.strip()}")
        
        if not init_state:
            init_state = state_names[0]
            
        class_decls.append(f"enum {enum_name} {{ {', '.join(state_names)} }};")
        class_decls.append(f"{enum_name} {prefix_name}_current_state = {init_state};")
        
        fsm_lines = []
        fsm_lines.append(f"{indent}switch({prefix_name}_current_state) {{")
        
        for s in states:
            s_label = state_map[s.get("id")]
            s_id = s.get("id")
            
            fsm_lines.append(f"{indent}    case {s_label}: {{")
            
            action_tag = s.find("Action")
            action_text = action_tag.text if action_tag is not None else ""
            if action_text and action_text.strip():
                for line in action_text.strip().split('\n'):
                    fsm_lines.append(f"{indent}        {line.strip()}")
            
            nested_states = s.findall("State")
            if nested_states:
                fsm_lines.append(f"{indent}        /* --- Inner Nested State Machine --- */")
                class_decls.append(f"int {s_label}_T = 0; // Sub-state machine timer")
                nested_code = self.process_fsm_recursive(s, s_label, class_decls, indent + "        ")
                fsm_lines.extend(nested_code)
                fsm_lines.append(f"{indent}        {s_label}_T += TIME_QUANTA;")
                
            out_trans = [t for t in transitions if t.get("start_id") == s_id]
            for t in out_trans:

                cond_tag = t.find("Condition")
                cond = cond_tag.text if cond_tag is not None and cond_tag.text is not None else t.get("condition", "1")
                
                act_tag = t.find("Action")
                t_action = act_tag.text if act_tag is not None and act_tag.text is not None else t.get("action", "")

                target_id = t.get("end_id")
                target_label = state_map.get(target_id)
                
                if cond == "[cond]" or not cond.strip():
                    cond = "1"
                    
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
            fsm_lines.append(f"{indent}    }}")
            
        fsm_lines.append(f"{indent}}}")
        return fsm_lines

    def process_node_class(self, node, class_name, used_queues):
        """Generates the C++ class contents and fills the class constructor with initialization logic."""
        class_decls = []
        ctor_actions = []  # <--- NEW: Accumulator for boot-up/initialization code
        
        states = node.findall("State")
        sub_procs = node.findall("Process")
        ports = node.findall("Port")
        
        for p in ports:
            p_typ = p.get("class", "double")
            p_lab = sanitize_name(p.get("label"))
            p_val = p.get("value", "0")
            class_decls.append(f"{p_typ} {p_lab} = {p_val};")
            if p.get("id") in self.wire_vars:
                used_queues.add(self.wire_vars[p.get("id")])
            
        for p in sub_procs:
            p_name = sanitize_name(p.get("label", "Process"))
            class_decls.append(f"{p_name} {p_name}_inst;")
        
        body = []
        
        # READ PHASE
        for p in ports:
            if p.get("direction") == "IN" and p.get("id") in self.wire_vars:
                q_handle = self.wire_vars[p.get("id")]
                p_label = sanitize_name(p.get("label"))
                body.append(f"        if ({q_handle} != NULL) {{")
                body.append(f"            xQueueReceive({q_handle}, (void *)&{p_label}, 0);")
                body.append(f"        }}")

        # Action Phase
        action_tag = node.find("Action")
        proc_action_text = action_tag.text if action_tag is not None else ""
        if proc_action_text and proc_action_text.strip():
            body.append("\n        /* Continuous Process Logic */")
            for line in proc_action_text.strip().split('\n'):
                body.append(f"        {line.strip()}")
            body.append("")
            
        for p in sub_procs:
            p_name = sanitize_name(p.get("label", "Process"))
            body.append(f"        {p_name}_inst.step();")
            
        if states:
            class_decls.append(f"int {class_name}_T = 0;")
            body.append(f"        static int T = 0;\n")
            # PASS THE REF: Send ctor_actions list to the FSM parser layer
            fsm_code = self.process_fsm_recursive(node, class_name, class_decls, ctor_actions, "        ")
            body.extend(fsm_code)
            body.append(f"        {class_name}_T += TIME_QUANTA;")
        
        # WRITE PHASE
        for p in ports:
            if p.get("direction") == "OUT" and p.get("id") in self.wire_vars:
                q_handle = self.wire_vars[p.get("id")]
                p_label = sanitize_name(p.get("label"))
                body.append(f"        if ({q_handle} != NULL) {{")
                body.append(f"            xQueueSend({q_handle}, (const void *)&{p_label}, 0);")
                body.append(f"        }}")

        # Assemble class string array
        lines = [f"class {class_name} {{", "private:"]
        for decl in class_decls:
            lines.append(f"    {decl}")
        lines.append("\npublic:")
        
        # FIXED: The constructor now populates custom initial script commands!
        lines.append(f"    {class_name}() {{")
        for action in ctor_actions:
            lines.append(f"        {action}")
        lines.append("    }")
        
        lines.append("    void step() {")
        lines.extend(body)
        lines.append("    }")
        lines.append("};")
        
        return lines

    def generate(self, xml_file, output_dir):
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        tree = ET.parse(xml_file)
        root_node = tree.getroot().find("Node")
        
        self.wire_vars.clear()
        self.wire_types.clear()
        self.queue_definitions.clear()
        self.queue_initializations.clear()

        # Pass 1: Identify all wires and map them to standard FreeRTOS queue variables
        self.identify_wires(tree.getroot())

        root_processes = root_node.findall("Process")
        include_headers = []
        headers = []

        # Pass 2: Take all attributes

        for attrib in root_node.findall("Attribute"):
            if attrib.get("name").startswith("#"):
                include_headers.append(f"{attrib.get('name')} {attrib.get('value')} \n")
            else:
                headers.append(f"/* {attrib.get('name')} : {attrib.get('value')} */\n")
        
        # Pass 3: Generate an individual .hpp class file for each top-level root process
        
        for proc in root_processes:
            p_name = sanitize_name(proc.get("label", "Process"))
            file_path = os.path.join(output_dir, f"{p_name}.hpp")
            include_headers.append(f'#include "{p_name}.hpp"\n')


            used_queues = set()
            class_src = self.process_node_class(proc, p_name, used_queues)

            with open(file_path, 'w') as pf:
                pf.write(f"/* Auto-generated Subsystem Class for {p_name} */\n")
                pf.write(f"/* Generation Date: {datetime.today().strftime('%Y-%m-%d')} */\n")
                pf.write(f"#ifndef {p_name.upper()}_HPP\n#define {p_name.upper()}_HPP\n\n")
                pf.write('#include "freertos/FreeRTOS.h"\n#include "freertos/queue.h"\n\n')

                for h in include_headers:
                    pf.write(f"{h}")
                
                if used_queues:
                    pf.write("/* --- Extern Queue Declarations for System Wires --- */\n")
                    for q in used_queues:
                        pf.write(f"extern QueueHandle_t {q};\n")
                    pf.write("\n")

                pf.write("\n".join(class_src))
                pf.write(f"\n\n#endif // {p_name.upper()}_HPP\n")
            print(f"Generated process file: {file_path}")

        # Pass 4: Write out centralized coordinating main.cpp file
        main_path = os.path.join(output_dir, "main.cpp")
        with open(main_path, 'w') as mf:
            mf.write("/* Auto-generated Coordinating Main Runner */\n")
            mf.write(f"/* Generation Date: {datetime.today().strftime('%Y-%m-%d')} */\n")
            for h in headers:
                mf.write(f"{h}")
            mf.write('#include "freertos/FreeRTOS.h"\n#include "freertos/task.h"\n#include "freertos/queue.h"\n')
            
            # Dynamically include process component definitions
            for h in include_headers:
                mf.write(f"{h}")
            mf.write("\n#define TIME_QUANTA 10\n\n")

            mf.write("/* --- Instantiated Global FreeRTOS Queues --- */\n")
            mf.write("\n".join(self.queue_definitions) + "\n\n")

            root_label = sanitize_name(root_node.get("label", "RootSystem"))
            mf.write(f"/* --- System Loop Context Function --- */\n")
            mf.write(f"int {root_label}_run(void) {{\n")
            
            mf.write("    /* --- Initialize Routing Queues --- */\n")
            mf.write("\n".join(self.queue_initializations) + "\n\n")

            mf.write("    /* --- Instantiate Subsystem Classes --- */\n")
            instances = []
            for proc in root_processes:
                p_name = sanitize_name(proc.get("label"))
                mf.write(f"    {p_name} {p_name.lower()}_instance;\n")
                instances.append(f"{p_name.lower()}_instance")
            
            mf.write("\n    /* --- Main Architectural Processing Pipeline Loop --- */\n")
            mf.write("    while(1) {\n")
            for inst in instances:
                mf.write(f"        {inst}.step();\n")
            mf.write("\n        vTaskDelay(pdMS_TO_TICKS(TIME_QUANTA));\n")
            mf.write("    }\n")
            mf.write("    return 0;\n")
            mf.write("}\n")
            
        print(f"Generated orchestrator file: {main_path}")

if __name__ == "__main__":
    generator = CodeGenerator()
    input_xml = sys.argv[1] if len(sys.argv) > 1 else "diagram.xdi"
    # Generates source layout into an output project directory 'src_generated'
    generator.generate(input_xml, "src_generated")
    