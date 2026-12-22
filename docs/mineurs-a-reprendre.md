# Mineurs à reprendre plus tard

Règle de Fef (chat, 2026-12-22) : lors des revues, les points **mineurs** sont notés ici pour être repris plus tard ; les autres (bloquant, majeur) sont traités tout de suite, avant le merge. Piloto tient ce fichier ; un ticket de reprise est ouvert avant l'audit T06.

| Origine | Point | Fichier / lieu | Source |
|---|---|---|---|
| T23 (Securo) | Un `ctx` construit hors verrou pendant une suppression recrée le dossier et y réécrit `dossier_client.csv` (R-SEC-13) | `partie.py:114`, `contexte.py:50-52` | coordination/codo-1.md 16:40 |
| T23 (Securo) | Si l'effacement d'une partie échoue, elle reste « en suppression » jusqu'au relancement (affichée, 404, non supprimable) | `partie.py` | piloto.md 16:40 |
| T23 (Testo) | Deux créations du même fichier dans la même seconde : même identifiant de partie, erreur 500 | `partie.py:71` | piloto.md 17:37 |
| T23 (Testo) | Valeurs par défaut `derniere=lambda: None` inutiles | `partie.py` (`prechauffer_noyau`, `liberer_noyau_prechauffe`) | piloto.md 17:37 |
| T09 (Testo) | `NOM_IMAGE.match` accepte un `\n` final : passer à `fullmatch` | `cours.py:201` | codo-2.md 19:15 |
| T09 (Testo) | Reste de brouillon `${""}` dans un gabarit | `cours.js:369-370` | codo-2.md 19:15 |
| T09 (Testo) | Deux `if (!entree)` successifs : un seul `if … else` | `cours.js:280-282` | codo-2.md 19:15 |
| T09 (Testo) | Focus rendu au bouton « Cours » à la fermeture du panneau (clavier) | `cours.js:474` | codo-2.md 19:15 |
| T09 (Concepto) | C1 : le « piège » ne cite pas le message que le joueur verra (R-CO-05), sur les 3 thèmes relus, probablement les 20 | `mission_data/cours/*.md` | piloto.md 20:15 |
| T09 (Concepto) | C2 : l'ouverture ne situe pas le dossier client (R-CO-04) : `evaluer`, `temps` | idem | idem |
| T09 (Concepto) | C3 : plusieurs notions sur une ligne non commentée (R-CO-06) : `nettoyer.md:103`, `temps.md:28-29`, `evaluer.md:31` | idem | idem |
| T09 (Concepto) | C4 : termes absents du lexique ou non marqués (score, index, moyenne glissante, expression régulière, casse, bruit ; « arbre » dans `evaluer`, MAE dans `temps`) (R-CO-07) | idem, lexique | idem |
| T09 (Concepto) | Une douzaine de mineurs propres à un thème (ex. « trois colonnes » alors qu'il y en a quatre, `evaluer.md:25`) ; 17 thèmes non relus | idem | idem |
| T20 (Testo) | Barre d'avant-partie non couverte par le test | `tests/test_barre_haut.py` | plan T20 |
| T12 (Securo) | Deux mineurs de contre-vérification de 0c831b8 | voir coordination/codo-1.md 10:30 | piloto.md |
| T09 (Securo) | `pid` de l'adresse placé tel quel dans des chaînes HTML (R-SEC-09) : même défaut que `app.js:25` et `mission.js:559-560` ; à corriger partout (décoder/contrôler `pid` à la source, `app.js:91`) | `cours.js:385, 490, 578, 640` | piloto.md 19:35 |
| T14 (Securo) | Tout `WinError 10013` donne M-NO-15 même si la sonde du noyau a mesuré « ouvert » ou si le 10013 vient d'un `bind` sur un port exclu (R-SEC-26) : ne garder la nature « reseau » que si `Noyau.reseau == RESEAU_BLOQUE` | `preambule_noyau.py:232`, `rendu.py:572` | piloto.md 20:58 |
| T14 (Securo) | En session administrateur, le banc `lancer` du script de pare-feu tourne quand même : sauter les essais si `_est_administrateur()` | `tests/test_pare_feu_script.py:189-196` | idem |
| T14 (Securo) | Aucun test ne garde que `SONDE_IMPOSEE` n'est écrit que par les tests : recherche dans `mission_data/**/*.py` | `tests/test_sonde_reseau.py:172` | idem |
| T14 (Securo) | M-NO-15 a deux textes (`noyau.md:46` et `erreurs-expliquees.md:116`) : à unifier (Concepto) | docs/specs | idem |
