# Calcul des variables : C++, Rust et Python

**Question.** Quel langage utiliser pour résumer chaque minute d'activité ?

![Temps et mémoire de C++, Rust et Python](../schemas/benchmark.svg)

*Figure : traitement de 50 000 événements, 30 lancements par version.*

**Résultat.** C++ est le plus rapide (0,17 s), puis Rust (0,21 s) et Python (1,34 s). Les trois tiennent largement le délai de 60 s.

**Choix : Rust.** La vitesse ne suffit pas à décider. Le programme lit des textes choisis par l'attaquant, comme le `user-agent`. Rust évite la plupart des erreurs de mémoire possibles en C++, avec une vitesse proche et bien moins de mémoire que Python.

**Limites.** Une seule machine, des événements simulés et une bibliothèque JSON différente par langage.

Protocole et mesures : [libs/features-rs/bench](../../libs/features-rs/bench/README.md). Sources : références 3, 6, 7 et 8.
