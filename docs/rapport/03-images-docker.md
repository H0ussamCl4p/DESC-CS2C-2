# Images Docker légères

**Question.** Comment réduire la taille et la mémoire de l'application ?

![Image de Streamlit avant et après](../schemas/images.svg)

*Figure : version simple et version optimisée.*

| Changement | Effet |
|---|---|
| Construction en deux étapes, avec les seules bibliothèques utiles | image de 1,43 Go à 724 Mo |
| Assistant réécrit sans scikit-learn | mémoire de 175 à 132 Mio |

L'image d'envoi des prédictions, `detector`, fait 70 Mo.

Les réponses de l'assistant n'ont pas changé : un test compare ses scores à ceux de scikit-learn.

**Protections ajoutées**

- Le conteneur n'a pas les droits administrateur.
- Ses fichiers sont en lecture seule.
- Il ne peut pas obtenir de nouveaux droits.
- Sa mémoire est limitée à 512 Mio, et à 64 Mio pour `detector`.
- `detector` n'a pas accès au réseau.

**Limites.** Une seule mesure de mémoire par version : c'est un ordre de grandeur.

Configuration : [services/compose.yaml](../../services/compose.yaml).
