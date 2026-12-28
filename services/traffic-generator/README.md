# Générateur de trafic

Responsable : P2. Tâches : T4, T9, T14.

Crée dix comptes, leurs droits et des faux Secrets dans notre cluster kind, puis joue les scénarios en temps réel. Tous les Secrets contiennent le mot « faux ».

## Lancer une capture

Avec le fichier `.env` de l'équipe et un accès au serveur AWS :

```powershell
python services/traffic-generator/capture.py start --minutes 120
```

La capture commence environ deux minutes plus tard. Elle tourne sur le serveur : l'ordinateur peut être éteint. Pendant la capture, personne ne lance `infra/essai.py` et personne ne change les droits.

Vérifier la capture (T15), autant de fois que nécessaire :

```powershell
python services/traffic-generator/capture.py fetch
```

```powershell
python jobs/ml-pipeline/check_capture.py data/raw/capture
```

`--name` choisit le dossier dans `data/raw/`. `stop` arrête la capture.

## Scénarios

| Code | Ce qui est joué | Piège pour la détection |
|---|---|---|
| L1 | sept applications lisent leurs Secrets, une configuration ou des pods. Parfois un rechargement de 6 à 12 lectures | peut déclencher R4 |
| L2 | un déploiement lit 2 à 9 Secrets d'un autre namespace et en modifie un | déclenche R2, parfois R1 |
| L3 | une sauvegarde liste les Secrets d'un ou deux namespaces, puis en lit 1 à 5 | déclenche R1, souvent R2 |
| L4 | une rotation lit puis modifie 2 à 6 Secrets | déclenche souvent R2 |
| L5 | une erreur de configuration répète 2 à 9 demandes refusées | peut déclencher R3 |
| A1 | liste des Secrets, puis 2 à 10 lectures rapides | cas évident |
| A2 | le compte demande ses droits, tente parfois 1 ou 2 lectures au hasard, puis lit 1 à 3 Secrets autorisés | peut ne déclencher aucune règle |
| A3 | lectures dans 2 ou 3 autres namespaces | accès parfois refusés |
| A4 | un Secret par minute pendant 6 minutes | seulement dans la partie test |

Les attaques utilisent le vrai jeton d'un des dix comptes, pendant que son activité normale continue.

## Choix pour ne pas fausser la mesure

- Une attaque sur deux part de la même adresse et du même programme que l'application. L'autre moitié utilise une adresse et un programme tirés au hasard, avec des valeurs que le trafic normal utilise aussi.
- Les applications changent parfois d'adresse ou de version, comme après un redémarrage.
- Les adresses sont réelles : le conteneur en possède 40 sur le réseau du cluster.
- Les nombres d'appels sont tirés au hasard autour des limites des règles, des deux côtés. Ils ont été choisis avant de voir un résultat du modèle et ne changent plus ensuite.
- Une attaque commence toutes les 45 secondes environ. C'est beaucoup plus que dans la réalité : il en faut assez pour calibrer les seuils. La précision mesurée ne vaut donc pas pour un vrai cluster.

## Fichiers produits

| Fichier de `data/raw/capture/` | Contenu |
|---|---|
| `plan.json` | début, fin, début de la partie test, découpage, comptes et graine du tirage |
| `execution_log.jsonl` | un appel par ligne, format 3 de `contracts/FORMATS.md` |
| `errors.jsonl` | appels sans réponse, normalement vide |
| `access.json` | jetons temporaires des comptes, valables 8 heures. Ignoré par Git, ne pas partager |

La même graine redonne exactement le même plan. Le journal contient aussi les étiquettes de la partie test : elles ne servent qu'après le gel.

## Version locale, écrite par P2

`generate.py` joue les mêmes types de scénarios sur le cluster kind d'un ordinateur, sans serveur AWS. Ses comptes, Secrets et droits sont dans `t4-comptes.yaml`. Il faut `kubectl` et l'installation locale, `python infra/setup.py` :

```powershell
$env:KUBECONFIG = "$PWD\infra\runtime\kubeconfig"
kubectl apply -f services/traffic-generator/t4-comptes.yaml
python services/traffic-generator/generate.py --minutes 120
```

- Le programme refuse tout autre cluster que `kind-desc` sur cet ordinateur. Ne pas appliquer `t4-comptes.yaml` sur le serveur partagé : des noms de comptes sont communs avec `src/environment.py`.
- Il écrit `plan.json` et `execution_log.jsonl` dans `data/raw/locale/`, avec les mêmes formats que `capture.py`. Il refuse d'écraser un journal existant : `--start` reprend une capture coupée, `--output` en commence une autre.
- Plus la capture est courte, plus les attaques sont rapprochées, de 120 à 40 secondes, pour garder assez de fenêtres dans la validation B.
- **Les données de ce projet ne viennent pas de cette version**, mais de `capture.py`. Les deux captures ne doivent pas être mélangées.
- Toutes les requêtes partent de la même adresse. La variable `new_ip` n'apporte donc presque rien ici.
- Certains comptes de cette version locale ont un droit limité à des Secrets précis (`resourceNames`). `rbac_snapshot.py` compte ce droit pour tout le namespace : à corriger avant d'utiliser ces données pour un modèle. Notre capture n'est pas concernée, car les comptes de `capture.py` n'ont pas ce type de droit.

Essai du 28 décembre 2026 : 2 minutes sur un cluster kind local, 65 appels sur 65 retrouvés dans le journal d'audit, sans erreur. Le passage par Wazuh en local n'a pas été essayé.

## Code

| Fichier | Rôle |
|---|---|
| `capture.py` | prépare le cluster, lance, récupère ou arrête |
| `generate.py`, `t4-comptes.yaml` | version locale de P2 : scénarios, puis comptes et droits |
| `src/environment.py` | namespaces, comptes, droits, faux Secrets |
| `src/schedule.py` | scénarios et plan de la capture |
| `src/play.py` | joue le plan à l'heure prévue et écrit le journal |
