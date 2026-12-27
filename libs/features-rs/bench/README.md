# Mesure de performance : C++, Rust et Python

## Question

Le détecteur a une minute pour traiter chaque fenêtre. À chaque fois, il recalcule les variables sur tous les événements depuis le début de la capture. Quel langage convient à ce calcul ?

## Protocole

- Les trois programmes suivent le même algorithme et lisent les mêmes fichiers. La mesure s'arrête si leurs résultats diffèrent.
- Le temps mesuré va du lancement du programme à sa fin, lecture et écriture comprises.
- Chaque version est lancée 30 fois par taille, sur un seul cœur, dans un ordre aléatoire. Un premier lancement est écarté.
- L'intervalle de confiance à 95 % utilise la loi de Student, selon la méthode de Georges et al. pour les programmes courts [3].
- Les événements sont générés avec une graine fixe : 10 comptes, 6 heures, environ 1 Kio par événement.

| Version | Lecture du JSON | Compilation |
|---|---|---|
| C++20 | simdjson 5.6.0 [6] | g++ 12, `-O3` |
| Rust 1.100.1 | serde_json 1.0.157 | `--release` |
| Python 3.13.18 | module `json` standard | sans objet |

Machine : Intel Core i5-1135G7, Docker 29.6.1 sous WSL2. Mesure du 27 décembre 2026.

## Résultats

![Temps et mémoire des trois versions sur 50 000 événements](../../../docs/schemas/benchmark.svg)

| Événements | Version | Temps moyen (s) | IC 95 % (s) | Mémoire max (Mio) |
|---|---|---|---|---|
| 10 000 | C++ | 0,030 | 0,029 à 0,031 | 16 au plus |
| 10 000 | Rust | 0,037 | 0,036 à 0,038 | 16 au plus |
| 10 000 | Python | 0,258 | 0,251 à 0,264 | 66 |
| 25 000 | C++ | 0,073 | 0,071 à 0,074 | 16 au plus |
| 25 000 | Rust | 0,094 | 0,091 à 0,096 | 22 |
| 25 000 | Python | 0,575 | 0,564 à 0,585 | 144 |
| 50 000 | C++ | 0,170 | 0,162 à 0,179 | 28 |
| 50 000 | Rust | 0,211 | 0,202 à 0,221 | 42 |
| 50 000 | Python | 1,342 | 1,287 à 1,397 | 276 |

La méthode ne mesure pas moins de 16 Mio, d'où « 16 au plus ». Les 270 mesures sont dans [runs.csv](runs.csv).

## Ce que montrent les mesures

- C++ est le plus rapide. Rust prend 1,2 à 1,3 fois plus de temps que C++.
- Python prend 6 à 7 fois plus de temps que Rust.
- **Les trois versions tiennent largement le délai d'une minute.** La vitesse seule ne justifie donc ni Rust ni C++ à notre échelle.

## Pourquoi Rust

1. **Sûreté.** Le programme lit des champs que l'attaquant choisit, comme le `user-agent` ou le nom d'un Secret. En C++, une erreur de mémoire dans cette lecture peut devenir une faille dans l'outil de détection. Rust empêche la plupart de ces erreurs, sauf dans le code marqué `unsafe`.
2. **Performance.** Rust reste proche de C++, avec bien moins de mémoire que Python sur une machine qui héberge déjà Wazuh et kind.
3. **Tendance.** Google mesure bien moins de failles mémoire dans le code Rust d'Android que dans son code C et C++ [7]. La CISA et la NSA encouragent l'adoption de langages à mémoire sûre [8].

Python est aussi un langage à mémoire sûre et tient le délai. C'est pourquoi il reste notre solution de secours. L'essentiel est d'utiliser le même programme à l'entraînement et à la détection [2].

## Limites

- Une seule machine et des événements simulés.
- Chaque version utilise une bibliothèque JSON différente. L'écart mesure le langage et sa bibliothèque ensemble, pas le langage seul.
- La version Python privilégie la lisibilité. Une version optimisée réduirait l'écart.
- La version C++ sert uniquement à cette mesure. Elle n'est pas utilisée dans le projet.
- Seul le calcul des variables est mesuré, pas l'extraction depuis Wazuh ni le score.

## Reproduire

Depuis la racine du dépôt. La mesure dure environ 1 min 30, après la construction des images :

```powershell
docker build -t desc/features-rs libs/features-rs
docker build -t desc/features-bench libs/features-rs/bench
docker run --rm --cpuset-cpus=2 -v "${PWD}:/repo" desc/features-bench
```

La commande remplace `runs.csv`. Pour mettre à jour le schéma, voir [docs/schemas](../../../docs/schemas/README.md).

Les numéros entre crochets renvoient aux [références](../../../docs/references.md).
