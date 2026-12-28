# Échantillon de la capture

Extrait de la capture du 28 décembre 2026, pour voir le format des données sans accès à Wazuh.

| Fichier | Contenu |
|---|---|
| `events.jsonl` | événements d'audit extraits de Wazuh, champs utiles seulement |
| `execution_log.jsonl` | lignes du journal des scénarios pour les mêmes appels |
| `labels.csv` | étiquette de chaque fenêtre |

- Une fenêtre complète par scénario, de L1 à L5 et de A1 à A3, toutes prises dans l'entraînement.
- A4 est absent, car il existe seulement dans le test.
- Les adresses IP sont remplacées par `192.0.2.1`. Les Secrets sont faux et leur contenu n'est jamais dans le journal.
- Cet extrait sert à comprendre le format, pas à entraîner ni à évaluer.
