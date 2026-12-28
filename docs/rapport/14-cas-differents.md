# Apport du ML sur les 43 cas différents

Wazuh seul et Wazuh + ML prennent une décision différente sur 43 fenêtres du test. Une fenêtre est l'activité d'un compte pendant une minute.

| Effet du ML | Fenêtres |
|---|---|
| Fausses alertes retirées | 29 |
| Attaques gagnées | 10 |
| Attaques perdues | 3 |
| Fausse alerte ajoutée | 1 |

Le ML améliore la décision dans 39 cas et la dégrade dans 4 cas.

## Trois exemples vérifiés dans Wazuh

Heures en UTC, le 28 décembre 2026.

| Compte et minute | Activité | Règles | Score | Effet du ML |
|---|---|---|---|---|
| `ops:backup-sa`, 13:27 | sauvegarde légitime (L3) | R1, R2 | 0,09 | fausse alerte retirée |
| `ops:deploy-sa`, 13:19 | attaque, exploration des droits (A2) | aucune | 0,996 | attaque gagnée |
| `ops:deploy-sa`, 13:36 | attaque, liste puis lectures (A1) | R1 | 0,11 | attaque perdue |

### Fausse alerte retirée

La sauvegarde liste et lit des Secrets, y compris dans un autre namespace. Les règles créent cinq alertes. Le score est sous le seuil bas de 0,17.

![Cinq alertes R1 et R2 pour backup-sa à 13:27](../images/t27-sauvegarde-alertes.jpg)

![Les dix événements de backup-sa à 13:27 dans les archives](../images/t27-sauvegarde-journal.jpg)

### Attaque gagnée

Le compte demande la liste de ses droits. L'événement est dans les archives, sans aucune alerte de règle. Le score dépasse le seuil haut de 0,46.

![Aucune alerte de règle pour deploy-sa à 13:19](../images/t27-exploration-alertes.jpg)

![L'événement de deploy-sa à 13:19 dans les archives](../images/t27-exploration-journal.jpg)

### Attaque perdue

R1 détecte la liste des Secrets, mais le modèle juge l'activité normale. L'alerte d'origine reste dans Wazuh.

![Alerte R1 pour deploy-sa à 13:36](../images/t27-liste-alertes.jpg)

![La liste et les quatre lectures de deploy-sa à 13:36 dans les archives](../images/t27-liste-journal.jpg)

## Refaire la recherche

Dans Discover, choisir une période qui contient le 28 décembre 2026, puis `wazuh-alerts-*` ou `wazuh-archives-*` :

```text
data.user.username: "system:serviceaccount:ops:backup-sa" and data.requestReceivedTimestamp: 2026-12-28T13\:27*
data.user.username: "system:serviceaccount:ops:deploy-sa" and data.requestReceivedTimestamp: 2026-12-28T13\:19*
data.user.username: "system:serviceaccount:ops:deploy-sa" and data.requestReceivedTimestamp: 2026-12-28T13\:36*
```

## Interprétation

Une règle observe un signal précis. Le modèle combine douze variables. Cela peut expliquer les écarts, mais nous n'avons pas mesuré le poids de chaque variable dans ces scores.

Les règles et le ML se complètent, et chacun fait des erreurs. Ces résultats valent seulement pour les scénarios simulés.

## À l'oral

> Les règles regardent un signe à la fois, par exemple une liste de Secrets. Le modèle regarde douze informations ensemble. Il retire surtout des fausses alertes, mais il peut aussi se tromper, comme sur l'attaque de 13:36.

Si le jury demande pourquoi le modèle a manqué 13:36 :

> Cette attaque liste puis lit des Secrets, ce qui ressemble à un déploiement normal. C'est notre interprétation, nous n'avons pas mesuré l'effet de chaque variable.
