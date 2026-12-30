"""Command-line client for EdiPro remote sessions."""

import argparse
import json
import os
import sys
import tempfile

from edipro_remote import RemoteClientSession, RemoteError


SESSION_FILE = os.path.expanduser("~/.edipro_remote_session.json")


def _write_session(server_url, token):
    session = {
        "server_url": server_url,
        "token": token,
    }
    session_dir = os.path.dirname(SESSION_FILE)
    os.makedirs(session_dir, exist_ok=True)
    descriptor, temporary_file = tempfile.mkstemp(prefix=".edipro-session-", dir=session_dir)
    try:
        if hasattr(os, "fchmod"):
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            json.dump(session, file)
        os.replace(temporary_file, SESSION_FILE)
    except OSError:
        if os.path.exists(temporary_file):
            os.remove(temporary_file)
        raise


def _load_session():
    try:
        with open(SESSION_FILE, encoding="utf-8") as file:
            session = json.load(file)
    except FileNotFoundError as exc:
        raise RemoteError("No active session. Run `edipro connect` first.") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise RemoteError(f"Unable to read the session file: {exc}") from exc

    if not isinstance(session, dict):
        raise RemoteError("The session file must contain a JSON object.")
    for key in ("server_url", "token"):
        if not isinstance(session.get(key), str) or not session[key]:
            raise RemoteError(f"The session file is missing a valid {key}.")
    return session


def _client_from_session():
    session = _load_session()
    return RemoteClientSession(
        session["server_url"],
        token=session["token"],
    )


def _print_json(payload):
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="edipro",
        description="Read and update EdiPro models through an approved remote session.",
    )
    subparsers = parser.add_subparsers(dest="action", required=True)

    connect_parser = subparsers.add_parser("connect", help="Request master approval")
    connect_parser.add_argument("server_url", help="HTTP server origin, e.g. http://host:8080")
    connect_parser.add_argument("--name", default=os.environ.get("USER", "EdiPro CLI"))
    connect_parser.add_argument("--timeout", type=int, default=300)

    subparsers.add_parser("get-model", help="Write the current model JSON to stdout")

    apply_parser = subparsers.add_parser(
        "apply-model",
        help="Replace the model using JSON from stdin; submits the current revision.",
    )
    apply_parser.add_argument(
        "--expected-revision",
        type=int,
        help="Optional revision guard; otherwise fetched immediately before submission.",
    )

    subparsers.add_parser("save", help="Ask the master to save the current model")
    subparsers.add_parser("disconnect", help="Revoke this client session")
    args = parser.parse_args(argv)

    try:
        if args.action == "connect":
            client = RemoteClientSession(args.server_url)
            token = client.connect(args.name, timeout=args.timeout)
            _write_session(args.server_url.rstrip("/"), token)
            _print_json({"status": "connected"})
            return 0

        client = _client_from_session()

        if args.action == "get-model":
            _print_json(client.get_model())
        elif args.action == "apply-model":
            xml = sys.stdin.read()
            if not xml.strip():
                raise RemoteError("No model XML was provided on stdin.")
            current = client.get_model()
            revision = args.expected_revision
            if revision is None:
                revision = current["revision"]
            _print_json(client.command("replace_model", revision, xml))
        elif args.action == "save":
            current = client.get_model()
            _print_json(client.command("save", current["revision"]))
        elif args.action == "disconnect":
            try:
                client.disconnect()
            finally:
                if os.path.exists(SESSION_FILE):
                    os.remove(SESSION_FILE)
            _print_json({"status": "disconnected"})
        return 0
    except (RemoteError, KeyError, TypeError, ValueError, OSError) as exc:
        print(f"edipro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
