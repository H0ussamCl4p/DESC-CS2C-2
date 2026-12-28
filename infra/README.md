# Infrastructure

Responsable : P1. Périmètre : infrastructure Kubernetes, collecte des journaux et intégration Wazuh (T2, T3, T5, T6 avec P3).

## 1. Architecture générale

Wazuh et le cluster Kubernetes sont déjà déployés sur un serveur AWS partagé. Les membres de l'équipe utilisent cette même infrastructure.

Il existe deux possibilités :
- **Serveur partagé :** méthode recommandée pour consulter les résultats et travailler sur les données existantes. Il faut demander un accès à P5.
- **Installation locale :** réservée aux tests sur son propre ordinateur, avec Docker Desktop. Elle ne doit pas être confondue avec le serveur partagé.

## 2. Accéder au serveur partagé

### Étape 1 : demander l'accès

1. Ouvrir https://checkip.amazonaws.com.
2. Envoyer l'adresse IP affichée à P5.
3. Attendre que P5 autorise l'adresse IP et fournisse le lien HTTPS ainsi que le fichier `equipe.env`.

### Étape 2 : configurer l'accès

1. Copier `equipe.env` à la racine du dépôt.
2. Le renommer `.env`.
3. Ne jamais publier ce fichier, ses mots de passe ou ses jetons sur GitHub ou dans un dépôt partagé.

### Étape 3 : préparer Python

À la racine du dépôt, activer l'environnement virtuel puis installer les dépendances :

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Sous Windows PowerShell, l'activation est :

```powershell
.venv\Scripts\Activate.ps1
```

La préparation de l'environnement Python ne nécessite pas de redémarrer le serveur.

**Attention :** le script `infra/essai.py` génère des événements de test dans Kubernetes. Ne pas le lancer sur le serveur partagé sans autorisation de P5 et en dehors de la période de capture.

## 3. Consulter les résultats dans Wazuh

1. Ouvrir le lien HTTPS communiqué par P5.
2. Utiliser le compte `equipe`.
3. Utiliser le mot de passe correspondant à `WAZUH_INDEXER_PASSWORD` dans `.env`.
4. Ouvrir la page **Discover**.
5. Choisir l'index adapté :
   - `wazuh-alerts-*` : événements ayant déclenché une alerte ;
   - `wazuh-archives-*` : événements collectés.

Pour retrouver les événements d'un test existant, utiliser son identifiant, par exemple `essai-3f9a1c`, dans la recherche.

### Principales règles de détection

| Identifiant | Signification |
|---|---|
| 100101 | Un compte a listé les Secrets (R1). |
| 100107 | Un compte a essayé de lister les Secrets sans autorisation (R1). |
| 100103 | Un compte a lu un Secret d'un autre namespace (R2). |
| 100104 | Un compte a reçu au moins 2 refus en une minute (R3). |
| 100105 | Un compte a lu au moins 10 Secrets en une minute (R4). |
| 100201 | Le modèle ML a décidé une alerte. |

Les seuils de R3 et R4 ont été fixés sur les données d'entraînement, puis gelés avec le tag `freeze-v1`. La capture du 28 décembre a tourné avec 5 refus pour R3 : ses alertes R3 ont été recomptées avec 2 refus.

## 4. Comprendre le trajet des journaux

Le fonctionnement général est le suivant :

1. **Kubernetes API Server :** reçoit les demandes adressées au cluster.
2. **Audit Kubernetes :** enregistre les événements dans `infra/runtime/audit/audit.log`.
3. **Wazuh Manager :** lit le fichier d'audit et applique les règles de détection.
4. **Wazuh Indexer :** stocke et indexe les événements et les alertes.
5. **Wazuh Dashboard :** permet de consulter les résultats.

Le Manager surveille également `data/processed/predictions.jsonl`, qui contient les prédictions produites par le pipeline ML.

La politique d'audit utilise le niveau `Metadata` : elle enregistre les informations relatives aux requêtes, sans journaliser le contenu des Secrets.

Les détails techniques et les mesures sont présentés dans `docs/rapport/07-infrastructure-partagee.md`.

## 5. Configuration de kubectl

Pour éviter de communiquer avec un cluster Kubernetes incorrect, il faut utiliser le kubeconfig prévu pour le projet.

Après la génération du kubeconfig, sous Linux / WSL :

```bash
export KUBECONFIG="$PWD/infra/runtime/kubeconfig"
```

Sous PowerShell :

```powershell
$env:KUBECONFIG = "$PWD\infra\runtime\kubeconfig"
```

Sans cette configuration, `kubectl` peut utiliser le contexte Kubernetes par défaut de la machine.

Ne pas exécuter de commande modifiant le cluster partagé sans autorisation.

## 6. Installation locale

Cette procédure concerne uniquement un environnement local de test.

Prérequis :
- Docker Desktop démarré ;
- au moins 5 Gio de mémoire disponibles ;
- au moins 15 Gio d'espace disque libre ;
- Python installé.

Pour lancer l'installation locale :

```bash
python infra/setup.py
```

Le script accepte les commandes suivantes :

- `install` : installation sans dashboard (commande par défaut) ;
- `dashboard` : installation avec dashboard ;
- `rules` : rechargement des règles Wazuh ;
- `logs` : affichage des journaux des conteneurs ;
- `stop` : arrêt des services ;
- `reset` : réinitialisation de l'environnement local, avec confirmation.

La première installation télécharge un peu plus de 2 Go. Les commandes d'installation, de redémarrage et de réinitialisation ne doivent jamais être lancées sur le serveur partagé par un membre de l'équipe sans accord de P5.

## 7. Démonstration pour la soutenance (T28)

La démonstration doit utiliser les résultats déjà disponibles. Elle ne nécessite pas de générer de nouveaux événements ni de redémarrer l'infrastructure partagée.

1. Présenter l'architecture : serveur AWS, cluster Kubernetes et composants Wazuh.
2. Expliquer la politique d'audit Kubernetes et le niveau `Metadata`.
3. Montrer le fichier d'audit existant `audit.log`.
4. Montrer dans Wazuh les événements collectés dans `wazuh-archives-*`.
5. Montrer les alertes existantes dans `wazuh-alerts-*`.
6. Présenter quelques exemples correspondant aux règles R1 à R4.
7. Montrer les 54 alertes ML : chercher `rule.id:"100201"` dans `wazuh-alerts-*`, avec une période qui contient le 28 décembre 2026 à 18 h 00 UTC.
8. Présenter les mesures et les limites décrites dans le rapport `docs/rapport/07-infrastructure-partagee.md`.

**Important :** ne pas lancer `essai.py`, `infra/setup.py`, `infra/aws.py` ou les commandes de redémarrage pendant la capture ou la démonstration sur le serveur partagé.

## 8. Répartition des tâches

| Rôle | Responsabilité |
|---|---|
| P1 | Documentation, compréhension de l'infrastructure et aide à la validation de l'installation. |
| P2 | Scénarios de test et validation de leur fonctionnement. |
| P3 | Règles Wazuh et tableau de bord. |
| P4 | Extraction et préparation des journaux pour le pipeline ML. |
| P5 | Administration du serveur partagé et gestion des accès. |

Pour extraire une période précise de journaux, la commande documentée est :

```bash
python jobs/ml-pipeline/extract.py --start 2026-12-28T10:00:00Z --end 2026-12-28T11:00:00Z
```

Ne pas lancer cette extraction sur les données partagées sans coordination avec P4.

## 9. Précautions pendant la capture

- Ne pas lancer `essai.py` : il génère des événements artificiels dans le cluster.
- Ne pas lancer les commandes d'installation, de redémarrage ou de réinitialisation.
- Ne pas modifier les règles Wazuh directement sur le serveur.
- Ne jamais ajouter de mots de passe, jetons ou contenus de Secrets dans Git.
- Les namespaces de test `desc-controle`, `desc-essai` et `desc-essai-voisin` doivent être identifiés et exclus des données d'analyse lorsque cela est nécessaire.

## 10. Administration du serveur (P5 uniquement)

Prérequis : AWS CLI configurée avec le compte autorisé.

| Opération | Commande |
|---|---|
| Créer ou rallumer le serveur | `python infra/aws.py create` |
| Installer Wazuh, le dashboard et le cluster | `python infra/aws.py dashboard` |
| Ouvrir l'accès HTTPS | `python infra/aws.py web` |
| Ajouter un membre ou modifier son IP | `python infra/aws.py member --name p3 --address 1.2.3.4` |
| Appliquer les règles | `python infra/aws.py rules` |
| Arrêter le serveur | `python infra/aws.py stop` |
| Supprimer le serveur | `python infra/aws.py delete` |

Ces commandes sont réservées à P5. Le serveur consomme des crédits lorsqu'il est allumé. Après un arrêt, son adresse peut changer et les accès doivent être reconfigurés.

## 11. En cas de problème

| Message | Solution |
|---|---|
| Connexion impossible, ou la page ne s'ouvre pas | votre adresse a changé : l'envoyer à P5 |
| Fichier .env absent | refaire l'étape 2 de l'accès, à la racine du dépôt |
| 401 ou 403 | votre fichier est ancien : en demander un nouveau |
| ÉCHEC sur une ligne de `essai.py` | envoyer l'affichage à P5 |

## 12. Documentation complémentaire

Pour les choix techniques, les mesures, les tests et les limites de l'infrastructure, consulter :

`docs/rapport/07-infrastructure-partagee.md`
