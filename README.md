# Détection des événements de sécurité cloud

Projet fédérateur, ENSAM Casablanca, filière Cybersécurité et Cloud Computing, 2e année, 2026-2027.

Nous détectons l'accès inhabituel d'un compte de service Kubernetes à des Secrets, puis nous mesurons ce que le machine learning ajoute aux règles Wazuh sur les mêmes données de test.

**État : en construction.** Les règles Wazuh, l'extraction, le calcul des variables, l'envoi des prédictions et l'application Streamlit sont écrits. Le cluster kind et Wazuh s'installent avec une commande, et les règles, l'extraction et l'envoi d'une prédiction y ont été testés. Les scénarios, la capture, l'entraînement du modèle et la règle ML restent à ajouter.

## Organisation

| Dossier | Contenu | Responsable |
|---|---|---|
| `contracts/` | formats communs et exemples | tous |
| `infra/` | cluster kind et Wazuh | P1 |
| `services/traffic-generator/` | scénarios légitimes et attaques | P2 |
| `services/detector/` | score et envoi des prédictions | P5, P4 |
| `services/comparison-app/` | application Streamlit | P5 |
| `jobs/ml-pipeline/` | extraction, entraînement, évaluation | P4, P2 |
| `libs/features-rs/` | calcul des variables en Rust | P5 |
| `libs/common/` | code Python partagé | P4 |
| `detection/` | règles et tableau de bord Wazuh | P3 |
| `tests/` | tests communs | tous |
| `data/`, `models/`, `results/` | données, modèle, résultats | P2, P4 |
| `data/external/` | jeu public Zenodo et sa source | P2 |
| `docs/` | architecture et synthèse | P1, P4, P5 |

Voir [les fiches du rapport](docs/rapport/README.md), [l'architecture](docs/architecture.md), [les formats communs](contracts/FORMATS.md) et [les références](docs/references.md).

## Installation

Prérequis : Python 3.13, et kubectl pour les scénarios.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m unittest discover tests
```

Wazuh et le cluster kind sont partagés par toute l'équipe : suivre [infra/README.md](infra/README.md). Les étapes de la démonstration seront ajoutées quand elles auront été testées.

## Connexion à Wazuh

Copier en `.env` le fichier `equipe.env` reçu du responsable du serveur. `WAZUH_INDEXER_VERIFY=false` désactive la vérification du certificat, car celui du Wazuh de laboratoire est auto-signé. Mettre `true` avec un certificat reconnu. Ne jamais envoyer `.env` dans Git.

## Règles de travail

1. Chacun modifie son dossier. Pour un autre dossier, demander à son responsable.
2. Tout changement dans `contracts/` est annoncé à toute l'équipe.
3. Une branche courte par tâche, par exemple `p3/regles-r1-r4`, puis une relecture rapide. `main` doit toujours fonctionner.
4. Les étiquettes du test restent hors de Git jusqu'au gel. P2 les garde.
5. Le gel est marqué par le tag `freeze-v1`. Aucun réglage ensuite.
6. Aucun vrai mot de passe et aucun vrai Secret dans le dépôt.
