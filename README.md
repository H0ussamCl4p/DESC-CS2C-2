# Détection des événements de sécurité cloud

Projet fédérateur, ENSAM Casablanca, filière Cybersécurité et Cloud Computing, 2e année, 2026-2027.

Dans Kubernetes, chaque application utilise un compte de service. Si son jeton est volé, un attaquant peut lire des Secrets : mots de passe, clés, jetons. Nous détectons ces lectures inhabituelles, puis nous mesurons ce que le machine learning (ML) ajoute aux règles Wazuh, sur les mêmes données de test.

## État actuel

| Partie | État |
|---|---|
| Cluster kind, Wazuh, collecte des journaux, accès de l'équipe | fait et testé |
| Règles Wazuh R1 à R4 | faites et testées. Seuils fixés sur l'entraînement : X = 2 refus, Y = 10 lectures en 60 s |
| Extraction, droits RBAC, variables en Rust | faits et testés |
| Application Streamlit et vue 3D | faites. Les vrais résultats s'affichent sur l'ordinateur qui a les données ; sinon, l'application montre des **données fictives** |
| Scénarios et contrôle de la capture | faits et testés sur 5 minutes |
| Capture de deux heures | faite le 28 décembre 2026 : 3 777 appels, tous retrouvés dans Wazuh |
| Tableau de bord Wazuh | exporté, avec les alertes ML et leur explication |
| Étiquettes, entraînement, seuils du modèle | faits, puis gelés avec le tag `freeze-v1`. Modèle retenu : Random Forest |
| Envoi des prédictions et règle ML 100201 | faits et testés : 163 prédictions envoyées, 54 alertes ML dans Wazuh |
| Évaluation sur le test | faite une seule fois, après le gel. Deux calculs séparés donnent les mêmes chiffres |
| Cas où les décisions diffèrent | [43 cas analysés](docs/rapport/14-cas-differents.md), dont trois avec des captures de Wazuh |
| Score chaque minute | fait. Essayé en direct sur une seule attaque : alerte ML en 49 secondes |
| Infrastructure | serveur AWS supprimé le 31 décembre 2026, après la capture et les essais. [Coût et reconstruction](docs/rapport/15-exploitation.md) |
| Haute disponibilité | [architecture proposée](docs/rapport/12-disponibilite.md), non déployée |

## Résultats

Sur les 45 fenêtres d'attaques connues et les 100 fenêtres légitimes du test :

| Mesure | Wazuh seul | Wazuh + ML |
|---|---|---|
| Attaques détectées | 34 sur 45 | 41 sur 45 |
| Attaques manquées | 11 | 4 |
| Fausses alertes | 37 sur 100 | 9 sur 100 |

L'attaque lente, absente de l'entraînement, n'est pas mieux détectée : 4 fenêtres sur 18 dans les deux cas. Analyse et limites : [synthèse](docs/rapport/10-synthese.md).

## Vue d'ensemble

![Le système complet : cluster kind et Wazuh sur un serveur, extraction, variables, modèle et Streamlit sur les ordinateurs de l'équipe](docs/schemas/pipeline.svg)

Cas d'abus, séquence d'une attaque, décision et exigences : [architecture](docs/architecture.md).

## Démarrage rapide, avec le serveur partagé

Le serveur partagé du projet a été supprimé le 31 décembre 2026. Cette partie sert si un nouveau serveur est créé. Sinon, passer à [l'installation complète](#installation-complète-depuis-zéro). Il faut Python 3.13.

**1. Préparer Python**, à la racine du dépôt :

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Sous Linux ou macOS, la deuxième ligne devient `source .venv/bin/activate`.

**2. Demander l'accès** au responsable du serveur. Il ouvre l'accès à votre adresse et envoie un lien et un fichier `equipe.env`. Copier ce fichier à la racine du dépôt et le renommer `.env`.

**3. Tester l'accès au serveur partagé.**

Attention : `infra/essai.py` génère des événements de test, dont de fausses attaques. Ne pas le lancer pendant une capture ni sans l'accord du responsable du serveur.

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

Si un ancien cluster s'appelle déjà `desc`, le script le réutilise, même s'il n'envoie pas son journal à Wazuh. Le supprimer d'abord avec `docker rm -f -v desc-control-plane`, après avoir vérifié qu'il ne sert plus.

`infra/essai.py` est réservé au serveur partagé. En local, `setup.py` fait lui-même le contrôle.

### Sur un serveur AWS

Il faut AWS CLI connectée à votre compte, `ssh` et `tar`. Le serveur est payant tant qu'il est allumé.

```powershell
python infra/aws.py create
python infra/aws.py dashboard
python infra/aws.py web
python infra/aws.py member --name membre1 --address 1.2.3.4
```

La dernière commande est à répéter pour chaque membre, avec son adresse à la place de l'exemple. Elle crée `infra/runtime/equipe.env`, à lui envoyer en privé. Arrêt et suppression : [infra/README.md](infra/README.md). Coût : [environ 2,77 $ par jour](docs/rapport/15-exploitation.md#coût).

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
python jobs/ml-pipeline/extract.py --start 2026-12-28T11:39:00Z --end 2026-12-28T13:39:00Z --rules 100101 100103 100104 100105 100107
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

**5. Étiqueter, entraîner, calibrer et donner un score au test.** Adapter la période de la dernière commande à la partie test, écrite dans `data/raw/capture/plan.json` :

```powershell
copy data/processed/features.csv data/raw/capture/features.csv
python jobs/ml-pipeline/make_labels.py data/raw/capture --features data/raw/capture/features.csv
python jobs/ml-pipeline/train.py
python jobs/ml-pipeline/recount_r3.py data/raw/events.jsonl data/raw/alerts.jsonl 2 data/processed/alerts_x2.jsonl
python jobs/ml-pipeline/score.py data/raw/capture/features.csv data/processed/alerts_x2.jsonl data/processed/model.joblib data/processed/scores.csv --start 2026-12-28T13:15:00Z --end 2026-12-28T13:39:00Z
```

`train.py` ne lit pas la partie test. Il écrit le modèle, `model.json` et `thresholds.json`. `recount_r3.py` est utile seulement parce que notre capture a tourné avec X = 5, avant le choix de X = 2. La dernière commande se lance une seule fois, après le gel.

L'évaluation est dans `jobs/ml-pipeline/evaluer_t24.py`, et ses résultats dans `data/processed/t24/`. Ce script se lance depuis un dossier qui contient `predictions.jsonl`, `labels_test.csv`, `scores.csv`, `thresholds.json` et `alerts.jsonl` (les alertes recomptées avec X = 2).

**6. Écrire et publier les prédictions.**

Le script `send.py` applique les seuils aux scores du modèle et écrit les décisions dans `data/processed/predictions.jsonl`. Sur une installation locale, Wazuh lit directement ce fichier.

```powershell
python services/detector/src/send.py data/processed/scores.csv data/processed/thresholds.json data/processed/predictions.jsonl --model-version v1
```

Pour le serveur partagé, `publish.py` les envoie ensuite. Il faut l'accès AWS, donc l'accord du responsable du serveur.

```powershell
python services/detector/src/publish.py data/processed/predictions.jsonl
```

La règle ML 100201 crée une alerte pour chaque prédiction dont la décision est `alert`.

Pour donner un score à chaque minute au lieu d'un lot, sans rien envoyer :

```powershell
python services/detector/src/watch.py
```

Options et vérification : [README du détecteur](services/detector/README.md#score-chaque-minute).

**7. Relier les prédictions aux journaux**, après l'étape 6 :

```powershell
python services/comparison-app/src/build_evidence.py data/raw/events.jsonl data/processed/alerts_x2.jsonl data/processed/predictions.jsonl data/processed/evidence.jsonl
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

| Dossier | Contenu |
|---|---|
| [`infra/`](infra/README.md) | cluster kind, Wazuh, serveur et accès |
| [`detection/`](detection/README.md) | règles Wazuh et événements de test |
| [`services/traffic-generator/`](services/traffic-generator/README.md) | scénarios et capture |
| [`services/detector/`](services/detector/README.md) | décision et écriture des prédictions |
| [`services/comparison-app/`](services/comparison-app/README.md) | application Streamlit |
| [`services/bench/`](services/bench/README.md) | mesure des moteurs de conteneurs |
| [`jobs/ml-pipeline/`](jobs/ml-pipeline/README.md) | extraction et droits RBAC, puis entraînement et évaluation |
| [`libs/features-rs/`](libs/features-rs/README.md) | calcul des variables en Rust |
| [`libs/common/`](libs/common/README.md) | code Python partagé |
| [`contracts/`](contracts/FORMATS.md) | formats communs et exemples |
| `tests/` | tests communs |
| [`data/`](data/README.md), [`models/`](models/README.md), [`results/`](results/README.md) | données, modèle, résultats |
| [`docs/`](docs/architecture.md) | architecture, [fiches du rapport](docs/rapport/README.md), [références](docs/references.md) |

## Haute disponibilité et scalabilité

La version testée tournait sur un seul serveur, avec redémarrage automatique des conteneurs. L'architecture proposée ajoute des copies dans trois zones AWS. Elle n'est pas encore déployée.

![Trois zones AWS avec des copies de Kubernetes, Wazuh et Streamlit](docs/schemas/disponibilite.svg)

| Partie | Version testée | Haute disponibilité | Scalabilité |
|---|---|---|---|
| Kubernetes | un nœud | trois nœuds de contrôle | ajouter des nœuds |
| Serveur Wazuh | un | un nœud maître et deux nœuds de travail | ajouter des nœuds de travail |
| Données Wazuh | un indexeur | trois indexeurs, données copiées | ajouter des indexeurs |
| Variables et score | un programme, par lot ou chaque minute | tâche relancée en cas d'échec | répartir les comptes entre plusieurs tâches |
| Streamlit | une copie | deux copies | ajouter des copies |

Détail, étapes et tests à faire : [haute disponibilité et scalabilité](docs/rapport/12-disponibilite.md).

## Limites

- L'activité est simulée. Les conclusions ne valent que pour les scénarios testés.
- Le ML réduit surtout les fausses alertes. Il n'aide pas contre l'attaque lente, et une règle de plus aurait pu trouver les attaques qu'il gagne.
- Les vrais résultats ne sont pas dans le dépôt : sans eux, l'application affiche des données fictives.
- Les composants internes de Kubernetes ne sont pas journalisés : un vol de leurs comptes ne serait pas vu.
