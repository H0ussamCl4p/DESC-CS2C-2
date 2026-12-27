# Schémas

| Fichier | Contenu |
|---|---|
| `pipeline.svg` | parcours complet, du journal à l'alerte |
| `fenetre.svg` | calcul des variables pour une fenêtre, à partir de l'exemple vérifié à la main |
| `benchmark.svg` | temps et mémoire des trois versions, lus dans `runs.csv` |

Les schémas sont produits par `draw.js`. Pour les modifier, avec Node.js 22 :

```powershell
cd docs/schemas
npm ci
npm run draw
```

Dessin : roughjs. Police : Patrick Hand, licence SIL Open Font License 1.1.
