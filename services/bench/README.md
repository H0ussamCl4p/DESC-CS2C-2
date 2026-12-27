# Moteurs de conteneurs : runc, crun et Kiri

La conclusion et les graphiques sont dans [la fiche du rapport](../../docs/rapport/04-moteurs-de-conteneurs.md). Ce fichier contient le protocole et les chiffres.

## Versions

| Solution | Versions |
|---|---|
| Docker + runc | Docker 29.10.2, runc 1.5.4 |
| Docker + crun | Docker 29.10.2, crun 1.32 |
| Kiri | Kiri 0.3.4 |

Les fichiers de runc, crun et Kiri sont vérifiés par leur empreinte SHA-256. Machine : Intel Core i5-1135G7, Docker 29.6.1 sous WSL2. Mesure du 27 décembre 2026.

## Résultats

Médianes. Entre crochets, la moitié centrale des mesures.

| Mesure | n | Docker + runc | Docker + crun | Kiri |
|---|---|---|---|---|
| Programme de création seul, temps | 150 | 40 ms [31 ; 50] | 28 ms [13 ; 30] | sans équivalent |
| Programme de création seul, mémoire maximale | 30 | 10,6 Mio | 2,5 Mio | sans équivalent |
| `docker run` d'un programme vide | 30 | 366 ms [347 ; 394] | 288 ms [271 ; 304] | 40 ms [37 ; 43] |
| Mémoire du moteur, aucun conteneur | 3 | 96 Mio | 96 Mio | 16 Mio |
| Mémoire du moteur, 5 conteneurs | 3 | 122 Mio | 127 Mio | 16 Mio |
| Démarrage de Streamlit | 10 | 1 771 ms [1 461 ; 2 611] | 1 571 ms [1 315 ; 1 923] | 1 720 ms [1 190 ; 2 135] |
| Mémoire de Streamlit | 10 | 47 Mio | 47 Mio | 47 Mio |
| Reprise après l'arrêt brutal de l'application | 6 | 2,3 s | 2,0 s | 1,9 s |
| Reprise après l'arrêt brutal du moteur | 3 | 3,8 s | 3,9 s | 1,7 s |

Écarts entre médianes, intervalle à 95 % par bootstrap (4 000 tirages) :

| Comparaison | `docker run` | Démarrage de Streamlit |
|---|---|---|
| crun - runc | -101 à -57 ms | -1 112 à 278 ms, non concluant |
| Kiri - runc | -348 à -314 ms | -1 066 à 437 ms, non concluant |

Un conteneur démarre avec une limite de 4 Mio avec runc, 10 fois sur 10. crun y arrive dès 1 Mio. Kiri n'a pas été mesuré sur ce point.

Avec `live-restore`, l'application répond pendant la panne et garde le même processus. Avec `restart: unless-stopped`, elle est restée arrêtée après le redémarrage du moteur, d'où notre choix de `always`. Ces deux observations viennent d'un essai séparé.

## Protocole

- Les trois solutions tournent dans un même conteneur isolé. La configuration de la machine n'est pas modifiée.
- L'ordre est tiré au hasard à chaque essai et le premier lancement est écarté.
- Le même client `docker` pilote Docker et Kiri.
- Streamlit démarre avec les protections de `services/compose.yaml`.
- La mémoire du moteur est la somme des mémoires proportionnelles (PSS) de ses processus, sans les applications.
- Une panne est un arrêt `SIGKILL`. La reprise est mesurée jusqu'à la première réponse de l'application. Pour une panne du moteur, le temps compte à partir de son redémarrage.

## Limites

- Un ordinateur portable, avec d'autres programmes ouverts, et Docker dans Docker.
- Trois essais pour la panne et la mémoire du moteur, six pour l'arrêt de l'application.
- Kiri est lancé sans systemd. Avec son service officiel, l'arrêt du moteur arrête aussi les conteneurs.
- Le cluster kind et Wazuh n'ont pas été testés avec crun ou Kiri.

## Refaire la mesure

Depuis la racine du dépôt. La mesure dure environ 7 minutes.

```powershell
docker compose -f services/compose.yaml --profile send build
docker build -t desc/runtime-bench services/bench
docker save -o services/bench/images.tar desc/detector desc/comparison-app
docker run --rm --init --privileged -v "${PWD}/services/bench:/out" desc/runtime-bench
Remove-Item services/bench/images.tar
```

La commande remplace `runs.csv`. Pour mettre à jour les graphiques, voir [docs/schemas](../../docs/schemas/README.md).

`--privileged` est nécessaire pour lancer Docker dans un conteneur. À utiliser seulement pour cette mesure.
