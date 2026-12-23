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
| T16 (Testo) | `syntaxe` sans numéro de ligne : « Python ne comprend pas la ligne . » | `erreurs.py:571-575` | rapport Testo 21:15 |
| T16 (Testo) | « le tableau » entre accents graves comme un nom de variable quand le DataFrame n'a pas de nom | `erreurs.py:547-555` | idem |
| T16 (Testo) | `_tableau_concerne` peut citer le mauvais tableau (colonnes les plus proches) | `erreurs.py:436-444` | idem |
| T16 (Testo) | `evaluer` : un `erreur` non texte rompt le noyau puis lève `ErreurJoueur` ; après la rupture, `ErreurNoyau` | `noyau.py:492-500` | idem |
| T16 (Testo) | Textes en double avec `messages.py` : `cadrage.js:81-90` (M-ER-08, commentaire faux), `outils.js:35-73` (M-ER-05, 09, 11) | JS | idem |
| T16 (Testo) | Un 404 hors `/api/parties/` donne M-ER-11 (cours absent : « fichier n'est plus disponible ») | `outils.js:85`, `sorties.js:305-308` | idem |
| T16 (Testo) | 404 en texte simple, pas au format R-ER-24 ; mission inconnue affiche M-ER-05 | `serveur.py:150, 378, 510` | idem |
| T16 (Testo) | `simplefilter("always")` : boucle qui avertit à chaque ligne plus lente ; à mesurer | `noyau_worker.py:228` | idem |
| T16 (Testo) | `COURS_DU_THEME` : catalogue côté client ; libellé « Revoir le cours » manque avant `/api/competences` | `sorties.js:180` | idem |
| T16 (Testo) | Noms réservés Windows (`CON.csv`, `NUL.csv`) non traités dans `_nom_import` (pas de fuite ; avis Securo) | `serveur.py:222` | idem |
| T11/T16 | `test_rsec22_entier_geant_refuse_vite` : seuil de durée fragile sous charge ; démarrage serveur > 60 s dans `test_erreurs_client` (même symptôme ailleurs) | tests | idem |
| T14 (Testo) | `test_t23_preparation_annoncee_pendant_le_prechauffage` a échoué une fois dans un lot sous charge (passe seul, non reproduit) | tests | piloto.md 22:22 |
| T14 (Testo) | `graphisme/maquettes/bac-a-sable.html:8-9` garde la vue « non-isole » (Grapho, T05) | graphisme | idem |
| T14 (Testo) | Aucun test ne couvre les liens de l'écran « Préparation du bac à sable… » | tests | idem |
| T24 (Testo) | L'erreur tardive d'une page abandonnée peut recouvrir la page ouverte | `app.js:93-96` | idem |
| T16 (Testo) | Il manque une espace après `=` | `erreurs.py:458` | idem |
| Retrait de l'option (Concepto) | `docs/securite/menaces.md:125` et `:209` citent encore l'option (Securo) ; `graphisme/charte.md:53` (Grapho) | docs, graphisme | piloto.md 22:00 |
