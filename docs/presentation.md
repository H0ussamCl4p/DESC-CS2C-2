# DESC en bref

## Le projet

Dans Kubernetes, un attaquant vole le compte d'une application et lit des Secrets (mots de passe, clés). Nous mesurons si le machine learning (ML) aide Wazuh à le repérer.

## Le système complet

![Vue 3D du projet : serveur AWS, cluster Kubernetes, Wazuh, accès sécurisé et ordinateurs de l'équipe](images/app-vue-3d.png)

1. Le cluster Kubernetes écrit chaque demande dans un journal.
2. Wazuh reçoit ce journal et applique quatre règles.
3. Python extrait les événements, et Rust résume chaque minute de chaque compte.
4. Le modèle donne un score entre 0 et 1.
5. La décision retourne dans Wazuh, où une règle ML crée l'alerte.
6. Streamlit compare Wazuh seul et Wazuh + ML.

## Le résultat

Sur les attaques connues du test :

| | Wazuh seul | Wazuh + ML |
|---|---|---|
| Attaques trouvées | 34 sur 45 | **41 sur 45** |
| Fausses alertes | 37 sur 100 | **9 sur 100** |

![Page Résumé de Streamlit avec les vrais résultats](images/app-resume.png)

Le ML réduit surtout les fausses alertes. Il ne remplace pas les règles.

Les deux configurations diffèrent sur 43 minutes d'activité : le ML améliore la décision dans 39 cas et la dégrade dans 4. Trois exemples avec des captures : [cas différents](rapport/14-cas-differents.md).

Essai en direct : une attaque qu'aucune règle n'a vue a créé une alerte ML en 49 secondes. Cet essai unique n'est pas compté dans les résultats.

## Travail réalisé

| Partie | Contenu |
|---|---|
| Infrastructure | serveur AWS, cluster Kubernetes, Wazuh, accès de l'équipe |
| Données | scénarios, capture de deux heures, étiquettes |
| Wazuh | règles R1 à R4, règle ML, tableau de bord |
| Modèle | extraction, variables en Rust, entraînement, évaluation |
| Présentation des résultats | Streamlit, vue 3D, retour des prédictions dans Wazuh |

## Ce que nous allons montrer

| Ordre | À l'écran | Message |
|---|---|---|
| 1 | Une diapositive | Le compte volé et notre question |
| 2 | Vue 3D | Le trajet d'une demande jusqu'à l'alerte |
| 3 | Tableau de bord Wazuh | 3 777 appels capturés en deux heures, tous retrouvés dans Wazuh |
| 4 | Une attaque dans Wazuh | De l'alerte ML au journal d'origine |
| 5 | Streamlit : Résumé, Modèle, Alertes | Le choix du modèle et les résultats |
| 6 | Une diapositive | Les limites, la haute disponibilité et la conclusion |

**L'exemple de l'étape 4** : `ops:backup-sa` à 13 h 24 UTC. Aucune règle ne l'a vu, le modèle lui donne 0,996. Dans Wazuh, choisir toute la journée du 28 décembre 2026, puis chercher dans `wazuh-alerts-*` :

```text
rule.id:"100201" and data.window_id:"ops:backup-sa:2026-12-28T13:24:00Z"
```

Puis le journal d'origine, dans `wazuh-archives-*`, de 13 h 24 à 13 h 25 UTC :

```text
data.user.username:"system:serviceaccount:ops:backup-sa"
```

## Les questions probables

Réponses détaillées sur l'architecture, les variables, l'entraînement, les règles, l'apport du ML et les limites : [questions du jury](rapport/13-questions-jury.md).

| Question | Réponse courte |
|---|---|
| Avez-vous réglé le modèle sur le test ? | Non. Tout a été gelé avant (`freeze-v1`), et le test a été évalué une seule fois. |
| Pourquoi AWS et pas vos machines ? | Pour partager un seul Wazuh. L'installation complète a aussi réussi sur un autre PC. |
| Et si le serveur tombe en panne ? | Aujourd'hui, la collecte s'arrête. Nous proposons une [architecture à trois zones](rapport/12-disponibilite.md), pas encore déployée. |
| Le ML perd-il des attaques ? | Oui, 3 sur l'ensemble du test. L'alerte Wazuh d'origine reste consultable. |
| Et contre une attaque nouvelle ? | Pas de gain : l'attaque lente est trouvée 4 fois sur 18 dans les deux cas. |
| Une règle de plus aurait-elle suffi ? | Pour la plupart des attaques gagnées, oui. Elle n'aurait pas réduit les fausses alertes. |
| Est-ce que cela marche en direct ? | Oui, sur une attaque simulée : alerte ML en 49 secondes. Un seul essai, sans activité normale en direct. |
| Pourquoi le modèle manque-t-il certaines attaques ? | Certaines ressemblent à un déploiement normal. C'est notre interprétation : nous n'avons pas mesuré l'effet de chaque variable. |
| Les données sont-elles réelles ? | Le cluster et les journaux sont réels, les attaques sont simulées. Nos conclusions valent pour ces scénarios. |

Voir aussi : [schémas UML et SysML](architecture.md), [synthèse](rapport/10-synthese.md), [README](../README.md).
