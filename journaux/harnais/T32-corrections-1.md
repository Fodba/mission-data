# T32 · corrections du tour 1

Commit relu : 3b9f1a29a802897dabdbbd1de34d94d512c462af. Liste unique de tous les relecteurs (testo).

1. **majeur** · mission_data/web/style.css:592 · testo (cause : code)
   - Constat : La grille `.domaines` de la page des compétences (`repeat(auto-fill, minmax(360px, 1fr))`) s'applique aussi au `div.domaines` de la carte « Compétences » de la colonne latérale de la page des missions (campagne.js:116, colonne de 320 px). Chaque `div.domaine` y occupe 19 à 379 px pour 320 px : à 1280 px la page déborde de 11 px à droite (test_barre_haut::test_t20…[carte-1280] et [epilogue-1280] rouges sur dev depuis le merge de T29, toujours rouges sur 3b9f1a2) ; à 1920 px la page ne déborde plus mais les domaines sortent toujours de leur carte.
   - Correction : Lever la collision de classes : soit une classe propre à la liste de la carte latérale (campagne.js:86 et 116) avec sa propre règle, soit borner la grille à la page des compétences (sélecteur de competences.js:25). Le rendu de la page des compétences ne change pas.
   - Test : tests/test_barre_haut.py::test_t20_barre_du_haut_sur_une_ligne_sans_debordement[carte-1280] et [epilogue-1280] (existants, rouges) ; tests/test_barre_pages_longues.py::test_t32_4_aucun_debordement_horizontal_de_la_page_ni_des_cartes (17 écrans × 900×600, 1280×720, 1920×1080 : page sans débordement, aucun élément hors d'une carte ou d'une colonne latérale ; rouges sur 3b9f1a2 : missions-1280x720 et missions-1920x1080), avec son témoin test_t32_4_la_mesure_voit_un_debordement (vert).
