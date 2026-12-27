# Mesure de performance : Rust et Python

## Question

Le détecteur a une minute pour traiter chaque fenêtre. À chaque fois, il recalcule les variables sur tous les événements depuis le début de la capture. Les deux versions tiennent-elles ce délai ?

## Protocole

- Les deux programmes lisent les mêmes fichiers. La mesure s'arrête si leurs résultats diffèrent.
- Le temps mesuré va du lancement du programme à sa fin, lecture et écriture comprises.
- Chaque version est lancée 30 fois par taille, sur un seul cœur, dans un ordre aléatoire. Un premier lancement est écarté.
- L'intervalle de confiance à 95 % utilise la loi de Student, selon la méthode de Georges et al. pour les programmes courts [3].
- Les événements sont générés avec une graine fixe : 10 comptes, 6 heures, environ 1 Kio par événement.

Machine : Intel Core i5-1135G7, Docker 29.6.1 sous WSL2, Python 3.13.18, Rust 1.100.1. Mesure du 27 décembre 2026.

## Résultats

| Événements | Version | Temps moyen (s) | IC 95 % (s) | Mémoire max (Mio) |
|---|---|---|---|---|
| 10 000 | Rust | 0,036 | 0,035 à 0,038 | 16 au plus |
| 10 000 | Python | 0,249 | 0,244 à 0,253 | 66 |
| 50 000 | Rust | 0,189 | 0,182 à 0,197 | 42 |
| 50 000 | Python | 1,200 | 1,152 à 1,249 | 276 |
| 100 000 | Rust | 0,389 | 0,374 à 0,403 | 82 |
| 100 000 | Python | 2,651 | 2,577 à 2,725 | 541 |

La méthode ne mesure pas moins de 16 Mio, d'où « 16 au plus ». Les 180 mesures sont dans [runs.csv](runs.csv).

## Conclusion

- Rust est 6 à 7 fois plus rapide et utilise 6 à 7 fois moins de mémoire à partir de 50 000 événements.
- **Les deux versions tiennent le délai d'une minute.** À notre échelle, la vitesse ne suffit pas à justifier Rust.
- Le point important est d'utiliser le même programme à l'entraînement et à la détection. Python le permettrait aussi. Rust ajoute une marge de temps et de mémoire sur une machine qui héberge déjà Wazuh et kind.

## Limites

- Une seule machine et des événements simulés.
- La version Python privilégie la lisibilité et utilise le module `json` standard. Une version optimisée réduirait l'écart.
- Seul le calcul des variables est mesuré, pas l'extraction depuis Wazuh ni le score.

## Reproduire

Depuis la racine du dépôt, environ 3 minutes :

```powershell
docker build -t desc/features-rs libs/features-rs
docker build -t desc/features-bench libs/features-rs/bench
docker run --rm --cpuset-cpus=2 -v "${PWD}:/repo" desc/features-bench
```

La commande remplace `runs.csv`.

[3] Voir [les références](../../../docs/references.md).
