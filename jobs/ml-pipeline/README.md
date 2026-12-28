# Pipeline ML

Responsable : P4 (étiquettes et découpage : P2). Tâches : T7, T12, T17, T19, T20, T21, T24.

Extraction, étiquettes, entraînement, calibration et évaluation. Chaque étape est un script Python qui s'exécute puis s'arrête.

- L'extraction lit `wazuh-archives-*`, pas `wazuh-alerts-*`.
- Le prétraitement est ajusté sur l'entraînement uniquement.
- `check_capture.py` compare le journal des scénarios avec Wazuh (T15). Il cache les étiquettes de la partie test et finit par `CAPTURE CORRECTE` ou la liste des problèmes. Voir [la fiche](../../docs/rapport/09-capture.md).
