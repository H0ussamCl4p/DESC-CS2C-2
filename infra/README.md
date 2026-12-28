# Infrastructure

Responsable : P1. Tâches : T2, T3, T5, T6 (avec P3).

Toute l'équipe utilise **un seul Wazuh et un seul cluster**, sur un serveur AWS. Personne d'autre n'a besoin de les installer. Le même script peut aussi tout installer sur un ordinateur, en secours.

## Pour les membres de l'équipe

1. Créer une clé SSH, si vous n'en avez pas :

```powershell
ssh-keygen -t ed25519
```

2. Envoyer au responsable du serveur le contenu du fichier `.pub` et votre adresse IPv4 publique, affichée par https://checkip.amazonaws.com. Ne jamais envoyer le fichier sans `.pub`.
3. Le responsable renvoie en privé une commande `ssh` et deux fichiers. Copier `equipe.env` à la racine du dépôt sous le nom `.env`, et `kubeconfig` dans `infra/runtime/`.
4. Lancer la commande `ssh` et garder la fenêtre ouverte. Elle n'affiche rien, c'est normal.

Ensuite :

- Wazuh : https://localhost:5601, utilisateur `equipe`, mot de passe dans `.env`. Le navigateur affiche un avertissement, car le certificat est créé par notre script.
- Extraction : `jobs/ml-pipeline/extract.py` fonctionne sans autre réglage.
- Cluster, dans chaque nouveau terminal :

```powershell
$env:KUBECONFIG = "$PWD\infra\runtime\kubeconfig"
```

Cette dernière ligne est obligatoire avant les scénarios et `rbac_snapshot.py`. Sans elle, `kubectl` utilise le cluster par défaut de votre machine, qui peut être un vrai cluster.

Le compte `equipe` lit les journaux et crée des tableaux de bord. Il ne peut ni modifier ni effacer les journaux.

## Pour le responsable du serveur

Prérequis : AWS CLI connectée à son compte, et Python.

| Besoin | Commande |
|---|---|
| Créer le serveur, ou le rallumer | `python infra/aws.py create` |
| Installer ou contrôler Wazuh et le cluster | `python infra/aws.py install` |
| Même chose, avec l'écran de Wazuh | `python infra/aws.py dashboard` |
| Ajouter un membre | `python infra/aws.py member --name khawla --key cle.pub --address 1.2.3.4` |
| Ouvrir l'accès à Wazuh pour soi | `python infra/aws.py tunnel` |
| Appliquer les règles de `detection/rules/` | `python infra/aws.py rules` |
| Autoriser sa nouvelle adresse | `python infra/aws.py access` |
| Éteindre | `python infra/aws.py stop` |
| Tout supprimer | `python infra/aws.py delete` |

Le serveur `m7i-flex.large` (2 processeurs, 8 Gio) consomme environ 0,12 dollar par heure de crédits, tant qu'il est allumé. Éteint, seul le disque est facturé. Après un arrêt, relancer `create` puis `dashboard`. L'adresse du serveur change : redonner la commande `ssh` aux membres.

## Installation sur un ordinateur

Prérequis : Docker Desktop démarré, avec au moins 5 Gio de mémoire, 15 Gio libres et Python.

```powershell
python infra/setup.py
```

Ajouter `dashboard` pour l'écran de Wazuh, `rules` pour recharger les règles, `logs`, `stop` ou `reset`. Relancer la commande est sans danger. La première fois, un peu plus de 2 Go sont téléchargés.

## Pendant la capture

- Lancer `install` avant la capture, jamais pendant : le contrôle crée de vraies demandes refusées, dans le namespace `desc-controle`. **Ce namespace doit être retiré des données.**
- Ne pas lancer `rules` pendant la capture : Wazuh redémarre.
- Les scénarios utilisent le vrai jeton de chaque compte de service, par exemple avec `kubectl create token`. L'option `--as` ne convient pas : le journal garde alors le nom de l'administrateur, et ni les règles ni les variables ne voient le compte.

## Comment les journaux circulent

1. L'API de Kubernetes écrit chaque demande dans `infra/runtime/audit/audit.log`.
2. Wazuh lit ce fichier et applique les règles.
3. Toutes les demandes vont dans `wazuh-archives-*`, et les alertes dans `wazuh-alerts-*`.
4. Wazuh lit aussi `data/processed/predictions.jsonl`, écrit par le service `detector`.

La politique d'audit reste au niveau `Metadata` : le contenu des Secrets n'est jamais journalisé. Elle ignore les composants internes de Kubernetes.

Les mesures et les choix sont dans [la fiche du rapport](../docs/rapport/07-infrastructure-partagee.md).
