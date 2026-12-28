import streamlit as st

import comparison
from ui import NONE, decimal, explained, heading, number, percent, period, table

KNOWN = "Attaques connues"
VIEWS = {
    KNOWN: (comparison.known, "Trois types d'attaques vus à l'entraînement, et l'activité normale."),
    "Attaque nouvelle": (lambda windows: windows[windows["scenario_id"] == "A4"], "Vol lent, absent de l'entraînement. Aucune activité normale."),
    "Tout": (lambda windows: windows, "Toutes les fenêtres du test."),
}


def card(title, note, rules, ml):
    size = " none" if rules is None else ""
    return f"""<section class="card"><h2>{title}</h2><p>{note}</p><dl>
<div><dt>Wazuh seul</dt><dd class="rules{size}">{number(rules)}</dd></div>
<div><dt>Wazuh + ML</dt><dd class="{size}">{number(ml)}</dd></div></dl></section>"""


def score(measure):
    precision, recall = measure["precision"], measure["recall"]
    return NONE if not precision or not recall else decimal(2 * precision * recall / (precision + recall))


def show(windows):
    heading("Comparaison", f"Test du {period(windows)}")
    with st.container(gap="small", key="choice"):
        view = st.segmented_control("Fenêtres comptées", list(VIEWS), default=KNOWN, required=True, key="view", label_visibility="collapsed")
        select, note = VIEWS[view]
        st.html(f'<p class="note">{note}</p>')

    result = comparison.compare(select(windows))
    rules, ml = result["rules"], result["ml"]
    total, attacks = result["windows"], result["attacks"]
    st.html('<div class="cards">' + card("Attaques détectées", f"sur {attacks}", rules["detected"], ml["detected"])
            + card("Attaques manquées", f"sur {attacks}", rules["missed"], ml["missed"])
            + card("Fausses alertes", f"sur {total - attacks} fenêtres normales", rules["false_alerts"], ml["false_alerts"]) + "</div>")
    st.html('<section class="panel"><h2>Mesures</h2>' + table([f"{total} fenêtres", "Wazuh seul", "Wazuh + ML"], [
        (explained("Précision", "Alertes justes / alertes"), percent(rules["precision"]), percent(ml["precision"])),
        (explained("Rappel", "Attaques détectées / attaques"), percent(rules["recall"]), percent(ml["recall"])),
        (explained("Score F1", "Précision et rappel réunis"), score(rules), score(ml)),
        (explained("Cas à vérifier", "Score entre les deux seuils"), NONE, result["review"]),
    ]) + "</section>")
