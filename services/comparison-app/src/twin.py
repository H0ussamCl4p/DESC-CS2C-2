from html import escape
from pathlib import Path

import requests
import streamlit as st

import live
import ui

HERE = Path(__file__).parent
LIVE, REPLAY = "En direct", "Rejouer un essai"

scene = st.components.v2.component(
    "architecture", html='<div class="scene"></div>',
    css=(HERE / "architecture.css").read_text(encoding="utf-8"), js=(HERE / "loader.js").read_text(encoding="utf-8"),
)


@st.cache_data(ttl=3, show_spinner=False)
def read(values):
    return live.read(values)


def journal(events):
    rows = "".join(
        f"<li><time>{event['time'][11:19]}</time><span>{escape(event['text'])}</span>"
        f"<b>{escape(event['rule'] or ('refusé' if event.get('refused') else 'accepté'))}</b></li>"
        for event in reversed(events[-8:])
    )
    return f'<ul class="journal">{rows}</ul>' if rows else '<p class="note">Aucune demande.</p>'


@st.fragment(run_every=4)
def board(values):
    choice = st.session_state.get("source") or (LIVE if values["WAZUH_INDEXER_PASSWORD"] else REPLAY)
    data, problem = None, ""
    if choice == LIVE:
        if not values["WAZUH_INDEXER_PASSWORD"]:
            problem = "Pas de fichier .env : la vue en direct a besoin de l'accès à Wazuh."
        else:
            try:
                data = read(values)
            except (requests.RequestException, KeyError, ValueError):
                problem = "Wazuh ne répond pas. Vérifier que le serveur est allumé et que votre adresse est autorisée."
    if data is None:
        data = live.replay(HERE / "replay.json")

    if problem:
        message = f'<b class="warning">{problem}</b> Voici le rejeu d\'un vrai essai du 28 décembre 2026.'
    elif choice == REPLAY:
        message = "Rejeu d'un vrai essai du 28 décembre 2026 : 31 demandes, 4 alertes."
    elif data["stats"]["recent"]:
        message = f"Connecté à Wazuh. {data['stats']['recent']} événements dans les 5 dernières minutes."
    else:
        message = "Connecté à Wazuh. Aucune demande depuis 5 minutes : c'est calme."
    st.html(f'<p class="note" role="status">{message}</p>')
    scene(data=data, key="architecture")
    st.html(f'<div class="panel"><h2>Dernières demandes</h2><p>Heure UTC. Le trajet est ralenti pour rester visible.</p>{journal(data["events"])}</div>')


def show():
    values = live.settings()
    ui.heading("Le projet en 3D", "Suivez une demande, du cluster Kubernetes jusqu'à l'alerte Wazuh.")
    with st.container(key="source_box"):
        st.segmented_control("Source", [LIVE, REPLAY], default=LIVE if values["WAZUH_INDEXER_PASSWORD"] else REPLAY,
                             key="source", required=True, label_visibility="collapsed")
    board(values)
