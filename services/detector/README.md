# Détecteur

Responsable : P5 (envoi), P4 (score). Tâches : T22.

`src/send.py` applique les deux seuils aux scores du modèle et ajoute les prédictions au fichier lu par Wazuh. L'envoi se fait par lot, comme le sujet le permet. Il n'y a pas de calcul automatique chaque minute.

Le 28 décembre 2026, après le gel, 163 prédictions ont été envoyées à Wazuh. Les 54 dont la décision est `alert` ont créé 54 alertes ML.

## Utiliser

```powershell
python services/detector/src/send.py scores.csv thresholds.json predictions.jsonl --model-version v1
```

| Fichier | Contenu |
|---|---|
| `scores.csv` | `window_id`, `score` entre 0 et 1, `baseline_hit` (`true` ou `false`) |
| `thresholds.json` | `low` et `high` |
| `predictions.jsonl` | sortie, format 4 de `contracts/FORMATS.md` |

`score.py` écrit `scores.csv` et `train.py` écrit `thresholds.json`. Ces deux scripts de P4 sont dans `jobs/ml-pipeline/`.

`baseline_hit` vaut `true` si une des règles 100101, 100103, 100104, 100105 ou 100107 s'est déclenchée pendant la fenêtre.

Avec Docker, placer `scores.csv` et `thresholds.json` dans `data/processed`, puis :

```powershell
docker compose -f services/compose.yaml run --rm --build detector
```

`DETECTOR_DATA` permet de choisir un autre dossier. Le conteneur n'a pas accès au réseau.

## Envoyer au serveur partagé

`send.py` écrit le fichier sur l'ordinateur. Cette commande l'ajoute au fichier du serveur, puis cherche chaque prédiction dans `wazuh-archives-*` :

```powershell
python services/detector/src/publish.py data/processed/predictions.jsonl
```

Elle est réservée au responsable du serveur : il faut AWS CLI, la clé SSH et le fichier `.env`. Elle peut être relancée sans risque, car une prédiction déjà présente n'est pas renvoyée.

## Décision

| Score | Zone | Décision |
|---|---|---|
| au-dessus de `high` | `suspicious` | `alert` |
| de `low` à `high` inclus | `uncertain` | `alert` si `baseline_hit` vaut `true`, sinon `no_alert` |
| en dessous de `low` | `benign` | `no_alert` |

Si `low` dépasse `high`, leur milieu devient le seuil unique : alerte à partir de cette valeur.

## Protections

- Tout le fichier est vérifié avant l'écriture. Une seule ligne invalide bloque l'envoi.
- Une fenêtre déjà envoyée avec la même version du modèle n'est pas renvoyée.
- Le fichier de sortie est complété, jamais réécrit, car Wazuh lit seulement les nouvelles lignes.

## Collecte dans Wazuh

Déjà réglée dans `infra/wazuh/manager.conf`. La règle ML 100201, dans `detection/rules/ml_rules.xml`, crée une alerte de niveau 12 si `decision` vaut `alert`.

```xml
<localfile>
  <log_format>json</log_format>
  <location>/var/log/desc/predictions.jsonl</location>
</localfile>
```

Depuis une alerte ML, `data.window_id` donne le compte et la minute. Chercher ensuite ce compte et cette minute dans `wazuh-archives-*`, avec `requestReceivedTimestamp`.

## Tests

```powershell
python -m unittest tests/test_send.py tests/test_publish.py
```
