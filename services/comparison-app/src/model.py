from html import escape

import streamlit as st

import comparison
from ui import decimal, explained, facts, heading, percent, table

PARTS = [
    ("train", "Entraînement", "Apprentissage"),
    ("validation_a", "Validation A", "Choix du modèle"),
    ("validation_b", "Validation B", "Réglage des seuils"),
    ("test", "Test", "Une seule fois"),
]


def section(title, content, note=""):
    st.html(f'<section class="panel"><h2>{title}</h2>{f"<p>{note}</p>" if note else ""}{content}</section>')


def show(windows, thresholds, model):
    chosen = f"{escape(model['chosen'])}. " if model else ""
    heading("Modèle", f"{chosen}Seuils {decimal(thresholds['low'])} et {decimal(thresholds['high'])}.")
    rows = [(explained(name, note), f"{rules} / {total}", f"{ml} / {total}") for name, note, total, rules, ml in comparison.by_scenario(windows)]
    section("Détection par type d'attaque", table(["Type d'attaque", "Wazuh seul", "Wazuh + ML"], rows))

    errors = comparison.model_errors(comparison.known(windows))
    target = f"{percent(thresholds['target_error'], 0)} au plus"
    section("Taux d'erreur", table(["Attaques connues", "Objectif", "Mesuré"], [
        ("Activité normale jugée suspecte", target, percent(errors["benign_as_suspicious"])),
        ("Attaque jugée normale", target, percent(errors["attack_as_benign"])),
    ], emphasis=False))

    if model is None:
        st.html('<p class="note">model.json est absent.</p>')
        return
    parts = "".join(f"<li><b>{percent(model['split'][key], 0)}</b><h3>{name}</h3><p>{note}</p></li>" for key, name, note in PARTS)
    st.html(f'<h2 class="section">Découpage chronologique</h2><ol class="steps">{parts}</ol>')

    names = [item["name"] for item in model["models"]]
    lines = "".join(
        f'<tr><th scope="row">{label}</th>' + "".join(f'<td{" class=ml" if item["name"] == model["chosen"] else ""}>{escape(str(value(item)))}</td>' for item in model["models"]) + "</tr>"
        for label, value in (
            (explained("PR-AUC", "De 0 à 1, plus haut est mieux"), lambda item: decimal(item["pr_auc"])),
            (explained("Essais", "Recherche aléatoire"), lambda item: item["trials"]),
        )
    )
    head = "".join(f'<th scope="col">{escape(name)}</th>' for name in ["Validation A", *names])
    section("Modèles comparés", f"<table><thead><tr>{head}</tr></thead><tbody>{lines}</tbody></table>"
            + "<h3>Réglages retenus</h3>" + facts([(escape(item["name"]), escape(item["settings"])) for item in model["models"]]))

    section("Droits du compte (RBAC)", table(["PR-AUC, validation A", "Sans les droits", "Avec les droits"], [
        (escape(model["chosen"]), decimal(model["rbac"]["without"]), decimal(model["rbac"]["with"])),
    ]))

    size = model["calibration"]
    section("Calibration des seuils", table(["Validation B", "Minimum", "Obtenu"], [
        ("Fenêtres normales", size["minimum"], size["normal"]),
        ("Fenêtres d'attaque", size["minimum"], size["attack"]),
    ], emphasis=False))
