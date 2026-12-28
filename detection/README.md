# Détection Wazuh

Responsable : P3. Tâches : T11, T18, T23, T25.

- `rules/` : règles de référence R1 à R4 et règle ML.
- `dashboard/` : export du tableau de bord « Détection Kubernetes Secrets », créé par P3. Pour l'importer : Dashboards Management, Saved objects, Import. Sa période va du début de la capture, le 28 décembre 2026 à 11 h 39 UTC, à l'arrivée des alertes ML, à 18 h 00 UTC. La changer pour d'autres données. L'import n'a pas encore été essayé.
- `tests/` : événements qui déclenchent chaque règle, et événements qui ne la déclenchent pas. `sortie-logtest.txt` garde le résultat de `wazuh-logtest` pour ces 11 fichiers, avec les règles gelées : tous donnent la règle attendue.

X et Y sont fixés sur les données d'entraînement uniquement.
