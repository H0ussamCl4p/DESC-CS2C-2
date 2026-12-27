# Choix final

**Nous gardons Docker avec runc, dans une version à jour, avec `restart: always` et `live-restore`.**

| Critère, par ordre d'importance | Docker + runc | Docker + crun | Kiri |
|---|---|---|---|
| Sécurité | mêmes protections, projet mûr, Go protège la mémoire | mêmes protections, projet mûr, mais écrit en C | mêmes protections, mais projet de deux mois |
| Fiabilité | relance l'application | relance l'application | relance l'application, peu de recul |
| Disponibilité | continue pendant une panne du moteur avec `live-restore` | identique | l'application redémarre avec le moteur |
| Lancement d'un conteneur | 366 ms | 288 ms | **40 ms** |
| Mémoire du moteur, 5 conteneurs | 122 Mio | 127 Mio | **16 Mio** |
| Mémoire de l'application | 47 Mio | 47 Mio | 47 Mio |

## Pourquoi pas le plus rapide

Kiri gagne nettement sur la vitesse et la mémoire du moteur. Mais nos services démarrent une fois, puis restent allumés : nous gagnerions environ 100 Mio et presque aucun temps. Pour un outil de sécurité, un moteur de deux mois est un risque plus grand que ce gain.

crun est un bon choix pour lancer beaucoup de conteneurs courts. Ce n'est pas notre cas.

## Configuration retenue

| Réglage | Où | État |
|---|---|---|
| Aucun privilège, lecture seule, limites de mémoire | `services/compose.yaml` | en place et testé |
| `restart: always` pour Streamlit | `services/compose.yaml` | en place, testé sur Docker 29.10.2 |
| `"live-restore": true` | réglages du moteur Docker | testé dans la mesure, à activer sur la machine de démonstration |
| Version de runc encore maintenue | mise à jour de Docker | à faire après le projet |

## Haute disponibilité

**Nous n'avons pas de haute disponibilité, et nous ne le prétendons pas.** Tout tourne sur un seul ordinateur : s'il s'arrête, tout s'arrête. Nous avons une reprise automatique.

Une vraie haute disponibilité demanderait plusieurs machines : deux copies de Streamlit sur un cluster Kubernetes à plusieurs nœuds, et un cluster Wazuh. C'est une évolution possible, non testée.

## Quand revoir ce choix

- Si Kiri atteint une version stable et suivie dans la durée.
- Si nous lançons un conteneur par événement : le temps de lancement deviendrait important.
