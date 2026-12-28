# Schémas

| Fichier | Contenu |
|---|---|
| `pipeline.svg` | architecture complète |
| `cas-abus.svg` | cas d'usage et cas d'abus, UML |
| `sequence.svg` | séquence d'une attaque du test, UML |
| `decision.svg` | décision finale, activité UML |
| `exigences.svg` | exigences, réalisation et vérification, SysML |
| `disponibilite.svg` | architecture proposée à haute disponibilité |
| `serveur.svg` | serveur partagé et accès de l'équipe |
| `fenetre.svg` | calcul des variables pour une fenêtre, à partir de l'exemple vérifié à la main |
| `benchmark.svg` | temps et mémoire de C++, Rust et Python, lus dans `libs/features-rs/bench/runs.csv` |
| `moteurs.svg` | lancement et mémoire de runc, crun et Kiri, lus dans `services/bench/runs.csv` |
| `application.svg` | démarrage et mémoire de Streamlit avec chaque moteur, même fichier |
| `images.svg` | image Streamlit avant et après optimisation, valeurs écrites dans `draw.js` |
| `panne.svg` | effet d'une panne du moteur Docker selon le réglage |

Les schémas sont produits par `draw.js`. Pour les modifier, avec Node.js 22 :

```powershell
cd docs/schemas
npm ci
npm run draw
```

Dessin : roughjs. Police : Patrick Hand, licence SIL Open Font License 1.1.
