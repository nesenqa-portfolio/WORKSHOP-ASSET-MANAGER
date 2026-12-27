"""Datos ficticios. Nunca cargar sobre la operación real."""

import db
import secrets
from datetime import timedelta


PRACTICE_PASSWORD = secrets.token_urlsafe(24)
ACCOUNTS = ("admin", "instructora", "instructorb", "instructorc")


def seed():
    assert db.DEMO
    with db.tx() as c:
        if db.one(c, "SELECT id FROM users"):
            # Regenerate only the synthetic demo accounts on each restart.
            for i, user in enumerate(ACCOUNTS):
                c.execute(
                    "UPDATE users SET secret=?,epoch=epoch+1,change=0 WHERE email=? AND staff=?",
                    (db.password(PRACTICE_PASSWORD), user + "@example.invalid", f"DEMO-0{i}"),
                )
            return
        for i, name in enumerate(
            ["Administración demo", "Instructor A", "Instructor B", "Instructor C"]
        ):
            db.add_user(
                c,
                dict(
                    name=name,
                    email=ACCOUNTS[i] + "@example.invalid",
                    staff=f"DEMO-0{i}",
                    **{"pass": PRACTICE_PASSWORD},
                ),
                i == 0,
                False,
            )
        day = db.now().date()
        c.execute(
            "INSERT INTO terms(name,start,end) VALUES('Semestre de práctica',?,?)",
            (
                (day - timedelta(days=15)).isoformat(),
                (day + timedelta(days=165)).isoformat(),
            ),
        )
        for i, area in enumerate(("Motores", "Motores", "Diagnóstico"), 1):
            c.execute(
                "INSERT INTO sites(area,name) VALUES(?,?)", (area, f"Puesto DEMO-{i:02d}")
            )
            c.execute(
                "INSERT INTO assignments(term,who,site) VALUES(1,?,?)", (i + 1, i)
            )
        for mod, task, cond in [
            (
                "Motores",
                "Inspección básica",
                "Registrar componentes y dejar el puesto ordenado.",
            ),
            (
                "Motores",
                "Medición de componentes",
                "Registrar mediciones y dejar el equipo en condiciones de uso.",
            ),
            (
                "Electricidad",
                "Diagnóstico eléctrico",
                "Revisar conectores y dejar el puesto limpio.",
            ),
            ("Motores", "Revisión de componentes", "Ordenar e identificar componentes."),
        ]:
            c.execute(
                "INSERT INTO tasks(module,name,expected) VALUES(?,?,?)",
                (mod, task, cond),
            )
        c.execute(
            "UPDATE tasks SET major=CASE WHEN id=2 OR id=3 THEN 'Mecatrónica' ELSE 'Mecánica automotriz' END"
        )
        c.executemany(
            "INSERT INTO permissions VALUES(?,?)",
            [(1, 1), (1, 2), (1, 4), (2, 1), (2, 3), (3, 3)],
        )
        for i, (name, model, n, kind) in enumerate(
            [
                ("Multímetro digital", "Serie M", 4, "Equipo"),
                ("Llave dinamométrica", "1/2 pulg", 5, "Herramienta"),
                ("Taladro eléctrico", "18 V", 3, "Herramienta"),
                ("Juego de dados", "24 piezas", 6, "Herramienta"),
                ("Motor didáctico", "4 cilindros", 2, "Equipo"),
                ("Elevador hidráulico", "Puesto DEMO-01", 1, "Máquina fija"),
                ("Calibrador Vernier", "150 mm", 4, "Herramienta"),
                ("Vehículo didáctico", "Sedán", 2, "Vehículo"),
            ],
            1,
        ):
            c.execute(
                "INSERT INTO types(name,kind,model,place,site,notes) VALUES(?,?,?,?,?,'')",
                (
                    name,
                    kind,
                    model,
                    f"Estante A{i}" if i != 6 else "Puesto DEMO-01",
                    1 if i == 6 else None,
                ),
            )
            for k in range(1, n + 1):
                label = f"DEMO-{chr(64+i)}{k:03d}"
                key = c.execute(
                    "INSERT INTO units(type,code) VALUES(?,?)", (i, label)
                ).lastrowid
                c.execute("INSERT INTO labels VALUES(?,?)", (label, key))
                db.log(c, 1, "Alta de unidad", label, key)
                if label == "DEMO-H001":
                    c.execute("INSERT INTO access_list VALUES(?,2)", (key,))
                    db.log(c, 1, "Permisos de unidad", "Solo Instructor A", key)
        db.log(c, 1, "Configuración inicial", "Práctica local")
        db.tick(c)
