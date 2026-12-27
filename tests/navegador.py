"""Ensayo opcional de navegador. Solo escribe sobre una copia temporal."""

import os, sys, shutil, tempfile, socket, time, urllib.request, secrets
from pathlib import Path
from subprocess import Popen
from contextlib import contextmanager
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def session(demo=True):
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        dst = Path(tmp) / "workshop"
        shutil.copytree(
            ROOT,
            dst,
            ignore=shutil.ignore_patterns(
                "data", "practica", "__pycache__", ".venv", ".git"
            ),
        )
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}/"
        server = Popen(
            [sys.executable, "iniciar.py", "--sin-navegador", "--puerto", str(port)]
            + (["--demo"] if demo else []),
            cwd=dst,
        )
        browser = None
        try:
            for attempt in range(60):
                try:
                    with urllib.request.urlopen(url + "api/info", timeout=2) as info:
                        if info.status == 200:
                            break
                except OSError:
                    time.sleep(0.2)
            browser = pw.chromium.launch(
                executable_path=os.getenv("WORKSHOP_TEST_CHROME") or None
            )
            p = browser.new_page(viewport={"width": 1366, "height": 810})
            errors = []
            p.on("pageerror", lambda error: errors.append(str(error)))
            p.set_default_timeout(8000)
            p.goto(url)
            p.wait_for_selector("form")
            yield p
            assert not errors, errors
        finally:
            if browser:
                browser.close()
            server.terminate()
            server.wait(timeout=10)


with session() as p:

    def click(s):
        p.get_by_role("button", name=s, exact=True).first.click()

    def snap(s):
        p.wait_for_timeout(160)
        p.wait_for_selector("body")

    snap("login")
    click("Admin")
    click("Ingresar")
    p.wait_for_selector("aside")
    snap("admin")
    for x in [
        "Instructores",
        "Semestres y tareas",
        "Ubicaciones",
        "Inventario",
        "Actividades",
        "Reservas",
        "Préstamos",
        "Incidencias",
        "Historial",
        "Reportes",
        "Configuración",
    ]:
        click(x)
    click("Salir")
    click("Instructor A")
    click("Ingresar")
    p.wait_for_selector("aside")
    snap("instructora")
    click("Nueva actividad")
    p.select_option("dialog [name=major]", "Mecánica automotriz")
    p.select_option("dialog [name=task]", "1")
    p.fill("dialog [name=grp]", "S-1")
    click("Elegir recursos")
    snap("cart")
    assert p.get_by_role("button", name="DEMO-H001").is_enabled()
    p.fill("#q", "demo-a00")
    for code in ["DEMO-A001", "DEMO-A002"]:
        click(code)
    click("Revisar retiro")
    p.check("dialog input[type=checkbox]")
    click("Confirmar retiro")
    click("Instructor A")
    click("Ingresar")
    click("Devolver equipos")
    p.locator("td button").first.click()
    click("Marcar todas las visibles")
    click("Confirmar devolución")
    click("Instructor B")
    click("Ingresar")
    click("Nueva actividad")
    p.select_option("dialog [name=major]", "Mecatrónica")
    assert "Diagnóstico eléctrico" in p.inner_text("[name=task]")
    assert "Inspección básica" not in p.inner_text("[name=task]")
    p.select_option("[name=task]", "3")
    p.fill("[name=grp]", "XX")
    click("Elegir recursos")
    assert p.get_by_role("button", name="DEMO-H001").is_disabled()
    assert p.get_by_role("button", name="DEMO-H002").is_enabled()
    click("Reportar problema")
    p.fill("[data-find]", "DEMO-A001")
    click("Reportar")
    p.fill("dialog textarea", "Pantalla sin señal")
    click("Bloquear y reportar")
    click("Admin")
    click("Ingresar")
    click("Revisar")
    snap("inc")
    assert "Pantalla sin señal" in p.inner_text("dialog")

with session(False) as p:

    def click(s):
        p.get_by_role("button", name=s, exact=True).first.click()

    def fill(**kw):
        for k, v in kw.items():
            p.locator(f"[name={k}]").last.fill(v)

    def pick(k, v):
        p.locator(f"dialog [name={k}]").select_option(v)

    def submit():
        p.locator("dialog footer button[type=submit]").click()
        p.wait_for_selector("dialog[open]", state="detached")

    def login(email, pwd):
        fill(email=email, **{"pass": pwd})
        click("Ingresar")

    pwd = secrets.token_urlsafe(24)
    temporary = secrets.token_urlsafe(24)
    replacement = secrets.token_urlsafe(24)
    email = "admin@example.invalid"
    fill(
        name="A User",
        staff="AD1",
        email=email,
        **{"pass": pwd},
        again=pwd,
        title="Taller Prueba",
        color="#205742",
    )
    click("Crear taller")
    p.wait_for_selector("#login")
    login(email, pwd)
    click("Registrar semestre")
    fill(name="Semestre 1", end="2032-12-31")
    submit()
    click("Crear ubicación")
    fill(area="Motores", name="Banco 01")
    submit()
    click("Crear tarea")
    fill(
        major="Mecatrónica",
        module="Frenos",
        name="Diagnóstico",
        expected="Frenos listos",
    )
    submit()
    click("Asignar instructor")
    click("Crear instructor")
    fill(name="Test", email="test@example.invalid", staff="ID001", **{"pass": temporary})
    pick("site", "1")
    p.locator("[name=degree]").check()
    p.locator("[name=allowed]").check()
    submit()
    click("Inventario")
    click("Ingresar recursos")
    pick("kind", "Vehículo")
    p.check("#exclusive")
    p.check("[name=person]")
    fill(name="Vehículo", codes="001\n002\n003")
    submit()
    click("Salir")
    login("test@example.invalid", temporary)
    fill(password=temporary, again=replacement, **{"pass": replacement})
    submit()
    login("test@example.invalid", replacement)
    click("Nueva actividad")
    pick("major", "Mecatrónica")
    pick("task", "1")
    fill(grp="301", students="15", teams="3")
    submit()
    p.fill(".qty", "2")
    click("Fijar cantidad")
    click("001")
    click("002")
    click("Reservar")
    submit()
    login("test@example.invalid", replacement)
    click("Reservas")
    click("Ver detalle")
    click("Retirar reserva")
    for n in ("001", "002"):
        click(n)
    click("Revisar retiro")
    p.check("dialog [type=checkbox]")
    submit()
    login("test@example.invalid", replacement)
    click("Devolver equipos")
    p.locator("td button").first.click()
    p.check("#c1")
    submit()
    login("test@example.invalid", replacement)
    click("Devolver equipos")
    p.locator("td button").first.click()
    p.select_option("#s2", "Averiado")
    fill(note2="Roto")
    submit()
    login("test@example.invalid", replacement)
    click("Ver detalle")
    click("Registrar cierre o pendiente")
    fill(summary="Se terminó")
    pick("choice", "No")
    submit()
    login(email, pwd)
    click("Revisar")
    click("Registrar resolución")
    pick("status", "Disponible")
    fill(reason="Verificado", password=pwd)
    submit()
    click("Configuración")
    click("Crear copia")
    fill(password=pwd)
    submit()
    print("REAL OK")

with session() as p:

    def click(s):
        p.get_by_role("button", name=s, exact=True).first.click()

    click("Instructor A")
    click("Ingresar")
    click("Nueva actividad")
    p.select_option("dialog [name=major]", "Mecánica automotriz")
    p.select_option("dialog [name=task]", "1")
    p.fill("dialog [name=grp]", "S-1")
    click("Elegir recursos")
    click("DEMO-A001")
    click("DEMO-A002")
    click("DEMO-A002")
    assert "1 de 1" in p.inner_text("#basket")
    click("DEMO-A002")
    click("Reportar")
    p.fill("dialog textarea", "LCD roto")
    click("Bloquear y reportar")
    p.wait_for_selector("dialog[open]", state="detached")
    p.wait_for_timeout(300)
    assert "1 de 2" in p.inner_text("#basket"), p.inner_text("#basket")
    click("DEMO-A003")
    click("Revisar retiro")
    p.check("dialog [type=checkbox]")
    click("Confirmar retiro")
    click("Admin")
    click("Ingresar")
    click("Reportes")
    with p.expect_download() as d:
        click("Descargar Excel")
    assert d.value.path().stat().st_size > 2000
    print("extra OK")
