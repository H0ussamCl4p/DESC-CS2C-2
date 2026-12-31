# Synthèse du projet

**État : version complète du 28 décembre 2026.** Le test a été évalué une seule fois, après le gel des réglages (tag `freeze-v1`). Deux calculs séparés des chiffres du test donnent les mêmes valeurs. Les numéros entre crochets renvoient aux [références](../references.md).

## 1. Question et réponse

**Question.** Sur les mêmes données de test, quels comportements suspects chaque configuration détecte-t-elle, et comment le machine learning (ML, un programme qui apprend à partir d'exemples) modifie-t-il le nombre de cas manqués et de fausses alertes ?

Les deux configurations sont **Wazuh seul**, avec des règles fixes, et **Wazuh + ML**. Wazuh est l'outil qui centralise les journaux et crée les alertes.

**Réponse.** Sur les attaques connues, le ML fait passer les cas manqués de 11 à 4 sur 45, et les fausses alertes de 37 à 9 sur 100 fenêtres légitimes. Il n'aide pas contre l'attaque lente, absente de l'entraînement : 14 fenêtres sur 18 sont manquées dans les deux configurations.

## 2. Contexte cloud

Kubernetes gère des applications placées dans des conteneurs. Le service surveillé est son API, le point d'entrée de toutes les demandes. Notre cluster de test, créé avec l'outil kind, tourne sur un serveur AWS.

- **Identités** : dix comptes de service. Un compte de service est l'identité d'une application, prouvée par un jeton.
- **Ressources** : les Secrets, des objets qui contiennent des mots de passe, des clés et des jetons. Les nôtres sont faux.
- **Organisation** : quatre namespaces, des espaces qui séparent les applications.
- **Activité légitime** : lecture par une application de ses Secrets habituels, déploiement, sauvegarde, rotation (changement régulier des Secrets) et erreur de configuration.

## 3. Risque étudié

Si un conteneur est compromis, un attaquant peut voler son jeton et accéder à l'API [23]. Si les droits du compte le permettent, il peut y récupérer des Secrets [22], puis tenter d'atteindre d'autres services. Lister les Secrets suffit : la réponse contient aussi leur contenu [24].

Nous voyons l'utilisation du jeton, pas son vol. Une lecture normale et une attaque peuvent donner la même ligne de journal.

![Cas d'usage d'une application et cas d'abus d'un attaquant](../schemas/cas-abus.svg)

## 4. Architecture

![Parcours complet, du journal Kubernetes à l'alerte](../schemas/pipeline.svg)

1. L'API écrit chaque demande dans un journal d'audit : qui, quoi, quand et avec quelle réponse. Le contenu des Secrets n'y figure pas.
2. Wazuh lit ce fichier, archive les événements et applique ses règles.
3. Un script Python extrait les événements, et un programme Rust calcule les variables.
4. Le modèle donne un score. La prédiction retourne dans Wazuh, où la règle ML crée l'alerte.
5. L'application Streamlit compare les deux configurations.

Les 163 prédictions du test ont été envoyées à Wazuh et toutes retrouvées. Les résultats comparés sont calculés à partir de ces prédictions, pas des alertes de la règle ML. La règle ML porte le numéro 100201. Elle crée une alerte de niveau 12 quand la décision est `alert`, et n'en crée pas quand la décision est `no_alert`. Ces deux cas ont été testés. Sur le serveur, les 163 prédictions ont donné 54 alertes ML, pour les mêmes fenêtres que nos 54 décisions d'alerte. Les prédictions ont été envoyées deux fois, car la règle n'existait pas lors du premier envoi : elles sont en double dans les archives, mais pas dans les alertes. Détails : [architecture](../architecture.md) et [collecte](08-collecte-des-journaux.md).

**Score chaque minute.** Le programme `watch.py` donne un score à chaque minute terminée, avec le modèle et les seuils gelés. Relu minute par minute dans Wazuh, le test donne les mêmes 163 scores et décisions que par lot. Lors d'un essai en direct, une attaque sans aucune règle R1 à R4 a créé une alerte ML en 49 secondes. Cet essai unique n'est pas compté dans les résultats. Détail : [détecteur](../../services/detector/README.md#score-chaque-minute).

**Haute disponibilité et scalabilité.** La capture a tourné sur un seul serveur. L'architecture proposée place des copies de Kubernetes, de Wazuh et de Streamlit dans trois zones AWS. Elle n'est pas encore déployée. Détail : [fiche dédiée](12-disponibilite.md).

## 5. Données et protocole

**Source.** Nos programmes jouent les scénarios en temps réel dans le cluster. La capture a eu lieu le 28 décembre 2026, de 11 h 39 à 13 h 39 UTC, avec 3 777 appels.

| Code | Scénario | Type |
|---|---|---|
| L1 | Une application lit ses Secrets habituels. Une seule, `data:report-sa`, en lit aussi un dans un autre namespace | légitime |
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
| Test | 20 % | évaluer une seule fois, après le gel des réglages | 100 / 63, dont 18 fenêtres A4 |

**Contrôle.** Une collecte ne doit pas être supposée complète [26]. Pendant une répétition de 5 minutes, les 188 appels envoyés ont été retrouvés dans Wazuh. Pendant la capture principale, les 3 777 appels ont aussi été retrouvés, sans doublon, et Kubernetes n'a signalé aucune perte. Détails : [fiche capture](09-capture.md).

## 6. Règles de référence

| Règle | Condition pour un même compte de service |
|---|---|
| R1 | Il demande la liste des Secrets, même si l'accès est refusé |
| R2 | Il réussit à lire un Secret hors de son namespace |
| R3 | Il reçoit au moins X réponses 403 (accès refusé) en 60 secondes |
| R4 | Il réussit au moins Y lectures de Secrets en 60 secondes |

Valeurs fixées sur l'entraînement : X = 2 et Y = 10. La capture a tourné avec X = 5 et Y = 10, provisoires. Avec toutes les règles, X = 2 trouve 73 des 106 fenêtres d'attaque avec 78 fausses alertes, contre 59 et 72 avec X = 5. Les alertes R3 sont recomptées depuis les journaux avec `recount_r3.py`. Avec X = 5, ce recomptage donne les mêmes fenêtres en alerte que Wazuh, toutes règles réunies. Avec les valeurs provisoires, 7 cas d'essai sur 7 ont donné le résultat attendu. Cela vérifie les règles, pas la qualité de la détection.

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

Les valeurs doivent être les mêmes à l'entraînement et à la détection [2]. Le programme Rust calcule les variables de l'entraînement et du test. Le score chaque minute utilise la version Python, qui donne les mêmes scores sur les 163 fenêtres du test. Le déclenchement d'une règle Wazuh n'est jamais une variable.

Deux modèles ont été comparés sur les mêmes données. La **régression logistique** combine les variables avec des poids. **Random Forest** fait voter plusieurs arbres de décision.

## 8. Hyperparamètres et seuils

Un hyperparamètre est un réglage choisi avant l'apprentissage. Nous utilisons une recherche aléatoire (`ParameterSampler`), avec 40 essais par modèle : tirer des combinaisons au hasard, puis garder la meilleure. La régression logistique est dans un pipeline avec `StandardScaler`, appris sur l'entraînement seulement. Le critère est la PR-AUC, qui résume la précision et le rappel pour tous les seuils possibles.

| Modèle | Hyperparamètres retenus | PR-AUC, validation A |
|---|---|---|
| Régression logistique | C = 1,1436, class_weight = None | 0,805 |
| Random Forest | n_estimators = 478, max_depth = 8, min_samples_leaf = 1, max_features = None, class_weight = balanced | 0,899 |

Modèle choisi : le Random Forest, avec une PR-AUC de 0,899 sur la validation A, contre 0,805 pour la régression logistique. Ces chiffres viennent de la validation et non du test. La PR-AUC, mesurée sur les données qui ont servi à choisir le modèle, est probablement optimiste.

Les deux seuils sont calibrés sur la validation B (88 fenêtres normales et 30 d'attaque), en visant au plus 5 % d'erreur de chaque côté. Sous le seuil bas, aucune alerte n'est levée. Au-dessus du seuil haut, une alerte est levée. Entre les deux, la règle Wazuh décide.

La méthode est la prédiction conforme : les seuils sont placés d'après les scores de fenêtres que le modèle n'a pas apprises [21]. Il faut au moins 19 fenêtres de chaque classe pour ce calcul.

| Seuil | Valeur | Erreur visée | Erreur observée sur le test, hors A4 |
|---|---|---|---|
| Haut | 0,46 | 5 % des fenêtres légitimes | 4,0 % (4 sur 100) |
| Bas | 0,17 | 5 % des attaques | 6,7 % (3 sur 45), au-dessus de l'objectif |

## 9. Décision finale

| Zone | Score | Décision |
|---|---|---|
| Suspecte | au-dessus du seuil haut | alerte, même sans règle Wazuh |
| Incertaine | entre les deux seuils, inclus | la règle Wazuh décide, le cas est à revoir |
| Bénigne | en dessous du seuil bas | pas d'alerte finale, même si une règle s'est déclenchée |

![Décision finale selon le score et la règle Wazuh](../schemas/decision.svg)

Le ML peut donc ajouter une bonne ou une fausse alerte, et retirer une fausse ou une bonne alerte. L'alerte Wazuh d'origine reste consultable. Si le seuil bas dépasse le seuil haut, leur milieu devient le seuil unique.

## 10. Résultats comparés

La **précision** est la part des alertes qui sont de vraies attaques. Le **rappel** est la part des attaques détectées.

**Attaques connues (A1 à A3) et activité légitime (L1 à L5)**

| Mesure | Wazuh seul | Wazuh + ML |
|---|---|---|
| Attaques détectées | 34 sur 45 | 41 sur 45 |
| Attaques manquées | 11 | 4 |
| Fausses alertes | 37 sur 100 | 9 sur 100 |
| Précision | 0,48 | 0,82 |
| Rappel | 0,76 | 0,91 |
| Cas à revoir | sans objet | 34 sur 145 |

Le score F1, qui combine précision et rappel, passe de 0,59 à 0,86. La PR-AUC du modèle sur ce groupe est de 0,92.

| Attaque | Fenêtres | Wazuh seul | Wazuh + ML |
|---|---|---|---|
| A1, liste puis lectures rapides | 12 | 12 | 11 |
| A2, exploration des droits | 20 | 9 | 17 |
| A3, plusieurs namespaces | 13 | 13 | 13 |

Le gain en détection vient donc seulement de A2.

**Attaque nouvelle (A4), absente de l'entraînement et de la calibration**

Ce groupe ne contient que des attaques. La précision et les fausses alertes sont donc sans objet.

| Mesure | Wazuh seul | Wazuh + ML |
|---|---|---|
| Attaques détectées | 4 sur 18 | 4 sur 18 |
| Attaques manquées | 14 | 14 |
| Fausses alertes | sans objet | sans objet |
| Précision | sans objet | sans objet |
| Rappel | 0,22 | 0,22 |

## 11. Cas où les décisions diffèrent

Sur l'ensemble du test, A4 compris, les décisions diffèrent pour 43 fenêtres.

| Effet du ML | Fenêtres |
|---|---|
| Attaque gagnée | 10 (8 A2 et 2 A4) |
| Attaque perdue | 3 (1 A1 et 2 A4) |
| Fausse alerte retirée | 29 |
| Fausse alerte ajoutée | 1 |

Le ML améliore donc la décision dans 39 cas et la dégrade dans 4 cas. Trois exemples, avec les captures de Wazuh : [cas différents](14-cas-differents.md).

**Les 29 fausses alertes retirées.** Dans chaque cas, le score est sous le seuil bas : le modèle juge l'activité normale.

| Activité légitime | Règles déclenchées | Fenêtres |
|---|---|---|
| Rechargement d'une application, 10 lectures en 60 s, parfois à cheval sur deux fenêtres | R4 | 6 |
| Déploiement | R2, parfois avec R1 ou R4 | 6 |
| Sauvegarde | R1, parfois avec R2 | 6 |
| Erreur de configuration, refus répétés | R3 | 6 |
| Rotation des Secrets | R2 | 4 |
| Lecture habituelle dans un autre namespace | R2 | 1 |

Les règles regardent un seul signe à la fois. Le travail normal de ces comptes présente le même signe qu'une attaque.

**Les 10 attaques gagnées.** Aucune règle ne s'était déclenchée. Dans 7 des 8 fenêtres A2, le compte demande la liste de ses droits, une demande qu'aucune règle ne surveille. Deux de ces fenêtres contiennent aussi un refus, mais R3 en attend deux. La huitième ne contient que des lectures ordinaires, comme les deux fenêtres A4 gagnées.

**Les 3 attaques perdues.** Le modèle les juge normales, et sa décision efface l'alerte de Wazuh. Les deux fenêtres A4 viennent de `data:report-sa`, qui lit aussi un Secret d'un autre namespace dans son activité normale : l'attaque imite son habitude.

**A4 : même total, fenêtres différentes.** Wazuh seul et Wazuh + ML trouvent chacun 4 fenêtres sur 18, mais le ML en gagne 2 et en perd 2.

L'alerte d'origine reste consultable dans Wazuh : ces 3 attaques peuvent y être retrouvées.

Quatre exemples du 28 décembre, en heure UTC :

| Fenêtre | Scénario | Règles | Score | Wazuh seul | Wazuh + ML |
|---|---|---|---|---|---|
| `ops:backup-sa:2026-12-28T13:24:00Z` | A2 | aucune | 0,996 | pas d'alerte | alerte |
| `ops:deploy-sa:2026-12-28T13:36:00Z` | A1 | R1 | 0,111 | alerte | pas d'alerte |
| `ops:backup-sa:2026-12-28T13:17:00Z` | L3 | R1, R2 | 0,117 | alerte | pas d'alerte |
| `shop:web-sa:2026-12-28T13:21:00Z` | L1 | aucune | 0,894 | pas d'alerte | alerte |

1. **Attaque gagnée.** Le compte demande seulement la liste de ses propres droits. Aucune règle ne surveille cette demande. Voir la [séquence complète](../schemas/sequence.svg).
2. **Attaque perdue.** Le compte de déploiement liste les Secrets de son namespace, puis en lit quatre. Cela ressemble à un déploiement normal, qui lit aussi plusieurs Secrets.
3. **Fausse alerte retirée.** La sauvegarde liste et lit les Secrets d'un autre namespace. C'est son travail, mais les règles ne le savent pas.
4. **Fausse alerte ajoutée.** L'application lit ses Secrets huit fois en huit secondes, depuis une adresse IP nouvelle.

Ces explications décrivent les événements de chaque fenêtre. Nous n'avons pas mesuré le poids de chaque variable dans le score.

## 12. Limites

- **Activité simulée.** Les conclusions ne valent que pour les scénarios testés. C'est une évaluation de laboratoire [17], [20].
- **Attaques trop fréquentes.** Une attaque commence toutes les 45 secondes environ, bien plus que dans la réalité. La précision mesurée ne vaut pas pour un vrai cluster [18].
- **Une règle simple aurait aussi trouvé A2.** Dans notre capture, seules les attaques A2 demandent la liste de leurs droits. Une règle Wazuh sur cette demande, ajoutée à R1 à R4, aurait détecté 42 attaques connues sur 45, avec les mêmes 37 fausses alertes. Ce calcul a été fait après le test, à titre d'explication, et n'a rien changé aux réglages. L'apport le plus solide du ML est donc la baisse des fausses alertes.
- **R3 recomptée.** La capture a tourné avec X = 5. Les alertes R3 à X = 2 viennent d'un recomptage des journaux.
- **Objectif d'erreur dépassé d'un côté.** 6,7 % des attaques connues sont classées bénignes, pour 5 % visés. Cela représente 3 fenêtres sur 45.
- **Capture courte.** Deux heures au lieu des six prévues.
- **Peu de fenêtres de calibration.** 30 fenêtres d'attaque, pour un minimum de 19. Les auteurs de la méthode conseillent environ 1 000 points [21].
- **Minutes voisines liées.** Elles se ressemblent, alors que la garantie suppose des données comparables entre calibration et test. Les 5 % sont un objectif [21] et ne couvrent pas A4.
- **Même équipe pour les attaques et les règles.** Nos choix ont pu influencer les deux.
- **Composants internes de Kubernetes non audités.** Un vol de leurs jetons ne serait pas vu.

## 13. Conclusion

Le protocole compare les deux configurations sur les mêmes fenêtres, avec les mêmes étiquettes et le même comptage.

Dans les scénarios testés, le ML améliore la détection des attaques connues : 41 sur 45 au lieu de 34, avec 9 fausses alertes au lieu de 37. Son apport le plus solide est la baisse des fausses alertes, car une règle de plus aurait pu trouver les attaques gagnées.

Il a deux coûts. Il retire 3 alertes justes sur l'ensemble du test, et il n'améliore pas la détection de l'attaque lente. Les règles Wazuh restent donc utiles : elles décident des cas incertains, et leurs alertes restent consultables.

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
