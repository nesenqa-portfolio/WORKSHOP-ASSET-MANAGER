"""Libro de seis hojas solo para administración, sin secretos ni fórmulas de usuario."""

from io import BytesIO
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
import db


def workbook(data):
    wb = Workbook()
    wb.remove(wb.active)

    def sheet(name, heads, records):
        ws = wb.create_sheet(name)
        ws.freeze_panes = "B2"
        ws.sheet_view.showGridLines = False
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.sheet_properties.tabColor = "145CC2"
        ws.append(heads)
        for record in records:
            ws.append(
                [
                    ILLEGAL_CHARACTERS_RE.sub("", x) if isinstance(x, str) else x
                    for x in record
                ]
            )
        ws.auto_filter.ref = ws.dimensions
        ws.row_dimensions[1].height = 27
        for i, col in enumerate(ws.columns, 1):
            ws.column_dimensions[get_column_letter(i)].width = min(
                54, max(15, max(len(str(c.value or "")) for c in col) + 4)
            )
            for c in col:
                if isinstance(c.value, str):
                    c.data_type = "s"
                c.alignment = Alignment(vertical="center", wrap_text=True)
                if c.row == 1:
                    c.font = Font(name="Calibri", bold=True, color="FFFFFF")
                    c.fill = PatternFill("solid", fgColor="16385F")
                elif c.row % 2 == 0:
                    c.fill = PatternFill("solid", fgColor="EDF5FE")

    idx = {
        k: {r["id"]: r for r in data[k]}
        for k in ["users", "types", "units", "jobs", "tasks", "sites", "terms", "loans"]
    }

    def val(k, key, field="name"):
        return idx[k].get(key, {}).get(field, "")

    def name(uid):
        return val("users", uid) or "Sistema"

    def code(uid):
        return val("units", uid, "code")

    def site(key):
        return val("sites", key, "area") + " / " + val("sites", key)

    def time(t):
        return datetime.fromisoformat(t).replace(tzinfo=None) if t else None

    jobs = data["jobs"]
    sheet(
        "Resumen",
        ["Workshop Asset Manager", data["brand"]["title"]],
        [
            ("Taller", data["brand"]["subtitle"]),
            (f"Generado · {db.ZONE.key}", time(db.stamp())),
            ("Entorno", "Práctica" if db.DEMO else "Operación"),
            ("Unidades en uso", sum(u["status"] == "En uso" for u in data["units"])),
            ("Reservadas", sum(u["status"] == "Reservado" for u in data["units"])),
            ("Incidencias abiertas", sum(not r["closed"] for r in data["cases"])),
            (
                "Horas",
                "Custodia de unidades. No equivale a asistencia ni a uso efectivo.",
            ),
            (
                "Códigos internos",
                "Código actual de la unidad. Los cambios figuran en Historial.",
            ),
        ],
    )
    sheet(
        "Inventario",
        [
            "ID",
            "Código interno",
            "Recurso",
            "Modelo",
            "Ubicación habitual",
            "Estado",
            "Condición",
            "Actividad",
            "Observación",
        ],
        (
            (
                u["id"],
                u["code"],
                val("types", u["type"]),
                val("types", u["type"], "model"),
                val("types", u["type"], "place"),
                u["status"],
                u["condition"],
                u["job"],
                u["note"],
            )
            for u in data["units"]
        ),
    )
    sheet(
        "Actividades",
        [
            "Actividad",
            "Instructor",
            "Semestre",
            "Ubicación",
            "Módulo",
            "Carrera",
            "Tarea",
            "Grupo",
            "Alumnos",
            "Subgrupos",
            "Creación",
            "Inicio",
            "Fin",
            "Estado",
            "Trabajo declarado",
            "Intervención adicional",
            "Pendientes",
            "Fecha prevista",
        ],
        (
            (
                j["id"],
                name(j["who"]),
                val("terms", j["term"]),
                site(j["site"]),
                val("tasks", j["task"], "module"),
                val("tasks", j["task"], "major"),
                val("tasks", j["task"]),
                j["grp"],
                j["students"],
                j["teams"],
                time(j["created"]),
                time(j["started"]),
                time(j["finished"]),
                j["status"],
                j["summary"],
                j["extra"],
                j["pending"],
                j["due"],
            )
            for j in jobs
        ),
    )

    def loans():
        for l in data["loans"]:
            j = idx["jobs"][l["job"]]
            start, end = time(l["started"]), time(l["ended"])
            yield l["id"], l["job"], code(l["unit"]), val(
                "types", val("units", l["unit"], "type")
            ), name(j["who"]), val("terms", j["term"]), site(j["site"]), val(
                "tasks", j["task"], "major"
            ), val(
                "tasks", j["task"]
            ), start, end, (
                round((end - start).total_seconds() / 3600, 4) if end else None
            ), l[
                "initial"
            ], l[
                "final"
            ], l[
                "note"
            ]

    sheet(
        "Préstamos",
        [
            "Préstamo",
            "Actividad",
            "Código interno",
            "Recurso",
            "Instructor",
            "Semestre",
            "Ubicación",
            "Carrera",
            "Tarea",
            "Retiro",
            "Devolución",
            "Horas cerradas",
            "Recepción",
            "Estado final",
            "Observación",
        ],
        loans(),
    )
    sheet(
        "Incidencias",
        [
            "Incidencia",
            "Código interno",
            "Reporta",
            "Registro",
            "Etapa",
            "Observación",
            "Préstamo anterior",
            "Actividad",
            "Estado",
            "Consulta",
            "Respuesta",
            "Resolución",
            "Cierre",
        ],
        (
            (
                r["id"],
                code(r["unit"]),
                name(r["who"]),
                time(r["created"]),
                r["stage"],
                r["problem"],
                r["previous"],
                r["job"],
                r["status"],
                r["request"],
                r["answer"],
                r["solution"],
                time(r["closed"]),
            )
            for r in data["cases"]
        ),
    )
    sheet(
        "Historial",
        [
            "Registro",
            "Fecha",
            "Usuario",
            "Acción",
            "ID unidad",
            "Código interno",
            "Actividad",
            "Incidencia",
            "Detalle",
        ],
        (
            (
                e["id"],
                time(e["stamp"]),
                name(e["who"]),
                e["action"],
                e["unit"],
                code(e["unit"]),
                e["job"],
                e["ticket"],
                e["details"],
            )
            for e in data["events"]
        ),
    )
    out = BytesIO()
    wb.save(out)
    out.seek(0)
    return out
