# Capture des données

**Question.** Comment produire des données qui permettent une comparaison juste entre Wazuh seul et Wazuh + ML ?

**Réponse.** Un programme joue neuf scénarios en temps réel, note chaque appel, puis un contrôle compare ce journal avec ce que Wazuh a reçu.

## Protocole

| Choix | Raison | Source |
|---|---|---|
| Les attaques partent d'un jeton de compte de service déjà volé | C'est la suite connue de la compromission d'un conteneur | [22], [23] |
| Lister les Secrets compte comme un accès à leur contenu | La réponse à `list` contient les Secrets | [24] |
| Activité normale et attaques mélangées pendant toute la capture | Les deux classes doivent venir de la même période | [18] |
| Découpage dans l'ordre du temps, test à la fin | L'entraînement doit précéder le test | [18] |
| Mêmes comptes, adresses et programmes pour les deux classes | Le modèle ne doit pas reconnaître un détail de fabrication | [17] |
| Nombre d'appels et pauses tirés au hasard | Une attaque répétée à l'identique serait trop facile | [17], [19] |
| Scénarios légitimes inhabituels : déploiement, sauvegarde, rotation, erreur | Une activité anormale n'est pas forcément une attaque | [20] |
| Étiquette reliée à l'événement par `audit_id`, et non par l'heure ou l'adresse | Un étiquetage par adresse et par heure a produit des erreurs dans un jeu connu | [19] |
| Capture en temps réel | Un rejeu accéléré fausserait les règles qui comptent sur 60 secondes | choix de l'équipe |

Le détail des scénarios est dans le [README du générateur](../../services/traffic-generator/README.md).

## Déroulement

| Étape | Commande |
|---|---|
| Lancer (T14) | `python services/traffic-generator/capture.py start --minutes 120` |
| Copier le journal | `python services/traffic-generator/capture.py fetch` |
| Contrôler (T15) | `python jobs/ml-pipeline/check_capture.py data/raw/capture` |

La capture dure deux heures au lieu des six prévues, à cause du retard. Le nombre d'attaques par heure a été fixé pour garder assez de fenêtres dans la validation B.

## Ce que le contrôle vérifie

- **Rien ne manque.** Chaque appel envoyé est cherché dans Wazuh avec son `audit_id`. Une collecte ne doit pas être supposée complète [26].
- **Rien n'est perdu à la source.** Kubernetes compte les événements d'audit perdus dans `apiserver_audit_error_total` [25]. Ce compteur n'apparaît qu'à la première perte. Il était absent avant la capture et absent après : aucune perte signalée. Le journal utilise le mode par défaut, `blocking`.
- **Pas de trou.** Chaque minute doit contenir au moins un appel.
- **Assez de fenêtres pour calibrer.** Il en faut au moins 19 de chaque classe dans la validation B, voir [le calcul](../references.md#pourquoi-au-moins-19-fenêtres-par-classe).
- **Le test reste caché.** Seul son nombre de fenêtres est affiché. Ses étiquettes ne servent qu'après le gel.

## Répétition de 5 minutes

Faite le 28 décembre 2026 de 11 h 30 à 11 h 35 UTC, avec les mêmes programmes que la vraie capture. Ces données ne servent pas au modèle.

| Mesure | Résultat |
|---|---|
| Appels envoyés, sans réponse | 188, dont 0 sans réponse |
| Appels partis avec plus d'une seconde de retard | 0 |
| Appels retrouvés dans Wazuh | 188 sur 188, sans doublon |
| Délai entre l'API et Wazuh | médiane 0,9 s, 95e centile 1,9 s |
| Minutes sans appel | 0 |
| Alertes des règles R1 à R4 | 40 |
| Fenêtres calculées | 33, identiques entre Rust et Python |

Le délai compare l'horloge de l'API et celle de Wazuh, qui tournent sur la même machine.

## Capture principale

Faite le 28 décembre 2026, de 11 h 39 à 13 h 39 UTC. La partie test commence à 13 h 15. Contrôle final à 13 h 41 :

| Mesure | Résultat |
|---|---|
| Appels prévus et envoyés | 3 777 sur 3 777 |
| Appels sans réponse | 0 |
| Appels partis avec plus d'une seconde de retard | 0 |
| Appels retrouvés dans Wazuh | 3 777 sur 3 777, sans doublon |
| Délai entre l'API et Wazuh | médiane 1,0 s, 95e centile 1,9 s |
| Minutes sans appel | 0 |
| Pertes signalées par Kubernetes | aucune |

| Partie | Fenêtres légitimes | Fenêtres d'attaque | Total |
|---|---|---|---|
| Entraînement | 288 | 106 | 394 |
| Validation A | 77 | 32 | 109 |
| Validation B | 88 | 30 | 118 |
| Test | cachées jusqu'au gel | cachées jusqu'au gel | 163 |

Au total, 784 fenêtres. La validation B dépasse le minimum de 19 fenêtres de chaque classe.

## Limites

- Les attaques sont simulées et beaucoup plus fréquentes que dans la réalité. La précision mesurée ne vaut pas pour un vrai cluster, et une des trois règles de [18] n'est pas respectée.
- Une évaluation sur de l'activité simulée reste une évaluation de laboratoire [17], [20].
- Des minutes voisines se ressemblent. La garantie de 5 % est donc un objectif à vérifier sur le test, pas une promesse [21].
- Aucun de nos comptes n'a le droit `watch`, qui révèle aussi les Secrets [24]. Cet accès n'est pas testé.
- Nous avons créé à la fois les attaques et les règles. Les scénarios ont été fixés avant l'entraînement et ne changent plus.
