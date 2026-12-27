"""API local. Sesiones en memoria ligadas a cada pestaña y a la versión de la cuenta."""

from flask import Flask, request, jsonify, send_from_directory, abort
import time, secrets, sqlite3, threading, logging
from collections import deque
from werkzeug.security import check_password_hash
from werkzeug.exceptions import HTTPException
import db, operaciones as ops

app = Flask(__name__)
app.config.update(
    MAX_CONTENT_LENGTH=2_000_000, TRUSTED_HOSTS=["127.0.0.1", "localhost"]
)
sessions = {}
failures = deque(maxlen=12)
lock = threading.RLock()


@app.before_request
def gate():
    if request.method == "POST" and (
        not request.is_json
        or request.headers.get("X-Workshop") != "local"
        or request.headers.get("Origin", request.host_url.rstrip("/"))
        != request.host_url.rstrip("/")
    ):
        abort(403)


@app.after_request
def headers(r):
    r.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Frame-Options": "DENY",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        }
    )
    return r


@app.errorhandler(Exception)
def failed(e):
    if isinstance(e, HTTPException):
        return (
            jsonify(
                error={
                    401: "Sesión cerrada. Identifícate de nuevo.",
                    413: "Archivo demasiado grande.",
                    429: "Demasiados intentos. Espera un minuto.",
                }.get(e.code, "Petición no disponible.")
            ),
            e.code,
        )
    if isinstance(e, sqlite3.IntegrityError):
        return (
            jsonify(
                error="Registro duplicado o incompatible. Revisa correo, código y ubicación. No se guardó la operación."
            ),
            409,
        )
    if isinstance(e, ValueError):
        return jsonify(error=str(e)), 400
    if isinstance(e, (KeyError, TypeError, IndexError, OverflowError)):
        return (
            jsonify(
                error="Faltan datos o hay valores incorrectos. Revisa la solicitud."
            ),
            400,
        )
    logging.exception("Error de operación")
    return (
        jsonify(
            error="No se pudo completar la petición. Consulta el historial antes de repetir."
        ),
        500,
    )


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/info")
def info():
    with db.tx() as c:
        data = dict(brand=db.brand(c), demo=db.DEMO, setup=not db.one(c, "SELECT id FROM users"))
        # Practice-only credentials generated at runtime, never operational passwords.
        if db.DEMO:
            from demo import PRACTICE_PASSWORD

            data["demo_password"] = PRACTICE_PASSWORD
        return jsonify(data)


@app.post("/api/setup")
def setup():
    db.setup(request.json)
    return jsonify(ok=True)


@app.post("/api/login")
def login():
    with lock, db.tx() as c:
        if len(failures) == 12 and time.monotonic() - failures[0] < 60:
            abort(429)
        d = request.json
        u = db.one(
            c, "SELECT * FROM users WHERE email=?", (db.clean(d["email"]).lower(),)
        )
        if (
            not u
            or not u["active"]
            or not isinstance(d["pass"], str)
            or len(d["pass"]) > 128
            or not check_password_hash(u["secret"], d["pass"])
        ):
            failures.append(time.monotonic())
            raise ValueError("Credenciales incorrectas o cuenta inactiva.")
        sessions.clear()
        key = secrets.token_urlsafe(32)
        sessions[key] = (u["id"], u["epoch"], time.monotonic())
        return jsonify(token=key)


@app.post("/api/<action>")
def api(action):
    key = request.headers.get("Authorization", "")
    with lock:
        if action == "logout":
            sessions.pop(key, None)
            return jsonify(ok=True)
        if key not in sessions:
            abort(401)
        uid, epoch, last = sessions[key]
        with db.tx() as c:
            u = db.get(c, "users", uid)
            if (
                not u["active"]
                or u["epoch"] != epoch
                or time.monotonic() - last >= db.brand(c)["timeout"] * 60
            ):
                sessions.pop(key, None)
                abort(401)
            sessions[key] = (uid, epoch, time.monotonic())
            if action == "state":
                ops.expire(c)
                return jsonify(ops.snapshot(c, u))
            if action == "ping":
                return jsonify(ok=True)
        if action == "excel" and u["role"] == "Admin":
            from flask import send_file
            from reportes import workbook

            with db.tx() as c:
                ops.expire(c)
                data = ops.snapshot(c, u)
            return send_file(
                workbook(data), as_attachment=True, download_name="workshop-assets.xlsx"
            )
        if action == "backup" and u["role"] == "Admin":
            db.verify(u, request.json["password"])
            return jsonify(message="Copia verificada · " + db.backup().name)
        if action == "cmd":
            d = request.json
            result = ops.command(uid, epoch, d["op"], d["data"], d["token"], d["rev"])
            if d["op"] == "password":
                sessions.pop(key, None)
            return jsonify(message=result)
        abort(403)
