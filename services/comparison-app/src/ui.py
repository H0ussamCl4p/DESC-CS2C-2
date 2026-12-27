from base64 import b64encode
from pathlib import Path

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


def paragraphs(*texts):
    return "".join(f"<p>{text}</p>" for text in texts)


def style():
    images = "".join(
        f"--{name}: url('data:image/svg+xml;base64,{b64encode((HERE / f'{name}.svg').read_bytes()).decode()}');"
        for name in ("pandoc", "pandoc-face")
    )
    st.html(f"<style>:root {{ {images} }}</style>")
    st.html(HERE / "style.css")


def heading(title, lead):
    st.html(f'<h1 class="title">{title}</h1><p class="lead">{lead}</p>')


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
    label = '<span class="demo">Données fictives : maquette</span>' if fictional else ""
    st.html(f'<div class="topbar"><div class="brand"><i class="face"></i>DESC</div>{label}</div>')
