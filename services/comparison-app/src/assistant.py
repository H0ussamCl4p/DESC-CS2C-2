import math
import re
import unicodedata
from collections import Counter

MINIMUM = 0.42
STOP_WORDS = (
    "a ai as au aux avec c ce ces cette d dans de des du elle elles en est et etre fait il ils j je l la le les leur m me mon n ne nous on ou "
    "par pas pour qu que quel quelle quelles quels qui s sa se ses si son sont sur t tu un une vous y moi peux peut "
    "explique expliquer dire dis veut signifie definition quoi comment pourquoi"
).split()

TOPICS = {
    "desc": ("Qu'est-ce que DESC ?", ["que signifie desc", "but du projet", "objectif du projet", "c est quoi ce projet", "auteurs du projet", "equipe"]),
    "page": ("Que montre la comparaison ?", ["que montre cette page", "a quoi sert cette page", "page comparaison", "tableau de bord", "resume la page", "je ne comprends rien", "aide", "bonjour"]),
    "twin": ("Que montre la vue 3D ?", ["vue 3d", "page 3d", "architecture 3d", "points qui bougent", "points orange", "jumeau numerique"]),
    "aws": ("Où tourne le projet ?", ["aws", "amazon", "region irlande", "zone de disponibilite", "datacenter", "ou est le serveur"]),
    "alerts": ("Que montre la page Alertes ?", ["page alertes", "liste des alertes", "exemples d alertes", "journal du compte"]),
    "thresholds": ("Que montre la page Seuils ?", ["page seuils", "deplacer les limites", "changer les limites", "limite haute limite basse"]),
    "model": ("Que montre la page Modèle ?", ["page modele", "choix du modele", "pr auc", "droits rbac"]),
    "result": ("Le ML est-il utile ici ?", ["resultat final", "le ml apporte quoi", "gain du ml", "le machine learning ameliore les resultats", "conclusion", "utilite du ml", "le ml sert a quelque chose", "qui est le meilleur", "wazuh ou ml"]),
    "scenarios": ("Quelles attaques sont testées ?", ["types d'attaques", "resultats par attaque", "scenarios", "liste des attaques", "a1 a2 a3 a4", "vol en masse", "reperage puis vol cible"]),
    "errors": ("Le modèle se trompe-t-il souvent ?", ["erreurs du modele", "taux d'erreur", "objectif de 5 %", "le modele est il fiable", "peut on faire confiance au modele"]),
    "decision": ("Comment la décision est-elle prise ?", ["seuil bas et seuil haut", "seuils", "note de risque", "score", "quand une alerte est envoyee", "fonctionnement de la decision"]),
    "different": ("Qu'est-ce qui distingue ce projet ?", ["valeur ajoutee", "originalite", "difference avec les autres", "solutions existantes", "concurrents", "falco", "guardduty", "elastic", "existe deja"]),
    "secret": ("Qu'est-ce qu'un Secret ?", ["secret kubernetes", "mot de passe", "cle", "definition secret"]),
    "account": ("Qu'est-ce qu'un compte de service ?", ["compte pirate", "compte vole", "service account", "identite d'une application"]),
    "kubernetes": ("Qu'est-ce que Kubernetes ?", ["k8s", "cluster", "definition kubernetes"]),
    "wazuh": ("Qu'est-ce que Wazuh ?", ["wazuh seul", "regles wazuh", "regles fixes", "outil de surveillance", "siem"]),
    "ml": ("Qu'est-ce que le ML ?", ["apprentissage automatique", "machine learning", "modele", "intelligence artificielle", "definition ml", "random forest"]),
    "minute": ("Qu'est-ce qu'une fenêtre ?", ["que veut dire minute", "unite comptee", "minutes testees", "minutes d'attaque", "comment vous comptez"]),
    "precision": ("Qu'est-ce que la précision ?", ["que veut dire alertes justifiees", "pourcentage d'alertes justifiees", "calcul de la precision"]),
    "recall": ("Qu'est-ce que le rappel ?", ["que veut dire attaques reperees", "recall", "pourcentage d'attaques reperees", "calcul du rappel"]),
    "false_alerts": ("Qu'est-ce qu'une fausse alerte ?", ["fausses alertes", "faux positif", "alerte a tort"]),
    "missed": ("Qu'est-ce qu'une attaque manquée ?", ["attaques manquees", "faux negatif", "attaque ratee", "attaque non detectee"]),
    "review": ("Qu'est-ce qu'un cas à vérifier ?", ["cas a revoir", "cas incertain", "le modele hesite", "verification humaine"]),
    "new": ("Qu'est-ce que l'attaque nouvelle ?", ["attaque jamais vue", "attaque inconnue", "vol lent", "attaque absente de l'entrainement"]),
    "limits": ("Peut-on se fier à ces chiffres ?", ["donnees fictives", "vraies donnees", "chiffres reels", "limites", "simulation", "maquette"]),
    "pandoc": ("Qui est Pandoc ?", ["qui es tu", "nom de l assistant", "panda", "mascotte", "ton nom"]),
    "assistant": ("Es-tu une intelligence artificielle ?", ["tu es une ia", "ia", "chatgpt", "comment marche cet assistant", "chatbot", "tu es un robot"]),
}
SUGGESTED = {
    "home": ["desc", "result", "scenarios", "different", "kubernetes", "wazuh", "ml"],
    "twin": ["twin", "aws", "kubernetes", "wazuh", "account", "secret"],
    "compare": ["page", "result", "precision", "review", "minute", "limits"],
    "alerts": ["alerts", "false_alerts", "review", "new", "scenarios"],
    "thresholds": ["thresholds", "decision", "missed", "false_alerts"],
    "model": ["model", "errors", "scenarios", "ml", "limits"],
}


def normalize(text):
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(letter for letter in text if unicodedata.category(letter) != "Mn")
    words = re.findall(r"[a-z0-9]+", text)
    return " ".join(word for word in words if word not in STOP_WORDS)


KEYS, EXAMPLES = zip(*[(key, normalize(text)) for key, (question, others) in TOPICS.items() for text in [question, *others]])


def split_letters(text):
    pieces = Counter()
    for word in text.split():
        word = f" {word} "
        for size in (3, 4, 5):
            pieces.update(word[i:i + size] for i in range(max(1, len(word) - size + 1)))
            if len(word) <= size:
                break
    return pieces


COUNTS = [split_letters(example) for example in EXAMPLES]
SEEN = Counter(piece for counts in COUNTS for piece in counts)
WEIGHTS = {piece: math.log((1 + len(COUNTS)) / (1 + seen)) + 1 for piece, seen in SEEN.items()}


def weigh(counts):
    values = {piece: (1 + math.log(count)) * WEIGHTS[piece] for piece, count in counts.items() if piece in WEIGHTS}
    length = math.sqrt(sum(value * value for value in values.values())) or 1
    return {piece: value / length for piece, value in values.items()}


VECTORS = [weigh(counts) for counts in COUNTS]


def score_examples(question):
    vector = weigh(split_letters(normalize(question)))
    return [sum(value * example.get(piece, 0) for piece, value in vector.items()) for example in VECTORS]


def find_topic(question):
    scores = score_examples(question)
    best = scores.index(max(scores))
    return KEYS[best] if scores[best] >= MINIMUM else None
