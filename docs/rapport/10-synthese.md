# Synthèse du projet

**État : brouillon du 28 décembre 2026.** Le modèle n'est pas encore entraîné et l'évaluation n'a pas eu lieu. Chaque valeur manquante est marquée `À COMPLÉTER`, avec la tâche qui doit la fournir. Les numéros entre crochets renvoient aux [références](../references.md).

## 1. Question et réponse

**Question.** Sur les mêmes données de test, quels comportements suspects chaque configuration détecte-t-elle, et comment le machine learning (ML, un programme qui apprend à partir d'exemples) modifie-t-il le nombre de cas manqués et de fausses alertes ?

Les deux configurations sont **Wazuh seul**, avec des règles fixes, et **Wazuh + ML**. Wazuh est l'outil qui centralise les journaux et crée les alertes.

**Réponse.** `[À COMPLÉTER : réponse en deux phrases avec les cas manqués et les fausses alertes des deux configurations, T24]`

## 2. Contexte cloud

Kubernetes gère des applications placées dans des conteneurs. Le service surveillé est son API, le point d'entrée de toutes les demandes. Notre cluster de test, créé avec l'outil kind, tourne sur un serveur AWS.

- **Identités** : dix comptes de service. Un compte de service est l'identité d'une application, prouvée par un jeton.
- **Ressources** : les Secrets, des objets qui contiennent des mots de passe, des clés et des jetons. Les nôtres sont faux.
- **Organisation** : quatre namespaces, des espaces qui séparent les applications.
- **Activité légitime** : lecture par une application de ses propres Secrets, déploiement, sauvegarde, rotation (changement régulier des Secrets) et erreur de configuration.

## 3. Risque étudié

Si un conteneur est compromis, un attaquant peut voler son jeton et accéder à l'API [23]. Si les droits du compte le permettent, il peut y récupérer des Secrets [22], puis tenter d'atteindre d'autres services. Lister les Secrets suffit : la réponse contient aussi leur contenu [24].

Nous ne voyons pas le vol du jeton, seulement son utilisation. La difficulté est là : une lecture normale et une attaque peuvent donner la même ligne de journal.

## 4. Architecture

![Parcours complet, du journal Kubernetes à l'alerte](../schemas/pipeline.svg)

1. L'API écrit chaque demande dans un journal d'audit : qui, quoi, quand et avec quelle réponse. Le contenu des Secrets n'y figure pas.
2. Wazuh lit ce fichier, archive les événements et applique ses règles.
3. Un script Python extrait les événements, et un programme Rust calcule les variables.
4. Le modèle donnera un score. La prédiction retournera dans Wazuh, où une règle créera l'alerte.
5. L'application Streamlit comparera les deux configurations.

La lecture d'une prédiction de test par Wazuh a réussi. Règle ML et essai de ses deux cas : `[À COMPLÉTER : numéro de la règle ML, cas qui la déclenche et cas qui ne la déclenche pas, T23]`. Détails : [architecture](../architecture.md) et [collecte](08-collecte-des-journaux.md).

## 5. Données et protocole

**Source.** Nos programmes jouent les scénarios en temps réel dans le cluster. La capture a eu lieu le 28 décembre 2026, de 11 h 39 à 13 h 39 UTC, avec 3 777 appels.

| Code | Scénario | Type |
|---|---|---|
| L1 | Une application lit ses propres Secrets | légitime |
| L2 | Un déploiement lit plusieurs Secrets | légitime, fausse alerte possible |
| L3 | Une sauvegarde liste les Secrets | légitime, fausse alerte possible |
| L4 | Une rotation lit puis modifie des Secrets | légitime, fausse alerte possible |
| L5 | Une erreur de configuration provoque des refus | légitime, fausse alerte possible |
| A1 | Liste des Secrets, puis lectures rapides | attaque |
| A2 | Exploration des droits, puis lecture ciblée | attaque |
| A3 | Lectures dans plusieurs autres namespaces | attaque |
| A4 | Lecture lente, un Secret par minute | attaque, seulement dans le test |

**Unité d'analyse.** Une fenêtre est l'activité d'un compte pendant une minute. Plusieurs alertes dans une fenêtre comptent pour une seule, dans les deux configurations.

**Étiquettes.** Une fenêtre est une attaque si elle contient au moins un appel malveillant. L'étiquette vient du journal des scénarios, relié à chaque événement par son identifiant, jamais d'une règle Wazuh.

**Découpage chronologique.** L'entraînement précède le test [18].

| Partie | Part | Usage | Fenêtres légitimes / attaques |
|---|---|---|---|
| Entraînement | 50 % | apprendre, fixer X et Y | 288 / 106 |
| Validation A | 15 % | choisir le modèle et ses réglages | 77 / 32 |
| Validation B | 15 % | calibrer les deux seuils | 88 / 30 |
| Test | 20 % | évaluer une seule fois, après le gel des réglages | 163 au total, `[À COMPLÉTER : nombre de fenêtres par classe, T17]` |

**Contrôle.** Une collecte ne doit pas être supposée complète [26]. Pendant une répétition de 5 minutes, les 188 appels envoyés ont été retrouvés dans Wazuh. Pendant la capture principale, les 3 777 appels ont aussi été retrouvés, sans doublon, et Kubernetes n'a signalé aucune perte. Détails : [fiche capture](09-capture.md).

## 6. Règles de référence

| Règle | Condition pour un même compte de service |
|---|---|
| R1 | Il demande la liste des Secrets, même si l'accès est refusé |
| R2 | Il réussit à lire un Secret hors de son namespace |
| R3 | Il reçoit au moins X réponses 403 (accès refusé) en 60 secondes |
| R4 | Il réussit au moins Y lectures de Secrets en 60 secondes |

X = 5 et Y = 10 étaient provisoires, et la capture a tourné avec ces valeurs. Valeurs finales, fixées sur l'entraînement : X = 2 et Y = 10. Avec toutes les règles, X = 2 trouve 73 des 106 fenêtres d'attaque avec 78 fausses alertes, contre 59 et 72 avec X = 5. Les alertes R3 sont recomptées depuis les journaux avec `recount_r3.py`. Avec X = 5, ce recomptage donne les mêmes fenêtres en alerte que Wazuh, toutes règles réunies. Avec les valeurs provisoires, 7 cas d'essai sur 7 ont donné le résultat attendu. Cela vérifie les règles, pas la qualité de la détection.

## 7. Variables et modèles

Chaque fenêtre devient une ligne de douze variables.

| Groupe | Variables |
|---|---|
| Volume | requêtes, lectures de Secrets, listes de Secrets |
| Diversité | Secrets distincts, namespaces distincts |
| Échecs | nombre et part de réponses 403 |
| Contexte | adresse IP nouvelle, programme client nouveau |
| Droits RBAC | droits sensibles détenus, part utilisée, premier usage |

RBAC est le système de droits de Kubernetes. L'idée d'utiliser ces droits vient de JANUS [1], dont le gain n'est pas transposable à notre projet. Nous avons donc mesuré leur effet sur la validation A : avec le Random Forest, la PR-AUC passe de 0,837 sans elles à 0,899 avec elles.

Le même programme sert à l'entraînement et à la détection, pour obtenir les mêmes valeurs [2]. Le déclenchement d'une règle Wazuh n'est jamais une variable.

Deux modèles ont été comparés sur les mêmes données. La **régression logistique** combine les variables avec des poids. **Random Forest** fait voter plusieurs arbres de décision.

## 8. Hyperparamètres et seuils

Un hyperparamètre est un réglage choisi avant l'apprentissage. Le protocole prévoit une recherche aléatoire : essayer des combinaisons tirées au hasard, puis garder la meilleure. Le critère est la PR-AUC, qui résume la précision et le rappel pour tous les seuils possibles.

| Modèle | Hyperparamètres retenus | PR-AUC, validation A |
|---|---|---|
| Régression logistique | C = 1,1436, class_weight = None | 0,805 |
| Random Forest | n_estimators = 478, max_depth = 8, min_samples_leaf = 1, max_features = None, class_weight = balanced | 0,899 |

Modèle choisi : le Random Forest, avec une PR-AUC de 0,899 sur la validation A, contre 0,805 pour la régression logistique. Ces chiffres viennent de la validation et non du test. La PR-AUC, mesurée sur les données qui ont servi à choisir le modèle, est probablement optimiste.

Les deux seuils sont calibrés sur la validation B (88 fenêtres normales et 30 d'attaque), en visant au plus 5 % d'erreur de chaque côté. Sous le seuil bas, aucune alerte n'est levée. Au-dessus du seuil haut, une alerte est levée. Entre les deux, la règle Wazuh décide.

La méthode est la prédiction conforme : les seuils sont placés d'après les scores de fenêtres que le modèle n'a pas apprises [21]. Il faut au moins 19 fenêtres de chaque classe pour ce calcul.

| Seuil | Valeur | Erreur visée | Erreur observée sur le test, hors A4 |
|---|---|---|---|
| Haut | 0,46 | 5 % des fenêtres légitimes | `[À COMPLÉTER : part des fenêtres légitimes classées suspectes, T24]` |
| Bas | 0,17 | 5 % des attaques | `[À COMPLÉTER : part des attaques classées bénignes, T24]` |

## 9. Décision finale

| Zone | Score | Décision |
|---|---|---|
| Suspecte | au-dessus du seuil haut | alerte, même sans règle Wazuh |
| Incertaine | entre les deux seuils, inclus | la règle Wazuh décide, le cas est à revoir |
| Bénigne | en dessous du seuil bas | pas d'alerte finale, même si une règle s'est déclenchée |

Le ML peut donc ajouter une bonne ou une fausse alerte, et retirer une fausse ou une bonne alerte. L'alerte Wazuh d'origine reste consultable. Si le seuil bas dépasse le seuil haut, leur milieu devient le seuil unique.

## 10. Résultats comparés

La **précision** est la part des alertes qui sont de vraies attaques. Le **rappel** est la part des attaques détectées.

**Attaques connues (A1 à A3) et activité légitime (L1 à L5)**

| Mesure | Wazuh seul | Wazuh + ML |
|---|---|---|
| Attaques détectées | `[À COMPLÉTER : attaques détectées par Wazuh seul, T24]` | `[À COMPLÉTER : attaques détectées par Wazuh + ML, T24]` |
| Attaques manquées | `[À COMPLÉTER : attaques manquées par Wazuh seul, T24]` | `[À COMPLÉTER : attaques manquées par Wazuh + ML, T24]` |
| Fausses alertes | `[À COMPLÉTER : fausses alertes de Wazuh seul, T24]` | `[À COMPLÉTER : fausses alertes de Wazuh + ML, T24]` |
| Précision | `[À COMPLÉTER : précision de Wazuh seul, T24]` | `[À COMPLÉTER : précision de Wazuh + ML, T24]` |
| Rappel | `[À COMPLÉTER : rappel de Wazuh seul, T24]` | `[À COMPLÉTER : rappel de Wazuh + ML, T24]` |
| Cas à revoir | sans objet | `[À COMPLÉTER : nombre de cas incertains, T24]` |

**Attaque nouvelle (A4), absente de l'entraînement et de la calibration**

Ce groupe ne contient que des attaques. La précision et les fausses alertes sont donc sans objet.

| Mesure | Wazuh seul | Wazuh + ML |
|---|---|---|
| Attaques détectées | `[À COMPLÉTER : fenêtres A4 détectées par Wazuh seul, T24]` | `[À COMPLÉTER : fenêtres A4 détectées par Wazuh + ML, T24]` |
| Attaques manquées | `[À COMPLÉTER : fenêtres A4 manquées par Wazuh seul, T24]` | `[À COMPLÉTER : fenêtres A4 manquées par Wazuh + ML, T24]` |
| Fausses alertes | sans objet | sans objet |
| Précision | sans objet | sans objet |
| Rappel | `[À COMPLÉTER : rappel A4 de Wazuh seul, T24]` | `[À COMPLÉTER : rappel A4 de Wazuh + ML, T24]` |

## 11. Cas où les décisions diffèrent

`[À COMPLÉTER : au moins une fenêtre avec son identifiant, son scénario, les règles déclenchées, le score, les deux décisions et l'explication, T27]`

Si toutes les décisions sont identiques, nous analyserons ici une limite commune, comme le demande le sujet.

## 12. Limites

- **Activité simulée.** Les conclusions ne valent que pour les scénarios testés. C'est une évaluation de laboratoire [17], [20].
- **Attaques trop fréquentes.** Une attaque commence toutes les 45 secondes environ, bien plus que dans la réalité. La précision mesurée ne vaut pas pour un vrai cluster [18].
- **Capture courte.** Deux heures au lieu des six prévues.
- **Peu de fenêtres de calibration.** 19 par classe est un minimum de calcul, pas une taille confortable. Les auteurs de la méthode conseillent environ 1 000 points [21].
- **Minutes voisines liées.** Elles se ressemblent, alors que la garantie suppose des données comparables entre calibration et test. Les 5 % sont un objectif à vérifier, pas une promesse [21]. Ils ne couvrent pas A4.
- **Un seul serveur.** S'il s'arrête, la collecte s'arrête.
- **Même équipe pour les attaques et les règles.** Nos choix ont pu influencer les deux.
- **Composants internes de Kubernetes non audités.** Un vol de leurs jetons ne serait pas vu.

## 13. Conclusion

Le protocole compare les deux configurations sur les mêmes fenêtres, avec les mêmes étiquettes et le même comptage. Il ne permet pas encore de dire si le ML améliore, dégrade ou laisse inchangée la détection. Un résultat sans gain sera présenté de la même façon.

`[À COMPLÉTER : conclusion chiffrée, limitée aux scénarios testés, T24 et T27]`

## Références utilisées

Liens, résultats vérifiés et limites de chaque source : [docs/references.md](../references.md).

| N° | Source | Utilisée pour |
|---|---|---|
| [1] | Li et al., JANUS, 2026 | variables RBAC |
| [2] | Breck et al., The ML Test Score | même calcul des variables partout |
| [17] | Arp et al., 2022 | limite d'une évaluation en laboratoire |
| [18] | Pendlebury et al., TESSERACT, 2019 | découpage chronologique, part d'attaques |
| [20] | Sommer et Paxson, 2010 | limite de l'activité simulée |
| [21] | Angelopoulos et Bates, 2021 | calibration des deux seuils |
| [22], [23] | MITRE ATT&CK, T1552.007 et T1528 | risque étudié |
| [24] | Kubernetes, bonnes pratiques RBAC | danger du droit `list` |
| [26] | Sekar et al., eAudit | contrôle de la capture |
