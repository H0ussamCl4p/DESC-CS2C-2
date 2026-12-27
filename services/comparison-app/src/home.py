import streamlit as st

STEPS = [
    ("Kubernetes note tout", "Cette plateforme fait tourner les applications. Chaque demande reçue est écrite dans un journal."),
    ("Wazuh surveille", "Des règles fixes lisent ce journal. Exemple : trop de mots de passe lus en une minute."),
    ("Un modèle donne un avis", "Entraîné sur des exemples, il donne une note de risque à chaque minute d'activité."),
    ("DESC compare", "Avec et sans modèle : combien d'attaques manquées, combien de fausses alertes ?"),
]


def show(compare_page):
    text, picture = st.columns([3, 2], vertical_alignment="center", gap="large")
    with text:
        st.html("""<p class="over">Détection des événements de sécurité cloud</p>
<h1 class="title">Un compte piraté vole des mots de passe. Qui s'en aperçoit ?</h1>
<p class="lead">DESC surveille Kubernetes avec Wazuh, puis mesure si l'apprentissage automatique (ML) aide à mieux repérer le vol.</p>""")
        with st.container(key="start"):
            st.page_link(compare_page, label="Voir la comparaison")
    picture.html('<div class="pandoc" role="img" aria-label="Pandoc, un panda en forme de cadenas, tient une clé"></div>')

    steps = "".join(f"<li><h3>{title}</h3><p>{text}</p></li>" for title, text in STEPS)
    st.html(f'<h2 class="section">Comment ça marche</h2><ol class="steps">{steps}</ol>')
    st.html("""<div class="panel"><h2>Le projet</h2>
<p>DESC est le projet de cinq étudiants de l'ENSAM Casablanca, en 2e année de la filière Cybersécurité et Cloud Computing.</p>
<p>Les attaques sont simulées sur une installation locale, avec de faux mots de passe. Une question ? Pandoc répond, en bas à droite.</p></div>""")
