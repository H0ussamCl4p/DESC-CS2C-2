# Solutions existantes

Sources lues le 27 décembre 2026. Ce tableau compare des fonctions documentées, pas des performances mesurées par nous.

| Solution | Ce qu'elle fait sur les accès aux Secrets | Méthode | Différence avec notre projet |
|---|---|---|---|
| [Amazon GuardDuty](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty-finding-types-eks-audit-logs.html) | Signale un accès anormal aux Secrets (`AnomalousBehavior.SecretsAccessed`) | ML : utilisateur, lieu, user-agent et namespace | Fonctionne avec EKS, le service Kubernetes d'AWS. Cette page ne donne pas de taux d'erreur |
| [Falco, plugin k8saudit](https://github.com/falcosecurity/plugins/blob/main/plugins/k8saudit/rules/k8s_audit_rules.yaml) | Signale les lectures de Secrets, réussies ou refusées | Règles | Pas de ML dans ce fichier de règles |
| [Elastic Security](https://www.elastic.co/guide/en/security/8.19/prebuilt-rule-8-19-34-kubernetes-secret-get-or-list-from-node-or-pod-service-account.html) | Signale les `get` et `list` sur les Secrets par un compte de service | Règle | La documentation prévoit des fausses alertes pour les outils légitimes, à exclure à la main |
| [Wazuh, article officiel](https://wazuh.com/blog/detecting-kubernetes-attacks-with-wazuh-2/) | Signale la liste des Secrets de tout le cluster | Règles | Même outil que nous, sans ML dans cet article |
| [Chamkar et al., 2025](https://www.mdpi.com/2624-800X/5/2/34) | Rien sur Kubernetes : alertes de postes et de réseau | Wazuh avec Random Forest et DBSCAN | Travail le plus proche pour Wazuh + ML : 97,2 % d'exactitude annoncée, avec un découpage 80/20 |
| [JANUS, 2026](https://arxiv.org/abs/2611.36899) | Détection d'intrusion dans Kubernetes, guidée par les droits RBAC | Modèle de recherche | Pas d'intégration dans Wazuh étudiée ici. Voir la référence 1 de nos références |

## Limites de la comparaison

- GuardDuty utilise déjà le ML sur ces journaux.
- Chamkar et al. ont déjà ajouté du ML à Wazuh.
- Nous n'avons pas mesuré ces solutions.

## Apport du projet

Notre recherche, courte, n'a pas trouvé de projet qui réunit ces points :

1. **Mesure.** Wazuh seul et Wazuh + ML sur les mêmes minutes et les mêmes étiquettes, résultats sans gain compris.
2. **Deux seuils calibrés.** Si le modèle hésite, la règle Wazuh décide et le cas est à vérifier.
3. **Attaque nouvelle.** Le vol lent est absent de l'entraînement et présenté à part.
4. **Droits RBAC.** Effet mesuré sur la validation, avec et sans ces variables.
5. **Ordre du temps.** Le test est plus récent que l'entraînement.
6. **Assistant local.** Il explique les résultats avec des réponses écrites par l'équipe.

Les points 1 à 5 ont été appliqués pendant la capture et le test du 28 décembre 2026. Voir la [synthèse](rapport/10-synthese.md).

## Mesure non réalisée

GuardDuty ne peut pas être testé : il demande un cluster EKS. La logique de trois règles publiques aurait pu être appliquée à nos minutes de test :

| Référence | Alerte si, dans la minute |
|---|---|
| Wazuh, article officiel | le compte liste les Secrets de tout le cluster |
| Falco | le compte lit un Secret (`get`), avec succès ou non |
| Elastic | le compte de service fait un `get` ou un `list` sur un Secret |

Ces règles devaient être écrites avant le gel, et elles ne l'ont pas été. Les ajouter après avoir vu les résultats du test serait moins rigoureux. C'est une suite possible, sur une nouvelle capture. Elle comparerait leur logique, pas les produits complets, qui se règlent et s'enrichissent.
