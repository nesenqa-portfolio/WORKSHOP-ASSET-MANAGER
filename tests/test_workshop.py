"""Pruebas sin acceso a datos del taller. Todas usan carpetas temporales."""

import tempfile, unittest, secrets, sqlite3
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from contextlib import closing
import db, demo, operaciones as op, servidor

PASS = demo.PRACTICE_PASSWORD


class Flow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        changes = patch.multiple(db, DEMO=True, DB=Path(tmp.name) / "test.db")
        changes.start()
        self.addCleanup(changes.stop)
        db.init()
        demo.seed()
        self.auth = dict(password=PASS, reason="Inspección directa")
        self.d = dict(
            term=1,
            site=1,
            task=1,
            major="Mecánica automotriz",
            grp="MA",
            students=20,
            teams=5,
            accept=True,
            cart=[dict(type=1, qty=2)],
            units=[1, 2],
        )

    def do(self, name, d, user=2, token=None, rev=None):
        with db.tx() as c:
            epoch = db.get(c, "users", user)["epoch"]
            if rev is None:
                rev = db.revision(c)
        return op.command(user, epoch, name, d, token or secrets.token_hex(16), rev)

    def data(self, u=1):
        with db.tx() as c:
            return op.snapshot(c, db.get(c, "users", u))

    def state(self, k=1):
        with db.tx() as c:
            return db.get(c, "units", k)["status"]

    def give(self, k=1, j=1, condition="Óptimo"):
        return self.do(
            "return",
            dict(job=j, items=[dict(unit=k, condition=condition, note="Revisado")]),
        )

    def test_jornada_completa(self):
        self.do("draft", self.d)
        self.assertEqual(self.state(), "Disponible")
        self.do("reserve", {**self.d, "job": 1})
        self.assertEqual(self.state(), "Reservado")
        self.do("take", {**self.d, "job": 1})
        self.assertEqual(self.state(), "En uso")
        self.give()
        self.assertEqual(self.state(), "Disponible")
        self.assertEqual(self.state(2), "En uso")
        self.do("report", dict(unit=1, problem="No enciende"), 3)
        self.assertEqual(self.state(), "En revisión")
        self.assertEqual(self.data()["cases"][0]["previous"], 1)
        self.do("ask", dict(**self.auth, ticket=1), 1)
        self.assertFalse(self.data(3)["cases"])
        self.do("answer", dict(answer="Funcionaba al devolverlo", ticket=1))
        self.do("resolve", dict(**self.auth, ticket=1, status="Mantenimiento"), 1)
        self.assertEqual(self.state(), "Mantenimiento")
        self.do("resolve", dict(**self.auth, ticket=1, status="Disponible"), 1)
        self.give(2)
        self.do(
            "finish", dict(job=1, status="Finalizada", summary="Terminada", extra="No")
        )
        self.assertEqual(self.data()["jobs"][0]["status"], "Finalizada")
        self.assertEqual(
            sum(r["status"] == "Disponible" for r in self.data()["units"]), 27
        )

    def test_cancelar_y_vencer(self):
        self.do("draft", self.d)
        self.do("cancel", {"job": 1})
        self.do("reserve", self.d)
        self.do("cancel", {"job": 2})
        self.assertEqual(self.state(), "Disponible")
        self.do("reserve", self.d)
        with db.tx() as c:
            c.execute("update jobs set expires='2000' WHERE id=3")
        with self.assertRaises(ValueError):
            self.do("take", dict(self.d, job=3))
        self.assertEqual(self.state(), "Disponible")
        self.assertEqual(self.data()["jobs"][0]["status"], "Vencida")

    def test_rechazo_reservado(self):
        self.do("reserve", self.d)
        self.do("report", dict(unit=1, problem="Daño", job=1))
        self.assertEqual(self.state(), "En revisión")
        self.assertEqual(self.state(2), "Reservado")
        self.do(
            "take", dict(job=1, cart=[{"type": 1, "qty": 1}], units=[2], accept=True)
        )
        self.assertEqual(len(self.data()["loans"]), 1)

    def test_adicional_pendiente_y_reinicio(self):
        self.do("take", self.d)
        self.do("take", dict(self.d, job=1, units=[3, 4]))
        db.init()
        self.assertEqual(len(self.data()["loans"]), 4)
        self.assertRaises(
            ValueError,
            self.do,
            "finish",
            dict(job=1, status="Finalizada", summary="Fin", extra="No"),
        )
        self.do(
            "finish",
            dict(
                job=1,
                status="Inconclusa",
                pending="Motor desmontado",
                summary="Culata",
                extra="No",
            ),
        )
        self.do("resume", dict(job=1))
        self.give(1, 1, "Averiado")
        self.assertEqual(self.state(), "En revisión")
        self.assertRaises(ValueError, self.give)

    def test_concurrencia(self):
        rev = self.data()["rev"]

        def take(who):
            try:
                self.do("take", dict(self.d, site=who - 1), who, rev=rev)
                return 1
            except ValueError:
                return 0

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(take, [2, 3])), 1)
        self.assertEqual(len(self.data()["loans"]), 2)

    def test_reintento(self):
        token = secrets.token_hex(16)
        rev = self.data()["rev"]
        a = self.do("take", self.d, token=token, rev=rev)
        b = self.do("take", self.d, token=token, rev=rev)
        self.assertEqual(a, b)
        self.assertEqual(len(self.data()["jobs"]), 1)
        self.assertRaises(ValueError, self.do, "take", self.d, 3, token)

    def test_fallo_parcial(self):
        self.do("take", self.d)
        self.assertRaises(ValueError, self.do, "take", dict(self.d, units=[3, 1]))
        self.assertEqual(self.state(3), "Disponible")
        self.assertEqual(len(self.data()["jobs"]), 1)
        self.assertRaises(
            ValueError,
            self.do,
            "return",
            dict(job=1, items=[dict(unit=k, condition="Óptimo") for k in [1, 3]]),
        )
        self.assertEqual(self.state(), "En uso")

    def test_rol_y_asignacion(self):
        for d in [
            dict(task=3),
            dict(site=2),
            dict(accept=False),
            dict(units=[1, 1]),
            dict(students=1),
        ]:
            self.assertRaises(ValueError, self.do, "take", {**self.d, **d})
        self.assertRaises(ValueError, self.do, "term", {})
        self.assertRaises(
            ValueError, self.do, "assign", dict(who=2, site=2, term=1, tasks=[1]), 1
        )
        self.do("take", self.d)
        self.assertRaises(
            ValueError,
            self.do,
            "return",
            dict(job=1, items=[dict(unit=1, condition="Óptimo")]),
            3,
        )
        other = self.data(3)
        self.assertFalse(other["loans"] or other["jobs"] or other["events"])
        self.assertNotIn("users", other)
        self.assertTrue(all(not r["job"] for r in other["units"]))

    def test_terminar_semestre(self):
        self.do("take", self.d)
        with db.tx() as c:
            c.execute(
                "update terms set end=?",
                ((db.now().date() - timedelta(days=1)).isoformat(),),
            )
        self.assertRaises(
            ValueError, self.do, "take", dict(self.d, job=1, units=[3, 4])
        )
        self.give()
        self.do(
            "term", dict(name="Nuevo", start=db.today(), end="2099-01-01", copy=1), 1
        )
        self.assertEqual(self.data(2)["assignment"]["term"], 2)
        self.assertEqual(self.state(2), "En uso")

    def test_marca_manual(self):
        self.assertRaises(ValueError, self.do, "reserve", dict(self.d, units=[]))
        self.assertRaises(
            ValueError, self.do, "stock", dict(type=1, codes=["demo-a001"]), 1
        )
        self.assertRaises(
            ValueError, self.do, "stock", dict(type=1, codes=["b-23", " B-23 "]), 1
        )
        self.do("stock", dict(type=1, codes=[" b-23 ", "0098"]), 1)
        self.assertEqual(
            [u["code"] for u in self.data()["units"][-2:]], ["B-23", "0098"]
        )
        self.do("reserve", dict(self.d, units=[2, 4]))
        self.assertEqual(
            [u["id"] for u in self.data()["units"] if u["status"] == "Reservado"],
            [2, 4],
        )

    def test_codigos_internos(self):
        self.assertRaises(
            ValueError, self.do, "stock", dict(type=1, codes=["0100", "DEMO-A001"]), 1
        )
        self.assertEqual(len(self.data()["units"]), 27)
        self.do("label", dict(**self.auth, unit=1, code="0NUEVO"), 1)
        self.assertRaises(
            ValueError, self.do, "stock", dict(type=1, codes=["DEMO-A001"]), 1
        )
        self.assertEqual(self.data()["units"][0]["code"], "0NUEVO")

    def test_backup(self):
        self.do("take", self.d)
        path = db.backup()
        folder = path.parent / "recovered"
        db.recover(path, folder)
        with closing(sqlite3.connect(folder / "workshop.db")) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM loans").fetchone()[0], 2)
        self.assertRaises(ValueError, db.recover, path, folder)

    def test_sesion(self):
        client = servidor.app.test_client()
        headers = {"X-Workshop": "local"}

        def login(name):
            return client.post(
                "/api/login",
                headers=headers,
                json={"email": name + "@example.invalid", "pass": PASS},
            ).json["token"]

        self.assertEqual(client.post("/api/state", json={}).status_code, 403)
        headers["Authorization"] = login("instructora")
        self.assertEqual(
            client.post("/api/state", json={}, headers=headers).status_code, 200
        )
        login("instructorb")
        self.assertEqual(
            client.post("/api/state", json={}, headers=headers).status_code, 401
        )
        self.assertEqual(
            client.post("/api/setup", json={}, headers=headers).status_code, 400
        )

    def test_demo_credentials_are_not_exposed_in_operation(self):
        client = servidor.app.test_client()
        self.assertEqual(client.get("/api/info").json["demo_password"], PASS)
        with patch.object(db, "DEMO", False):
            self.assertNotIn("demo_password", client.get("/api/info").json)

    def test_ubicacion_fija(self):
        uid = next(u["id"] for u in self.data()["units"] if u["type"] == 6)
        d = dict(self.d, cart=[{"type": 6, "qty": 1}], units=[uid])
        self.assertRaises(ValueError, self.do, "take", dict(d, site=2), 3)
        self.do("take", d)
        self.assertEqual(self.state(uid), "En uso")

    def test_correccion(self):
        self.assertRaises(
            ValueError,
            self.do,
            "correct",
            dict(event=1, password="incorrecta", reason="Error", new="Cambio"),
            1,
        )
        self.do("correct", dict(**self.auth, event=1, new="Cambio"), 1)
        e = self.data()["events"]
        self.assertEqual(e[-1]["action"], "Alta de unidad")
        self.assertEqual(e[1]["action"], "Rectificación anexa")

    def test_libro(self):
        from reportes import workbook
        from openpyxl import load_workbook

        self.do("take", self.d)
        self.give()
        data = self.data()
        data["events"][0]["details"] = "=1+2"
        book = load_workbook(workbook(data))
        self.assertEqual(len(book.sheetnames), 6)
        self.assertEqual(book["Inventario"]["B2"].value, "DEMO-A001")
        self.assertEqual(book["Historial"]["I2"].data_type, "s")
        self.assertEqual(book["Préstamos"].max_row, 3)

    def test_password(self):
        self.do(
            "user",
            dict(name="Prof", staff="i", email="usuario@example.invalid", **{"pass": PASS}),
            1,
        )
        self.assertRaises(
            ValueError, self.do, "report", dict(unit=1, problem="Falla"), 5
        )
        self.do("password", dict(password=PASS, **{"pass": secrets.token_urlsafe(24)}), 5)
        self.assertFalse(self.data(5)["me"]["change"])

    def test_baja_cuenta(self):
        self.do("take", self.d)
        self.do("access", dict(**self.auth, who=2), 1)
        self.assertRaises(ValueError, self.give)
        self.do(
            "receive",
            dict(**self.auth, job=1, items=[dict(unit=1, condition="Óptimo")]),
            1,
        )
        self.assertEqual(self.state(1), "Disponible")
        self.assertEqual(self.state(2), "En uso")

    def test_exclusivo(self):
        payload = dict(self.d, site=2, cart=[dict(type=8, qty=1)], units=[26])
        for name in ["take", "reserve"]:
            self.assertRaisesRegex(ValueError, "exclusiva", self.do, name, payload, 3)
        self.assertEqual(self.data()["jobs"], [])
        self.do("take", dict(payload, units=[27]), 3)
        self.assertRaisesRegex(
            ValueError, "exclusiva", self.do, "take", dict(payload, job=1), 3
        )
        self.do("reserve", dict(payload, site=1))
        self.assertEqual(self.state(26), "Reservado")

    def test_carreras(self):
        self.assertRaises(
            ValueError, self.do, "take", dict(self.d, major="Mecatrónica")
        )
        self.do("take", dict(self.d, task=2, major="Mecatrónica"))
        self.do(
            "task",
            dict(
                major="Otra",
                module="Motores",
                name="Medición de componentes",
                expected="",
            ),
            1,
        )
        self.assertEqual(len(self.data()["tasks"]), 5)

    def test_acceso_editable(self):
        self.assertRaises(
            ValueError,
            self.do,
            "limit",
            dict(self.auth, unit=26, exclusive=True, people=[]),
            1,
        )
        self.do("limit", dict(self.auth, unit=26, exclusive=False, people=[]), 1)
        self.assertFalse(self.data(3)["units"][25]["restricted"])
        self.do(
            "stock", dict(type=8, codes=["V1", "V2"], exclusive=True, people=[3]), 1
        )
        self.assertTrue(self.data(2)["units"][-1]["restricted"])
        self.assertFalse(self.data(3)["units"][-1]["restricted"])


if __name__ == "__main__":
    unittest.main()
