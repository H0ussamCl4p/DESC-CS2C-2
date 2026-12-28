# Formats communs

Les valeurs des fichiers dans `examples/` sont fictives. Tout changement est annoncé aux cinq membres.

Les formats 1, 2 et 4 viennent du cahier des charges. Les formats 3 et 5 et les règles de calcul le complètent. Ils ont servi à toute la chaîne et n'ont pas changé depuis le gel (`freeze-v1`).

## 1. Identifiant de fenêtre

`namespace:compte:debut_utc`, par exemple `shop:cart-sa:2026-12-28T01:15:00Z`.

- `namespace` est celui du compte de service, pas celui de la ressource lue.
- Une fenêtre dure une minute, de `01:15:00` inclus à `01:16:00` exclu.
- L'heure vient de `requestReceivedTimestamp`, en UTC.
- L'heure contient des `:`. Pour découper l'identifiant, couper seulement aux deux premiers.
- Une fenêtre existe si le compte a envoyé au moins une requête.
- Seuls les événements `ResponseComplete` sont comptés, pour ne pas compter une requête deux fois.

## 2. Étiquettes : `labels.csv`

| Colonne | Valeur |
|---|---|
| `window_id` | voir section 1 |
| `label` | `1` si la fenêtre contient au moins un appel malveillant, sinon `0` |
| `scenario_id` | `L1` à `L5`, `A1` à `A4` |

Si une fenêtre mélange plusieurs scénarios, on garde l'attaque. Sans attaque, on garde le premier scénario exécuté.

## 3. Journal d'exécution : `execution_log.jsonl`

Une ligne par appel à l'API, écrite par `traffic-generator`. C'est la seule source des étiquettes.

| Champ | Valeur |
|---|---|
| `audit_id` | en-tête `Audit-Id` de la réponse, égal à `auditID` dans le journal d'audit |
| `timestamp` | heure d'envoi, en UTC |
| `namespace`, `account` | compte de service utilisé |
| `scenario_id` | scénario exécuté |
| `malicious` | `true` ou `false` |

`audit_id` relie chaque appel à son événement. Sans lui, un appel envoyé à la fin d'une minute peut être rangé dans la mauvaise fenêtre. P2 vérifie sa présence sur notre cluster avant la capture.

## 4. Prédictions : `predictions.jsonl`

Un objet JSON par ligne.

| Champ | Valeur |
|---|---|
| `source_app` | toujours `k8s-ml` |
| `timestamp` | heure d'émission de la prédiction, en UTC |
| `window_id` | voir section 1 |
| `score` | nombre entre 0 et 1 |
| `zone` | `suspicious`, `uncertain` ou `benign` |
| `baseline_hit` | texte `"true"` ou `"false"` |
| `decision` | `alert` ou `no_alert` |
| `model_version` | par exemple `v1` |

| Zone | Décision |
|---|---|
| `suspicious` | `alert` |
| `uncertain` | `alert` si `baseline_hit` vaut `"true"`, sinon `no_alert` |
| `benign` | `no_alert` |

La règle Wazuh lit `decision`, jamais `score`. Une alerte de référence appartient à la fenêtre de l'événement qui l'a déclenchée.

## 5. Variables : `features.csv`

Les colonnes sont dans cet ordre. Les parts ont quatre décimales.

| Colonne | Calcul sur la fenêtre |
|---|---|
| `window_id` | voir section 1 |
| `n_requests` | nombre de requêtes |
| `n_secret_reads` | requêtes `get` sur les Secrets, refus compris |
| `n_secret_lists` | requêtes `list` sur les Secrets, refus compris |
| `n_distinct_secrets` | couples namespace et nom de Secret distincts, visés par `get` |
| `n_distinct_namespaces` | namespaces distincts visés |
| `n_403` | réponses 403 |
| `ratio_403` | `n_403 / n_requests` |
| `new_ip` | `1` si le compte utilise une IP jamais vue pour lui |
| `new_user_agent` | `1` si le compte utilise un user-agent jamais vu pour lui |
| `rbac_sensitive_held` | nombre de droits sensibles détenus |
| `rbac_share_used` | droits sensibles utilisés dans la fenêtre / droits détenus, `0` si aucun |
| `rbac_first_use` | `1` si un droit sensible est utilisé pour la première fois |

- Un droit sensible est un couple verbe et namespace sur les Secrets. Un droit sur tout le cluster compte une fois, avec le namespace `*`.
- « Jamais vu » signifie depuis le début de la capture. Les premières fenêtres de chaque compte valent donc souvent `1`.
- Le déclenchement d'une règle Wazuh n'est jamais une variable.
