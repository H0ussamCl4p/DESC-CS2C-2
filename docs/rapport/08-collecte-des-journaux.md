# Collecte des journaux d'audit

**Question.** Comment être sûr qu'un accès à un Secret arrive dans Wazuh, avec la bonne heure et sans montrer le contenu du Secret ?

**Réponse.** L'API Kubernetes écrit un fichier, et Wazuh le lit. Sur 62 demandes de test, dont 44 sur des Secrets, les 62 ont été retrouvées dans Wazuh, sans doublon. L'exigence E1 est remplie.

## Le trajet d'une ligne

| Étape | Ce qui se passe | Réglage |
|---|---|---|
| 1 | Un compte de service envoie une demande à l'API Kubernetes | |
| 2 | L'API vérifie les droits, répond, puis écrit une ligne JSON dans `infra/runtime/audit/audit.log` | `infra/kind/cluster.yaml` |
| 3 | La politique d'audit choisit ce qui est écrit | `infra/kind/audit-policy.yaml` |
| 4 | Wazuh voit le même dossier, en lecture seule, et lit chaque nouvelle ligne | `infra/compose.yaml`, `infra/wazuh/manager.conf` |
| 5 | Wazuh découpe le JSON en champs et applique les règles | `detection/rules/` |
| 6 | Filebeat envoie tous les événements dans `wazuh-archives-*`, et les alertes aussi dans `wazuh-alerts-*` | `infra/wazuh/archives.sh` |
| 7 | L'équipe cherche dans Wazuh, ou extrait avec Python | `jobs/ml-pipeline/extract.py` |

`infra/setup.py` crée le fichier avant de démarrer Wazuh. Sans cela, les premières lignes étaient ignorées.

## Les choix

**Un fichier plutôt qu'un webhook.** Wazuh a publié les deux méthodes : un webhook reçu sur son serveur [13], et un fichier lu par un agent [14]. Ici, le cluster et Wazuh sont sur la même machine. Wazuh lit donc le fichier directement : pas d'agent, ni de service web à installer, protéger et surveiller. Le fichier garde aussi les lignes pendant un arrêt de Wazuh. La reprise après un tel arrêt n'a pas été mesurée.

**Les archives plutôt que les alertes.** `wazuh-alerts-*` contient seulement les événements qui déclenchent une règle de niveau 3 ou plus. Le modèle doit aussi apprendre l'activité normale. Dans notre essai, 62 événements ont donné 8 alertes : avec les alertes seules, presque toute l'activité aurait été perdue.

**L'heure `requestReceivedTimestamp`.** C'est l'heure où l'API reçoit la demande. Le champ `timestamp` de Wazuh donne l'heure où Wazuh traite la ligne, un peu plus tard. Une demande reçue à la fin d'une minute pourrait donc être comptée dans la minute suivante. Dans notre échantillon, aucun des 62 événements n'a changé de minute, mais le retard observé, jusqu'à 2 s, rend ce cas possible.

**Le niveau `Metadata`.** Le journal dit qui a fait quoi, sur quel Secret, quand et avec quelle réponse. Il ne contient ni le corps de la demande, ni celui de la réponse, donc jamais la valeur du Secret. Contrôle : sur les 116 événements liés aux Secrets présents dans Wazuh au moment de la mesure, tous sont au niveau `Metadata` et aucun ne contient `requestObject` ou `responseObject`. Le nom du Secret reste visible.

**Une politique réduite.** Une politique trop large produit beaucoup d'événements inutiles et doit être testée [16]. La nôtre ignore les composants internes de Kubernetes et l'étape `RequestReceived`, pour garder une seule ligne par demande ordinaire.

**Un regroupement par compte et par minute.** Une même action laisse des lignes dispersées dans le journal, difficiles à relier [15]. Nous les regroupons donc avant l'analyse, à partir du nom du compte et de l'heure.

## Exemple réel

Lecture d'un Secret par un compte de test, le 28 décembre 2026, retrouvée dans `wazuh-archives-*`. Champs utiles seulement : les adresses et les identifiants techniques du compte sont retirés.

```json
{
  "timestamp": "2026-12-28T11:09:39.669+0000",
  "location": "/var/log/k8s-audit/audit.log",
  "rule": {"id": "100102", "level": 1},
  "data": {
    "auditID": "a76d613b-d72a-4422-93a1-35e69f262109",
    "level": "Metadata",
    "stage": "ResponseComplete",
    "requestReceivedTimestamp": "2026-12-28T11:09:38.556415Z",
    "verb": "get",
    "user": {"username": "system:serviceaccount:desc-essai:essai-354283-7"},
    "objectRef": {"resource": "secrets", "namespace": "desc-essai", "name": "faux"},
    "responseStatus": {"code": "200"}
  }
}
```

Le compte `essai-354283-7` a lu le Secret `faux`, et l'API a accepté (code 200). Wazuh a traité la ligne 1,1 s après la demande. La règle 100102 est de niveau 1 : l'événement est archivé, sans alerte.

Pour le retrouver dans Wazuh, vue `wazuh-archives-*` :

```text
data.auditID:"a76d613b-d72a-4422-93a1-35e69f262109"
```

## Mesures

Deux essais du 28 décembre 2026 sur le serveur partagé, `essai-a72091` (10 h 56 UTC) et `essai-354283` (11 h 09 UTC). Chaque essai de `infra/essai.py` envoie 31 demandes avec 7 comptes de service. Les résultats ont ensuite été relus dans Wazuh, sans rien modifier.

| Mesure | Résultat |
|---|---|
| Demandes retrouvées dans les archives | 62 sur 62 |
| Doublons, d'après `auditID` | 0 |
| Demandes sur des Secrets | 44 sur 44 |
| Alertes R1 à R4 | 8 sur 8 attendues |
| Retard minimal | 0,04 s |
| **Retard médian** | **1,00 s** |
| Retard maximal | 1,98 s |

- **Complétude** : nombre d'événements par compte dans Wazuh, comparé au nombre de demandes prévu dans `infra/essai.py`.
- **Retard** : `timestamp` moins `requestReceivedTimestamp`, pour chacun des 62 événements.

Ce retard s'arrête au traitement par Wazuh. L'alerte devient consultable plus tard : 7 à 11 s après la demande, d'après [la fiche infrastructure](07-infrastructure-partagee.md). Cette fiche donne aussi un autre contrôle de complétude, fait directement avec le fichier d'audit : 332 événements sur 332.

## Limites

- L'échantillon est petit : 62 demandes, deux essais, un seul jour et peu de trafic. Il ne garantit pas l'absence de perte pendant une longue capture, qui doit être contrôlée à part.
- Le fichier change après 200 Mo. La lecture par Wazuh pendant ce changement n'a pas été testée.
- Les comptes de `kube-system` ne sont pas journalisés. Un vol de leur jeton ne serait pas vu.
- Le journal montre l'accès, pas l'intention : une lecture normale et une attaque peuvent donner la même ligne.
- Les sources ont leurs propres limites. [13] utilise Minikube et ne traite pas les Secrets. [14] utilise des règles fixes, sans ML, et présente sa politique comme un essai. [15] regroupe les journaux mais ne détecte pas d'attaque. [16] est un retour d'expérience, sans mesure.

Les numéros entre crochets renvoient aux [références](../references.md).
