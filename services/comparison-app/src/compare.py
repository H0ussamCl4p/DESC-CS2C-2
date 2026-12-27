import streamlit as st

import comparison
from ui import NONE, explained, number, percent, table

VIEWS = {
    "Attaques connues": (
        comparison.known,
        "Trois types d'attaques que le modèle a déjà rencontrés à l'entraînement, mêlés à une activité normale.",
    ),
    "Attaque nouvelle": (
        lambda windows: windows[windows["scenario_id"] == "A4"],
        "Un type d'attaque absent de l'entraînement : un vol lent, un Secret à la fois. Cette vue ne contient aucune activité normale.",
    ),
    "Tout": (
        lambda windows: windows,
        "Les attaques connues, l'attaque nouvelle et l'activité normale réunies.",
    ),
}
KNOWN = "Attaques connues"


def card(title, note, rules, ml):
    size = " none" if rules is None else ""
    return f"""<section class="card"><h2>{title}</h2><p>{note}</p><dl>
<div><dt>Wazuh seul</dt><dd class="rules{size}">{number(rules)}</dd></div>
<div><dt>Wazuh + ML</dt><dd class="{size}">{number(ml)}</dd></div></dl></section>"""


def show(windows):
    heading = st.empty()
    with st.container(gap="small", key="choice"):
        view = st.segmented_control("Attaques comptées", list(VIEWS), default=KNOWN, required=True, key="view", label_visibility="collapsed")
        select, note = VIEWS[view]
        st.html(f'<p class="note">{note}</p>')

    result = comparison.compare(select(windows))
    rules, ml = result["rules"], result["ml"]
    total, attacks = result["windows"], result["attacks"]
    heading.html('<h1 class="title">Le ML aide-t-il à repérer un compte piraté ?</h1>'
                 f'<p class="lead">Un compte volé lit des mots de passe dans Kubernetes. Nous comparons les alertes de Wazuh avec et sans apprentissage automatique (ML). <b>{comparison.summary(result)}</b></p>')
    st.html('<div class="cards">' + card("Attaques détectées", f"sur {attacks} minutes d'attaque", rules["detected"], ml["detected"])
            + card("Attaques manquées", "aucune alerte envoyée", rules["missed"], ml["missed"])
            + card("Fausses alertes", f"sur {total - attacks} minutes normales" if total > attacks else "aucune minute normale ici", rules["false_alerts"], ml["false_alerts"]) + "</div>")
    st.html('<div class="panel">' + table([f"{total} minutes testées", "Wazuh seul", "Wazuh + ML"], [
        (explained("Alertes justifiées", "Part des alertes qui signalent une vraie attaque (précision)"), percent(rules["precision"]), percent(ml["precision"])),
        (explained("Attaques repérées", "Part des minutes d'attaque détectées (rappel)"), percent(rules["recall"]), percent(ml["recall"])),
        (explained("Cas à vérifier", "Le modèle hésite, une personne doit regarder"), NONE, result["review"]),
    ]) + "</div>")
