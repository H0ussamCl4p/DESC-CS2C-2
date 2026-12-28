from html import escape

import streamlit as st

import assistant
import comparison
from compare import KNOWN, VIEWS
from ui import decimal, explained, number, paragraphs, percent, table


def answer(key, windows, thresholds):
    view = st.session_state.get("view", KNOWN)
    result = comparison.compare(VIEWS[view][0](windows))
    rules, ml = result["rules"], result["ml"]
    low, high = decimal(thresholds["low"]), decimal(thresholds["high"])
    target = percent(thresholds["target_error"], 0)
    fictional = thresholds.get("fictional", True)
    warning = "Attention, ces chiffres sont fictifs : ils servent à préparer l'application." if fictional else "Les attaques sont simulées par notre équipe : les conclusions ne valent que pour elles."

    if key == "scenarios":
        rows = [(explained(name, note), f"{left} / {total}", f"{right} / {total}") for name, note, total, left, right in comparison.by_scenario(windows)]
        return paragraphs("Quatre types d'attaques, tous simulés. Le dernier est absent de l'entraînement du modèle.") + table(["Minutes d'attaque détectées", "Wazuh seul", "Wazuh + ML"], rows)
    if key == "errors":
        errors = comparison.model_errors(VIEWS[KNOWN][0](windows))
        return paragraphs("Voici l'objectif fixé avant le test et le résultat mesuré, sur les attaques connues.") + table(["Erreur du modèle", "Objectif", "Mesuré"], [
            (explained("Activité normale jugée suspecte", "Part de l'activité normale"), f"{target} au plus", percent(errors["benign_as_suspicious"])),
            (explained("Attaque jugée normale", "Part des minutes d'attaque"), f"{target} au plus", percent(errors["attack_as_benign"])),
        ], emphasis=False)

    texts = {
        "page": ["Un pirate vole l'identité d'une application et lit des mots de passe dans Kubernetes. La page Comparaison montre deux façons de le repérer : Wazuh seul, avec des règles fixes, et Wazuh aidé par un modèle (ML).",
                 "Sur cette page, commencez par les trois cadres : attaques détectées, attaques manquées et fausses alertes."],
        "desc": ["DESC signifie Détection des Événements de Sécurité Cloud. C'est un projet d'étudiants de l'ENSAM Casablanca.",
                 "Il cherche à repérer un compte piraté qui lit des mots de passe dans Kubernetes, et mesure ce que le ML ajoute aux règles de Wazuh."],
        "pandoc": ["Je suis Pandoc, moitié panda, moitié cadenas. Je garde les Secrets et j'explique les mots et les chiffres de DESC."],
        "twin": ["La vue 3D montre toute l'installation, de la région AWS jusqu'à l'intérieur de Wazuh. Chaque point est une vraie demande faite au cluster. Il devient orange quand une règle Wazuh se déclenche.", "Touchez un objet pour lire son rôle, ou lancez la visite pas à pas."],
        "aws": ["Kubernetes et Wazuh tournent sur une seule machine louée chez Amazon, en Irlande. Une région contient plusieurs zones, et une zone contient un ou plusieurs centres de données.", "AWS ne dit pas quel bâtiment abrite notre machine."],
        "alerts": ["La page Alertes liste les minutes où le ML change la décision, en mieux ou en moins bien.", "Touchez une ligne pour voir ce que le compte a fait, la règle déclenchée et l'avis du modèle."],
        "thresholds": ["La page Seuils montre l'effet des deux limites d'alerte. Montez la limite haute : il y a moins de fausses alertes, mais plus d'attaques manquées.", "C'est une exploration : les limites retenues ne changent pas."],
        "model": ["La page Modèle montre les résultats par type d'attaque, les erreurs du modèle et la façon dont il a été choisi."],
        "result": [f"Dans la vue « {view} ». {comparison.summary(result)}", warning],
        "decision": [f"Le modèle donne une note de 0 à 1 à chaque minute. Sous {low}, pas d'alerte. Au-dessus de {high}, alerte. Entre les deux, la règle Wazuh décide et le cas est à vérifier.",
                     "Ces deux limites sont fixées avant le test, sur d'autres données."],
        "different": ["Des solutions existent. Amazon GuardDuty utilise déjà le ML pour repérer des accès anormaux aux Secrets, mais seulement sur le service Kubernetes d'AWS. Falco, Elastic et Wazuh proposent des règles sur les mêmes journaux.",
                      "Notre apport est la mesure : Wazuh avec et sans ML, sur les mêmes minutes, avec les erreurs du modèle et une attaque nouvelle présentée à part. Le détail et les sources sont dans docs/solutions-existantes.md."],
        "secret": ["Un mot de passe ou une clé, conservé par Kubernetes pour les applications."],
        "account": ["L'identité utilisée par une application dans Kubernetes. Si un pirate la vole, il peut lire des Secrets à sa place."],
        "kubernetes": ["La plateforme qui fait tourner et surveille les applications d'une entreprise. Elle note chaque demande reçue dans un journal : c'est ce journal que nous analysons."],
        "wazuh": ["Un outil libre de surveillance de la sécurité. Ici, il alerte avec des règles fixes, par exemple trop de lectures de Secrets en une minute."],
        "ml": ["ML signifie apprentissage automatique. Un modèle apprend sur des exemples d'activité normale et d'attaques, puis donne une note de risque à chaque nouvelle minute."],
        "minute": ["L'activité d'un seul compte pendant une minute. C'est l'unité comptée partout. Plusieurs alertes dans la même minute comptent une seule fois."],
        "precision": [f"La part des alertes qui signalent une vraie attaque. On l'appelle aussi précision. Vue « {view} » : {percent(rules['precision'])} avec Wazuh seul, {percent(ml['precision'])} avec le ML."],
        "recall": [f"La part des minutes d'attaque qui ont déclenché une alerte. On l'appelle aussi rappel. Vue « {view} » : {percent(rules['recall'])} avec Wazuh seul, {percent(ml['recall'])} avec le ML."],
        "false_alerts": [f"Une alerte envoyée alors que l'activité était normale. Vue « {view} » : {number(rules['false_alerts'])} avec Wazuh seul, {number(ml['false_alerts'])} avec le ML."],
        "missed": [f"Une minute d'attaque sans aucune alerte. Vue « {view} » : {rules['missed']} avec Wazuh seul, {ml['missed']} avec le ML."],
        "review": [f"Le modèle hésite : sa note est entre {low} et {high}. La règle Wazuh décide, et une personne doit regarder. Vue « {view} » : {result['review']} cas."],
        "new": ["Un vol lent : le compte lit un Secret à la fois pour rester discret. Le modèle n'a jamais vu ce type d'attaque à l'entraînement, donc nous montrons son résultat à part."],
        "limits": [warning, "Avec de vrais résultats, les conclusions ne vaudront que pour les attaques simulées par notre équipe."] if fictional else [warning],
        "assistant": ["Non. Je suis un petit programme qui reconnaît le sujet de votre question et affiche une réponse écrite par l'équipe. Les chiffres viennent des données affichées, et je n'invente rien."],
    }
    return paragraphs(*texts[key])


def ask(question, key=None):
    st.session_state.setdefault("chat", []).append((question, key or assistant.find_topic(question)))


def ask_typed():
    if st.session_state.question.strip():
        ask(st.session_state.question)


def toggle_chat():
    st.session_state.chat_open = not st.session_state.get("chat_open", False)


def show(windows, thresholds, page):
    is_open = st.session_state.get("chat_open", False)
    if is_open:
        panel(windows, thresholds, page)
    st.button("Fermer Pandoc" if is_open else "Demander à Pandoc", key="mascot_open" if is_open else "mascot", on_click=toggle_chat)


def panel(windows, thresholds, page):
    history = st.session_state.setdefault("chat", [])[-5:]
    with st.container(key="assistant", gap="small"):
        st.html('<div class="hello"><i class="face"></i><div><h2>Pandoc</h2><p>Assistant de DESC</p></div></div>')
        talk = '<div class="reply"><p>Bonjour, je suis Pandoc ! Je peux expliquer les mots et les chiffres de DESC. Mes réponses sont écrites par l\'équipe, et votre question reste sur cet ordinateur.</p></div>'
        for question, key in history:
            reply = answer(key, windows, thresholds) if key else paragraphs("Je ne sais pas répondre à cette question. Essayez une des propositions ci-dessous.")
            talk += f'<div class="asked">{escape(question)}</div><div class="reply">{reply}</div>'
        st.html(f'<div class="log" tabindex="0"><div class="talk" role="log">{talk}</div></div>')
        done = {key for _, key in history}
        left = [key for key in assistant.SUGGESTED[page] if key not in done][:3]
        with st.container(horizontal=True, gap="small", key="suggestions"):
            for key in left:
                question = assistant.TOPICS[key][0]
                st.button(question, key=f"ask_{key}", on_click=ask, args=(question, key))
        st.chat_input("Écrivez votre question", key="question", max_chars=200, on_submit=ask_typed)
