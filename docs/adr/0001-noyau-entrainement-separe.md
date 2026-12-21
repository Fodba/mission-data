# ADR-0001 : un noyau d'entraînement séparé, unique pour tout le jeu

Statut : proposé (Concepto, 2026-12-21, cadrage autonome ; à valider : D-03).

## Contexte

L'entraînement libre (EF-14) fait exécuter du code au joueur. Le noyau de la partie porte les variables de ses missions (`df` nettoyé par lui, `pipeline`, `reponse`…) ; une mission se vérifie en lisant ces variables. La machine a peu de mémoire libre (≈ 0,55 Go pour le banc).

## Décision

Les exercices s'exécutent dans un **noyau d'entraînement** distinct du noyau de la partie (même classe `Noyau`). Il n'en existe qu'un pour tout le jeu : il démarre à l'ouverture d'un exercice, s'arrête quand le joueur quitte l'entraînement ou après 10 minutes sans requête, et il est remplacé quand le joueur s'entraîne sur une autre partie.

## Conséquences

- Les variables de mission ne sont jamais écrasées par un exercice (R-EL-12, A-EL-03).
- Un processus Python de plus au plus (ENF-08) ; premier exercice plus lent (démarrage du noyau, préambule).
- Mêmes protections d'API que l'exécution de mission (`R-SEC-01` à `R-SEC-03`) et même bac à sable, avec son propre dossier de travail (ADR-0003, R-NO-05).
- Rejeté : même noyau avec des noms réservés (`reponse` partagée, `df` modifiable : vérifications de mission faussées) ; un noyau d'entraînement par partie (mémoire).
