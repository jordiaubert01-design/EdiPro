# EdiPro

EdiPro is a desktop application for designing hierarchical embedded systems,
combining data-flow diagrams, nested processes, and finite-state-machine
models. It is built with Python and Qt6 and uses `.xdi` XML files as its
portable project format.

EdiPro supports the complete transition from design to implementation:

- Model system structure as a nested hierarchy of processes.
- Describe continuous behavior with actions and local registers.
- Define interfaces with input and output ports.
- Connect processes through data channels.
- Design sequential behavior with states and conditional transitions.
- Link direct events between nodes and build requirement traceability.
- Generate source code and HTML documentation from the same model.
- Collaborate through approved local-network remote sessions.

## Modeling concepts

An EdiPro document is organized as a tree with a root process at its top.
Processes can contain other processes, states, ports, registers, connections,
links, requirements, text notes, and SVG drawings.

The execution model separates structural organization from implementation:

- **Processes** represent subsystems or concurrent task units.
- **Ports** define typed input and output interfaces.
- **Registers** provide process-local storage.
- **States** describe discrete operating modes.
- **Transitions** move between states when a condition becomes true.
- **Connections** route data between ports or registers.
- **Links** provide direct event-style relationships between nodes.
- **Requirements** capture design requirements and trace them to implementing
  nodes.

Nested processes can be opened directly from the canvas. Breadcrumb navigation
makes it possible to move between a subsystem and any of its parents.

## Diagram editor

The Qt6 editor provides:

- Multiple document tools and undo/redo history.
- A diagram tree for navigating and filtering the model hierarchy.
- Copy, cut, paste, selection, alignment, distribution, and image export.
- Zooming, panning, and configurable object movement in stepped increments.
- Editable properties for nodes, states, transitions, connections, links,
  requirements, and SVG drawings.
- Compact state-machine views for large or highly detailed diagrams.
- Configurable themes and a real-time calculation pane.
- Library loading for reusing existing `.xdi` components.

Models can be saved as `.xdi` files and documented in HTML. SVG drawings are
stored in the model so diagrams remain portable.

## Code generation

EdiPro separates the diagram from the implementation by using adaptable coder
modules. The project includes generators for:

- General C-style embedded code.
- FreeRTOS-oriented applications.
- PLC/SCL projects.
- Python applications.
- Mindmap-style HTML views.

Generators read the `.xdi` model and write output for the selected project or
target. Coder modules can be copied and adapted for another language,
architecture, operating system, framework, or application domain.

## Requirements and documentation

Requirements can be created in the diagram and linked to one or more nodes.
The Requirements Sheet displays all requirements, the nodes that implement
them, and unlinked requirements. It can export the traceability report as CSV.

The HTML documentation generator uses the model hierarchy and node descriptions
to produce a readable report suitable for design review and publication.

## File format

An `.xdi` file is a well-formed XML document. `EdiPro.xsd` documents the schema,
and the model structure is designed to be inspectable and maintainable by both
people and external tools.

## Running and building

Run the application from source with:

```sh
python EdiPro.pyw
```

The application uses PyQt6 and Qt components included in the project's
Python environment. `make.bat` shows the Windows release-build flow using
PyInstaller and 7-Zip.

Run the focused test suite with:

```sh
python -m unittest discover -s tests
```

## Remote sessions and CLI

Start a master session in the GUI with **File → Host Remote Session**. The
master chooses a network interface and HTTP port. Each incoming client must
be approved in the master window.

To connect the GUI as a slave, use **File → Connect to Server**. The slave
loads the authoritative model from the master and synchronizes edits there;
disconnecting clears the remote model from the slave.

The command-line client is `python edipro_cli.py`. Its commands are:

```text
python edipro_cli.py connect http://host:8080 --name "AI client"
python edipro_cli.py get-model
python edipro_cli.py apply-model < updated-model.xdi
python edipro_cli.py save
python edipro_cli.py disconnect
```

`get-model` writes the current XML model and revision as JSON. `apply-model`
replaces the full model using XML read from stdin. Commands require a connected,
approved session; stale revisions are rejected rather than overwriting newer
master changes. A successful `apply-model` prints the master's resulting XML
and revision. The CLI stores its session token in
`~/.edipro_remote_session.json` with owner-only permissions on POSIX systems
(and in the current user's home directory on Windows).

Remote sessions use plain HTTP: session tokens and model data are not
encrypted in transit. Use only on a trusted network or VPN; do not expose the
server directly to the public internet.

Run the focused remote protocol tests with:

```sh
python -m unittest discover -s tests
```
