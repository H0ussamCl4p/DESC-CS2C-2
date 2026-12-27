# Références

Chaque résultat cité a été vérifié dans le texte de l'article. La dernière colonne dit ce que nous n'avons pas le droit d'en conclure.

| N° | Référence | Résultat vérifié | Usage dans le projet | Limite |
|---|---|---|---|---|
| 1 | Li et al., [JANUS: Permission-Guided Intrusion Detection in Kubernetes via Cross-Modal Association](https://arxiv.org/abs/2611.36899), arXiv, 2026 | Avec les droits RBAC, les fausses alertes passent de 2 722 à 2 332 (14,3 % de moins) et le rappel de 0,569 à 0,571 | Justifie les variables RBAC et leur mesure avec et sans (E13) | Autre modèle, autres données et autre unité d'analyse. Le gain n'est pas transposable |
| 2 | Breck et al., [The ML Test Score](https://research.google.com/pubs/archive/aad9f93b86b7addfea4c419b9100c6cdd26cacea.pdf), Google | Le test « Monitor 3 » demande que les variables aient les mêmes valeurs à l'entraînement et en service | Justifie un programme unique pour les variables (E15) | Recommandation d'experts, sans mesure du gain |
| 3 | Georges, Buytaert et Eeckhout, [Statistically Rigorous Java Performance Evaluation](https://dri.es/files/oopsla07-georges.pdf), OOPSLA 2007 | Pour un programme court : plusieurs lancements, premier écarté, intervalle de confiance | Protocole de notre mesure de performance | Écrit pour Java. Nous reprenons la méthode, pas les résultats |
| 4 | Yu et al., [CAShift: Benchmarking Log-Based Cloud Attack Detection under Normality Shift](https://arxiv.org/abs/2504.09115), FSE 2025 | Quand l'activité normale change, le F1 baisse jusqu'à 34 % | Appuie nos limites : les résultats ne valent que pour les scénarios testés | Journaux d'appels système, pas journaux d'audit |
| 5 | [K8s Cross-Service Attack Testbed Dataset](https://doi.org/10.5281/zenodo.23939881), Zenodo, 2026 | Fenêtres d'une minute, avec des lectures légitimes de Secrets | Précédent pour notre unité d'analyse | Un seul compte de service applicatif |
| 6 | Langdale et Lemire, [Parsing Gigabytes of JSON per Second](https://arxiv.org/abs/1902.08318), The VLDB Journal, 2019 | simdjson lit plusieurs gigaoctets de JSON par seconde sur un seul cœur | Bibliothèque de la version C++ de notre mesure | Mesure la lecture du JSON seule, pas un programme complet |
| 7 | Vander Stoep, [Rust in Android: move fast and fix things](https://blog.google/security/rust-in-android-move-fast-fix-things/), Google, 2025 | Environ 0,2 faille mémoire par million de lignes en Rust, contre près de 1 000 en C et C++ | Justifie Rust plutôt que C++ | Publié par Google sur son propre code. Le chiffre Rust repose sur une seule faille, et le chiffre C et C++ est historique |
| 8 | CISA et NSA, [Memory Safe Languages: Reducing Vulnerabilities in Modern Software Development](https://www.cisa.gov/resources-tools/resources/memory-safe-languages-reducing-vulnerabilities-modern-software-development), 2025 | Guide commun qui aide les organisations à adopter des langages à mémoire sûre | Montre que ce choix suit une recommandation officielle | Présentation lue, guide complet non lu. Python est aussi un langage à mémoire sûre |
| 9 | [crun](https://github.com/containers/crun), projet Containers | Runtime écrit en C. Les auteurs annoncent 49,4 % de temps en moins que runc pour 100 conteneurs | Comparé dans [notre mesure](../services/bench/README.md) | Mesure des auteurs sur leur machine. La nôtre donne environ 31 % pour le runtime seul |
| 10 | [Kiri](https://github.com/libracoder/kiri), 2026 | Moteur de conteneurs en Rust, sans runc. Sous WSL2, les auteurs mesurent 188 ms par `docker run`, contre 697 ms pour Docker Engine | Comparé dans [notre mesure](../services/bench/README.md) : 40 ms contre 366 ms | Projet créé en novembre 2026, version 0.3.4 |
| 11 | Docker, [Live restore](https://docs.docker.com/engine/daemon/live-restore/) | Les conteneurs continuent de tourner si le moteur s'arrête. Fonctionne avec les conteneurs Linux de Docker Desktop pour Windows | Réglage retenu dans le choix final | Ne protège pas d'une panne de l'ordinateur |
| 12 | Alertes de sécurité publiées par [runc](https://github.com/opencontainers/runc/security/advisories), [crun](https://github.com/containers/crun/security/advisories) et [Kiri](https://github.com/libracoder/kiri/security/advisories) | Lues le 27 décembre 2026 : 15, 11 et 23 alertes | Critère de sécurité du choix final | Un nombre d'alertes ne mesure pas la sécurité : il dépend de l'âge du projet et de sa transparence |

## Ce que JANUS change pour nous

- Les auteurs notent qu'un droit sensible peut aussi être utilisé par une application légitime. L'usage d'un droit seul ne prouve donc pas une attaque : c'est une variable parmi d'autres.
- Ils notent aussi qu'un changement de rôle peut rendre les informations RBAC enregistrées invalides. Notre fichier `rbac.json` est un instantané : les droits ne doivent pas changer pendant la capture.

## À vérifier

La référence [2] du cahier des charges, *Dual-Threshold Conformal Deferral for Trustworthy Security Alert Triage*, n'a pas pu être ouverte automatiquement. Elle doit être lue avant d'être citée.
