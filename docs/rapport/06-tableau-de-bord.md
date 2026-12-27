# Tableau de bord

**État : les données affichées sont fictives. Ne pas copier de chiffre de l'application dans le rapport avant le test final.**

| Page | Question posée au lecteur |
|---|---|
| Accueil | De quoi parle le projet ? |
| Comparaison | Le ML aide-t-il à repérer une attaque ? |
| Alertes | Où le ML change-t-il la décision ? |
| Seuils | Et si on réglait l'alerte autrement ? |
| Modèle | Peut-on faire confiance au modèle ? |

**Choix de conception**

- Les pages sont conçues d'abord pour le téléphone.
- Les textes n'utilisent pas les codes internes du cahier des charges.
- L'assistant Pandoc explique les résultats avec des réponses écrites par l'équipe. Il n'invente rien et n'envoie rien sur internet.
- Chaque décision est reliée aux règles Wazuh et aux journaux d'origine.

**À ajouter après le test final** : captures d'écran, résultats réels et limites observées.

Détail : [services/comparison-app](../../services/comparison-app/README.md).
