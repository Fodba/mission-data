# Rapport de bêta : Mission Data v0.1.0-beta.1

Rédigé par Piloto le 2026-12-24, pour la validation de Fef. Code : branche `dev`. Le code testé est identique à celui de la bêta ; seuls des documents et journaux ont été commités depuis.

## 1. Ce qui est prouvé par des tests

| Preuve | Résultat | Source |
|---|---|---|
| Suite complète (23 commandes) | verte, code 0 sur les 23 : 1 339 tests réussis, 4 ignorés, 0 échec | `recette/campagnes/2026-12-24-suite-releve.md` |
| Banc des missions, 7 jeux (solution officielle acceptée, réponse fausse plausible refusée) | 0 échec | même relevé |
| Parcours de bout en bout (captures) | 58 captures, aucune erreur | même relevé |
| Rendu et UX (Grapho, sur captures) | livrable, aucun bloquant ni majeur ; 1 mineur (M-G3) | `graphisme/jugements/2026-12-24-jalon.md` |
| Audit de sécurité court (Securo, niveau « essentielle ») | livrable : 0 bloquant, 0 majeur, 1 mineur (M-S1) | `recette/securite/rapport-2026-12-24.md` |
| Dépendances (`pip-audit`, `npm audit`) | 49 avis sur 3 paquets, tous théoriques ici ; npm : 0 | même rapport |

Défauts trouvés au jalon et corrigés avant la bêta, chacun avec test vu en échec : T33 (R-SEC-08, noms de colonne par `repr()`), T34 (R-SEC-10 CSP et `nosniff`, R-SEC-15 dépendances de test séparées), T35 (mission `s1.groupby` : quartiles Q1 à Q4), T36 (tranches confondues : `pd.qcut`).

## 2. Ce qui est seulement construit, non prouvé

- Règle de pare-feu réelle en administrateur : le script n'a jamais été lancé en administrateur ; les tests l'analysent et le jouent sur des cmdlets masqués. **À essayer par Fef** (README, « Pare-feu du noyau »).
- Tests qui touchent la session Windows (presse-papiers, fenêtre témoin ; 3 ignorés) et la station saine : non lancés.
- Le cours qui s'ouvre dans le jeu (retour 1 de Fef du 22/12) : couvert par des tests, **à vérifier à la main par Fef**.
- Parcours « nouveau joueur en 5 minutes » : jamais chronométré ; le rendu a été jugé sur captures, pas par un joueur.
- Le banc ne couvre que les 7 jeux de `tests/jeux/` ; un CSV quelconque n'est prouvé que par ces cas.

## 3. Décisions prises à la place de Fef (à signaler, pas à valider)

- D-35 à D-49 de `docs/decisions-a-valider.md`, dont D-48 (quartiles nommés Q1 à Q4 dans `s1.groupby`) et D-49 (si des tranches se confondent, la mission prend la variable suivante qui se découpe ; sinon elle est indisponible, avec sa raison). Coût d'un changement d'avis : faible.
- Les corrections T33 à T36 sont nées de revues (mandat de Fef : corrections ajoutées sans question).
- Points mineurs tous reportés à la version suivante (T28), selon la décision de Fef du 2026-12-23.

Décisions de Fef de la session : niveau de sécurité « léger » → « essentielle » (usage par lui seul, local, code du joueur exécuté dans le noyau confiné, rien de sensible conservé) ; risque RA-01 (R-SEC-04) accepté ; liste des fichiers du point d'attention ; durée maximale d'une partie de la suite portée à 15 min. **La sécurité a été allégée depuis la dernière bêta** ; les cinq questions sont à repasser avant tout partage à des collègues.

## 4. Écarts avec le cahier des charges

- **EF-16 / R-NO-16** (ajout de fichiers à la partie) : au cahier des charges, sans route dans le code ni ticket au plan (relevé par Securo).
- **EF-12 / R-SEC-13** : supprimer une partie n'efface pas la copie du CSV importé (`sauvegardes/_imports/`) : mineur M-S1, à corriger avant tout partage à des collègues.
- **Reportés à la version suivante par Fef** : T04 (entraînement libre), T05 (charte globale et maquettes de tous les écrans), T21 (performance : création de partie 6 à 10 s, carte 0,7 à 2,7 s).
- Windows seulement (D-47) ; version Linux plus tard.

## 5. Manques

- T02 (retours de Fef sur son test de l'ensemble) : encore ouvert, côté Fef.
- 29 points mineurs reportés (`configuration/points-mineurs.md`, ticket T28), dont : seuil de 10 valeurs écrit à trois endroits (M-J4), Échap ne ferme pas la figure agrandie (M-J5), accent grave dans un nom de colonne (M-J6), guide des erreurs où la fiche active sort de la fenêtre (M-G3), avis de dépendances à revoir avant partage, Pillow (M-S2).
- Le premier lancement de la suite à 9 minutes par partie a donné des dépassements de délai sans échec réel ; relevés comme causes d'environnement (machine chargée), pas comme défauts du jeu.

## 6. Demande à Fef

Valider la bêta v0.1.0-beta.1. Sans sa validation explicite, `main` ne bouge pas (T07 reste bloqué).
