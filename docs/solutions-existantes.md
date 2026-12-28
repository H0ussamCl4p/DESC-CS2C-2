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

## Ce que nous ne pouvons pas dire

- Que nous sommes les premiers à utiliser le ML sur ces journaux : GuardDuty le fait déjà.
- Que nous sommes les premiers à ajouter du ML à Wazuh : Chamkar et al. l'ont fait.
- Que nous sommes meilleurs que ces solutions : nous ne les avons pas mesurées.

## Ce qui distingue notre projet

Aucun point n'est nouveau seul. C'est leur réunion, dans un projet libre et reproductible, qui fait notre apport. Nous n'avons pas trouvé d'équivalent, mais notre recherche était courte.

1. **Une question mesurée.** Wazuh seul et Wazuh + ML sont jugés sur les mêmes minutes, avec les mêmes étiquettes. Les résultats sans gain sont publiés aussi : le ML n'aide pas contre l'attaque lente.
2. **Un modèle qui peut hésiter.** Deux seuils calibrés : si le modèle n'est pas sûr, la règle Wazuh décide et le cas est à vérifier.
3. **Une attaque nouvelle.** Le vol lent est absent de l'entraînement et présenté à part.
4. **Les droits RBAC.** Leur effet est mesuré sur la validation, avec et sans ces variables.
5. **Un ordre du temps respecté.** Le modèle est testé sur des données plus récentes que celles de l'entraînement.
6. **Une page lisible par tous.** Un assistant local explique les résultats sans inventer de réponse.

Les points 1 à 5 ont été appliqués pendant la capture et le test du 28 décembre 2026. Voir la [synthèse](rapport/10-synthese.md).

## Mesure non réalisée

GuardDuty ne peut pas être testé : il demande un cluster EKS. La logique de trois règles publiques aurait pu être appliquée à nos minutes de test :

| Référence | Alerte si, dans la minute |
|---|---|
| Wazuh, article officiel | le compte liste les Secrets de tout le cluster |
| Falco | le compte lit un Secret (`get`), avec succès ou non |
| Elastic | le compte de service fait un `get` ou un `list` sur un Secret |

Ces règles devaient être écrites avant le gel, et elles ne l'ont pas été. Les ajouter après avoir vu les résultats du test serait moins rigoureux. C'est une suite possible, sur une nouvelle capture. Elle comparerait leur logique, pas les produits complets, qui se règlent et s'enrichissent.
