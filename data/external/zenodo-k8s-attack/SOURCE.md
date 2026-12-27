# Source du jeu de données

- Titre : K8s Cross-Service Attack Testbed Dataset (v1.0)
- Publication : Zenodo, 4 novembre 2026
- DOI : https://doi.org/10.5281/zenodo.23939881
- Licence des données : CC BY 4.0
- Récupéré le : 27 décembre 2026

Les fichiers d'origine sont copiés sans modification. Ce fichier est le seul ajout de notre équipe.

| Fichier | Contenu |
|---|---|
| `README.md` | description des auteurs |
| `apiserver.log.gz` | 356 événements d'audit Kubernetes et 40 lignes d'un autre type |
| `windows.jsonl` | 298 fenêtres d'une minute étiquetées |
| `labels.csv` | événements programmés par les auteurs |
| `campaign.json`, `campaign_end.json` | début et fin de leur campagne |

Le reste du jeu n'est pas copié, dont `traces.jsonl.gz` (163 Mo), au-dessus de la limite de 100 Mo par fichier de GitHub.

## Usage dans notre projet

- Tester la lecture d'un vrai journal d'audit avant notre capture.
- Citer un travail proche dans la synthèse.
- Vérification externe facultative après le gel, présentée à part.

Ces données ne sont jamais mélangées à nos jeux d'entraînement, de validation ou de test.

## Limites

- Un seul compte de service applicatif : `order-sa`.
- Aucune réponse 403, donc R3 ne peut pas être testée avec ce fichier.
- 11 fenêtres de vol de jeton. Seules 7 contiennent un `list` de Secrets par `order-sa`, donc la règle R1 en manquerait 4. Aucune autre fenêtre étiquetée ne contient ce `list`.
- Notre identifiant de fenêtre et nos étiquettes ont un format différent.
