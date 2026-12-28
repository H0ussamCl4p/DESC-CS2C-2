# Tableau de bord

L'application affiche les vrais résultats sur l'ordinateur qui a les données. Ailleurs, elle affiche la mention « Données fictives » : ne pas copier ces chiffres.

| Page | Contenu |
|---|---|
| Résumé | chiffres clés, alertes par minute, détection par type d'attaque, comptes de service |
| Vue 3D | architecture et événements en direct |
| Comparaison | Wazuh seul et Wazuh + ML : cas détectés, manqués, fausses alertes, précision, rappel, F1 |
| Alertes | fenêtres où la décision change, avec le journal du compte |
| Seuils | effet des deux seuils |
| Modèle | erreurs, découpage des données, modèles comparés, droits RBAC |

- Pages conçues d'abord pour le téléphone.
- Codes du cahier des charges remplacés par des noms.
- Assistant Pandoc : réponses écrites par l'équipe, rien n'est envoyé sur internet.

**Résultats affichés, sur les attaques connues**

| Mesure | Wazuh seul | Wazuh + ML |
|---|---|---|
| Attaques détectées | 34 sur 45 | 41 sur 45 |
| Fausses alertes | 37 sur 100 | 9 sur 100 |

L'attaque nouvelle, lente, n'est pas mieux détectée : 4 fenêtres sur 18 dans les deux cas. La page Alertes montre les 43 fenêtres où les deux solutions décident autrement.

**Limites observées**

- Les pages de résultats lisent des fichiers préparés à la main. Seule la vue 3D lit Wazuh en direct.
- Les seuils gelés ne changent pas, même si un autre réglage semble meilleur sur le test.

Analyse complète : [synthèse](10-synthese.md).

## Captures d'écran

Prises le 28 décembre 2026, avec les vrais résultats du test.

**Résumé**

![Résumé : 41 attaques détectées sur 45, 9 fausses alertes sur 100, alertes par minute et par type d'attaque](../images/app-resume.png)

**Comparaison**

![Comparaison : 34 attaques détectées par Wazuh seul et 41 avec le ML, 37 fausses alertes contre 9](../images/app-comparaison.png)

**Alertes**

![Alertes : 10 attaques gagnées, 29 fausses alertes évitées, 3 attaques perdues, 1 fausse alerte ajoutée](../images/app-alertes.png)

**Seuils**

![Seuils : valeurs gelées 0,17 et 0,46, et courbes selon le seuil haut](../images/app-seuils.png)

**Modèle**

![Modèle : Random Forest retenu, erreurs mesurées de 4,0 % et 6,7 % pour 5 % visés](../images/app-modele.png)

Détail : [services/comparison-app](../../services/comparison-app/README.md).
