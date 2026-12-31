# DESC, application Streamlit

DESC signifie Détection des Événements de Sécurité Cloud, le titre du sujet.

Tâches du cahier des charges : T8, T26.

Compare les deux configurations, affiche des exemples d'alertes et montre l'effet du seuil.

| Page | État |
|---|---|
| Résumé | faite |
| Vue 3D | faite, sur les vrais événements de Wazuh |
| Comparaison, Alertes, Seuils, Modèle | faites et vérifiées avec les vrais résultats du test |

Les vrais résultats ne sont pas dans le dépôt. Sans eux, ces pages montrent des données fictives et l'indiquent. Pour les afficher : [Afficher les vrais résultats](#afficher-les-vrais-résultats). La page Alertes lit des fichiers extraits de Wazuh ; seule la vue 3D lit Wazuh en direct.

## Lancer

Depuis la racine du dépôt, après l'installation décrite dans le README principal :

```powershell
streamlit run services/comparison-app/src/app.py
```

L'application s'ouvre sur http://localhost:8501 et n'est pas accessible depuis le réseau.

## Lancer avec Docker

Depuis la racine du dépôt :

```powershell
docker compose -f services/compose.yaml up --build comparison-app
```

L'application s'ouvre aussi sur http://localhost:8501. Pour de vraies données, définir `COMPARISON_DATA` avec le chemin complet du dossier avant la commande.

Pour la vue 3D en direct, ajouter `--env-file .env` après `docker compose`. Sans accès à Wazuh, la page rejoue un essai.

Le conteneur n'a pas les droits administrateur, ses fichiers sont en lecture seule et sa mémoire est limitée à 512 Mio. Il redémarre seul après une panne. Voir [les mesures](../../docs/rapport/03-images-docker.md).

`requirements.txt` contient seulement les bibliothèques de l'application, avec les versions du fichier principal.

Pour l'ouvrir sur Internet : [application publique](../../docs/rapport/15-exploitation.md#application-publique).

## Vue 3D

La page montre l'architecture complète : région AWS, zone, centre de données, machine, cluster Kubernetes, intérieur de Wazuh, ordinateurs de l'équipe.

| Mode | Source |
|---|---|
| En direct | `wazuh-archives-*`, lu toutes les 4 secondes avec le compte `equipe` du fichier `.env` |
| Rejouer un essai | `src/replay.json`, 31 demandes d'un vrai essai du 28 décembre 2026 |

- Un point est une demande au cluster. Il devient orange si une règle Wazuh s'est déclenchée. Son trajet est ralenti, et seules les demandes de la dernière minute sont animées.
- Si Wazuh ne répond pas, la page l'écrit et passe au rejeu.
- Le mot de passe reste côté Python. Le navigateur reçoit seulement des événements simplifiés, sans adresse IP.
- Mesuré en direct : événements, alertes, prédictions reçues, délai entre la demande et Wazuh, réponse du cluster et de l'écran Wazuh.
- Écrit à la main dans `scene/src/nodes.js` : région, zone, type de machine et disque, relevés sur AWS le 28 décembre 2026. Ce serveur est supprimé depuis le 31 décembre 2026 : à corriger s'il est recréé.
- Illustration : le centre de données. AWS ne dit pas quel bâtiment abrite la machine.
- Les traits pointillés sont le trajet du ML. Un point bleu y passe seulement si une prédiction arrive dans Wazuh.

Le dessin utilise Three.js 0.188.0 (licence MIT), inclus dans `src/static/architecture.js` : rien n'est chargé depuis un autre site. Pour le modifier :

```powershell
cd services/comparison-app/scene
npm ci
npm run build
```

| Fichier de `scene/src/` | Contenu |
|---|---|
| `nodes.js` | objets, textes, trajets et vues |
| `objects.js` | formes 3D |
| `main.js` | caméra, animation et clics |

Sources sur les zones AWS : [Availability Zones](https://docs.aws.amazon.com/whitepapers/latest/aws-fault-isolation-boundaries/availability-zones.html).

## Données

Le dossier `demo/` contient des données fictives, créées par `demo/generate.py`. La page affiche alors « Données fictives ».

Pour un autre dossier, définir la variable `COMPARISON_DATA`. Il doit contenir :

| Fichier | Contenu |
|---|---|
| `labels.csv` | fenêtres de test, format 2 de `contracts/FORMATS.md` |
| `predictions.jsonl` | mêmes fenêtres, format 4 |
| `thresholds.json` | `low`, `high`, `target_error` et `fictional` |
| `evidence.jsonl` | par fenêtre : `window_id`, `rules` (R1 à R4) et `events` (`time`, `verb`, `resource`, `namespace`, `name`, `code`) |
| `model.json` | découpage des données, modèles comparés, effet des droits RBAC, taille du calibrage et `fictional` |

`train.py` écrit `thresholds.json` et `model.json` dans ce format. `evidence.jsonl` et `model.json` sont facultatifs : sans eux, la page concernée affiche le reste.

La mention « Données fictives » disparaît seulement si `fictional` vaut `false` dans `thresholds.json` et dans `model.json`.

## Afficher les vrais résultats

Après le gel et le calcul des prédictions :

```powershell
mkdir data/raw/evaluation
copy data/raw/capture/events.jsonl data/raw/evaluation/
python jobs/ml-pipeline/recount_r3.py data/raw/capture/events.jsonl data/raw/capture/alerts.jsonl 2 data/raw/evaluation/alerts.jsonl
python services/comparison-app/src/build_data.py data/processed data/raw/evaluation data/processed/app
$env:COMPARISON_DATA = "$PWD\data\processed\app"
streamlit run services/comparison-app/src/app.py
```

La capture a tourné avec X = 5. `recount_r3.py` recompte donc les alertes R3 avec X = 2, la valeur gelée.

| Dossier | Fichiers attendus |
|---|---|
| `data/processed` | `labels_test.csv` et `split.csv`, écrits par `make_labels.py`, `predictions.jsonl`, `thresholds.json`, `model.json` |
| `data/raw/evaluation` | `events.jsonl`, `alerts.jsonl` |

`labels_test.csv` reste privé jusqu'au gel. Le programme crée aussi `evidence.jsonl`. Il n'écrit rien si :

- une fenêtre de test n'a pas d'étiquette ou de prédiction, ou l'inverse ;
- une décision ne correspond pas aux seuils ;
- `baseline_hit` ne correspond pas aux alertes Wazuh ;
- `thresholds.json` ou `model.json` ne contient pas `"fictional": false`.

Lancé le 28 décembre 2026 avec les 163 fenêtres du test et les prédictions du modèle gelé. Les mêmes chiffres sont obtenus avec `jobs/ml-pipeline/evaluer_t24.py`.

## Créer `evidence.jsonl` seul

`src/build_evidence.py` relie chaque prédiction aux règles Wazuh déclenchées et aux événements d'audit d'origine :

```powershell
python services/comparison-app/src/build_evidence.py events.jsonl alerts.jsonl predictions.jsonl evidence.jsonl
```

| Entrée | Contenu |
|---|---|
| `events.jsonl` | événements d'audit d'origine, le même fichier que pour `features-rs` |
| `alerts.jsonl` | alertes écrites par `jobs/ml-pipeline/extract.py` avec `--rules 100101 100103 100104 100105 100107` : `window_id`, `audit_id` et `rule_id` |
| `predictions.jsonl` | prédictions, format 4 |

- Règles : 100101 et 100107 (list refusé) donnent R1, 100103 R2, 100104 R3 et 100105 R4. Les autres numéros sont ignorés.
- Une alerte appartient à la minute de l'événement qui l'a déclenchée, pas à l'heure de Wazuh. `extract.py` fait ce calcul.
- La sortie contient une ligne par prédiction, dans le même ordre, avec toutes les requêtes du compte pendant la minute. Le contenu des requêtes et des réponses n'est jamais copié.
- `audit_id` est ajouté à chaque requête. Pour la retrouver dans Wazuh : `data.auditID:"valeur"`.
- Une sous-ressource est écrite avec sa ressource, par exemple `pods/exec`.
- Le programme signale les désaccords, par exemple si `baseline_hit` ne correspond pas aux règles trouvées, mais ne corrige rien. Si une prédiction ou une alerte R1 à R4 est inutilisable, il n'écrit rien.

La page Alertes montre au plus 20 requêtes par minute : d'abord celles sur les Secrets et les refus, puis les autres, affichées dans l'ordre du temps.

## Code

| Fichier de `src/` | Rôle |
|---|---|
| `app.py` | démarrage, navigation et lecture des données |
| `home.py`, `compare.py`, `alerts.py`, `thresholds.py`, `model.py` | une page par fichier |
| `twin.py`, `live.py`, `loader.js`, `architecture.css` | vue 3D : page, lecture de Wazuh, chargement et apparence |
| `chat.py`, `assistant.py` | fenêtre de Pandoc, reconnaissance des questions |
| `comparison.py` | calculs, sans Streamlit |
| `build_data.py`, `build_evidence.py` | préparation des vrais résultats, à lancer à la main |
| `ui.py`, `style.css` | éléments partagés et apparence |

## Calculs

- Une fenêtre compte une seule fois, même avec plusieurs alertes.
- Règles Wazuh : alerte si `baseline_hit` vaut `"true"`. Wazuh + ML : alerte si `decision` vaut `alert`.
- Précision : attaques détectées / alertes. Rappel : attaques détectées / attaques.
- Page Résumé : attaques connues et activité normale. Seul le graphique par type d'attaque ajoute l'attaque nouvelle.
- La page n'affiche pas les codes du cahier des charges. « Attaques connues » : A1 à A3 et L1 à L5. « Attaque nouvelle » : A4, absent de l'entraînement. Cette vue ne contient que des attaques, donc la précision et les fausses alertes sont sans objet.
- Page Seuils : score au-dessus du seuil haut, alerte ; entre les deux, la règle Wazuh décide ; en dessous, pas d'alerte. Si le seuil bas dépasse le haut, leur milieu devient le seuil unique. `send.py` applique la même règle. Avec nos seuils gelés, 0,17 et 0,46, ce cas ne se présente pas.
- La page refuse les fichiers dont les fenêtres sont différentes ou en double.

## Mise en page

`style.css` est écrit pour le téléphone d'abord. Les blocs `min-width` ajoutent ensuite des colonnes à 560 px, le menu latéral à 900 px et quatre blocs par ligne à 1100 px. Sur téléphone et tablette, la navigation est une barre en bas de l'écran.

## Assistant

Pandoc, moitié panda, moitié cadenas, ouvre l'assistant en bas à droite. Ses dessins sont originaux : `src/pandoc-face.svg`, et `src/pandoc.svg`, version entière non affichée. Il n'a pas de lien avec le logiciel libre Pandoc, qui convertit des documents.

L'assistant reconnaît le sujet d'une question (TF-IDF et similarité cosinus), puis affiche une réponse écrite par l'équipe avec les chiffres de la page. Le calcul est écrit en Python simple, et un test vérifie que les scores sont ceux de scikit-learn. Ce n'est pas une IA générative : il n'invente pas de réponse, n'a pas besoin de clé et n'envoie pas la question sur internet.

Il peut se tromper de sujet. Si la question est trop éloignée des sujets connus, il répond qu'il ne sait pas.

- Sujets et exemples de questions : `src/assistant.py`.
- Réponses : fonction `answer` dans `src/chat.py`.

## Tests

`tests/test_comparison.py` contient un exemple compté à la main. `tests/test_pages.py` ouvre chaque page, change les filtres et les limites, et vérifie que le journal fictif correspond aux règles. `tests/test_assistant.py` vérifie des questions avec fautes, des questions hors sujet et toutes les réponses. `tests/test_evidence.py` vérifie `build_evidence.py` et le journal de la page Alertes.
