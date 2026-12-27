# Détecteur

Responsable : P5 (envoi), P4 (score). Tâches : T22.

Chaque minute : extraction, calcul des variables, score, décision, envoi.

- Entrées : index Wazuh, modèle et seuils gelés.
- Sortie : `predictions.jsonl`, lu par Wazuh.
- Ne pas le lancer sur la période de test avant le gel.
