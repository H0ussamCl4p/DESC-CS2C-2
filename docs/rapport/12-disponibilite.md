# Haute disponibilité et scalabilité

- **Haute disponibilité :** le service continue quand une machine tombe en panne.
- **Scalabilité :** on ajoute des machines quand l'activité augmente.

## Version actuelle

Tout tourne sur un seul serveur AWS.

| Élément | État |
|---|---|
| Conteneurs Wazuh et Streamlit | redémarrage automatique |
| Streamlit pendant une panne du moteur Docker | continue avec `live-restore`, [mesuré](04-moteurs-de-conteneurs.md) |
| Journal d'audit | gardé dans un fichier : Wazuh reprend sa lecture après un arrêt |
| Panne du serveur | arrêt de la collecte |

## Architecture proposée

![Trois zones AWS avec des copies de Kubernetes, Wazuh et Streamlit](../schemas/disponibilite.svg)

Une zone AWS est un groupe de centres de données séparé des autres. Avec trois zones, la perte d'une zone laisse deux copies.

| Partie | Copies | Effet d'une panne |
|---|---|---|
| Kubernetes | trois nœuds de contrôle, le minimum recommandé [28] | l'API répond toujours |
| Collecte | un agent Wazuh par nœud de contrôle | chaque agent lit le journal de son nœud |
| Serveur Wazuh | un nœud maître et deux nœuds de travail, derrière un répartiteur de charge [27] | les agents passent sur un autre nœud |
| Indexeur Wazuh | trois nœuds, chaque donnée copiée [27] | archives et alertes restent lisibles |
| Variables et score | une tâche Kubernetes | la tâche est relancée |
| Streamlit | deux copies, avec des données partagées | l'autre copie répond |

## Montée en charge

- **Wazuh :** ajouter des nœuds de travail pour analyser plus d'événements, et des indexeurs pour en garder plus.
- **Variables :** chaque ligne concerne un seul compte. Les comptes peuvent donc être répartis entre plusieurs tâches.
- **Marge mesurée :** le programme Rust traite 50 000 événements en 0,21 s sur notre machine de test. La capture de deux heures contient 3 777 appels.
- **Streamlit :** ajouter des copies si le nombre d'utilisateurs augmente.

## Points d'attention

- **Règles R3 et R4.** Elles comptent les événements d'un compte pendant 60 secondes. Avec plusieurs serveurs Wazuh, ces événements peuvent être séparés. Il faut les envoyer au même nœud, ou compter dans l'indexeur.
- **Prédictions.** Un envoi répété ne doit pas créer deux alertes. L'identifiant de la fenêtre sert à repérer les doublons.
- **Coût.** Trois zones demandent plusieurs serveurs. Un seul suffisait pour l'essai.

## Étapes

1. Passer l'indexeur, puis le serveur Wazuh, à trois nœuds.
2. Remplacer kind par un cluster Kubernetes à trois nœuds de contrôle.
3. Ajouter le répartiteur de charge et la deuxième copie de Streamlit.
4. Arrêter une zone pendant une capture, puis vérifier que chaque appel est dans Wazuh.
5. Multiplier le nombre d'appels et mesurer le délai d'arrivée des alertes.

**État :** architecture proposée, non déployée et non testée. Les résultats du projet viennent de la version à un serveur.
