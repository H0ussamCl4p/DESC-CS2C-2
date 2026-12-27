from html import escape

import streamlit as st

import comparison
from ui import decimal, facts, heading

PAGE_SIZE = 8
OUTCOMES = {
    "gain": ("Attaque repérée grâce au ML", "Attaques gagnées", "Mieux"),
    "avoided": ("Fausse alerte évitée par le ML", "Fausses alertes évitées", "Mieux"),
    "loss": ("Attaque perdue avec le ML", "Attaques perdues", "Moins bien"),
    "added": ("Fausse alerte ajoutée par le ML", "Fausses alertes ajoutées", "Moins bien"),
}
SAME = {
    (True, True): "Attaque repérée dans les deux cas",
    (True, False): "Attaque manquée dans les deux cas",
    (False, True): "Fausse alerte dans les deux cas",
    (False, False): "Activité normale, sans alerte",
}
RULES = {"R1": "liste de Secrets", "R2": "lecture hors de son espace", "R3": "trop de refus", "R4": "trop de lectures"}
ZONES = {"suspicious": "Suspect", "uncertain": "Hésite", "benign": "Normal"}
VERBS = {"get": "Lit", "list": "Liste", "update": "Modifie", "create": "Crée", "delete": "Supprime", "watch": "Surveille"}
DIFFERENT = "Toutes les différences"
ALL = "Toutes les minutes"


def describe(event):
    if event["resource"].startswith("selfsubject"):
        text = "Vérifie ses droits"
    elif event["name"]:
        text = f"{VERBS.get(event['verb'], event['verb'])} {event['namespace']}/{event['name']}"
    else:
        place = f"de l'espace {event['namespace']}" if event["namespace"] else "de tout le cluster"
        text = f"{VERBS.get(event['verb'], event['verb'])} les Secrets {place}"
    return f"<li><time>{escape(event['time'][11:19])}</time><span>{escape(text)}</span><b>{'refusé' if event['code'] == 403 else 'accepté'}</b></li>"


def row(window, evidence, opened):
    effect = comparison.outcome(window.attack, window.rules, window.ml)
    title = OUTCOMES[effect][0] if effect in OUTCOMES else SAME[(window.attack, window.ml)]
    badge = f'<i class="badge {effect}">{OUTCOMES[effect][2]}</i>' if effect in OUTCOMES else ""
    namespace, account, start = window.window_id.split(":", 2)
    proof = evidence.get(window.window_id)
    names = ", ".join(RULES.get(rule, rule) for rule in proof["rules"]) if proof else ""
    rules = f"Alerte{' : ' + names if names else ''}" if window.rules else "Aucune alerte"
    decision = ("Alerte" if window.ml else "Aucune alerte") + (", à vérifier" if window.zone == "uncertain" else "")
    detail = facts([
        ("Ce qui s'est passé", ("Attaque : " if window.attack else "Normal : ") + comparison.ACTIVITIES.get(window.scenario_id, window.scenario_id)),
        ("Wazuh seul", rules),
        ("Avis du modèle", f"{ZONES[window.zone]}, note {decimal(window.score)}"),
        ("Wazuh + ML", decision),
    ])
    if proof:
        detail += f'<h3>Journal du compte</h3><ul class="journal">{"".join(describe(event) for event in proof["events"])}</ul>'
    detail += f'<h3>Retrouver dans Wazuh</h3><code>data.window_id:"{escape(window.window_id)}"</code>'
    return f"""<details{' open' if opened else ''}><summary><span class="what"><b>{title}</b><small>{escape(namespace)}/{escape(account)}, {escape(start[11:16])} UTC</small></span>{badge}</summary>
<div class="detail">{detail}</div></details>"""


def show(windows, evidence):
    effects = [comparison.outcome(*values) for values in zip(windows["attack"], windows["rules"], windows["ml"])]
    windows = windows.assign(effect=effects)
    heading("Où le ML <span class='keep'>change-t-il</span> la décision ?", "Chaque ligne est une minute d'activité d'un compte. Touchez une ligne pour voir la preuve.")
    st.html('<dl class="tiles">' + "".join(
        f'<div class="{effect}"><dt>{name}</dt><dd>{effects.count(effect)}</dd></div>' for effect, (title, name, badge) in OUTCOMES.items()
    ) + "</dl>")

    choices = {DIFFERENT: None, **{name: effect for effect, (title, name, badge) in OUTCOMES.items()}, ALL: None}
    with st.container(key="filters", horizontal=True, gap="small"):
        choice = st.selectbox("Afficher", list(choices), key="show_outcome")
        activity = st.selectbox("Type d'activité", ["Tous", *comparison.ACTIVITIES.values()], key="show_activity")
        zone = st.selectbox("Avis du modèle", ["Tous", *ZONES.values()], key="show_zone")
    if choice == DIFFERENT:
        windows = windows[windows["effect"] != "same"]
    elif choice != ALL:
        windows = windows[windows["effect"] == choices[choice]]
    if activity != "Tous":
        windows = windows[windows["scenario_id"].map(comparison.ACTIVITIES) == activity]
    if zone != "Tous":
        windows = windows[windows["zone"].map(ZONES) == zone]

    filters = (choice, activity, zone)
    if st.session_state.get("alert_filters") != filters:
        st.session_state.alert_filters = filters
        st.session_state.alert_limit = PAGE_SIZE
    limit = st.session_state.alert_limit
    if windows.empty:
        st.html('<p class="note">Aucune minute ne correspond à ces choix.</p>')
        return
    shown = list(windows.head(limit).itertuples())
    st.html(f'<p class="note">{len(shown)} sur {len(windows)}</p><div class="fold">{"".join(row(window, evidence, i == 0) for i, window in enumerate(shown))}</div>')
    if limit < len(windows):
        with st.container(key="more"):
            st.button("Afficher plus", key="show_more", on_click=lambda: st.session_state.update(alert_limit=limit + PAGE_SIZE))
