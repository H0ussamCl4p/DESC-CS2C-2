# Infrastructure partagée et légère

**Question.** Comment donner un Wazuh fiable à cinq personnes, sans cinq installations ?

![Un serveur, un lien HTTPS pour l'équipe](../schemas/serveur.svg)

*Figure : Wazuh et le cluster sont sur un seul serveur, ouvert aux adresses autorisées.*

## Choix

- **Un seul serveur.** Tout le monde voit les mêmes journaux, et la capture continue si un ordinateur portable s'éteint.
- **Un fichier plutôt qu'un webhook.** Wazuh a publié les deux méthodes : un [webhook](https://wazuh.com/blog/auditing-kubernetes-with-wazuh) et un [fichier lu par un agent](https://wazuh.com/blog/detecting-kubernetes-attacks-with-wazuh-2/). Notre cluster et Wazuh sont sur la même machine : Wazuh lit donc le fichier directement, sans agent ni service en plus.
- **Images réduites.** Nous partons des images officielles et retirons la base de vulnérabilités, les caches et les extensions de recherche inutiles ici.

## Mesures

Serveur AWS `m7i-flex.large`, 28 décembre 2026.

| Mesure | Images officielles | Nos images |
|---|---|---|
| Disque, serveur Wazuh | 2,89 Go | 1,18 Go |
| Disque, indexeur | 2,62 Go | 1,07 Go |
| **Disque, total** | **5,51 Go** | **2,25 Go (59 % de moins)** |
| Mémoire de l'indexeur | 848 Mio | 776 Mio |

Avec l'écran de Wazuh et le cluster, l'ensemble utilise environ 1,8 Gio de mémoire.

## Contrôles

| Contrôle | Résultat |
|---|---|
| Événements du journal d'audit retrouvés dans Wazuh | 332 sur 332, sans doublon |
| Règles R1 à R4 avec de vrais comptes de service | 7 cas sur 7 conformes, dont les cas juste sous les seuils |
| Délai entre la demande et l'alerte consultable | 7 à 11 s |
| Prédiction de test renvoyée dans Wazuh | archivée. La règle ML reste à écrire |

Un défaut a été trouvé pendant ces essais : si le journal n'existe pas encore quand Wazuh démarre, ses premières lignes sont ignorées. Le script crée donc le fichier avant de lancer Wazuh.

## Rendre la référence stable

Avec le réglage d'origine, Wazuh traite les événements sur plusieurs fils à la fois. Quand des demandes arrivent presque en même temps, une règle qui compte peut en manquer une. Nous avons envoyé 5 refus par compte, juste au seuil de R3.

| Réglage | Comptes testés | Alertes R3 manquées |
|---|---|---|
| Origine, un fil par processeur | 120 | 3 |
| Le nôtre, un seul fil | 420 | 0 |

Sans ce réglage, la détection de référence changerait d'un essai à l'autre, et la comparaison avec le ML serait faussée. Le réglage est dans `infra/wazuh/local_internal_options.conf`. Une partie des essais avec un seul fil a été envoyée plus lentement : la différence observée reste donc une indication, pas une preuve à elle seule.

## Sécurité

- Le pare-feu accepte seulement les adresses autorisées. Une exception : le port 80, ouvert à tous pour obtenir le certificat, ne donne pas accès à Wazuh.
- Les échanges passent par HTTPS, avec un certificat reconnu par les navigateurs.
- Seul le responsable du serveur a un accès SSH.
- Le compte Wazuh de l'équipe lit les journaux sans pouvoir les modifier. Une écriture et une suppression ont été refusées pendant l'essai.
- Les mots de passe sont tirés au hasard et restent hors de Git.

## Limites

- Un seul serveur : s'il tombe en panne, tout s'arrête.
- Les mesures de mémoire sont ponctuelles : c'est un ordre de grandeur.
- Les 7 cas vérifient les règles. Ils ne mesurent pas la qualité de la détection.
- L'équipe est administratrice du cluster de test. Un membre malveillant pourrait en sortir et atteindre le serveur : ce choix convient à un laboratoire, pas à une production.
- Les images réduites ne sont pas prises en charge par Wazuh.
