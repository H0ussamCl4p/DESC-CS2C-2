from html import escape

import streamlit as st

import comparison
from ui import decimal, explained, heading, percent, table

PARTS = [
    ("train", "Apprendre", "Le modèle étudie des exemples."),
    ("validation_a", "Choisir", "Nous gardons le meilleur modèle."),
    ("validation_b", "Régler", "Nous fixons les deux limites d'alerte."),
    ("test", "Tester", "Une seule fois, sur les données les plus récentes."),
]


def section(title, note, content):
    st.html(f'<section class="panel"><h2>{title}</h2><p>{note}</p>{content}</section>')


def show(windows, thresholds, model):
    heading("Peut-on faire confiance au modèle ?", "Ses résultats par type d'attaque, ses erreurs, et la façon dont il a été choisi.")
    rows = [(explained(name, note), f"{rules} / {total}", f"{ml} / {total}") for name, note, total, rules, ml in comparison.by_scenario(windows)]
    section("Quelles attaques repère-t-il ?", "Minutes d'attaque repérées. Le modèle n'a jamais vu la dernière attaque pendant son entraînement.", table(["Type d'attaque", "Wazuh seul", "Wazuh + ML"], rows))

    errors = comparison.model_errors(comparison.known(windows))
    target = f"{percent(thresholds['target_error'], 0)} au plus"
    section("Se trompe-t-il plus que prévu ?", "Objectif fixé avant le test, comparé au résultat sur les attaques connues.", table(["Erreur", "Objectif", "Mesuré"], [
        ("Activité normale jugée suspecte", target, percent(errors["benign_as_suspicious"])),
        ("Attaque jugée normale", target, percent(errors["attack_as_benign"])),
    ], emphasis=False))

    if model is None:
        st.html('<p class="note">Le fichier model.json est absent : le choix du modèle ne peut pas être affiché.</p>')
        return
    parts = "".join(f"<li><b>{percent(model['split'][key], 0)}</b><h3>{name}</h3><p>{note}</p></li>" for key, name, note in PARTS)
    st.html(f'<h2 class="section">Quatre étapes, dans l\'ordre du temps</h2><ol class="steps parts">{parts}</ol>')

    names = [item["name"] for item in model["models"]]
    lines = "".join(
        f'<tr><th scope="row">{label}</th>' + "".join(f'<td{" class=ml" if item["name"] == model["chosen"] else ""}>{escape(str(value(item)))}</td>' for item in model["models"]) + "</tr>"
        for label, value in (
            (explained("Qualité du tri", "De 0 à 1, plus haut est mieux (PR-AUC)"), lambda item: decimal(item["pr_auc"])),
            (explained("Essais", "Réglages tirés au hasard"), lambda item: item["trials"]),
            (explained("Réglage gardé", "Le meilleur des essais"), lambda item: item["settings"]),
        )
    )
    head = "".join(f'<th scope="col">{escape(name)}</th>' for name in ["Étape Choisir", *names])
    section("Quel modèle a été gardé ?", f"{escape(model['chosen'])}, choisi sur la qualité du tri entre attaques et activité normale.", f"<table><thead><tr>{head}</tr></thead><tbody>{lines}</tbody></table>")

    without, with_rights = model["rbac"]["without"], model["rbac"]["with"]
    difference = round(with_rights - without, 2)
    verdict = "ne change pas le résultat" if difference == 0 else f"{'améliore' if difference > 0 else 'baisse'} la qualité du tri de {decimal(abs(difference))}"
    section("Connaître les droits du compte <span class='keep'>aide-t-il ?</span>", f"Donner au modèle les droits de chaque compte (RBAC) {verdict}.", table(["Qualité du tri", "Sans les droits", "Avec les droits"], [
        (escape(model["chosen"]), decimal(without), decimal(with_rights)),
    ]))

    size = model["calibration"]
    enough = min(size["normal"], size["attack"]) >= size["minimum"]
    verdict_size = "c'est suffisant" if enough else "ce n'est pas suffisant"
    limits = [
        f"Les limites d'alerte sont réglées sur {size['normal']} minutes normales et {size['attack']} minutes d'attaque. Il en faut au moins {size['minimum']} de chaque : {verdict_size}.",
        "Les attaques sont simulées par notre équipe. Les conclusions ne valent que pour elles.",
        "L'objectif d'erreur ne couvre pas l'attaque nouvelle, absente du réglage.",
    ]
    section("Quelles sont les limites ?", "À garder en tête en lisant ces résultats.", "<ul>" + "".join(f"<li>{text}</li>" for text in limits) + "</ul>")
