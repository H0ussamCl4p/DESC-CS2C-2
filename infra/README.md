# Infrastructure

Responsable : P1. Tâches : T2, T3, T5, T6 (avec P3).

Wazuh et le cluster Kubernetes tournent déjà sur un serveur partagé. **Vous n'avez rien à installer**, sauf Python.

## Commencer en 3 étapes

**1. Demander l'accès.** Ouvrir https://checkip.amazonaws.com et envoyer le numéro affiché au responsable du serveur (P5). Il vous renvoie un lien et un fichier `equipe.env`.

**2. Placer le fichier.** Le copier à la racine du dépôt et le renommer `.env`. Il contient des mots de passe : ne pas l'envoyer dans Git ni dans un groupe.

**3. Tester.** À la racine du dépôt :

```powershell
pip install requests
```

```powershell
python infra/essai.py
```

En une minute environ, ce test joue 7 situations dans le cluster et vérifie la réaction de Wazuh. Il doit finir par « Tout fonctionne ».

## Voir les résultats dans Wazuh

1. Ouvrir le lien reçu. Utilisateur : `equipe`. Mot de passe : la ligne `WAZUH_INDEXER_PASSWORD` du fichier `.env`.
2. La page **Discover** s'ouvre. Sinon, la choisir dans le menu.
3. Choisir la vue `wazuh-alerts-*` pour les alertes, ou `wazuh-archives-*` pour toutes les demandes.
4. Chercher le mot affiché à la fin du test, par exemple `*essai-3f9a1c*`.

| Numéro de règle | Signification |
|---|---|
| 100101 | un compte a listé les Secrets (R1) |
| 100107 | un compte a essayé de lister les Secrets, sans en avoir le droit (R1) |
| 100103 | un compte a lu un Secret d'un autre namespace (R2) |
| 100104 | un compte a reçu au moins 2 refus en 1 minute (R3) |
| 100105 | un compte a lu au moins 10 Secrets en 1 minute (R4) |

## Faire son travail

| Rôle | Quoi faire | Comment |
|---|---|---|
| P1 | relire l'installation | ce fichier, puis `infra/setup.py` |
| P2 | écrire les scénarios | partir de `infra/essai.py` : il crée un compte, prend son jeton et envoie de vraies demandes |
| P3 | tester une règle | modifier `detection/rules/`, pousser la branche, prévenir P5 qui l'applique, puis relancer `essai.py` |
| P3 | créer le tableau de bord | dans Wazuh, avec les vues `wazuh-alerts-*` et `wazuh-archives-*` |
| P4 | extraire les journaux | `python jobs/ml-pipeline/extract.py --start 2026-12-28T10:00:00Z --end 2026-12-28T11:00:00Z` |

Pour `kubectl` et `rbac_snapshot.py`, lancer d'abord `essai.py` une fois, puis dans chaque nouveau terminal :

```powershell
$env:KUBECONFIG = "$PWD\infra\runtime\kubeconfig"
```

Sans cette ligne, `kubectl` utilise le cluster par défaut de votre machine, qui peut être un vrai cluster.

## En cas de problème

| Message | Solution |
|---|---|
| Connexion impossible, ou la page ne s'ouvre pas | votre adresse a changé : refaire l'étape 1 |
| Fichier .env absent | refaire l'étape 2, à la racine du dépôt |
| 401 ou 403 | votre fichier est ancien : en demander un nouveau |
| ÉCHEC sur une ligne | relancer une fois, puis envoyer l'affichage à P5 |

## Pendant la capture

- **Ne pas lancer `essai.py`, `install`, `dashboard` ou `rules`.** Ils créent de fausses attaques ou redémarrent Wazuh.
- Retirer des données les namespaces `desc-controle`, `desc-essai` et `desc-essai-voisin`.
- Les scénarios utilisent le vrai jeton de chaque compte. L'option `--as` de `kubectl` ne convient pas : le journal garde alors un autre nom.

## Pour le responsable du serveur

Prérequis : AWS CLI connectée à son compte.

| Besoin | Commande |
|---|---|
| Créer le serveur, ou le rallumer | `python infra/aws.py create` |
| Installer Wazuh, son écran et le cluster | `python infra/aws.py dashboard` |
| Ouvrir l'accès HTTPS | `python infra/aws.py web` |
| Ajouter un membre, ou changer son adresse | `python infra/aws.py member --name p3 --address 1.2.3.4` |
| Appliquer les règles de `detection/rules/` | `python infra/aws.py rules` |
| Éteindre | `python infra/aws.py stop` |
| Tout supprimer | `python infra/aws.py delete` |

Le serveur consomme environ 0,12 dollar par heure de crédits tant qu'il est allumé. Après un arrêt, son lien change : relancer `create`, `dashboard`, `web`, puis `member` pour chacun, et renvoyer le fichier.

## Installation sur un ordinateur

Prérequis : Docker Desktop démarré, avec au moins 5 Gio de mémoire, 15 Gio libres et Python.

```powershell
python infra/setup.py
```

Ajouter `dashboard` pour l'écran de Wazuh, `rules` pour recharger les règles, `logs`, `stop` ou `reset`. Relancer la commande est sans danger. La première fois, un peu plus de 2 Go sont téléchargés.

## Comment les journaux circulent

1. L'API de Kubernetes écrit chaque demande dans `infra/runtime/audit/audit.log`.
2. Wazuh lit ce fichier et applique les règles.
3. Toutes les demandes vont dans `wazuh-archives-*`, et les alertes dans `wazuh-alerts-*`.
4. Wazuh lit aussi `data/processed/predictions.jsonl`, écrit par le service `detector`.

La politique d'audit reste au niveau `Metadata` : le contenu des Secrets n'est jamais journalisé. Elle ignore les composants internes de Kubernetes.

Les mesures et les choix sont dans [la fiche du rapport](../docs/rapport/07-infrastructure-partagee.md).
