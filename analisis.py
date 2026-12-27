"""Visor opcional de reportes ya exportados. No abre la base ni solicita credenciales."""

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Workshop Asset Manager · Análisis", layout="wide")
st.title("Uso del taller")
st.caption(
    "Visor local de un informe exportado por administración. Las horas miden custodia por unidad."
)
source = st.file_uploader("Abre el libro de Workshop Asset Manager generado en Reportes", type=["xlsx"])
if not source:
    st.stop()
try:
    data = pd.read_excel(source, sheet_name="Préstamos", dtype={"Código interno": str})
    if not {
        "Recurso",
        "Instructor",
        "Semestre",
        "Ubicación",
        "Tarea",
        "Retiro",
        "Devolución",
        "Horas cerradas",
    } <= set(data):
        raise ValueError()
except Exception:
    st.error("Usa un libro exportado desde Workshop Asset Manager.")
    st.stop()
if data.empty:
    st.info("El libro aún no tiene retiros.")
    st.stop()
for key in ("Semestre", "Carrera", "Instructor", "Ubicación", "Tarea", "Recurso"):
    if key not in data:
        continue
    chosen = st.sidebar.multiselect(key, sorted(data[key].dropna().unique()))
    if chosen:
        data = data[data[key].isin(chosen)]
a, b, c = st.columns(3)
a.metric("Retiros", len(data))
b.metric("Sin devolución al exportar", int(data["Devolución"].isna().sum()))
c.metric(
    "Horas de préstamos cerrados",
    round(pd.to_numeric(data["Horas cerradas"], errors="coerce").sum(), 2),
)
if not data.empty:
    st.subheader("Retiros por recurso")
    st.bar_chart(
        data["Recurso"].value_counts().rename("Retiros"),
        color="#095ACC",
        horizontal=True,
    )
    st.dataframe(data, hide_index=True)
st.caption("Cierra la pestaña y detén el proceso al terminar en una PC compartida.")
