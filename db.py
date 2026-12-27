"""Persistencia local, reloj del taller y copias consistentes."""

import sqlite3, os, json, secrets, base64, io, re
from pathlib import Path
from contextlib import contextmanager, closing
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo
from werkzeug.security import generate_password_hash, check_password_hash
from PIL import Image

ROOT = Path(__file__).resolve().parent
DEMO = os.environ.get("WORKSHOP_DEMO") == "1"
DB = ROOT / ("practica" if DEMO else "data") / "workshop.db"
ZONE = ZoneInfo(os.environ.get("WORKSHOP_TIMEZONE", "UTC"))
DEFAULT = dict(
    title="Workshop Asset Manager",
    subtitle="Centro de formación · Taller técnico",
    color="#095acc",
    font="Manrope",
    logo="",
    minutes=90,
    timeout=3,
)


def now():
    return datetime.now(ZONE).replace(microsecond=0)


def stamp():
    return now().isoformat()


def today():
    return now().date().isoformat()


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def clean(s, n=150, required=True):
    check(
        isinstance(s, str) and len(s.strip()) <= n and (not required or s.strip()),
        f"Revisa los campos. Se admiten hasta {n} caracteres por valor.",
    )
    return s.strip()


def num(n, maximum=10**9):
    check(
        type(n) is int and 1 <= n <= maximum, f"Indica un entero entre 1 y {maximum}."
    )
    return n


def dump(data):
    return json.dumps(data, ensure_ascii=False)


def one(c, sql, args=()):
    row = c.execute(sql, args).fetchone()
    return dict(row) if row else None


def rows(c, sql, args=()):
    return [dict(r) for r in c.execute(sql, args)]


def get(c, table, key):
    row = one(c, f"SELECT * FROM {table} WHERE id=?", (num(key),))
    check(row, "El registro ya no está disponible.")
    return row


def conn():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c


@contextmanager
def tx():
    with closing(conn()) as c, c:
        c.execute("BEGIN IMMEDIATE")
        yield c


def init():
    DB.parent.mkdir(exist_ok=True, parents=True)
    with closing(conn()) as c, c:
        check(
            c.execute("PRAGMA user_version").fetchone()[0] in (0, 1, 2),
            "La base pertenece a otra versión.",
        )
        c.execute("PRAGMA journal_mode=WAL")
        schema = (ROOT / "schema.sql").read_text(encoding="utf-8")
        migration = ""
        if c.execute("PRAGMA user_version").fetchone()[0] == 1:
            backup()
            c.execute("PRAGMA foreign_keys=OFF")
            task_sql = next(
                line for line in schema.splitlines() if "EXISTS tasks(" in line
            )
            migration = (
                task_sql.replace("tasks(", "new_tasks(")
                + "INSERT INTO new_tasks(id,module,name,expected) SELECT id,module,name,expected FROM tasks; DROP TABLE tasks; ALTER TABLE new_tasks RENAME TO tasks;"
            )
        c.executescript("BEGIN IMMEDIATE;" + migration + schema)
        check(
            not c.execute("PRAGMA foreign_key_check").fetchone(),
            "Revisa la integridad de la base.",
        )
        c.execute(
            "INSERT OR IGNORE INTO config(id,brand) VALUES(1,?)", (dump(DEFAULT),)
        )


def brand(c):
    return json.loads(one(c, "SELECT brand FROM config")["brand"])


def revision(c):
    return one(c, "SELECT rev FROM config")["rev"]


def tick(c):
    c.execute("UPDATE config SET rev=rev+1")


def log(c, u, action, details="", unit=None, job=None, ticket=None, ref=None):
    return c.execute(
        "INSERT INTO events(stamp,who,action,details,unit,job,ticket,ref) VALUES(?,?,?,?,?,?,?,?)",
        (stamp(), u, action, details, unit, job, ticket, ref),
    ).lastrowid


def password(p):
    check(
        isinstance(p, str) and 10 <= len(p) <= 128 and len(p.strip()) >= 10,
        "Usa entre 10 y 128 caracteres para la contraseña.",
    )
    return generate_password_hash(p)


def verify(user, p):
    check(
        isinstance(p, str) and len(p) <= 128 and check_password_hash(user["secret"], p),
        "Contraseña incorrecta.",
    )


def add_user(c, d, admin=False, temporary=True):
    email = clean(d["email"]).lower()
    check(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email), "Correo no válido.")
    return c.execute(
        "INSERT INTO users(name,email,staff,role,secret,change) VALUES(?,?,?,?,?,?)",
        (
            clean(d["name"]),
            email,
            clean(d["staff"], 40),
            "Admin" if admin else "Instructor",
            password(d["pass"]),
            int(temporary and not admin),
        ),
    ).lastrowid


def save_brand(c, d):
    b = brand(c)
    check(
        d["font"] in ("Manrope", "Segoe UI", "Arial", "Georgia")
        and re.fullmatch("#[0-9a-fA-F]{6}", d["color"]),
        "Elige un color y una fuente.",
    )
    b.update(
        title=clean(d["title"], 35),
        subtitle=clean(d["subtitle"], 80),
        color=d["color"],
        font=d["font"],
        minutes=num(d["minutes"], 10080),
        timeout=num(d["timeout"], 30),
    )
    if "logo" in d:
        if not d["logo"]:
            b["logo"] = ""
        else:
            try:
                with Image.open(
                    io.BytesIO(base64.b64decode(d["logo"].split(",")[1], validate=True))
                ) as im:
                    check(im.width * im.height <= 8000000, "Logo muy grande")
                    im.thumbnail((360, 180))
                    buf = io.BytesIO()
                    im.convert("RGBA").save(buf, "PNG")
                    b["logo"] = (
                        "data:image/png;base64,"
                        + base64.b64encode(buf.getvalue()).decode()
                    )
            except Exception as e:
                raise ValueError(
                    "Utiliza un logo PNG o JPG de hasta 8 megapíxeles y 1 MB."
                ) from e
    c.execute("UPDATE config SET brand=?", (dump(b),))


def setup(d):
    with tx() as c:
        check(not one(c, "SELECT id FROM users"), "Ya se realizó la configuración.")
        save_brand(c, d)
        uid = add_user(c, d, True)
        log(c, uid, "Configuración inicial")
        tick(c)


def integrity(c):
    check(
        c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        and not c.execute("PRAGMA foreign_key_check").fetchone(),
        "La copia no supera la comprobación de integridad.",
    )
    check(
        c.execute("PRAGMA user_version").fetchone()[0] in (1, 2)
        and c.execute("SELECT count(*) FROM config").fetchone()[0] == 1,
        "Formato de copia incompatible.",
    )


def backup(auto=False):
    folder = DB.parent / "copias"
    folder.mkdir(exist_ok=True)
    key = now().strftime(
        "auto_%Y%m%d_%H" if auto else "manual_%Y%m%d_%H%M%S_" + secrets.token_hex(3)
    )
    out = folder / (key + ".db")
    if out.exists():
        return out
    tmp = out.with_suffix("." + secrets.token_hex(5) + ".tmp")
    try:
        with closing(conn()) as src, closing(sqlite3.connect(tmp)) as dst:
            src.backup(dst)
            integrity(dst)
        tmp.replace(out)
    finally:
        tmp.unlink(missing_ok=True)
    if auto:
        for path in sorted(folder.glob("auto_*.db"))[:-168]:
            path.unlink(missing_ok=True)
    return out


def recover(source, target):
    check(
        source.is_file() and not target.exists(),
        "Usa una copia existente y una carpeta nueva.",
    )
    target.mkdir(parents=True)
    try:
        with closing(
            sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)
        ) as src, closing(sqlite3.connect(target / "workshop.db")) as dst:
            integrity(src)
            src.backup(dst)
            integrity(dst)
    except Exception:
        (target / "workshop.db").unlink(missing_ok=True)
        target.rmdir()
        raise
