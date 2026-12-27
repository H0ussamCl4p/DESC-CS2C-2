import altair as alt
import pandas as pd
import streamlit as st

import comparison
from ui import decimal, heading, table

SERIES = {"alerts": "Alertes", "false_alerts": "Fausses alertes", "missed": "Attaques manquées"}
COLORS = ["#0f0f0e", "#b8430c", "#007f63"]
DASHES = [[1, 0], [1, 0], [6, 4]]


@st.cache_data
def sweep(windows, low):
    steps = [step / 50 for step in range(51) if step / 50 >= low]
    rows = [(high, comparison.count_at(windows, low, high)) for high in steps]
    return pd.DataFrame([{"high": high, "name": SERIES[key], "count": counts[key]} for high, counts in rows for key in SERIES])


def chart(data, chosen):
    color = alt.Color("name:N", sort=None, title=None, scale=alt.Scale(domain=list(SERIES.values()), range=COLORS), legend=None)
    dash = alt.StrokeDash("name:N", sort=None, scale=alt.Scale(domain=list(SERIES.values()), range=DASHES), legend=None)
    x = alt.X("high:Q", title="Limite haute", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(values=[0, 0.25, 0.5, 0.75, 1], grid=False, labelExpr="replace(datum.label, '.', ',')"))
    y = alt.Y("count:Q", title=None, axis=alt.Axis(tickCount=5, domain=False, ticks=False))
    lines = alt.Chart(data).mark_line(strokeWidth=2, interpolate="step-after").encode(x=x, y=y, color=color, strokeDash=dash)
    near = alt.selection_point(nearest=True, on="pointerover", fields=["high"], empty=False)
    wide = data.pivot(index="high", columns="name", values="count").reset_index()
    tooltip = [alt.Tooltip("high:Q", title="Limite haute", format=".2f"), *[alt.Tooltip(f"{name}:Q") for name in SERIES.values()]]
    pointer = alt.Chart(wide).mark_rule(strokeWidth=1, color="#777771").encode(x="high:Q", opacity=alt.condition(near, alt.value(1), alt.value(0)), tooltip=tooltip).add_params(near)
    current = alt.Chart(pd.DataFrame({"high": [chosen]})).mark_rule(strokeWidth=2, color="#0f0f0e", strokeDash=[2, 3]).encode(x="high:Q")
    return (lines + current + pointer).properties(height=280).configure(font="Inter", background="transparent").configure_view(stroke=None).configure_axis(
        labelColor="#4e4e4b", titleColor="#4e4e4b", labelFontSize=13, titleFontSize=13, titleFontWeight="normal", gridColor="#e6e5e1", domainColor="#cfcec9", tickColor="#cfcec9",
    )


def copy(name, source):
    st.session_state[name] = st.session_state[f"{name}_{source}"]


def control(name, label, note):
    value = st.session_state[name]
    st.session_state[f"{name}_slider"] = value
    st.session_state[f"{name}_box"] = value
    with st.container(key=f"control_{name}", gap="small"):
        st.number_input(label, 0.0, 1.0, step=0.01, format="%.2f", key=f"{name}_box", on_change=copy, args=(name, "box"))
        st.slider(label, 0.0, 1.0, step=0.01, format="%.2f", key=f"{name}_slider", on_change=copy, args=(name, "slider"), label_visibility="collapsed")
        st.html(f'<p class="note">{note}</p>')


def show(windows, thresholds):
    windows = comparison.known(windows)
    frozen = {"low": thresholds["low"], "high": thresholds["high"]}
    for name, value in frozen.items():
        st.session_state.setdefault(name, value)
    heading("Et si on réglait l'alerte autrement ?", "Le modèle note chaque minute de 0, normal, à 1, suspect. Deux limites décident de l'alerte. Déplacez-les pour voir l'effet.")
    with st.container(key="controls", horizontal=True):
        control("low", "Limite basse", "En dessous : pas d'alerte.")
        control("high", "Limite haute", "Au-dessus : alerte. Entre les deux : la règle Wazuh décide.")
    low, high = st.session_state.low, st.session_state.high
    changed = (low, high) != (frozen["low"], frozen["high"])
    if low > high:
        st.html(f'<p class="note warning">La limite basse dépasse la limite haute. Nous utilisons leur milieu, {decimal((low + high) / 2)}, comme limite unique.</p>')

    counts = comparison.count_at(windows, low, high)
    reference = comparison.count_at(windows, **frozen)
    names = {**SERIES, "review": "Cas à vérifier"}
    st.html('<dl class="tiles">' + "".join(
        f"<div><dt>{name}</dt><dd>{counts[key]}</dd><small>retenu : {reference[key]}</small></div>" for key, name in names.items()
    ) + "</dl>")
    with st.container(key="reset"):
        st.button("Revenir aux limites retenues", key="reset_limits", disabled=not changed, on_click=lambda: st.session_state.update(frozen))

    data = sweep(windows, min(low, high))
    with st.container(key="chart", gap="small"):
        st.html("<h2>Moins d'alertes, mais plus d'attaques manquées</h2><p>Effet de la limite haute. La ligne verticale montre votre réglage.</p>"
                '<ul class="legend">' + "".join(f'<li class="{key}">{name}</li>' for key, name in SERIES.items()) + "</ul>")
        st.altair_chart(chart(data, max(low, high)), theme=None, width="stretch")
        wide = data.pivot(index="high", columns="name", values="count")
        rows = "".join(
            f'<tr><th scope="row">{decimal(limit)}</th>' + "".join(f"<td>{line[name]}</td>" for name in SERIES.values()) + "</tr>"
            for limit, line in wide.iloc[::5].iterrows()
        )
        head = "".join(f'<th scope="col">{name}</th>' for name in ["Limite haute", *SERIES.values()])
        st.html(f'<div class="fold flat"><details><summary><span class="what"><b>Voir les valeurs</b></span></summary><div class="detail"><table class="four"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div></details></div>')
    st.html(f'<p class="note">Cette page sert à explorer, sur les attaques connues. Les limites retenues, {decimal(frozen["low"])} et {decimal(frozen["high"])}, sont fixées avant le test et ne changent pas.</p>')
