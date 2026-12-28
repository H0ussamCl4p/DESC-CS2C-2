# Architecture

![Schéma complet : cluster kind et Wazuh sur un serveur AWS, passerelle HTTPS, extraction, variables, modèle et Streamlit sur les ordinateurs de l'équipe](schemas/pipeline.svg)

Ce qui est en pointillés reste à faire : le modèle, l'envoi des prédictions au serveur partagé et la règle ML. La lecture des prédictions par Wazuh a déjà été testée.

1. Les scénarios envoient des demandes à l'API Kubernetes avec de vrais comptes de service.
2. L'API écrit chaque demande dans un journal d'audit, que Wazuh lit. Voir [la collecte](rapport/08-collecte-des-journaux.md).
3. Wazuh applique ses règles, puis garde tous les événements et les alertes.
4. L'extraction lit Wazuh et les droits RBAC à travers la passerelle HTTPS.
5. Le programme Rust calcule une ligne de variables par compte et par minute.
6. Le modèle donnera un score et une décision. La prédiction retournera dans Wazuh, où une règle créera l'alerte.
7. Streamlit compare les deux configurations et montre l'activité en 3D.

## Échanges entre les composants

Architecture conteneurisée, orientée services. Les services partagent Wazuh comme stockage des événements.

```mermaid
flowchart LR
    traffic[traffic-generator] -->|appels API| kind[Cluster kind]
    kind -->|journaux d'audit| wazuh[Wazuh]
    wazuh -->|archives et alertes| detector[detector]
    detector -->|predictions.jsonl| wazuh
    wazuh -->|archives et alertes| ml[ml-pipeline]
    traffic -->|execution_log.jsonl| ml
    kind -->|droits RBAC| ml
    kind -->|droits RBAC| detector
    ml -->|modèle et seuils| detector
    ml -->|résultats| app[comparison-app]
    wazuh -->|alertes| app
```

## Où tourne chaque composant

![Un serveur partagé et un lien HTTPS pour l'équipe](schemas/serveur.svg)

Wazuh et le cluster kind tournent sur un seul serveur AWS. Les membres y accèdent par un lien HTTPS et gardent sur leur ordinateur l'extraction, l'entraînement et Streamlit. Pendant la capture, les scénarios tournent sur le serveur : un ordinateur éteint ne l'interrompt pas. Wazuh lit les prédictions dans un fichier du serveur. L'envoi de ce fichier depuis un ordinateur reste à écrire. Installation et accès : [infra/README.md](../infra/README.md).

| Composant | Type | Exécution |
|---|---|---|
| Wazuh | service | continue |
| Cluster kind | infrastructure | continue |
| `traffic-generator` | service | pendant la capture et la démonstration |
| `detector` | service | lancé par lot, après le gel |
| `comparison-app` | service | continue |
| `ml-pipeline` | tâche | s'exécute puis s'arrête |
| `features-rs` | programme partagé | appelé par `ml-pipeline` et `detector` |

`features-rs` n'est pas un service séparé : le même programme est copié dans les deux images, donc les calculs sont identiques à l'entraînement et à la détection.
