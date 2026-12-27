# Moteurs de conteneurs : runc, crun et Kiri

**Question.** Un moteur écrit en C ou en Rust fait-il mieux que Docker, écrit en Go ?

| Solution | Ce que c'est | Langage |
|---|---|---|
| Docker + runc | le choix par défaut de Docker | Go |
| Docker + crun | Docker, avec un autre programme pour créer les conteneurs | Go et C |
| Kiri | un moteur complet, qui remplace Docker | Rust |

## Performance

![Lancement et mémoire des trois moteurs](../schemas/moteurs.svg)

*Figure : lancement d'un conteneur vide et mémoire du moteur.*

Kiri lance un conteneur en 40 ms, contre 366 ms avec runc. Son moteur utilise 16 Mio, contre 122 Mio.

![Démarrage et mémoire de Streamlit](../schemas/application.svg)

*Figure : la même mesure avec notre application.*

Pour notre application, l'écart disparaît. Elle utilise 47 Mio dans les trois cas, et les temps de démarrage se recouvrent.

## Sécurité

Les trois solutions appliquent nos protections : aucun privilège, fichiers en lecture seule, limites de mémoire et de processus, filtre des appels système.

La différence est la maturité. Kiri date de novembre 2026 et a déjà publié 23 alertes de sécurité, dont 8 élevées ou critiques. Publier ses failles est une bonne pratique, mais le projet change encore beaucoup. runc existe depuis 2015 et crun depuis 2017.

crun est écrit en C, un langage sans protection de la mémoire. Nous avons écarté C++ pour cette raison dans le calcul des variables.

## Reprise après une panne

![Effet d'une panne du moteur Docker](../schemas/panne.svg)

*Figure : le réglage compte plus que le moteur.*

- Si l'application s'arrête brutalement, les trois solutions la relancent en 2 s environ.
- Si le moteur Docker s'arrête brutalement, `restart: always` relance l'application. Avec `live-restore`, elle continue de répondre.
- Kiri relance aussi l'application, 1,7 s après le redémarrage de son moteur.

## Limites

- Un ordinateur portable et Docker dans Docker : les temps absolus ne sont pas ceux d'un serveur.
- Trois essais seulement pour la panne du moteur.
- Kiri a été testé en version 0.3.4, sans le service système fourni par son paquet. Ce service arrête les conteneurs avec le moteur.

Protocole, tableau complet et mesures : [services/bench](../../services/bench/README.md). Sources : références 9 à 12.
