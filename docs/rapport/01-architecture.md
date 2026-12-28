# Architecture

![Parcours complet, du journal à l'alerte](../schemas/pipeline.svg)

1. Le cluster kind écrit chaque demande dans un journal d'audit.
2. Wazuh reçoit ce journal, l'archive et applique ses règles.
3. Un script Python extrait les événements.
4. Un programme Rust résume chaque minute d'activité d'un compte en une ligne de variables.
5. Le modèle donne un score, puis une décision : alerte, pas d'alerte, ou cas incertain laissé à la règle Wazuh.
6. La prédiction retourne dans Wazuh, où une règle crée l'alerte.
7. Streamlit compare Wazuh seul et Wazuh + ML sur les mêmes minutes.

![Une minute d'activité devient une ligne de variables](../schemas/fenetre.svg)

Exemple fictif, vérifié à la main.

Wazuh et le cluster sont sur un serveur partagé, décrit dans [la fiche infrastructure](07-infrastructure-partagee.md).

![Décision finale selon le score et la règle Wazuh](../schemas/decision.svg)

Les cas d'abus, la séquence d'une attaque et les exigences sont dans [docs/architecture.md](../architecture.md).
