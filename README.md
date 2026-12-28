# Détection des événements de sécurité cloud

Projet fédérateur, ENSAM Casablanca, filière Cybersécurité et Cloud Computing, 2e année, 2026-2027.

Dans Kubernetes, chaque application utilise un compte de service. Si son jeton est volé, un attaquant peut lire des Secrets : mots de passe, clés, jetons. Nous détectons ces lectures inhabituelles, puis nous mesurons ce que le machine learning (ML) ajoute aux règles Wazuh, sur les mêmes données de test.

## État actuel

| Partie | État |
|---|---|
| Cluster kind, Wazuh, collecte des journaux, accès de l'équipe | fait et testé |
| Règles Wazuh R1 à R4 | faites et testées. Seuils provisoires, à fixer sur les données d'entraînement |
| Extraction, droits RBAC, variables en Rust | faits et testés |
| Application Streamlit et vue 3D | faites. La comparaison utilise des **données fictives** |
| Scénarios et contrôle de la capture | faits et testés sur 5 minutes |
| Capture de deux heures | faite le 28 décembre 2026 : 3 777 appels, tous retrouvés dans Wazuh |
| Tableau de bord Wazuh | fait par P3 et exporté. Le graphique des alertes ML est à venir |
| Étiquettes, entraînement, seuils du modèle | à venir |
| Scripts de génération et de publication des prédictions | présents, chaîne complète à valider |
| Règle Wazuh ML et validation de son fonctionnement | à venir |
| Résultats | à venir |

## Vue d'ensemble

![Le système complet : cluster kind et Wazuh sur un serveur, extraction, variables, modèle et Streamlit sur les ordinateurs de l'équipe](docs/schemas/pipeline.svg)

Le détail est dans [l'architecture](docs/architecture.md).

## Démarrage rapide, avec le serveur partagé

Wazuh et le cluster sont déjà en ligne. Il faut Python 3.13, et rien d'autre pour commencer.

**1. Préparer Python**, à la racine du dépôt :

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Sous Linux ou macOS, la deuxième ligne devient `source .venv/bin/activate`.

**2. Demander l'accès** au responsable du serveur (P5). Il ouvre l'accès à votre adresse et envoie un lien et un fichier `equipe.env`. Copier ce fichier à la racine du dépôt et le renommer `.env`.

**3. Tester l'accès au serveur partagé.**

Attention : `infra/essai.py` génère des événements de test,
dont de fausses attaques. Ne pas le lancer pendant une capture
ni sans l'accord explicite de P5.

```powershell
python infra/essai.py
```

L'affichage doit finir par « Tout fonctionne ». L'écran de Wazuh, les numéros des règles et les pannes courantes sont expliqués dans [infra/README.md](infra/README.md).

## Installation complète, depuis zéro

Préparer d'abord Python, comme à l'étape 1 ci-dessus. Choisir ensuite une des deux solutions.

### Sur un ordinateur

Il faut Docker Desktop démarré, avec au moins 5 Gio de mémoire, et 15 Gio libres sur le disque.

```powershell
python infra/setup.py dashboard
```

Cette commande crée les mots de passe dans `.env`, démarre Wazuh et le cluster, puis vérifie qu'une demande arrive bien dans Wazuh. L'écran est sur https://localhost:5601, avec l'utilisateur `admin` et le mot de passe `WAZUH_INDEXER_PASSWORD` du fichier `.env`. Le navigateur signale un certificat inconnu : c'est normal en local.

`infra/essai.py` est réservé au serveur partagé. En local, `setup.py` fait lui-même le contrôle.

### Sur un serveur AWS

Il faut AWS CLI connectée à votre compte, `ssh` et `tar`. Le serveur est payant tant qu'il est allumé.

```powershell
python infra/aws.py create
python infra/aws.py dashboard
python infra/aws.py web
python infra/aws.py member --name p3 --address 1.2.3.4
```

La dernière commande est à répéter pour chaque membre, avec son adresse à la place de l'exemple. Elle crée `infra/runtime/equipe.env`, à lui envoyer en privé. Arrêt, coût et suppression : [infra/README.md](infra/README.md).

## Refaire chaque étape

Toutes les commandes se lancent à la racine du dépôt. Les heures sont en UTC.

**1. Capturer l'activité.** Réservé au responsable du serveur, avec AWS CLI :

```powershell
python services/traffic-generator/capture.py start --minutes 120 --name capture
python services/traffic-generator/capture.py fetch --name capture
python jobs/ml-pipeline/check_capture.py data/raw/capture
```

La première commande lance les scénarios, la deuxième copie leur journal, la troisième contrôle la capture dans Wazuh.

**2. Enregistrer les droits RBAC.** Il faut `kubectl` :

```powershell
$env:KUBECONFIG = "$PWD\infra\runtime\kubeconfig"
python jobs/ml-pipeline/rbac_snapshot.py
```

Ce fichier `kubeconfig` est créé par `essai.py` ou `setup.py`. Sans la première ligne, `kubectl` utilise un autre cluster.

**3. Extraire les événements et les alertes de référence.** Adapter la période :

```powershell
python jobs/ml-pipeline/extract.py --start 2026-12-28T11:09:00Z --end 2026-12-28T11:10:00Z --rules 100101 100103 100104 100105 100107
```

Résultat : `data/raw/events.jsonl` et `data/raw/alerts.jsonl`. Sans accès à Wazuh, essayer avec le jeu public :

```powershell
python jobs/ml-pipeline/extract.py --from-file data/external/zenodo-k8s-attack/apiserver.log.gz --start 2026-11-03T00:00:00Z --end 2026-11-05T00:00:00Z
```

**4. Calculer les variables**, avec Docker :

```powershell
docker build -t desc/features-rs libs/features-rs
docker run --rm -v "${PWD}/data:/data" desc/features-rs /data/raw/events.jsonl /data/raw/rbac.json /data/processed/features.csv
```

Sans Docker, la version Python donne le même résultat sur l'exemple vérifié à la main :

```powershell
python libs/common/features.py data/raw/events.jsonl data/raw/rbac.json data/processed/features.csv
```

**5. Étiqueter, entraîner, calibrer et évaluer : à venir.** Ces scripts n'existent pas encore. Ils devront produire `scores.csv` et `thresholds.json`.

**6. Écrire et publier les prédictions.**

Le script `send.py` utilise les scores et les seuils du modèle
pour générer les prédictions au format JSONL.
Il écrit le résultat dans `data/processed/predictions.jsonl`.

Sur une installation locale, Wazuh peut lire directement ce fichier.

```powershell
python services/detector/src/send.py data/processed/scores.csv data/processed/thresholds.json
```

Pour envoyer les prédictions vers le serveur partagé, le script
`publish.py` est utilisé. Cette opération nécessite l'accord de P5.

```powershell
python services/detector/src/publish.py data/processed/predictions.jsonl
```

La règle Wazuh ML et la validation complète de cette chaîne restent à faire.

**7. Relier les prédictions aux journaux**, après l'étape 6 :

```powershell
python services/comparison-app/src/build_evidence.py data/raw/events.jsonl data/raw/alerts.jsonl data/processed/predictions.jsonl data/processed/evidence.jsonl
```

**8. Ouvrir l'application :**

```powershell
streamlit run services/comparison-app/src/app.py
```

Elle s'ouvre sur http://localhost:8501 avec des données fictives. Pour de vraies données ou pour Docker, voir [son README](services/comparison-app/README.md).

## Tests

```powershell
python -m unittest discover tests
```

Ces tests ne demandent ni Docker, ni accès à Wazuh. La construction de l'image Rust, à l'étape 4, lance aussi son propre test.

## Contenu des dossiers

| Dossier | Contenu | Responsable |
|---|---|---|
| [`infra/`](infra/README.md) | cluster kind, Wazuh, serveur et accès | P1 |
| [`detection/`](detection/README.md) | règles Wazuh et événements de test | P3 |
| [`services/traffic-generator/`](services/traffic-generator/README.md) | scénarios et capture | P2 |
| [`services/detector/`](services/detector/README.md) | décision et écriture des prédictions | P5, P4 |
| [`services/comparison-app/`](services/comparison-app/README.md) | application Streamlit | P5 |
| [`services/bench/`](services/bench/README.md) | mesure des moteurs de conteneurs | P5 |
| [`jobs/ml-pipeline/`](jobs/ml-pipeline/README.md) | extraction et droits RBAC, puis entraînement et évaluation | P4, P2 |
| [`libs/features-rs/`](libs/features-rs/README.md) | calcul des variables en Rust | P5 |
| [`libs/common/`](libs/common/README.md) | code Python partagé | P4 |
| [`contracts/`](contracts/FORMATS.md) | formats communs et exemples | tous |
| `tests/` | tests communs | tous |
| [`data/`](data/README.md), [`models/`](models/README.md), [`results/`](results/README.md) | données, modèle, résultats | P2, P4 |
| [`docs/`](docs/architecture.md) | architecture, [fiches du rapport](docs/rapport/README.md), [références](docs/references.md) | P1, P4, P5 |

## Limites

- L'activité est simulée. Les conclusions ne vaudront que pour les scénarios testés.
- Aucun résultat ne permet encore de dire si le ML aide. Les chiffres affichés dans la comparaison sont fictifs.
- Tout est sur un seul serveur : s'il s'arrête, la collecte s'arrête.
- Les composants internes de Kubernetes ne sont pas journalisés : un vol de leurs comptes ne serait pas vu.

## Règles de travail

1. Chacun modifie son dossier. Pour un autre dossier, demander à son responsable.
2. Tout changement dans `contracts/` est annoncé à toute l'équipe.
3. Une branche courte par tâche, par exemple `p3/regles-r1-r4`, puis une relecture rapide. `main` doit toujours fonctionner.
4. Les étiquettes du test restent hors de Git jusqu'au gel. P2 les garde.
5. Le gel est marqué par le tag `freeze-v1`. Aucun réglage ensuite.
6. Aucun vrai mot de passe et aucun vrai Secret dans le dépôt. Ne jamais envoyer `.env` dans Git.
