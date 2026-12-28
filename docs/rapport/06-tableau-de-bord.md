# Tableau de bord

**État : l'application affiche les vrais résultats du test sur l'ordinateur qui a les données. Ailleurs, elle affiche des données fictives et l'indique. Ne copier un chiffre dans le rapport que si cette mention est absente.**

| Page | Question posée au lecteur |
|---|---|
| Accueil | De quoi parle le projet ? |
| Vue 3D | Par où passe une demande, du cluster à l'alerte ? |
| Comparaison | Le ML aide-t-il à repérer une attaque ? |
| Alertes | Où le ML change-t-il la décision ? |
| Seuils | Et si on réglait l'alerte autrement ? |
| Modèle | Peut-on faire confiance au modèle ? |

**Choix de conception**

- Les pages sont conçues d'abord pour le téléphone.
- Les textes n'utilisent pas les codes internes du cahier des charges.
- L'assistant Pandoc explique les résultats avec des réponses écrites par l'équipe. Il n'invente rien et n'envoie rien sur internet.
- Chaque décision est reliée aux règles Wazuh et aux journaux d'origine.

**Résultats affichés, sur les attaques connues**

| Mesure | Wazuh seul | Wazuh + ML |
|---|---|---|
| Attaques détectées | 34 sur 45 | 41 sur 45 |
| Fausses alertes | 37 sur 100 | 9 sur 100 |

L'attaque nouvelle, lente, n'est pas mieux détectée : 4 fenêtres sur 18 dans les deux cas. La page Alertes montre les 43 fenêtres où les deux solutions décident autrement.

**Limites observées**

- Les pages de résultats lisent des fichiers préparés à la main. Seule la vue 3D lit Wazuh en direct.
- La page Seuils sert à comprendre. Les seuils gelés ne changent pas, même si un autre réglage semble meilleur sur le test.

Analyse complète : [synthèse](10-synthese.md).

## Captures d'écran

Prises le 28 décembre 2026, avec les vrais résultats du test.

**1. Comparaison.** Les attaques connues, au réglage retenu.

![Page Comparaison : 34 attaques détectées par Wazuh seul et 41 avec le ML, 37 fausses alertes contre 9](../images/app-comparaison.png)

**2. Alertes.** Les 43 décisions différentes. Chaque ligne s'ouvre sur les règles, la note du modèle et le journal du compte.

![Page Alertes : 10 attaques gagnées, 29 fausses alertes évitées, 3 attaques perdues, 1 fausse alerte ajoutée](../images/app-alertes.png)

**3. Seuils.** L'effet de la limite haute sur les alertes, les fausses alertes et les attaques manquées.

![Page Seuils : limites retenues 0,17 et 0,46, et courbes selon la limite haute](../images/app-seuils.png)

**4. Modèle.** Les résultats par type d'attaque, les erreurs prévues et mesurées, et le choix du modèle.

![Page Modèle : Random Forest retenu, erreurs mesurées de 4,0 % et 6,7 % pour 5 % visés](../images/app-modele.png)

Détail : [services/comparison-app](../../services/comparison-app/README.md).
