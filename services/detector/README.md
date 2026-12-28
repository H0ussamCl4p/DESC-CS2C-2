# Détecteur

Tâches du cahier des charges : T22.

`src/send.py` applique les deux seuils aux scores du modèle et ajoute les prédictions au fichier lu par Wazuh. L'envoi se fait par lot, comme le sujet le permet. `src/watch.py` donne aussi un score [chaque minute](#score-chaque-minute).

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

`score.py` écrit `scores.csv` et `train.py` écrit `thresholds.json`. Ces deux scripts sont dans `jobs/ml-pipeline/`.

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

## Score chaque minute

`watch.py` attend la fin de chaque minute, plus 15 secondes pour l'arrivée des journaux. Il lit ensuite les événements et les alertes dans Wazuh, calcule les variables, puis applique le modèle et les seuils gelés.

```powershell
python services/detector/src/watch.py
```

Il faut le fichier `.env`, `data/raw/rbac.json`, `model.joblib` et `thresholds.json`. Ctrl+C pour arrêter.

| Option | Effet |
|---|---|
| aucune | écrit dans `data/processed/live.jsonl`, sans rien envoyer |
| `--output data/processed/predictions.jsonl` | installation locale : Wazuh lit ce fichier. À éviter dans un dossier qui contient les prédictions du test |
| `--server` | envoie aussi au serveur partagé. Réservé au responsable du serveur |
| `--history 120` | minutes relues au départ, pour connaître les adresses, les programmes et les droits déjà vus |

- Ces prédictions portent la version `v1-live`. Elles ne se mélangent pas avec les 163 prédictions du test, en version `v1`.
- Si Wazuh ne répond pas, la minute est traitée au passage suivant.
- Un compte absent de `rbac.json` est ignoré.
- Un journal qui arrive plus de 15 secondes après la fin de la minute n'est pas compté.
- Sans historique, une adresse habituelle paraît nouvelle : le score peut être trop haut au début.

**Vérification du 28 décembre 2026.** Les 24 minutes du test ont été relues dans Wazuh, une par une. Les 163 fenêtres ont les mêmes scores et les mêmes décisions que par lot. Le calcul prend 2,6 secondes par minute en général, 7,6 secondes au plus. La règle de référence diffère pour 9 fenêtres, sans changer la décision : la capture a tourné avec X = 5, et le lot utilise les alertes recomptées avec X = 2.

**Essai en direct du 28 décembre 2026, heure UTC.** Une attaque simulée sur le serveur partagé, avec `--server --history 600` :

| Heure | Événement |
|---|---|
| 21:03:32 | `shop:cart-sa` demande la liste de ses droits |
| 21:03:37 | un Secret d'un autre espace lui est refusé |
| 21:03:43 | il lit un Secret de son espace |
| 21:04:15 | score 0,98, décision `alert` |
| 21:04:21 | alerte ML 100201 dans Wazuh, 49 secondes après le début |

Aucune règle R1 à R4 ne s'est déclenchée : R3 attend deux refus.

Limites de l'essai : une seule attaque, envoyée depuis une adresse nouvelle pour ce compte, ce qui aide le modèle. Aucune activité normale n'a été essayée en direct. Une attaque au début d'une minute attend plus longtemps, car le score arrive 15 secondes après la fin de la minute.

Les variables sont calculées avec la version Python, dont les résultats sont identiques à ceux de Rust sur la capture.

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
python -m unittest tests/test_send.py tests/test_publish.py tests/test_watch.py
```
