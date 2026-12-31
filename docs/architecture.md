# Architecture

![Schéma complet : cluster kind et Wazuh sur un serveur AWS, passerelle HTTPS, extraction, variables, modèle et Streamlit sur les ordinateurs de l'équipe](schemas/pipeline.svg)

Toute la chaîne a fonctionné : les 163 prédictions du test ont été envoyées à Wazuh, et la règle ML 100201 a créé 54 alertes. Le score peut aussi être calculé [chaque minute](../services/detector/README.md#score-chaque-minute).

1. Les scénarios envoient des demandes à l'API Kubernetes avec de vrais comptes de service.
2. L'API écrit chaque demande dans un journal d'audit, lu par Wazuh. Voir [la collecte](rapport/08-collecte-des-journaux.md).
3. Wazuh applique ses règles et garde les événements et les alertes.
4. L'extraction lit Wazuh et les droits RBAC à travers la passerelle HTTPS.
5. Le programme Rust calcule une ligne de variables par compte et par minute.
6. Le modèle donne un score et une décision. La prédiction retourne dans Wazuh, où la règle ML crée l'alerte.
7. Streamlit compare les deux configurations et montre l'activité en 3D.

## Usages et attaques

![Cas d'usage d'une application et cas d'abus d'un attaquant avec un jeton volé](schemas/cas-abus.svg)

Cas d'usage UML, avec les cas d'abus en rouge.

## Séquence d'une attaque

![Une demande de l'attaquant, son passage dans Wazuh, le score du modèle et l'alerte](schemas/sequence.svg)

Séquence UML d'une attaque du test, vue par le modèle et par aucune règle.

## Décision finale

![Score au-dessus de 0,46 : alerte. En dessous de 0,17 : pas d'alerte. Entre les deux : la règle Wazuh décide](schemas/decision.svg)

Activité UML.

## Exigences

![Chaque groupe d'exigences, sa réalisation et sa vérification](schemas/exigences.svg)

Exigences SysML. Les codes E1 à E16 viennent du cahier des charges.

## Où tourne chaque composant

![Serveur partagé et accès HTTPS](schemas/serveur.svg)

Le schéma montre l'installation utilisée du 28 au 31 décembre 2026, supprimée depuis : [état, coût et reconstruction](rapport/15-exploitation.md).

Wazuh et le cluster kind tournent sur un seul serveur AWS. Les membres y accèdent par un lien HTTPS et gardent sur leur ordinateur l'extraction, l'entraînement et Streamlit. Pendant la capture, les scénarios tournent sur le serveur : un ordinateur éteint ne l'interrompt pas. Wazuh lit les prédictions dans un fichier du serveur, envoyé par `publish.py`. Installation et accès : [infra/README.md](../infra/README.md).

| Composant | Type | Reçoit | Produit |
|---|---|---|---|
| `traffic-generator` | service, pendant la capture | plan des scénarios | appels à l'API, `execution_log.jsonl` |
| Cluster kind | infrastructure | appels | journal d'audit, droits RBAC |
| Wazuh | service | journal d'audit, `predictions.jsonl` | archives et alertes |
| `ml-pipeline` | tâche | archives, alertes, droits RBAC | modèle, seuils et scores |
| `detector` | tâche, par lot ou chaque minute | scores et seuils | `predictions.jsonl` ou `live.jsonl` |
| `comparison-app` | service | prédictions, étiquettes, alertes | tableau de bord |
| `features-rs` | programme partagé | événements, droits RBAC | `features.csv` |

`features-rs` n'est pas un service séparé. Il calcule les variables de l'entraînement et du test. Le score chaque minute utilise la version Python : sur les 163 fenêtres du test, elle donne les mêmes scores et les mêmes décisions.

## Haute disponibilité et scalabilité

![Trois zones AWS avec des copies de Kubernetes, Wazuh et Streamlit](schemas/disponibilite.svg)

Architecture proposée, non déployée. Détail : [fiche dédiée](rapport/12-disponibilite.md).
