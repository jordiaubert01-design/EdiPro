# EdiPro

EdiPro is a hierarchical embedded-systems modeling and code-generation tool,
written in Python and Qt6.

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
