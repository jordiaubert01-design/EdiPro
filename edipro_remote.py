"""Authenticated HTTP transport for EdiPro remote sessions."""

import json
import queue
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


MAX_REQUEST_BYTES = 8 * 1024 * 1024
CONNECTION_REQUEST_TIMEOUT = 300
COMMAND_WAIT_TIMEOUT = 60


class RemoteError(Exception):
    """A remote-session transport or protocol error."""


class RemoteHTTPError(RemoteError):
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self.payload = payload
        message = payload.get("error", f"HTTP {status_code}")
        super().__init__(message)


class RemoteConflictError(RemoteHTTPError):
    """Raised when a command targets an outdated model revision."""


class RemoteMaster:
    def __init__(self, host, port, model_xml):
        self.pending_connections = queue.Queue()
        self.commands = queue.Queue()
        self._lock = threading.RLock()
        self._pending = {}
        self._sessions = {}
        self._model_xml = model_xml
        self._revision = 1
        self._thread = None

        master = self

        class RequestHandler(BaseHTTPRequestHandler):
            server_version = "EdiProRemote/1"
            sys_version = ""

            def log_message(self, format, *args):
                return

            def send_json(self, status, payload):
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    return

            def read_json(self):
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError as exc:
                    raise ValueError("Invalid Content-Length.") from exc
                if length <= 0 or length > MAX_REQUEST_BYTES:
                    raise ValueError("Request body is empty or too large.")
                try:
                    payload = json.loads(self.rfile.read(length).decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise ValueError("Request body must be valid UTF-8 JSON.") from exc
                if not isinstance(payload, dict):
                    raise ValueError("Request body must be a JSON object.")
                return payload

            def authorized_token(self):
                value = self.headers.get("Authorization", "")
                scheme, separator, token = value.partition(" ")
                if separator != " " or scheme.lower() != "bearer" or not token:
                    return None
                return token if master.is_authorized(token) else None

            def do_GET(self):
                path = urlparse(self.path).path
                if path == "/api/health":
                    self.send_json(200, {"status": "ready"})
                    return

                if path.startswith("/api/connect/"):
                    request_id = path.rsplit("/", 1)[-1]
                    result = master.connection_status(request_id)
                    self.send_json(result.pop("status_code"), result)
                    return

                if path == "/api/model":
                    if self.authorized_token() is None:
                        self.send_json(401, {"error": "Unauthorized."})
                        return
                    xml, revision = master.get_model()
                    self.send_json(200, {"xml": xml, "revision": revision})
                    return

                self.send_json(404, {"error": "Not found."})

            def do_POST(self):
                path = urlparse(self.path).path
                try:
                    payload = self.read_json()
                except ValueError as exc:
                    self.send_json(400, {"error": str(exc)})
                    return

                if path == "/api/connect":
                    name = payload.get("name")
                    if not isinstance(name, str) or not name.strip() or len(name) > 128:
                        self.send_json(400, {"error": "A client name of 1-128 characters is required."})
                        return
                    request_id = master.request_connection(
                        name.strip(), self.client_address[0]
                    )
                    self.send_json(202, {"request_id": request_id})
                    return

                if path == "/api/command":
                    token = self.authorized_token()
                    if token is None:
                        self.send_json(401, {"error": "Unauthorized."})
                        return
                    self.handle_command(token, payload)
                    return

                if path == "/api/disconnect":
                    token = self.authorized_token()
                    if token is None:
                        self.send_json(401, {"error": "Unauthorized."})
                        return
                    master.disconnect(token)
                    self.send_json(200, {"status": "disconnected"})
                    return

                self.send_json(404, {"error": "Not found."})

            def handle_command(self, token, payload):
                command = payload.get("command")
                if command not in {"replace_model", "save"}:
                    self.send_json(400, {"error": "Unsupported command."})
                    return

                revision = payload.get("expected_revision")
                if not isinstance(revision, int) or isinstance(revision, bool):
                    self.send_json(400, {"error": "expected_revision must be an integer."})
                    return

                xml = payload.get("xml")
                if command == "replace_model" and (
                    not isinstance(xml, str) or len(xml.encode("utf-8")) > MAX_REQUEST_BYTES
                ):
                    self.send_json(400, {"error": "Model XML is missing or too large."})
                    return

                current_xml, current_revision = master.get_model()
                if revision != current_revision:
                    self.send_json(409, {
                        "error": "Model revision conflict.",
                        "revision": current_revision,
                        "xml": current_xml,
                    })
                    return

                request = {
                    "id": secrets.token_urlsafe(18),
                    "token": token,
                    "command": command,
                    "expected_revision": revision,
                    "xml": xml,
                    "event": threading.Event(),
                    "state_lock": threading.Lock(),
                    "cancelled": False,
                    "claimed": False,
                    "result": None,
                }
                master.commands.put(request)
                if not request["event"].wait(COMMAND_WAIT_TIMEOUT):
                    with request["state_lock"]:
                        if not request["claimed"]:
                            request["cancelled"] = True
                    self.send_json(504, {"error": "The master did not complete the command in time."})
                    return

                status, response = request["result"]
                self.send_json(status, response)

        self.httpd = ThreadingHTTPServer((host, port), RequestHandler)
        self.httpd.daemon_threads = True

    @property
    def address(self):
        return self.httpd.server_address

    def start(self):
        if self._thread is not None and self._thread.is_alive():
            raise RuntimeError("Remote server is already running.")
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self._thread.start()

    def stop(self):
        if self._thread is None:
            return
        self.httpd.shutdown()
        self.httpd.server_close()
        self._thread.join(timeout=5)
        for request in self.pending_commands():
            self.respond_to_command(request, 503, {"error": "The master stopped hosting."})
        with self._lock:
            self._sessions.clear()
            self._pending.clear()
        self._thread = None

    def request_connection(self, name, address):
        request_id = secrets.token_urlsafe(24)
        request = {
            "request_id": request_id,
            "name": name,
            "address": address,
            "created": time.monotonic(),
            "status": "pending",
            "token": None,
        }
        with self._lock:
            self._expire_pending_locked()
            self._pending[request_id] = request
        self.pending_connections.put({
            "request_id": request_id,
            "name": name,
            "address": address,
        })
        return request_id

    def _expire_pending_locked(self):
        now = time.monotonic()
        expired = [
            request_id
            for request_id, request in self._pending.items()
            if now - request["created"] > CONNECTION_REQUEST_TIMEOUT
        ]
        for request_id in expired:
            self._pending.pop(request_id, None)

    def connection_status(self, request_id):
        with self._lock:
            self._expire_pending_locked()
            request = self._pending.get(request_id)
            if request is None:
                return {"status_code": 404, "status": "expired"}
            if request["status"] == "approved":
                return {
                    "status_code": 200,
                    "status": "approved",
                    "token": request["token"],
                }
            if request["status"] == "denied":
                return {"status_code": 403, "status": "denied"}
            return {"status_code": 202, "status": "pending"}

    def approve_connection(self, request_id, approved):
        with self._lock:
            request = self._pending.get(request_id)
            if request is None or request["status"] != "pending":
                return False
            if approved:
                token = secrets.token_urlsafe(32)
                self._sessions[token] = request["name"]
                request["token"] = token
                request["status"] = "approved"
            else:
                request["status"] = "denied"
            return True

    def is_authorized(self, token):
        with self._lock:
            return token in self._sessions

    def active_clients(self):
        with self._lock:
            return list(self._sessions.values())

    def revoke_sessions(self):
        with self._lock:
            count = len(self._sessions)
            self._sessions.clear()
            return count

    def disconnect(self, token):
        with self._lock:
            self._sessions.pop(token, None)

    def get_model(self):
        with self._lock:
            return self._model_xml, self._revision

    def update_model(self, xml):
        with self._lock:
            if xml != self._model_xml:
                self._model_xml = xml
                self._revision += 1
            return self._revision

    def respond_to_command(self, request, status, response):
        with request["state_lock"]:
            request["result"] = (status, response)
            request["event"].set()

    def claim_command(self, request):
        with request["state_lock"]:
            if request["cancelled"]:
                return False
            request["claimed"] = True
            return True

    def pending_commands(self):
        while True:
            try:
                yield self.commands.get_nowait()
            except queue.Empty:
                return

    def pending_connection_requests(self):
        while True:
            try:
                yield self.pending_connections.get_nowait()
            except queue.Empty:
                return


class RemoteClientSession:
    def __init__(self, server_url, token=None, timeout=65):
        parsed = urlparse(server_url.rstrip("/"))
        if (
            parsed.scheme != "http"
            or not parsed.hostname
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
        ):
            raise RemoteError("Server URL must be an HTTP origin, for example http://host:8085.")
        if parsed.username or parsed.password:
            raise RemoteError("Credentials must not be embedded in the server URL.")
        self.server_url = server_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def _request(self, method, path, payload=None, authenticated=True):
        headers = {"Accept": "application/json"}
        body = None
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"
        if authenticated:
            if not self.token:
                raise RemoteError("Not connected to a server.")
            headers["Authorization"] = f"Bearer {self.token}"

        request = Request(
            self.server_url + path,
            data=body,
            headers=headers,
            method=method,
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            try:
                error_payload = json.loads(exc.read().decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                error_payload = {"error": f"HTTP {exc.code}"}
            finally:
                exc.close()
            error_type = RemoteConflictError if exc.code == 409 else RemoteHTTPError
            raise error_type(exc.code, error_payload) from exc
        except (URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RemoteError(f"Remote request failed: {exc}") from exc

    def connect(self, name, timeout=300, cancel_event=None):
        response = self._request(
            "POST",
            "/api/connect",
            {"name": name},
            authenticated=False,
        )
        request_id = response.get("request_id")
        if not isinstance(request_id, str):
            raise RemoteError("The server returned an invalid connection request.")

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if cancel_event is not None and cancel_event.is_set():
                raise RemoteError("Connection cancelled.")
            try:
                response = self._request(
                    "GET",
                    f"/api/connect/{request_id}",
                    authenticated=False,
                )
            except RemoteHTTPError as exc:
                if exc.status_code == 403:
                    raise RemoteError("The master denied the connection.") from exc
                if exc.status_code == 404:
                    raise RemoteError("The connection request expired.") from exc
                raise
            status = response.get("status")
            if status == "approved":
                token = response.get("token")
                if not isinstance(token, str) or not token:
                    raise RemoteError("The server approved the connection without a session token.")
                self.token = token
                return token
            if status == "denied":
                raise RemoteError("The master denied the connection.")
            if status == "expired":
                raise RemoteError("The connection request expired.")
            if status != "pending":
                raise RemoteError("The server returned an invalid connection status.")
            if cancel_event is not None:
                cancel_event.wait(0.5)
            else:
                time.sleep(0.5)

        raise RemoteError("Timed out waiting for the master to approve the connection.")

    def get_model(self):
        return self._request("GET", "/api/model")

    def command(self, command, expected_revision, xml=None):
        payload = {
            "command": command,
            "expected_revision": expected_revision,
        }
        if xml is not None:
            payload["xml"] = xml
        return self._request("POST", "/api/command", payload)

    def disconnect(self):
        if self.token:
            try:
                self._request("POST", "/api/disconnect", {})
            finally:
                self.token = None

