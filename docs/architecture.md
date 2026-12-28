# Architecture

![Schéma dessiné à la main : du cluster kind à l'alerte Wazuh et à Streamlit](schemas/pipeline.svg)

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

Wazuh et le cluster kind tournent sur un seul serveur AWS. Les membres y accèdent par un lien HTTPS et gardent sur leur ordinateur l'extraction, l'entraînement et Streamlit. Le service `detector` écrit ses prédictions sur le serveur, où Wazuh les lit. Installation et accès : [infra/README.md](../infra/README.md).

| Composant | Type | Exécution |
|---|---|---|
| Wazuh | service | continue |
| Cluster kind | infrastructure | continue |
| `traffic-generator` | service | pendant la capture et la démonstration |
| `detector` | service | une fois par minute, après le gel |
| `comparison-app` | service | continue |
| `ml-pipeline` | tâche | s'exécute puis s'arrête |
| `features-rs` | programme partagé | appelé par `ml-pipeline` et `detector` |

`features-rs` n'est pas un service séparé : le même programme est copié dans les deux images, donc les calculs sont identiques à l'entraînement et à la détection.
