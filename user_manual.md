# EdiPro User Manual

Hierarchical Embedded Systems Modeling & Code Generation

## About
This document defines the complete technical architecture, operational syntax, XML schema (.xdi), and behavioral semantics of the EdiPro Diagram Editor design suite. It is optimized for structural ingestion by advanced Large Language Models (such as Gemini or NotebookLM) to enable the automated synthesis, validation, and alteration of complex embedded system models.

```mermaid

graph LR
    html@{ shape: doc, label: "HTML doc" }
    code@{ shape: doc, label: "Code" }
    edipro["EdiPro editor"]
    coder_template@{ shape: doc, label: "✍🏼Coder (.py)" }
    xdi@{ shape: doc, label: "✍🏼Edi Diagram (.xdi)" }
    edicoder["Coder"]
    docgen@{ shape: doc, label: "Doc Generator" }
    coder_template --> edicoder
    xdi --> edipro --> edicoder --> code;
    edipro --> docgen --> html;

```
EdiPro is based on a common editor and project-based coder.
It provides several coders that users can copy and adapt to specific project needs (language variants, architecture, OS variants, frameworks, etc)


## The EdiPro principles

* Beautiful is better than ugly.
* Simple is better than complex.
* Complex is better than complicated.
* Nested as much as possible
* Readability is a must
* Document the design gently
* Special cases aren't special enough to break the rules, although practicality beats purity.
* Strict separation between design and implementation
* If the design is hard to explain, it's a bad idea.
* If thedesign is easy to explain, it may be a good idea.

## 1. Architectural Overview & Design Philosophy

EdiPro is a dual-paradigm, hierarchical system prototyping environment combining Data-Flow Data Networks (similar to Simulink) with nested Finite State Machine (FSM) Execution Arrays (similar to Stateflow). It targets low-level embedded deployments, safety-critical processing pipelines, and real-time operating systems (RTOS) like FreeRTOS.

Key Behavioral Axioms:
Strict Encapsulation: A system is managed by a top-level Root node container. Any structural subsystem block is modeled as a Process.

Hierarchy Nesting: A Process can contain nested child Process blocks (subsystems) or local State nodes (state machine logic structures).

Execution Ordering: Execution within a Process follows an atomized pipeline cycle: Data Read Phase → Continuous Processing Logic → Nested Task Dispatches → FSM State Evaluation → Data Publish Phase.

Decoupled Connectivity: Data flow between peer subsystems is entirely decoupled. Inter-process dependencies are handled via global data channels (Wires or xQueues) mapping output ports to input ports.

To navigate nested subsystems, double-click a Process. The underlined breadcrumb
path at the top of the canvas lets you jump directly to any ancestor; use
Backspace to return to the immediate parent.

## 2. XDI document structure (.xdi)

The underlying file layout format is standard, well-formed XML with a .xdi file extension. For an AI to generate or modify valid EdiPro models, it must comply with the schema definitions mapped below.

### 2.1 XML  Schema Layout

The document EdiPro.xsd documents the file format that an XDI must follow in order to be well-structured.

### 2.2 Component Element Glossary

### A. \<Process>
Represents a structural subsystem or concurrent task unit.

Attributes: 

```label (alphanumeric string)```

```<Description>: Documentation string used by the HTML report generator.```

```<Action>: Raw C/C++ string statements executed continuously during the step phase.```

### B. \<State>

Represents an individual discrete configuration within a finite state machine.

Attributes: 

```id (UUIDv4), label (string), x, y, w, h (integers), initial ("1" if the FSM enters here first, else "0"), init_action (optional string code block executed exactly once on system startup).```

```<Description>: Documentation detailing state context.```

```<Action>: Target operations executed sequentially while this state remains active.```

### C. \<Port>
Defines a subsystem interface boundary element.

Attributes: 

```id (UUIDv4), label (string), x, y, w, h (integers), direction ("IN" or "OUT"), class (C++ variable data type, e.g., int, double, bool, string), value (initial configuration number).```

### D. \<Register>
Internal local storage or tracking variable bounded inside a process scope layer.

Attributes: 

```id, label, x, y, w, h, class, value.```

### E. \<Transition>
Defines a state machine transition vector. It must be placed inside the process containing the target states.

Attributes: 

```start_id (source state UUID), end_id (target state UUID), label (descriptive string), condition (C-compliant boolean evaluation expression), action (code executed during the transition path), x, y (pivot handle locations).```

### F. \<Connection>
Traces a routing link wire connecting peer components. It must live in the parent process enclosing the connections.

Attributes: 
```start_id (source Port/Register UUID), end_id (target Port/Register UUID).        ```


### G. \<Link>

Lorem ipsum...

### H. \<Requirement>

Create requirement nodes from **Object → New Requirement**. Edit each requirement's
name and description in its Properties dialog. To link requirements to a diagram
node, open that node's **Properties → Requirements** tab and select
**Add Requirement**. In the picker, select one or more entries by their IDs and
confirm to add them. Duplicate links are ignored. A node can implement multiple
requirements; use **Remove Selected** to unlink one.

Open **File → Requirements Sheet** to review every requirement and the diagram
nodes implementing it. The sheet also identifies requirements with no linked
nodes and can export the report as CSV.

## SVG Drawing Nodes

Add an SVG node from **Object → New SVG drawing**. Its Properties dialog exposes
the SVG markup in **Description (SVG Data)**; edit this text and confirm to
update the drawing. The markup is saved in the node's Description field.

## View

Toggle **View → Move Objects in 5-Pixel Steps** to move dragged nodes, resize
handles, and transition pivots in 5-pixel increments. The option is off by
default.

Toggle **View → Compact State Machines** to hide action text in states and
transitions while keeping the actions saved and available in their Properties
dialogs.

## Remote sessions and CLI

The master opens a local diagram and chooses **File → Host Remote Session**.
The server listens over HTTP without additional transport setup. Each client requests
access, and the master approves or denies it in the GUI. An approved client
receives a session token and can then read or update the model without further
prompts. Stopping the server revokes all connected sessions.

To connect the EdiPro GUI as a slave, choose **File → Connect to Server** and
enter the HTTP address and client name. The GUI loads the master's complete
`.xdi` model. Diagram changes are sent to the master automatically; **Save**
asks the master to save to its local file. The slave cannot open or save a
local model while connected. Disconnecting clears the remote model from the
slave.

The same protocol is available to an AI or other command-line client:

```sh
python edipro_cli.py connect http://edipro-host:8080 --name "AI client"
python edipro_cli.py get-model
python edipro_cli.py apply-model < updated-model.xdi
python edipro_cli.py save
python edipro_cli.py disconnect
```

`get-model` prints JSON containing the XML and its revision. `apply-model`
submits a complete `.xdi` document read from standard input. The master rejects
an update if the model changed since the client's revision, preventing stale
overwrites; successful updates return the master's resulting XML and revision.
The CLI session token is stored in
`~/.edipro_remote_session.json` with owner-only permissions on POSIX systems;
on Windows it is stored in the current user's home directory. The CLI has no
local model cache and cannot read or modify a disconnected model.

Remote traffic uses plain HTTP. Session tokens, commands, and diagram data are
not encrypted in transit; use a trusted network or VPN and do not expose the
server directly to the public internet.

## Calc
Calc is activated with the menú option View → Show Calc (Ctrl+A)

It performs a real time calculation of a certain formula. Examples:
```
4

4+2

sum(CHILDREN())

count(CHILDREN())
```


## 5. Modeling Reference Examples

### 5.1 Example A: Core LED Blinking System
This configuration implements a periodic square-wave signal generator operating an external LED module interface pin.

Inputs: None.

Outputs: led_pin (Boolean tracking state output).

States: LED_OFF (writes led_pin = false;), LED_ON (writes led_pin = true;).

Timing Dynamics: Transitions check the localized system execution instance tracker T against fixed microsecond boundaries.

```
<?xml version="1.0" encoding="utf-8"?>
<EdiDiagram>
  <Node id="root-system-000" label="Root" x="0" y="0" w="800" h="600">
    <Description>Automated LED Blinker Control Profile</Description>
    <Attribute name="Coder" value="EdiCoderMultiFile.py" />
    
    <Process id="proc-led-ctrl-999" label="Blinker" x="50" y="50" w="400" h="300">
      <Description>Performs periodic hardware state updates</Description>
      <Action></Action>
      
      <!-- Interface Definition -->
      <Port id="port-led-out-001" label="led_pin" direction="OUT" class="bool" value="0" x="440" y="150" w="30" h="15" />
      
      <!-- Behavioral Machine Control Model -->
      <State id="state-off-001" label="LED_OFF" initial="1" init_action="led_pin = false;" x="80" y="100" w="120" h="60">
        <Description>De-asserts driver trace current</Description>
        <Action>led_pin = false;</Action>
      </State>
      
      <State id="state-on-002" label="LED_ON" initial="0" init_action="" x="260" y="100" w="120" h="60">
        <Description>Asserts system forward voltage bias</Description>
        <Action>led_pin = true;</Action>
      </State>
      
      <!-- FSM Inter-State Transitions -->
      <Transition start_id="state-off-001" end_id="state-on-002" label="timeout_off" condition="Blinker_T >= 500" action="" x="190" y="80" />
      <Transition start_id="state-on-002" end_id="state-off-001" label="timeout_on" condition="Blinker_T >= 500" action="" x="190" y="140" />
    </Process>
  </Node>
</EdiDiagram>

```

### 5.2 Example B: Hierarchical MP3 Media Player System

This model demonstrates hierarchy and concurrency. It consists of an interface tracking block (ButtonDebouncer) communicating with a nested control kernel (AudioEngine) via system routing trace networks.

```
<?xml version="1.0" encoding="utf-8"?>
<EdiDiagram>
  <Node id="mp3-root-000" label="MP3_Player" x="0" y="0" w="1200" h="800">
    <Description>Multi-module Hierarchical Audio Deck Framework</Description>
    <Attribute name="Coder" value="EdiCoderMultiFile.py" />
    
    <!-- Top-Level System Infrastructure Components -->
    <Port id="sys-p-in" label="raw_input" direction="IN" class="int" value="0" x="10" y="100" w="30" h="15" />

    <!-- Subsystem Node Module 1: Input Debouncer Core -->
    <Process id="proc-debouncer" label="ButtonDebouncer" x="100" y="80" w="250" h="150">
      <Description>Filters mechanical bouncing from physical tactile buttons</Description>
      <Action></Action>
      <Port id="deb-p-in" label="raw_input" direction="IN" class="int" value="0" x="90" y="120" w="30" h="15" />
      <Port id="deb-p-out" label="debounced_o" direction="OUT" class="int" value="0" x="360" y="120" w="30" h="15" />
      
      <State id="deb-s-idle" label="WAIT_PRESS" initial="1" x="20" y="40" w="80" h="50">
        <Action>debounced_o = 0;</Action>
      </State>
    </Process>

    <!-- Subsystem Node Module 2: Hierarchical Audio Controller Kernel -->
    <Process id="proc-audio" label="AudioEngine" x="500" y="80" w="450" h="400">
      <Description>Orchestrates media streaming codecs and state pipelines</Description>
      <Action></Action>
      <Port id="aud-p-in" label="cmd_in" direction="IN" class="int" value="0" x="490" y="120" w="30" h="15" />
      
      <!-- Primary FSM Logic Layer -->
      <State id="aud-s-idle" label="IDLE" initial="1" x="40" y="60" w="100" h="60">
        <Action>stop_codec();</Action>
      </State>
      
      <State id="aud-s-play" label="PLAYBACK" initial="0" x="220" y="60" w="200" h="250">
        <Action>run_amplifier();</Action>
        
        <!-- NESTED STATE MACHINE ARRAY: Deep execution layers inside PLAYBACK state -->
        <State id="nest-s-decode" label="DECODE" initial="1" x="240" y="100" w="70" h="40">
          <Action>fill_buffer();</Action>
        </State>
        <State id="nest-s-stream" label="STREAM" initial="0" x="330" y="100" w="70" h="40">
          <Action>shuttle_dma();</Action>
        </State>
        <Transition start_id="nest-s-decode" end_id="nest-s-stream" label="buf_ready" condition="buffer_full == true" action="" x="310" y="90" />
        <Transition start_id="nest-s-stream" end_id="nest-s-decode" label="buf_empty" condition="buffer_low == true" action="" x="310" y="130" />
      </State>
      
      <!-- Main Kernel Transitions -->
      <Transition start_id="aud-s-idle" end_id="aud-s-play" label="play_cmd" condition="cmd_in == 1" action="init_decoder();" x="180" y="50" />
      <Transition start_id="aud-s-play" end_id="aud-s-idle" label="stop_cmd" condition="cmd_in == 2" action="" x="180" y="150" />
    </Process>

    <!-- Global Cross-Subsystem Wire Connections -->
    <Connection start_id="sys-p-in" end_id="deb-p-in" />
    <Connection start_id="deb-p-out" end_id="aud-p-in" />
    
  </Node>
</EdiDiagram>
```

## 6. AI Prompting Instructions

When instructing an AI to generate or modify an EdiPro system file, use the following template to guarantee standard format compliance:

Prompt Template for AI Generation:
"Act as an expert embedded system systems architect specialized in the EdiPro Diagram Specification.
Generate a complete, structurally sound .xdi XML code layout matching the following functional parameters:
* Subsystem Modules: [Define list of processes, internal registers, and boundary interface ports with C++ data classes].
* FSM Model Sequence: [Provide state labels, actions, initialization configurations, and conditions].
* Routing Connectivity: [Map explicitly which output ports connect to corresponding inputs].

Strict Output Guidelines:
1. Ensure all elements use valid UUIDv4 strings for their id, start_id, and end_id reference links to keep routing networks intact.
2. Ensure nested states are placed directly within their respective parent <State> block context layers to ensure correct recursive compilation.
3. Do not include conversational markdown text wrappers or explanations. Return exclusively the clean, raw XML block contents encapsulated inside an <EdiDiagram> root element."
