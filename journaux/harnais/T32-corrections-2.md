# T32 · corrections du tour 2

Commit relu : f60364cb6a10f107a4d2b79caf55fe77ff7b6766. Liste unique de tous les relecteurs (testo).

1. **majeur** · tests/test_barre_pages_longues.py · testo (cause : test)
   - Constat : Aucun test ne prouvait que la réécriture de f60364c laisse le rendu inchangé : valeurs fixes passées sur --haut-barre (colonnes latérales et sommaire collants, max-height du sommaire, scroll-margin-top des sections, titres, termes, chapitres, y compris 118 px à 900 px) et grilles de jauges (.domaines de la page des compétences, .jauges-domaines de la carte Compétences à 900 px). Les tests 2 et 3a prouvent seulement que rien n'est masqué, pas que les valeurs sont celles d'avant.
   - Correction : Contrôle (5) écrit par Testo (non commité : branche figée pendant la revue) : test_t32_5_reglages_sous_la_barre_et_grilles_de_jauges_inchanges (8 écrans x 3 tailles) et son témoin test_t32_5_la_mesure_voit_un_reglage_change. 25 verts sur f60364c. Rien à changer au code : à commiter et enregistrer par Testo dès que la branche est dégelée.
   - Test : Valeurs calculées égales à celles de 110a6db : top min(72, 100vh - hauteur - 16) des panneaux collants, sommaire 76 px / 100vh - 96 px au-delà de 900 px, marges d'ancre 70/72 px (118 px à 900 px), termes 70 px, chapitres 72 px ; .domaines minmax(360px, 1fr) écart 16 px ; .jauges-domaines minmax(180px, 1fr) écart 0 x 24 px jusqu'à 1050 px, empilées pleine largeur au-delà ; témoin : --haut-barre à 60 px, grille .domaines à une piste, jauges remises en grille à 1280 px, tous relevés.
