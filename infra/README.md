# Infrastructure

Responsable : P1. Tâches : T2, T3, T5, T6 (avec P3).

- `kind/` : configuration du cluster et politique d'audit.
- `wazuh/` : déploiement Wazuh, collecte et archives.

La politique d'audit enregistre les Secrets au niveau `Metadata`, pour ne jamais journaliser leur contenu.
