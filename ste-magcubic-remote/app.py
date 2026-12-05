#!/usr/bin/env python3
"""Telecomando web minimale per un proiettore MagCubic via ADB over Wi-Fi."""

import html
import json
import os
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

TARGET = os.environ.get("ADB_TARGET", "192.168.178.163:5555")
ADB = os.environ.get("ADB_BIN", "adb")
LISTEN_PORT = int(os.environ.get("LISTEN_PORT", "8000"))

KEYCODES = {
    "home": 3,
    "back": 4,
    "menu": 82,
    "ok": 66,
    "up": 19,
    "down": 20,
    "left": 21,
    "right": 22,
    "vol-up": 24,
    "vol-down": 25,
    "mute": 23,
    "play": 85,
    "pause": 127,
    "sleep": 223,
}

ACTIONS = {"hdmi": ["right"] * 6 + ["ok"]}
ACTIONS.update({name: [name] for name in KEYCODES})

APPS = {"jellyfin": "org.jellyfin.androidtv"}

PAGE = r"""<!doctype html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>MagCubic Remote</title>
<style>
  :root { color-scheme: dark; font-family: system-ui, sans-serif; }
  body { margin: 0; padding: 1.5rem; background: #111827; color: #e5e7eb; }
  main { max-width: 640px; margin: 0 auto; }
  h1 { margin: 0 0 .25rem; font-size: 1.5rem; }
  .target { color: #9ca3af; font-size: .9rem; margin-bottom: 1rem; }
  .status { display: flex; align-items: center; gap: .5rem; margin-bottom: 1.25rem; }
  .dot { width: 10px; height: 10px; border-radius: 50%; background: #ef4444; }
  .dot.on { background: #22c55e; }
  .grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: .6rem; }
  button, .button {
    appearance: none; border: 1px solid #374151; border-radius: .6rem;
    background: #1f2937; color: #e5e7eb; padding: .9rem .4rem;
    font: inherit; font-size: .9rem; cursor: pointer; text-align: center;
    text-decoration: none;
  }
  button:hover, .button:hover { background: #374151; }
  button.primary { background: #0369a1; border-color: #0284c7; }
  button.danger { border-color: #7f1d1d; color: #fca5a5; }
  .wide { grid-column: span 4; }
  .log { margin-top: 1.25rem; padding: .75rem; min-height: 3rem;
         background: #0b1220; border: 1px solid #1f2937; border-radius: .6rem;
         font-family: ui-monospace, monospace; font-size: .8rem; white-space: pre-wrap; }
</style>
</head>
<body>
<main>
  <h1>MagCubic Remote</h1>
  <div class="target">Destinazione: <code>__TARGET__</code></div>
  <div class="status"><span class="dot" id="dot"></span><span id="status">verifica connessione…</span></div>
  <div class="grid" id="grid"></div>
  <div class="log" id="log">Pronto.</div>
</main>
<script>
const target = "__TARGET__";
const dot = document.getElementById("dot");
const statusEl = document.getElementById("status");
const logEl = document.getElementById("log");
const grid = document.getElementById("grid");

function log(message) {
  logEl.textContent = message;
}

async function api(path, options) {
  try {
    const res = await fetch(path, options);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || res.statusText);
    log(data.message || "OK");
    return data;
  } catch (err) {
    log("Errore: " + err.message);
  }
}

async function refreshStatus() {
  const data = await api("/api/status");
  if (!data) return;
  dot.classList.toggle("on", data.connected);
  statusEl.textContent = data.connected
    ? "Connesso a " + data.target
    : "Non connesso — accetta il prompt ADB sul proiettore";
}

const buttons = [
  ["HDMI", "hdmi", "primary wide"],
  ["↑", "up"], ["↓", "down"], ["←", "left"], ["→", "right"],
  ["OK", "ok", "primary"], ["Back", "back"], ["Home", "home"], ["Menu", "menu"],
  ["Vol +", "vol-up"], ["Vol -", "vol-down"], ["Mute", "mute"], ["Play", "play"],
  ["Pause", "pause"], ["Sleep", "sleep"],
];

for (const [label, name, cls] of buttons) {
  const b = document.createElement("button");
  b.textContent = label;
  if (cls) b.className = cls;
  b.onclick = () => api("/api/action/" + encodeURIComponent(name), {method: "POST"});
  grid.appendChild(b);
}

const jellyfin = document.createElement("button");
jellyfin.textContent = "Jellyfin";
jellyfin.onclick = () => api("/api/app/jellyfin", {method: "POST"});
grid.appendChild(jellyfin);

const shot = document.createElement("a");
shot.className = "button";
shot.textContent = "Screenshot";
shot.href = "/api/screenshot.png";
shot.target = "_blank";
shot.onclick = () => { shot.href = "/api/screenshot.png?t=" + Date.now(); };
grid.appendChild(shot);

const reboot = document.createElement("button");
reboot.className = "danger";
reboot.textContent = "Reboot";
reboot.onclick = async () => {
  if (!confirm("Riavviare il proiettore?")) return;
  await api("/api/action/reboot", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({confirm: true}),
  });
};
grid.appendChild(reboot);

refreshStatus();
setInterval(refreshStatus, 10000);
</script>
</body>
</html>
"""


def ensure_connection(timeout=15):
    """Stabilisce la connessione TCP con il proiettore, se necessario."""
    try:
        subprocess.run(
            [ADB, "connect", TARGET],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired):
        pass


def adb(args, timeout=15):
    """Esegue un comando adb sul dispositivo configurato."""
    if args and args[0] != "connect":
        ensure_connection(timeout)
    try:
        proc = subprocess.run(
            [ADB, "-s", TARGET, *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    if proc.returncode != 0:
        return False, (proc.stderr or proc.stdout).strip()
    return True, proc.stdout.strip()


def send_keys(names):
    """Invia una sequenza di keyevent, con una piccola pausa tra essi."""
    parts = []
    for name in names:
        parts.append("input keyevent %d" % KEYCODES[name])
        parts.append("sleep 0.15")
    return adb(["shell", "; ".join(parts)])


def screenshot():
    """Restituisce (ok, PNG bytes) o (False, messaggio di errore)."""
    ensure_connection()
    try:
        proc = subprocess.run(
            [ADB, "-s", TARGET, "exec-out", "screencap", "-p"],
            capture_output=True,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    if proc.returncode != 0 or not proc.stdout.startswith(b"\x89PNG"):
        error = proc.stderr.decode(errors="replace").strip()
        return False, error or "screenshot vuoto"
    return True, proc.stdout


def status():
    """Stato della connessione ADB."""
    _, connect_out = adb(["connect", TARGET])
    ok, out = adb(["devices"])
    connected = False
    for line in out.splitlines():
        fields = line.split("\t")
        if len(fields) == 2 and fields[0] == TARGET:
            connected = fields[1] == "device"
    return {
        "target": TARGET,
        "connected": connected,
        "adb": out,
        "connect": connect_out,
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "MagCubicRemote/1.0"

    def log_message(self, fmt, *args):
        print("magcubic-remote: " + (fmt % args), flush=True)

    def _send(self, code, body, content_type):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, payload):
        self._send(code, json.dumps(payload).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            page = PAGE.replace("__TARGET__", html.escape(TARGET))
            self._send(200, page.encode(), "text/html; charset=utf-8")
        elif path == "/api/status":
            self._json(200, status())
        elif path == "/api/screenshot.png":
            ok, data = screenshot()
            if ok:
                self._send(200, data, "image/png")
            else:
                self._json(502, {"error": data})
        elif path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
        else:
            self._json(404, {"error": "non trovato"})

    def do_POST(self):
        path = urlparse(self.path).path
        if path.startswith("/api/key/"):
            name = unquote(path[len("/api/key/"):])
        elif path.startswith("/api/action/"):
            name = unquote(path[len("/api/action/"):])
        elif path.startswith("/api/app/"):
            name = unquote(path[len("/api/app/"):])
            if name not in APPS:
                self._json(400, {"error": "app non consentita"})
                return
            ok, out = adb([
                "shell",
                "monkey -p %s -c android.intent.category.LAUNCHER 1" % APPS[name],
            ])
            self._json(200 if ok else 502, {
                "ok": ok,
                "message": "%s avviata" % name if ok else out,
            })
            return
        else:
            self._json(404, {"error": "non trovato"})
            return

        if name == "reboot":
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                payload = json.loads(raw or b"{}")
            except ValueError:
                payload = {}
            if payload.get("confirm") is not True:
                self._json(400, {"error": "conferma richiesta"})
                return
            ok, out = adb(["reboot"], timeout=10)
            self._json(200 if ok else 502, {
                "ok": ok,
                "message": "reboot inviato" if ok else out,
            })
            return

        if name not in ACTIONS:
            self._json(400, {"error": "azione non consentita"})
            return

        ok, out = send_keys(ACTIONS[name])
        count = len(ACTIONS[name])
        self._json(200 if ok else 502, {
            "ok": ok,
            "message": "%s: %d tasti inviati" % (name, count) if ok else out,
        })


if __name__ == "__main__":
    ensure_connection()
    server = ThreadingHTTPServer(("0.0.0.0", LISTEN_PORT), Handler)
    print(
        "MagCubic Remote in ascolto su 0.0.0.0:%d -> %s" % (LISTEN_PORT, TARGET),
        flush=True,
    )
    server.serve_forever()
