"""Local Realtime patient test server; no conversation persistence."""
import json
import logging
import os
import shlex
import time
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import llm
import engine

ROOT = Path(__file__).resolve().parent
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
LOG = logging.getLogger("medlearn")
PERSONAS = {name: ROOT / "personas" / f"{name}.json" for name in ("reserved", "anxious", "friendly", "skeptical")}
PERSONAS.update({"patient_01": PERSONAS["reserved"], "patient_02": PERSONAS["anxious"], "patient_03": PERSONAS["friendly"], "patient_04": PERSONAS["skeptical"]})
SESSIONS = {}
SESSION_LOCK = threading.Lock()

def load_env():
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.removeprefix("export ").split("=", 1)
        if name.strip() != "OPENAI_API_KEY":
            continue
        try:
            parts = shlex.split(value, comments=True)
            if len(parts) == 1:
                os.environ.setdefault("OPENAI_API_KEY", parts[0])
        except ValueError:
            LOG.warning("Invalid quoting in .env for OPENAI_API_KEY")

load_env()

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        LOG.info("HTTP %s", args[0])

    def respond(self, code, body, content_type="application/json; charset=utf-8"):
        raw = json.dumps(body).encode() if isinstance(body, dict) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/":
            self.respond(200, (ROOT / "live_ui.html").read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif self.path == "/health":
            self.respond(200, {"status": "ok", "model": llm.MODEL, "key_configured": bool(os.environ.get("OPENAI_API_KEY"))})
        else:
            self.respond(404, {"error": "Not found"})

    def do_POST(self):
        if self.path not in ("/live/session", "/live/recall"):
            return self.respond(404, {"error": "Not found"})
        if self.headers.get("Origin") not in ("http://127.0.0.1:8765", "http://localhost:8765"):
            return self.respond(403, {"error": "Origin not allowed"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 65536:
                raise ValueError("Invalid request size")
            data = json.loads(self.rfile.read(size))
            if self.path == "/live/recall":
                session_id = data["session_id"]
                topic = data["topic"]
                if not isinstance(session_id, str) or not isinstance(topic, str) or len(topic) > 80:
                    raise ValueError("Invalid recall request")
                with SESSION_LOCK:
                    session = SESSIONS.get(session_id)
                    if not session or session["expires"] <= time.monotonic():
                        return self.respond(404, {"error": "Session expired; start a new session."})
                    case = session["case"]
                result = engine.recall(case, topic)
                LOG.info("Recall request: known_topic=%s", result["available"])
                return self.respond(200, result)
            persona_id = data["persona"]
            persona = json.loads(PERSONAS[persona_id].read_text(encoding="utf-8"))
            case = engine.case_for_persona(engine.load_case(), persona)
            offer = data["sdp"]
            if not isinstance(offer, str) or not offer.strip():
                raise ValueError("Missing SDP")
            instruction = engine.instructions(persona, case)
            LOG.info("Starting Realtime session model=%s persona=%s", llm.MODEL, persona_id)
            started = time.monotonic()
            answer = llm.create_call(offer, instruction, "cedar")
            LOG.info("Realtime session created in %d ms", (time.monotonic() - started) * 1000)
            session_id = secrets.token_urlsafe(24)
            with SESSION_LOCK:
                now = time.monotonic()
                for old_id in [key for key, value in SESSIONS.items() if value["expires"] <= now]:
                    del SESSIONS[old_id]
                SESSIONS[session_id] = {"case": case, "expires": now + 360}
            return self.respond(200, {"sdp": answer, "model": llm.MODEL, "session_id": session_id})
        except (ValueError, KeyError, TypeError):
            return self.respond(400, {"error": "Invalid persona, SDP or request."})
        except OSError:
            LOG.exception("Could not read persona")
            return self.respond(500, {"error": "Could not read persona file."})
        except llm.ModelError as exc:
            LOG.warning("Realtime setup failed: %s", exc)
            return self.respond(502, {"error": str(exc)})

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    LOG.info("Listening at http://127.0.0.1:8765; model=%s; key_configured=%s", llm.MODEL, bool(os.environ.get("OPENAI_API_KEY")))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        LOG.info("Stopping server")
    finally:
        server.server_close()
