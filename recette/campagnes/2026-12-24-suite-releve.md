# Relevé : suite complète avant la bêta (relance immédiate, 2026-12-24)

Ticket : Piloto → Exécuto, « Suite complète : relance immédiate » (03:15).
Commande : `node outils/revue.mjs suite --agent executo`, seule sur la ligne, délai 10 min du shell. Commande passée en arrière-plan après 180 s, puis terminée.
Début : 03:16 (lu). Fin de la tâche revue.mjs : 03:33 (lu, fichier de sortie). Pas de relance à la main.

## Par partie (sortie de revue.mjs)

| Partie | Fichiers | Code | Durée | Bilan |
|---|---|---|---|---|
| 1 / 23 | test_accueil_rapide, test_aide_bac, test_aucun_mode_non_confine, test_bac_confinement, test_bac_droits | 0 | 194 s | 96 passed, 6 warnings |
| 2 / 23 | test_bac_lancement, test_bac_prealables, test_bac_preambule, test_bac_session, test_barre_haut | 0 | 323 s | 86 passed, 3 skipped, 13 warnings |
| 3 / 23 | test_barre_pages_longues, test_cours_api, test_cours_contenu, test_cours_copie_attention, test_cours_lints, test_echange | 124 | 9 min | **délai dépassé** : arrêtée par revue.mjs, aucun bilan (sortie partielle : points de progression seulement, 59 % atteint, aucun FAILED ni ERROR visible) |
| 4 à 23 | — | — | — | **non lancées** : revue.mjs a rendu la main (code 1) après l'arrêt de la partie 3 |

Sortie complète de la partie 3 : `.tmp/executo/sorties/20261224-032457-990.log` (712 octets, dernière ligne : `# arrêté après 9 min (code 124) : découpe la commande`).
Sorties des parties 1 et 2 : `.tmp/executo/sorties/20261224-031618-374.log`, `.tmp/executo/sorties/20261224-031934-229.log`.

Message de revue.mjs, recopié : « revue : arrêté après 9 min : découpe commande_suite en plusieurs commandes, ou augmente duree_suite_minutes et laisse Piloto la lancer en tâche de fond ».

## Totaux

- Parties 1 et 2 : 182 réussis, 0 échec, 3 ignorés.
- Partie 3 : aucun total (délai dépassé).
- Parties 4 à 23 : non exécutées.
- Échecs (FAILED / ERROR) : aucun dans les parties terminées.

## Captures

Aucune capture prise (hors du périmètre de ce ticket).

## Point ouvert pour Piloto

La suite n'est pas complète : 20 parties sur 23 restent à lancer. La partie 3 dépasse la durée maximale de revue.mjs (9 min). Je n'ai pas relancé : c'est à Piloto de décider (découpe de commande_suite, ou relance en tâche de fond comme le suggère revue.mjs).

Relevé à : Piloto et Testo (messages dans leurs boîtes).

## Reprise à la partie 3 (lancement 03:43, fin lue à 04:53)

Commande : `node outils/revue.mjs suite --agent executo`, seule sur la ligne, délai 15 min par partie. Code de la suite : fin « suite complète verte sur e27a7b8, 23 partie(s) ».

| Partie | Code | Durée | Bilan |
|---|---|---|---|
| 3 / 23 | 0 | 491 s | 363 passed, 104 warnings |
| 4 / 23 | 0 | 579 s | 101 passed, 14 warnings |
| 5 / 23 | 0 | 167 s | 21 passed, 2 warnings |
| 6 / 23 | 0 | 202 s | 17 passed, 12 warnings |
| 7 / 23 | 0 | 106 s | 59 passed, 16 warnings |
| 8 / 23 | 0 | 284 s | 136 passed, 118 warnings |
| 9 / 23 | 0 | 293 s | 11 passed, 12 warnings |
| 10 / 23 | 0 | 350 s | 64 passed, 10 warnings |
| 11 / 23 | 0 | 182 s | 62 passed, 69 warnings |
| 12 / 23 | 0 | 318 s | 130 passed, 88 warnings |
| 13 / 23 | 0 | 49 s | 37 passed, 1 skipped, 8 warnings |
| 14 / 23 | 0 | 154 s | banc assurance : 0 échec(s) |
| 15 / 23 | 0 | 140 s | banc titanic : 0 échec(s) |
| 16 / 23 | 0 | 79 s | banc diabete : 0 échec(s) |
| 17 / 23 | 0 | 63 s | banc vins : 0 échec(s) |
| 18 / 23 | 0 | 79 s | banc tumeurs : 0 échec(s) |
| 19 / 23 | 0 | 94 s | banc logements_fr : 0 échec(s) |
| 20 / 23 | 0 | 93 s | banc ventes : 0 échec(s) |
| 21 / 23 | 0 | 83 s | captures parcours (49 lignes `capture`) |
| 22 / 23 | 0 | 33 s | captures code (9 lignes `capture`) |
| 23 / 23 | 0 | 216 s | 156 passed, 41 warnings |

Parties 1 et 2 : relevées plus haut (vertes au lancement précédent, non relancées ici).

## Totaux (parties 3 à 23)

- Pytest, parties 3 à 13 et 23 : 1 157 réussis (somme des bilans), 1 ignoré, 0 échec.
- Banc, parties 14 à 20 : 0 échec, aucune ligne FAILED ou ERROR.
- Captures, parties 21 et 22 : 58 lignes `capture`, aucune ligne `ERREUR` ou `Traceback`.
- Échecs (FAILED / ERROR) : aucun. Code 0 sur les 21 parties lancées ici.

## Remarques factuelles

- Les parties 14 à 22 n'affichent pas de bilan pytest : elles lancent le banc et les captures, pas pytest. Leurs bilans sont tirés des sorties complètes `.tmp/executo/sorties/20261224-0434*` à `20261224-0447*`.
- La partie 3 a duré 491 s, sous la limite de 15 min. Aucune relance à la main.
- Captures : aucune capture prise par cette suite hors de la commande elle-même.
