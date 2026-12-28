# Réinstallation avec le README (T29)

**Question.** Peut-on installer le projet sur un autre ordinateur en suivant le README ?

**Réponse.** Oui, pour l'installation locale. Le 28 décembre 2026, P2 a installé Wazuh et le cluster sur son PC, et les 112 tests ont réussi. Deux passages du README sont à corriger.

## Conditions

| Élément | Valeur |
|---|---|
| Ordinateur | PC Windows de P2, différent du serveur AWS de l'équipe |
| Mémoire de Docker | 7,6 Gio (minimum demandé : 5) |
| Dossier | nouvelle copie du dépôt, faite avec `git clone` |
| Déjà présents | Docker Desktop, Git et Python 3.13 |

## Résultats

| Étape | Commande | Résultat |
|---|---|---|
| Installer Wazuh et le cluster | `python infra/setup.py dashboard` | « Tout fonctionne. » |
| Contrôler le trajet du cluster à Wazuh | faite par `setup.py` | journal archivé, alerte R1 créée, 13 s |
| Installer les bibliothèques | `pip install -r requirements.txt` | réussi |
| Lancer les tests | `python -m unittest discover tests` | 112 tests, `OK`, 26,7 s |

## Captures d'écran

**1. Début de l'installation.** Docker répond, avec 7,6 Gio de mémoire. Le fichier `.env` est créé, puis Wazuh est téléchargé.

![Début de setup.py : Docker vérifié, fichier .env complété, téléchargement de Wazuh](../images/t29-1-installation-debut.png)

**2. Fin de l'installation.** Les conteneurs Wazuh sont `Healthy`, le cluster est prêt et le contrôle final a réussi.

![Fin de setup.py : conteneurs Wazuh démarrés, cluster créé, alerte R1 créée, « Tout fonctionne »](../images/t29-2-installation-fin.png)

**3. Bibliothèques Python.** Elles s'installent dans un environnement réservé au projet.

![Création de l'environnement Python et installation des bibliothèques](../images/t29-3-bibliotheques.png)

**4. Début des tests.** Les lignes `missing ScriptRunContext` viennent de Streamlit et peuvent être ignorées.

![Lancement des tests, avec les avertissements de Streamlit](../images/t29-4-tests-debut.png)

**5. Fin des tests.** 112 tests lancés, `OK`.

![Fin des tests : 112 tests lancés, OK](../images/t29-5-tests-fin.png)

## Problème rencontré

Un ancien cluster d'essai s'appelait déjà `desc`, comme celui de `setup.py`. Le script réutilise un cluster qui porte ce nom, même s'il n'envoie pas son journal à Wazuh. Il faut donc le supprimer avant :

```powershell
docker rm -f -v desc-control-plane
```

## À corriger dans le README

1. Le tableau « État actuel » indique « à venir » pour les étiquettes, l'entraînement, les seuils et les résultats, alors qu'ils sont faits.
2. L'étape 5 de « Refaire chaque étape » dit que les scripts n'existent pas encore. Il faut y mettre les commandes de `make_labels.py`, `train.py` et `score.py`.
3. Ajouter la remarque sur l'ancien cluster `desc`.

## Limites

- L'essai a été fait par un membre de l'équipe, qui connaissait déjà le projet.
- L'installation du serveur AWS n'a pas été refaite.
- La capture, l'entraînement et l'évaluation n'ont pas été relancés sur ce PC.
