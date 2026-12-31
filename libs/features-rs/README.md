# Variables en Rust

Tâches du cahier des charges : T10.

Programme en ligne de commande utilisé pour l'entraînement et le test. Il calcule `features.csv` comme défini dans [FORMATS.md](../../contracts/FORMATS.md).

![Six requêtes d'un compte pendant une minute deviennent une ligne de douze variables](../../docs/schemas/fenetre.svg)

## Utilisation

Depuis la racine du dépôt :

```powershell
docker build -t desc/features-rs libs/features-rs
docker run --rm -v "${PWD}/data:/data" desc/features-rs /data/raw/events.jsonl /data/raw/rbac.json /data/processed/features.csv
```

La construction de l'image lance aussi le test sur l'exemple vérifié à la main.

## Entrées

1. `events.jsonl` : un événement d'audit Kubernetes par ligne, au format d'origine. Les lignes illisibles sont ignorées et comptées dans la sortie d'erreur. Un événement présent deux fois, avec le même `auditID`, compte une fois.
2. `rbac.json` : droits de chaque compte sur les Secrets.

```json
{
  "shop:cart-sa": [
    {"verb": "get", "namespace": "shop"}
  ],
  "ops:backup-sa": [
    {"verb": "list", "namespace": "*"}
  ],
  "web:front-sa": []
}
```

- Seuls les comptes présents dans ce fichier sont analysés. Un compte sans droit sur les Secrets a une liste vide.
- Un verbe par ligne : le verbe `*` doit être remplacé par la liste des verbes.
- `"namespace": "*"` désigne un droit sur tout le cluster.

## Détection en direct

`new_ip`, `new_user_agent` et `rbac_first_use` dépendent du passé. `detector` doit donc fournir tous les événements depuis le début de la capture, puis lire seulement les lignes de la dernière minute terminée.

## Programme unique

Breck et al. recommandent que les variables aient les mêmes valeurs à l'entraînement et en service, car deux codes différents finissent souvent par diverger ([référence 2](../../docs/references.md)). Ici, Rust calcule les variables de l'entraînement et du test. Le score chaque minute utilise la version Python, vérifiée sur les 163 fenêtres du test : mêmes scores et mêmes décisions.

Sur 50 000 événements, il prend 0,21 s, contre 0,17 s en C++ et 1,34 s en Python. Les trois tiennent le délai d'une minute. Voir [le protocole, les limites et le choix de Rust](bench/README.md).

## Tests

- `tests/example/` : exemple dont les valeurs attendues ont été calculées à la main.
- `libs/common/features.py` : la même chose en Python, avec les mêmes arguments. Elle sert de contrôle et de secours.
