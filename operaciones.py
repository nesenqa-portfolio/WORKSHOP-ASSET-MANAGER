"""Reglas de circulación. La interfaz nunca asigna custodios ni estados por sí sola."""

import json, re
from datetime import date, timedelta
import db
from db import check, clean, num, get, one, rows, log, stamp, today, now, dump

OPEN = ("En curso", "Continuación", "Inconclusa", "Suspendida")
ADMIN = {
    "limit",
    "brand",
    "term",
    "site",
    "task",
    "user",
    "access",
    "assign",
    "stock",
    "label",
    "inspect",
    "resolve",
    "ask",
    "correct",
    "cancel_admin",
    "retire",
    "receive",
}


def reason(c, u, d):
    db.verify(u, d.get("password"))
    return clean(d.get("reason", ""), 1000)


def iso(t):
    return date.fromisoformat(t).isoformat()


def code(t):
    t = clean(t, 40).upper()
    check(
        len(t) <= 40 and t.isprintable() and any(k.isalnum() for k in t),
        "Escribe el código interno de la unidad, por ejemplo DEMO-A001.",
    )
    return t


def assigned(c, uid):
    a = one(
        c,
        "SELECT a.* FROM assignments a JOIN terms t ON t.id=a.term WHERE who=? AND t.start<=? AND t.end>=?",
        (uid, today(), today()),
    )
    if a:
        a["tasks"] = [
            r[0]
            for r in c.execute("SELECT task FROM permissions WHERE aid=?", (a["id"],))
        ]
    return a


def permitted(c, uid, j):
    a = assigned(c, uid)
    check(
        a
        and a["term"] == j["term"]
        and a["site"] == j["site"]
        and j["task"] in a["tasks"],
        "La asignación cambió o venció. Puedes devolver o cerrar lo pendiente.",
    )


def release(c, j, uid, status, msg):
    for r in rows(
        c, "SELECT * FROM units WHERE job=? AND status='Reservado'", (j["id"],)
    ):
        c.execute(
            "UPDATE units SET job=NULL,status='Disponible' WHERE id=?", (r["id"],)
        )
        log(c, uid, "Reserva liberada", msg, r["id"], j["id"])
    c.execute(
        "UPDATE jobs SET status=?,finished=?,expires=NULL WHERE id=?",
        (status, stamp(), j["id"]),
    )
    log(c, uid, status, msg, job=j["id"])


def expire(c):
    for j in rows(
        c, "SELECT * FROM jobs WHERE status='Reservada' AND expires<=?", (stamp(),)
    ):
        release(c, j, None, "Vencida", "Terminó el plazo de retiro")
        db.tick(c)


def assign(c, uid, d, admin):
    term = get(c, "terms", d["term"])
    get(c, "sites", d["site"])
    check(get(c, "users", uid)["role"] == "Instructor", "Selecciona un instructor.")
    tasks = set(num(t) for t in d["tasks"])
    check(tasks, "Selecciona al menos una tarea.")
    old = one(c, "SELECT * FROM assignments WHERE term=? AND who=?", (term["id"], uid))
    check(
        not one(
            c,
            "SELECT id FROM assignments WHERE term=? AND site=? AND who<>?",
            (term["id"], d["site"], uid),
        ),
        "La ubicación ya está asignada en ese semestre.",
    )
    before = ""
    if old:
        before = (
            dump(old)
            + " tareas "
            + str(
                [
                    r[0]
                    for r in c.execute(
                        "SELECT task FROM permissions WHERE aid=?", (old["id"],)
                    )
                ]
            )
            + " · "
            + reason(c, admin, d)
        )
        aid = old["id"]
        c.execute("DELETE FROM permissions WHERE aid=?", (aid,))
        c.execute("UPDATE assignments SET site=? WHERE id=?", (d["site"], aid))
    else:
        aid = c.execute(
            "INSERT INTO assignments(term,who,site) VALUES(?,?,?)",
            (term["id"], uid, d["site"]),
        ).lastrowid
    c.executemany("INSERT INTO permissions VALUES(?,?)", [(aid, t) for t in tasks])
    log(
        c,
        admin["id"],
        "Asignación",
        f'{before} → {get(c,"users",uid)["name"]} · {term["name"]} · {get(c,"sites",d["site"])["name"]} · '
        + ", ".join(get(c, "tasks", t)["name"] for t in sorted(tasks)),
    )


def limit(c, uid, key, d, why="Alta"):
    people = d.get("people", [])
    check(isinstance(people, list), "Revisa los instructores.")
    ids = sorted(set(num(i) for i in people))
    check(
        bool(ids) == (d.get("exclusive") is True),
        "Marca al menos un instructor para el acceso exclusivo.",
    )
    for i in ids:
        check(get(c, "users", i)["role"] == "Instructor", "Selecciona instructores.")
    old = [r[0] for r in c.execute("SELECT who FROM access_list WHERE unit=?", (key,))]
    c.execute("DELETE FROM access_list WHERE unit=?", (key,))
    c.executemany("INSERT INTO access_list VALUES(?,?)", [(key, i) for i in ids])

    def names(values):
        return ", ".join(get(c, "users", i)["staff"] for i in values) or "Todos"

    if ids or old:
        log(
            c,
            uid,
            "Permisos de unidad",
            names(old) + " → " + names(ids) + " · " + why,
            key,
        )


def admin_command(c, u, op, d):
    uid = u["id"]
    if op == "brand":
        db.save_brand(c, d)
        log(c, uid, "Personalización", db.brand(c)["title"])
    elif op == "term":
        start, end = iso(d["start"]), iso(d["end"])
        check(
            end >= start
            and not one(
                c, "SELECT id FROM terms WHERE start<=? AND end>=?", (end, start)
            ),
            "Revisa las fechas. Los semestres no pueden superponerse.",
        )
        tid = c.execute(
            "INSERT INTO terms(name,start,end) VALUES(?,?,?)",
            (clean(d["name"]), start, end),
        ).lastrowid
        if d.get("copy"):
            for a in rows(
                c, "SELECT * FROM assignments WHERE term=?", (num(d["copy"]),)
            ):
                aid = c.execute(
                    "INSERT INTO assignments(term,who,site) VALUES(?,?,?)",
                    (tid, a["who"], a["site"]),
                ).lastrowid
                c.execute(
                    "INSERT INTO permissions SELECT ?,task FROM permissions WHERE aid=?",
                    (aid, a["id"]),
                )
        log(c, uid, "Nuevo semestre", f'{d["name"]} · {start} / {end}')
    elif op == "site":
        c.execute(
            "INSERT INTO sites(area,name) VALUES(?,?)",
            (clean(d["area"]), clean(d["name"])),
        )
        log(c, uid, "Nueva ubicación", d["area"] + " · " + d["name"])
    elif op == "limit":
        unit = get(c, "units", d["unit"])
        check(unit["status"] == "Disponible", "Primero libera la unidad.")
        limit(c, uid, unit["id"], d, reason(c, u, d))
    elif op == "task":
        major = " ".join(clean(d["major"], 90).split())
        major = next(
            (
                r[0]
                for r in c.execute("SELECT DISTINCT major FROM tasks")
                if r[0].casefold() == major.casefold()
            ),
            major,
        )
        c.execute(
            "INSERT INTO tasks(major,module,name,expected) VALUES(?,?,?,?)",
            (
                major,
                clean(d["module"]),
                clean(d["name"]),
                clean(d["expected"], 1500, False),
            ),
        )
        log(c, uid, "Nueva tarea", major + " · " + d["module"] + " · " + d["name"])
    elif op == "user":
        who = db.add_user(c, d)
        if d.get("term"):
            assign(c, who, d, u)
        log(c, uid, "Alta de instructor", d["email"])
    elif op == "assign":
        assign(c, d["who"], d, u)
    elif op == "access":
        why = reason(c, u, d)
        other = get(c, "users", d["who"])
        check(other["role"] == "Instructor", "Selecciona un instructor.")
        if d.get("pass"):
            c.execute(
                "UPDATE users SET secret=?,epoch=epoch+1,change=1 WHERE id=?",
                (db.password(d["pass"]), other["id"]),
            )
            title = "Nueva clave temporal"
        else:
            c.execute(
                "UPDATE users SET active=1-active,epoch=epoch+1 WHERE id=?",
                (other["id"],),
            )
            title = "Desactivar" if other["active"] else "Reactivar"
        log(c, uid, title, other["name"] + " · " + why)
    elif op == "stock":
        if d.get("type"):
            typ = get(c, "types", d["type"])["id"]
        else:
            kind = d["kind"]
            check(
                kind in ("Herramienta", "Equipo", "Máquina fija", "Vehículo"),
                "Selecciona el tipo.",
            )
            typ = c.execute(
                "INSERT INTO types(name,kind,model,place,site,notes) VALUES(?,?,?,?,?,?)",
                (
                    clean(d["name"]),
                    kind,
                    clean(d["model"], 150, False),
                    clean(d["place"]),
                    num(d["site"]) if kind == "Máquina fija" else None,
                    clean(d.get("notes", ""), 500, False),
                ),
            ).lastrowid
        check(isinstance(d["codes"], list), "Revisa los códigos.")
        labels = [code(x) for x in d["codes"]]
        check(
            0 < len(labels) <= 1000 and len(set(labels)) == len(labels),
            "Incluye de 1 a 1000 códigos internos distintos por lote.",
        )
        for label in labels:
            check(
                not one(c, "SELECT 1 FROM labels WHERE code=?", (label,)),
                f"{label} ya existe o se utilizó anteriormente. No se guardó el lote.",
            )
            k = c.execute(
                "INSERT INTO units(type,code) VALUES(?,?)", (typ, label)
            ).lastrowid
            c.execute("INSERT INTO labels VALUES(?,?)", (label, k))
            log(c, uid, "Alta de unidad", label, k)
            limit(c, uid, k, d)
        return f"{len(labels)} unidades ingresadas"
    elif op in ("label", "inspect", "retire"):
        r = get(c, "units", d["unit"])
        why = reason(c, u, d)
        check(r["status"] == "Disponible", "Solo se modifica una unidad disponible.")
        if op == "label":
            new = code(d["code"])
            c.execute("INSERT INTO labels VALUES(?,?)", (new, r["id"]))
            c.execute("UPDATE units SET code=? WHERE id=?", (new, r["id"]))
            log(
                c,
                uid,
                "Cambio de código interno",
                r["code"] + " → " + new + " · " + why,
                r["id"],
            )
        elif op == "retire":
            c.execute("UPDATE units SET status='Baja' WHERE id=?", (r["id"],))
            log(c, uid, "Baja", why, r["id"])
        else:
            return incident(c, uid, r, None, "Inspección", why)
    elif op in ("ask", "resolve"):
        t = get(c, "cases", d["ticket"])
        check(not t["closed"], "La incidencia ya se cerró.")
        r = get(c, "units", t["unit"])
        why = reason(c, u, d)
        if op == "ask":
            check(
                t["previous"] and not t["request"],
                "No hay declaración previa o ya se pidió una aclaración.",
            )
            c.execute("UPDATE cases SET request=? WHERE id=?", (why, t["id"]))
            log(c, uid, "Solicitud de aclaración", why, r["id"], ticket=t["id"])
        else:
            state = d["status"]
            check(
                state in ("Mantenimiento", "Disponible", "Baja"),
                "Elige una resolución.",
            )
            check(r["status"] in ("En revisión", "Mantenimiento"), "Revisa la unidad.")
            cond = "Óptimo" if state == "Disponible" else r["condition"]
            c.execute(
                "UPDATE units SET status=?,condition=?,note=? WHERE id=?",
                (state, cond, why if state != "Disponible" else "", r["id"]),
            )
            c.execute(
                "UPDATE cases SET status=?,solution=?,closed=? WHERE id=?",
                (
                    "Mantenimiento" if state == "Mantenimiento" else "Cerrada",
                    why,
                    None if state == "Mantenimiento" else stamp(),
                    t["id"],
                ),
            )
            log(c, uid, "Inspección · " + state, why, r["id"], ticket=t["id"])
    elif op == "correct":
        ev = get(c, "events", d["event"])
        why = reason(c, u, d)
        log(
            c,
            uid,
            "Rectificación anexa",
            f'#{ev["id"]} · {ev["action"]} · {ev["details"]} → {clean(d["new"],1000)} · {why}',
            ev["unit"],
            ev["job"],
            ev["ticket"],
        )
    elif op == "cancel_admin":
        j = get(c, "jobs", d["job"])
        check(j["status"] in ("Reservada", "Borrador"), "Ya no está pendiente.")
        release(c, j, uid, "Cancelada", reason(c, u, d))
    elif op == "receive":
        why = reason(c, u, d)
        j = get(c, "jobs", d["job"])
        return give_back(c, uid, j, d, why)
    else:
        raise ValueError("Acción desconocida.")
    return "Cambios guardados"


def incident(c, uid, r, jid, stage, msg):
    key = r["id"]
    previous = one(
        c,
        "SELECT id FROM loans WHERE unit=? AND ended IS NOT NULL ORDER BY id DESC LIMIT 1",
        (key,),
    )
    ticket = c.execute(
        "INSERT INTO cases(unit,who,job,previous,stage,problem,created) VALUES(?,?,?,?,?,?,?)",
        (key, uid, jid, previous and previous["id"], stage, msg, stamp()),
    ).lastrowid
    c.execute(
        "UPDATE units SET status='En revisión',condition='Observado',note=?,job=NULL WHERE id=?",
        (msg, key),
    )
    log(c, uid, stage, msg, key, jid, ticket)
    if r["status"] == "Reservado":
        # No tocar las demás unidades. Si se perdió la última, permitir editar la solicitud.
        if not one(c, "SELECT id FROM units WHERE job=?", (r["job"],)):
            c.execute(
                "UPDATE jobs SET status='Borrador',expires=NULL WHERE id=?", (r["job"],)
            )
            log(c, uid, "Reserva sin unidades", "Vuelve a borrador", job=r["job"])
    return f"INC-{ticket:05} · Unidad en revisión"


def give_back(c, uid, j, d, why=""):
    check(j["status"] in OPEN and d["items"], "Selecciona unidades pendientes.")
    count = 0
    for item in d["items"]:
        r = get(c, "units", item["unit"])
        check(
            r["status"] == "En uso" and r["job"] == j["id"],
            "La unidad no está pendiente en esta actividad.",
        )
        cond = item["condition"]
        check(
            cond in ("Óptimo", "Deteriorado", "Averiado", "Incompleto", "Extraviado"),
            "Indica el estado de cada unidad.",
        )
        note = clean(item.get("note", ""), 1000, cond != "Óptimo")
        if cond != "Óptimo":
            incident(
                c,
                uid,
                r,
                j["id"],
                "Durante el uso" if d.get("during") else "Al devolver",
                cond + " · " + note,
            )
            count += 1
        else:
            c.execute(
                "UPDATE units SET job=NULL,status='Disponible',note='' WHERE id=?",
                (r["id"],),
            )
        c.execute("UPDATE units SET condition=? WHERE id=?", (cond, r["id"]))
        check(
            c.execute(
                "UPDATE loans SET ended=?,final=?,note=? WHERE unit=? AND ended IS NULL AND job=?",
                (stamp(), cond, note, r["id"], j["id"]),
            ).rowcount
            == 1,
            "No hay préstamo vigente.",
        )
        log(
            c,
            uid,
            "Recepción administrativa" if why else "Devolución",
            f"{cond} · {note} {why}",
            r["id"],
            j["id"],
        )
    left = one(c, "SELECT COUNT(*) n FROM units WHERE job=?", (j["id"],))["n"]
    return f'{len(d["items"])} registradas · {count} en revisión · {left} pendientes'


def validate_cart(c, cart, site):
    check(
        isinstance(cart, list) and 0 < len(cart) <= 500,
        "Añade recursos a la solicitud.",
    )
    data = {}
    for pair in cart:
        t = get(c, "types", pair["type"])
        check(
            not t["site"] or t["site"] == site,
            "Una máquina fija pertenece a otra ubicación.",
        )
        check(t["id"] not in data, "Tipo repetido.")
        data[t["id"]] = num(pair["qty"], 1000)
    return data


def request_stock(c, u, op, d, j):
    uid = u["id"]
    if not j:
        a = assigned(c, uid)
        check(
            a and num(d["task"]) in a["tasks"],
            "La tarea no está habilitada para este semestre.",
        )
        check(
            d["site"] == a["site"] and d["term"] == a["term"],
            "Actualiza tu asignación.",
        )
        check(
            str(d.get("major", "")) == get(c, "tasks", d["task"])["major"],
            "La tarea no corresponde a la carrera.",
        )
        students = num(d["students"], 999)
        teams = num(d["teams"], students)
        jid = c.execute(
            "INSERT INTO jobs(who,term,site,task,grp,students,teams,status,created) VALUES(?,?,?,?,?,?,?,'Borrador',?)",
            (
                uid,
                a["term"],
                a["site"],
                d["task"],
                clean(d["grp"], 80),
                students,
                teams,
                stamp(),
            ),
        ).lastrowid
        j = get(c, "jobs", jid)
    jid = j["id"]
    permitted(c, uid, j)
    s = j["status"]
    check(
        s == "Borrador" or (op == "take" and s in ("Reservada", "En curso")),
        "Revisa el estado de la actividad.",
    )
    cart = validate_cart(c, d["cart"], j["site"])
    if s == "Borrador":
        c.execute("UPDATE jobs SET cart=? WHERE id=?", (dump(d["cart"]), jid))
    if op == "draft":
        log(c, uid, "Borrador", dump(d["cart"]), job=jid)
        return f"ACT-{jid:05} · Guardada sin apartar unidades"
    reserved = op == "reserve"
    ids = [num(v) for v in d["units"]]
    check(len(set(ids)) == len(ids), "Hay códigos repetidos.")
    if reserved:
        end = (now() + timedelta(minutes=db.brand(c)["minutes"])).isoformat()
        c.execute("UPDATE jobs SET status='Reservada',expires=? WHERE id=?", (end, jid))
    else:
        check(d.get("accept") is True, "Verifica la recepción antes de confirmar.")
        if s == "Reservada":
            pending = {
                r[0] for r in c.execute("SELECT id FROM units WHERE job=?", (jid,))
            }
            check(
                pending and pending == set(ids),
                "Confirma exactamente los códigos de la reserva. Puedes cancelar y volver a solicitar.",
            )
        c.execute(
            "UPDATE jobs SET status='En curso',started=COALESCE(started,?),expires=NULL WHERE id=?",
            (stamp(), jid),
        )
    check(len(ids) == sum(cart.values()), "Faltan códigos o sobran unidades.")
    for key in ids:
        r = get(c, "units", key)
        members = [
            x[0] for x in c.execute("SELECT who FROM access_list WHERE unit=?", (key,))
        ]
        check(
            not members or uid in members,
            "Esta unidad es exclusiva para otros instructores.",
        )
        check(cart.get(r["type"], 0) > 0, "Revisa las cantidades por tipo.")
        cart[r["type"]] -= 1
        check(
            r["status"] == "Disponible"
            or (s == "Reservada" and r["status"] == "Reservado" and r["job"] == jid),
            f'{r["code"]} ya no está disponible.',
        )
        c.execute(
            "UPDATE units SET status=?,job=? WHERE id=?",
            ("Reservado" if reserved else "En uso", jid, key),
        )
        if not reserved:
            c.execute(
                "INSERT INTO loans(job,unit,started,initial) VALUES(?,?,?,?)",
                (jid, key, stamp(), r["condition"]),
            )
        log(
            c,
            uid,
            (
                "Reserva"
                if reserved
                else ("Retiro adicional" if s == "En curso" else "Retiro")
            ),
            r["code"] + (" · Conforme" if not reserved else ""),
            key,
            jid,
        )
    return f"ACT-{jid:05} · {len(ids)} unidades " + (
        "reservadas hasta " + end[:16].replace("T", " ") if reserved else "en uso"
    )


def execute(c, u, op, d):
    uid = u["id"]
    if op == "password":
        db.verify(u, d["password"])
        check(d["password"] != d["pass"], "Elige una clave distinta.")
        c.execute(
            "UPDATE users SET secret=?,change=0,epoch=epoch+1 WHERE id=?",
            (db.password(d["pass"]), uid),
        )
        log(c, uid, "Cambio de contraseña")
        return "Clave cambiada. Vuelve a identificarte."
    check(not u["change"], "Cambia la clave temporal antes de continuar.")
    if op in ADMIN:
        check(u["role"] == "Admin", "Acción reservada a administración.")
        return admin_command(c, u, op, d)
    check(u["role"] == "Instructor", "Inicia sesión como instructor.")
    j = get(c, "jobs", d["job"]) if d.get("job") else None
    check(not j or j["who"] == uid, "La actividad pertenece a otro instructor.")
    if op in ("take", "reserve", "draft"):
        return request_stock(c, u, op, d, j)
    if op == "report":
        r = get(c, "units", d["unit"])
        check(
            not j or j["status"] in ("Reservada", "Borrador", "En curso"),
            "Actividad ya cerrada.",
        )
        check(
            r["status"] == "Disponible"
            or (j and r["status"] == "Reservado" and r["job"] == j["id"]),
            "Para un préstamo activo utiliza Devolver y reporta su condición. Revisa si ya existe una incidencia.",
        )
        return incident(
            c, uid, r, j and j["id"], "Antes de recibir", clean(d["problem"], 1000)
        )
    if op == "answer":
        t = get(c, "cases", d["ticket"])
        check(
            t["previous"]
            and t["request"]
            and not t["answer"]
            and not t["closed"]
            and get(c, "jobs", get(c, "loans", t["previous"])["job"])["who"] == uid,
            "No hay una consulta pendiente.",
        )
        ans = clean(d["answer"], 1000)
        c.execute("UPDATE cases SET answer=? WHERE id=?", (ans, t["id"]))
        log(c, uid, "Aclaración", ans, t["unit"], ticket=t["id"])
        return "Respuesta registrada"
    check(j, "Selecciona una actividad.")
    s = j["status"]
    if op == "cancel":
        check(s in ("Borrador", "Reservada"), "Solo se cancelan reservas y borradores.")
        release(c, j, uid, "Cancelada", "Por el instructor")
        return "Solicitud cancelada"
    if op == "return":
        return give_back(c, uid, j, d)
    if op == "resume":
        permitted(c, uid, j)
        check(s in OPEN[1:], "No hay continuación pendiente.")
        c.execute("UPDATE jobs SET status='En curso' WHERE id=?", (j["id"],))
        log(c, uid, "Reanudación", job=j["id"])
        return "Actividad reanudada"
    if op == "finish":
        target = d["status"]
        check(
            s in OPEN and target in (*OPEN[1:], "Finalizada"),
            "Estado de cierre inválido.",
        )
        final = target == "Finalizada"
        check(
            not final or not one(c, "SELECT id FROM units WHERE job=?", (j["id"],)),
            "Devuelve las unidades pendientes antes del cierre definitivo.",
        )
        summary = clean(d["summary"], 1500)
        pending = clean(d.get("pending", ""), 1500, not final)
        extra = clean(d["extra"], 1000)
        due = iso(d["due"]) if not final and d.get("due") else ""
        check(not due or due >= today(), "La fecha de continuación ya pasó.")
        check(target != "Continuación" or due, "Indica cuándo continuará la práctica.")
        c.execute(
            "UPDATE jobs SET status=?,summary=?,pending=?,extra=?,due=?,finished=? WHERE id=?",
            (target, summary, pending, extra, due, stamp() if final else None, j["id"]),
        )
        log(
            c,
            uid,
            target,
            f"{summary} · Adicionales: {extra} · {pending} {due}",
            job=j["id"],
        )
        return f'ACT-{j["id"]:05} · {target}'
    raise ValueError("Acción inválida.")


def command(uid, epoch, op, d, token, rev):
    check(
        isinstance(token, str) and re.fullmatch("[a-zA-Z0-9-]{16,80}", token),
        "Falta el identificador de la operación.",
    )
    with db.tx() as c:
        u = get(c, "users", uid)
        check(
            u["active"] and u["epoch"] == epoch, "Cuenta modificada. Vuelve a ingresar."
        )
        old = one(c, "SELECT * FROM receipts WHERE token=?", (token,))
        if old:
            check(old["who"] == uid and old["op"] == op, "Identificador ya utilizado.")
            return old["result"]
        expire(c)
        if db.revision(c) == rev:
            message = execute(c, u, op, d)
            ref = log(c, uid, "Comprobante", message, ref=token)
            result = f"{message} · N.º {ref:05}"
            c.execute("INSERT INTO receipts VALUES(?,?,?,?)", (token, uid, op, result))
            db.tick(c)
            return result
    raise ValueError(
        "Cambió el inventario o la configuración. Actualiza y revisa antes de confirmar."
    )


def snapshot(c, u):
    admin = u["role"] == "Admin"
    uid = u["id"]

    def read(q, where="1", order=""):
        return rows(
            c,
            q + (" " if admin else " WHERE " + where + " ") + order,
            () if admin else (uid,) * where.count("?"),
        )

    a = assigned(c, uid)
    out = dict(
        me={k: u[k] for k in ("id", "name", "staff", "email", "role", "change")},
        brand=db.brand(c),
        rev=db.revision(c),
        today=today(),
        assignment=a,
    )
    if u["change"]:
        return out
    for table in ("types", "sites", "terms"):
        out[table] = rows(c, f"SELECT * FROM {table} ORDER BY id DESC")
    out["tasks"] = read(
        "SELECT * FROM tasks",
        "id IN (SELECT task FROM jobs WHERE who=? UNION SELECT p.task FROM permissions p JOIN assignments a ON p.aid=a.id JOIN terms t ON t.id=a.term WHERE a.who=? AND t.start<='"
        + today()
        + "' AND t.end>='"
        + today()
        + "')",
    )
    out["units"] = rows(
        c,
        (
            "SELECT * FROM units"
            if admin
            else "SELECT id,code,type,status,condition,CASE WHEN job IN (SELECT id FROM jobs WHERE who=?) THEN job END job FROM units"
        ),
        () if admin else (uid,),
    )
    if not admin:
        # El usuario ve las declaraciones de estado, nunca los datos del otro docente.
        last = {
            r["unit"]: r
            for r in rows(
                c,
                "SELECT unit,ended,final FROM loans WHERE id IN (SELECT MAX(id) FROM loans WHERE ended IS NOT NULL GROUP BY unit)",
            )
        }
        for r in out["units"]:
            r["last"] = last.get(r["id"])
    acl = {}
    for key, who in c.execute("SELECT unit,who FROM access_list"):
        acl.setdefault(key, []).append(who)
    for unit in out["units"]:
        people = acl.get(unit["id"], [])
        if admin:
            unit["people"] = people
        else:
            unit["restricted"] = bool(people and uid not in people)
    out["jobs"] = read("SELECT * FROM jobs", "who=?", "ORDER BY id DESC")
    out["loans"] = read(
        "SELECT * FROM loans",
        "job IN (SELECT id FROM jobs WHERE who=?)",
        "ORDER BY id DESC",
    )
    out["events"] = read("SELECT * FROM events", "who=?", "ORDER BY id DESC")
    if admin:
        out["cases"] = rows(c, "SELECT * FROM cases ORDER BY id DESC")
        out["users"] = rows(
            c, "SELECT id,name,staff,email,role,active,change FROM users"
        )
        out["assignments"] = rows(
            c,
            "SELECT a.*,group_concat(p.task) tasks FROM assignments a JOIN permissions p ON p.aid=a.id GROUP BY a.id",
        )
        out["backups"] = [
            p.name
            for p in sorted(
                (db.DB.parent / "copias").glob("*.db"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )[:10]
        ]
    else:
        out["cases"] = rows(
            c,
            "SELECT id,unit,created,request,answer,closed,previous FROM cases WHERE request<>'' AND previous IN (SELECT l.id FROM loans l JOIN jobs j ON j.id=l.job WHERE j.who=?) ORDER BY id DESC",
            (uid,),
        )
    return out
