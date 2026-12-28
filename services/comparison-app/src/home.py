import altair as alt
import pandas as pd
import streamlit as st

import comparison
from ui import bars, grid, heading, percent, period, styled

LEGEND = '<ul class="legend"><li class="rules">Wazuh seul</li><li>Wazuh + ML</li></ul>'
SERIES = {"rules": "Wazuh seul", "ml": "Wazuh + ML"}


def tile(name, value, before):
    return f"<div><dt>{name}</dt><dd>{value}</dd><small>Wazuh seul : {before}</small></div>"


def count_alerts(windows):
    minutes = windows["window_id"].str.split(":", n=2).str[2]
    counts = windows.groupby(minutes)[list(SERIES)].sum()
    every = pd.date_range(minutes.min(), minutes.max(), freq="min")
    counts.index = pd.to_datetime(counts.index)
    counts = counts.reindex(every, fill_value=0).astype(int)
    counts.insert(0, "minute", every.strftime("%H:%M"))
    return counts.reset_index(drop=True).rename(columns=SERIES)


def timeline(counts):
    names = list(SERIES.values())
    long = counts.melt("minute", names, "name", "count")
    x = alt.X("minute:O", title=None, axis=alt.Axis(labelAngle=0, labelOverlap=True, grid=False))
    lines = alt.Chart(long).mark_line(strokeWidth=2).encode(
        x=x, y=alt.Y("count:Q", title=None, axis=alt.Axis(tickMinStep=1, tickCount=4, domain=False, ticks=False)),
        color=alt.Color("name:N", scale=alt.Scale(domain=names, range=["#b8430c", "#0f0f0e"]), legend=None),
        strokeDash=alt.StrokeDash("name:N", scale=alt.Scale(domain=names, range=[[5, 3], [1, 0]]), legend=None),
    )
    near = alt.selection_point(nearest=True, on="pointerover", fields=["minute"], empty=False)
    pointer = alt.Chart(counts).mark_rule(color="#777771").encode(
        x=x, opacity=alt.condition(near, alt.value(1), alt.value(0)),
        tooltip=[alt.Tooltip("minute:O", title="Heure UTC"), *[alt.Tooltip(f"{name}:Q") for name in names]],
    ).add_params(near)
    return styled(lines + pointer, 290)


def by_account(windows):
    names = windows["window_id"].str.split(":", n=2).str[:2].str.join("/")
    rows = []
    for name, group in windows.groupby(names):
        wrong = group[~group["attack"]]
        rows.append((name, int(group["attack"].sum()), int((group["attack"] & group["ml"]).sum()), int(wrong["rules"].sum()), int(wrong["ml"].sum())))
    return sorted(rows, key=lambda row: (-row[1], -row[3], row[0]))


def show(windows):
    known = comparison.known(windows)
    result = comparison.compare(known)
    rules, ml = result["rules"], result["ml"]
    attacks, normal = result["attacks"], result["windows"] - result["attacks"]
    heading("Résumé", f"Test du {period(windows)}. {result['windows']} fenêtres, hors attaque nouvelle. Une fenêtre : un compte pendant une minute.")
    st.html('<dl class="tiles">'
            + tile("Attaques détectées", f"{ml['detected']}<sub>/{attacks}</sub>", rules["detected"])
            + tile("Fausses alertes", f"{ml['false_alerts']}<sub>/{normal}</sub>", rules["false_alerts"])
            + tile("Précision", percent(ml["precision"], 0), percent(rules["precision"], 0))
            + tile("Rappel", percent(ml["recall"], 0), percent(rules["recall"], 0)) + "</dl>")
    counts = count_alerts(known)
    left, right = st.columns([3, 2], gap="medium")
    with left.container(key="chart", gap="small"):
        st.html(f"<h2>Alertes par minute</h2>{LEGEND}")
        st.altair_chart(timeline(counts), theme=None, width="stretch")
    types = [(name, total, before, after) for name, note, total, before, after in comparison.by_scenario(windows)]
    right.html(f'<section class="panel"><h2>Détection par type d\'attaque</h2>{LEGEND}{bars(types)}</section>')
    st.html('<section class="panel"><h2>Comptes de service</h2>'
            + grid(["Compte", "Attaques", "Détectées avec ML", "Fausses alertes Wazuh", "Fausses alertes ML"], by_account(known), "five") + "</section>")
