import os
from pathlib import Path

import streamlit as st

import alerts
import chat
import compare
import comparison
import home
import model
import thresholds
import twin
import ui

DATA = Path(os.environ.get("COMPARISON_DATA", Path(__file__).parents[1] / "demo"))

st.set_page_config(page_title="DESC", page_icon=str(ui.HERE / "pandoc-face.svg"), layout="wide")
ui.style()

compare_page = st.Page(lambda: compare.show(windows), title="Comparaison", url_path="comparaison")
pages = [
    (st.Page(lambda: home.show(compare_page), title="Accueil", url_path="accueil", default=True), "home"),
    (st.Page(twin.show, title="Vue 3D", url_path="vue-3d"), "twin"),
    (compare_page, "compare"),
    (st.Page(lambda: alerts.show(windows, evidence), title="Alertes", url_path="alertes"), "alerts"),
    (st.Page(lambda: thresholds.show(windows, limits), title="Seuils", url_path="seuils"), "thresholds"),
    (st.Page(lambda: model.show(windows, limits, model_facts), title="Modèle", url_path="modele"), "model"),
]
current = st.navigation([page for page, icon in pages], position="hidden")
ui.navigation(pages, current)

try:
    windows, limits = comparison.load(DATA)
    evidence = comparison.load_evidence(DATA)
    model_facts = comparison.load_model(DATA)
except (OSError, ValueError, KeyError) as error:
    st.error(f"Données illisibles dans {DATA} : {error}")
    st.stop()

fictional = limits.get("fictional", True) or (model_facts or {}).get("fictional", False)
ui.topbar(fictional and current.title != "Vue 3D")
current.run()
chat.show(windows, limits, next(icon for page, icon in pages if page == current))
