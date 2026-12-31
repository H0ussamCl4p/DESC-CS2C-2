# Questions du jury

## 1. Quels sont les composants, et comment circulent les données ?

![Architecture complète](../schemas/pipeline.svg)

| Étape | Composant | Entrée | Sortie |
|---|---|---|---|
| 1 | Cluster Kubernetes (kind) | demandes des comptes de service | journal d'audit |
| 2 | Wazuh | journal d'audit | archives et alertes R1 à R4 |
| 3 | `extract.py`, en Python | archives et alertes | événements en JSON |
| 4 | `features-rs`, en Rust | événements et droits RBAC | une ligne par compte et par minute |
| 5 | Random Forest, `score.py` | variables | score entre 0 et 1 |
| 6 | `send.py` et `publish.py` | score, seuils, règle déclenchée ou non | prédictions en JSON |
| 7 | Wazuh, règle ML | prédictions | alerte ML |
| 8 | Streamlit | prédictions, alertes, étiquettes | comparaison |

Les étapes 1, 2 et 7 tournent sur le serveur AWS. Les autres tournent sur un ordinateur de l'équipe, à travers un accès HTTPS. Pour le test, le score a été calculé par lot. Le programme `watch.py` le calcule aussi chaque minute : lors d'un essai en direct, l'alerte ML est arrivée 49 secondes après le début de l'attaque.

**Réponse courte :** Kubernetes écrit un journal, Wazuh le collecte, nous le résumons par compte et par minute, le modèle donne un score, et la décision retourne dans Wazuh.

## 2. Comment avez-vous choisi et construit les variables ?

Unité d'analyse : un compte de service pendant une minute. Une seule ligne de journal ne suffit pas, car une lecture normale et une attaque peuvent s'écrire de la même façon.

Nous sommes partis des attaques possibles, puis nous avons cherché leur trace dans le journal.

| Comportement recherché | Variables |
|---|---|
| Vol en masse | `n_requests`, `n_secret_reads`, `n_secret_lists`, `n_distinct_secrets` |
| Vol dans plusieurs espaces | `n_distinct_namespaces` |
| Exploration des droits | `n_403`, `ratio_403` |
| Jeton utilisé ailleurs | `new_ip`, `new_user_agent` |
| Droit rarement utilisé | `rbac_sensitive_held`, `rbac_share_used`, `rbac_first_use` |

Construction :

1. Garder les demandes terminées des comptes étudiés, sans doublon.
2. Les grouper par compte et par minute, avec l'heure de réception par l'API.
3. Calculer les douze variables.

Précautions :

- Le déclenchement d'une règle Wazuh n'est pas une variable. Le modèle ne recopie donc pas les règles.
- `new_ip`, `new_user_agent` et `rbac_first_use` ne regardent que le passé.
- Le programme Rust calcule les variables de l'entraînement et du test. Le score chaque minute utilise la version Python, qui donne les mêmes scores sur les 163 fenêtres du test.
- L'apport des droits RBAC a été mesuré : sur la validation A, la PR-AUC du Random Forest passe de 0,837 à 0,899.

**Réponse courte :** douze variables, choisies d'après les attaques étudiées, calculées par compte et par minute.

## 3. Comment avez-vous entraîné, optimisé et testé les modèles ?

| Partie, dans l'ordre du temps | Part | Rôle |
|---|---|---|
| Entraînement | 50 % | apprendre |
| Validation A | 15 % | choisir le modèle et ses réglages |
| Validation B | 15 % | calibrer les deux seuils |
| Test | 20 % | évaluer une seule fois |

**Modèles.** Une régression logistique, simple, et un Random Forest, qui combine plusieurs arbres de décision.

**Pipeline.** La régression logistique est dans un pipeline scikit-learn : `StandardScaler`, puis le modèle. La mise à l'échelle est donc apprise sur l'entraînement seulement. Le Random Forest n'en a pas besoin.

**Optimisation.** Recherche aléatoire avec `ParameterSampler`, 40 essais par modèle.

| Pourquoi pas | Raison |
|---|---|
| `GridSearchCV` | Il teste toutes les combinaisons d'une grille. Avec cinq réglages pour le Random Forest, la grille devient vite très grande. La recherche aléatoire fixe le nombre d'essais. |
| Validation croisée mélangée | Elle ferait apprendre le modèle sur des minutes plus récentes que celles de la validation. |

**Critère.** La PR-AUC, adaptée quand les attaques sont moins nombreuses que l'activité normale.

| Modèle | PR-AUC, validation A | Réglages |
|---|---|---|
| Régression logistique | 0,805 | C = 1,14 |
| **Random Forest, retenu** | **0,899** | 478 arbres, profondeur 8, classes équilibrées |

**Seuils.** 0,17 et 0,46, calculés par prédiction conforme sur la validation B, avec un objectif de 5 % d'erreur de chaque côté.

**Test.** Modèle, seuils et règles gelés avec le tag `freeze-v1`, puis une seule évaluation. Erreurs observées : 4,0 % des fenêtres normales et 6,7 % des attaques connues. Le second objectif n'est pas atteint.

**Réponse courte :** découpage dans l'ordre du temps, recherche aléatoire de 40 essais par modèle, choix sur la PR-AUC, puis un seul test après le gel.

## 4. Comment fonctionnent les règles Wazuh classiques et la règle ML ?

**Règles classiques.** Elles lisent directement le journal d'audit.

| Règle | Condition | Type |
|---|---|---|
| R1 | liste des Secrets, même refusée | un événement |
| R2 | Secret lu hors de l'espace du compte | un événement |
| R3 | au moins 2 refus en 60 s | compteur |
| R4 | au moins 10 lectures de Secrets en 60 s | compteur |

Les limites 2 et 10 ont été fixées sur l'entraînement.

**Règle ML.** Elle lit les prédictions. Exemple du test, avec le score arrondi et sans l'heure d'envoi :

```json
{"source_app":"k8s-ml","window_id":"ops:backup-sa:2026-12-28T13:24:00Z","score":0.996,"zone":"suspicious","baseline_hit":"false","decision":"alert","model_version":"v1"}
```

La règle 100201 crée une alerte quand `decision` vaut `alert`. Elle ne compare pas le score : la décision est déjà prise par `send.py`.

![Décision finale](../schemas/decision.svg)

- Score au-dessus de 0,46 : alerte, même si aucune règle ne s'est déclenchée.
- Score entre 0,17 et 0,46 : la règle classique décide, et le cas est à vérifier.
- Score en dessous de 0,17 : pas d'alerte finale. L'alerte d'origine reste dans Wazuh.

Sur le test, 163 prédictions ont été envoyées et 54 alertes ML créées.

**Réponse courte :** une règle classique cherche un signe précis. La règle ML utilise une décision prise sur toute la minute.

## 5. Quelle est la valeur ajoutée du ML ?

| Attaques connues du test | Wazuh seul | Wazuh + ML |
|---|---|---|
| Attaques détectées | 34 sur 45 | **41 sur 45** |
| Fausses alertes | 37 sur 100 | **9 sur 100** |
| Précision | 0,48 | **0,82** |
| Rappel | 0,76 | **0,91** |

- **Fausses alertes :** le ML reconnaît des activités normales, comme une sauvegarde ou un déploiement, qui déclenchent les règles.
- **Détection :** le gain vient de l'exploration des droits, avec 17 attaques trouvées sur 20 au lieu de 9.
- **Coût, sur tout le test :** 3 attaques trouvées par les règles sont perdues (1 connue et 2 lentes), et 1 fausse alerte est ajoutée.
- **Attaque nouvelle :** aucun gain, 4 sur 18 dans les deux cas.

Une règle simple de plus aurait trouvé la plupart des attaques gagnées. Le gain le plus solide est donc la baisse des fausses alertes.

**Réponse courte :** environ quatre fois moins de fausses alertes et plus d'attaques connues trouvées, sans remplacer les règles.

## 6. Quelles sont les limites et les améliorations possibles ?

| Limite | Amélioration proposée |
|---|---|
| Activité simulée, attaques plus fréquentes que dans la réalité | capturer l'activité d'un vrai cluster de test pendant plusieurs jours |
| Deux heures de capture, 30 attaques pour la calibration | capture plus longue, puis nouvelle calibration |
| Attaque lente peu détectée | ajouter des variables sur une heure ou une journée |
| 3 attaques perdues | montrer à un analyste les alertes de règles annulées par le ML |
| Demande de liste des droits non surveillée | ajouter une règle Wazuh sur cette demande |
| Score chaque minute essayé en direct sur une seule attaque | le laisser tourner plusieurs jours, avec de l'activité normale et des attaques |
| L'activité normale peut changer | suivre les erreurs et réentraîner le modèle |
| Un seul serveur | [architecture à trois zones](12-disponibilite.md), proposée et non déployée |

Ces améliorations n'ont pas été testées. Pour changer le modèle ou les règles, il faudrait une nouvelle capture, car le test actuel a déjà servi.

**Réponse courte :** nos résultats valent pour nos scénarios. La priorité est une capture plus longue et des variables sur une durée plus grande, pour repérer l'attaque lente.

Voir aussi : [synthèse](10-synthese.md), [architecture](../architecture.md), [références](../references.md).
