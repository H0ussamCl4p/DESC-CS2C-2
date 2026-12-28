from base64 import b64encode
from pathlib import Path

import pandas as pd
import streamlit as st

HERE = Path(__file__).parent
NONE = "sans objet"


def number(value):
    return NONE if value is None else str(value)


def percent(value, digits=1):
    return NONE if value is None else f"{100 * value:.{digits}f} %".replace(".", ",").replace(" ", "\u00a0")


def decimal(value):
    return f"{value:.2f}".replace(".", ",")


def explained(name, note):
    return f"{name}<small>{note}</small>"


def table(headers, rows, emphasis=True):
    last = ' class="ml"' if emphasis else ""
    head = "".join(f'<th scope="col">{text}</th>' for text in headers)
    body = "".join(f'<tr><th scope="row">{name}</th><td>{left}</td><td{last}>{right}</td></tr>' for name, left, right in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def grid(headers, rows, name=""):
    head = "".join(f'<th scope="col">{text}</th>' for text in headers)
    body = "".join(f'<tr><th scope="row">{first}</th>' + "".join(f"<td>{value}</td>" for value in rest) + "</tr>" for first, *rest in rows)
    return f'<table class="{name}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def bars(rows):
    text = ""
    for name, total, rules, ml in rows:
        lines = "".join(
            f'<div class="{kind}"><i><b style="width:{100 * value / total:.1f}%"></b></i><span>{value} / {total}</span></div>'
            for kind, value in (("rules", rules), ("ml", ml))
        )
        text += f"<li><h3>{name}</h3>{lines}</li>"
    return f'<ul class="bars">{text}</ul>'


def period(windows):
    starts = windows["window_id"].str.split(":", n=2).str[2]
    first, last = pd.Timestamp(starts.min()), pd.Timestamp(starts.max()) + pd.Timedelta(minutes=1)
    return f"{first:%d/%m/%Y}, {first:%H:%M} à {last:%H:%M} UTC"


def styled(chart, height):
    return chart.properties(height=height).configure(font="Inter", background="transparent").configure_view(stroke=None).configure_axis(
        labelColor="#4e4e4b", titleColor="#4e4e4b", labelFontSize=13, titleFontSize=13, titleFontWeight="normal", gridColor="#e6e5e1", domainColor="#cfcec9", tickColor="#cfcec9",
    )


def paragraphs(*texts):
    return "".join(f"<p>{text}</p>" for text in texts)


def style():
    images = "".join(
        f"--{name}: url('data:image/svg+xml;base64,{b64encode((HERE / f'{name}.svg').read_bytes()).decode()}');"
        for name in ("pandoc-face",)
    )
    st.html(f"<style>:root {{ {images} }}</style>")
    st.html(HERE / "style.css")


def heading(title, detail):
    st.html(f'<h1 class="title">{title}</h1><p class="lead">{detail}</p>')


def facts(rows):
    return '<dl class="facts">' + "".join(f"<div><dt>{name}</dt><dd>{value}</dd></div>" for name, value in rows) + "</dl>"


def links(prefix, pages, current):
    for page, icon in pages:
        state = "on" if page == current else "off"
        with st.container(key=f"{prefix}_{state}_{icon}"):
            st.page_link(page)


def navigation(pages, current):
    with st.sidebar:
        st.html('<div class="brand"><i class="face"></i>DESC</div>')
        links("nav", pages, current)
    with st.container(key="tabs"):
        links("tab", pages, current)


def topbar(fictional):
    label = '<span class="demo">Données fictives</span>' if fictional else ""
    st.html(f'<div class="topbar"><div class="brand"><i class="face"></i>DESC</div>{label}</div>')
