# T27 · corrections du tour 1

Commit relu : 8977684cf301929e4e3b972704725a3765d4aed8. Liste unique de tous les relecteurs (testo, securo).

1. **majeur** · tests/test_barre_haut.py:380 · testo (cause : test)
   - Constat : La correction de la course de test_rco22 (garde `gardeDePage` dans pageAccueil et pageIntroduction, erreur d'une navigation abandonnée ignorée par le routeur, app.js:115) n'est prouvée par aucun test de la suite : seule la reproduction .tmp/codo-2/course_accueil.py l'a montrée. Aucun changement de code demandé : le code de 8977684 est juste (tests ci-dessous verts).
   - Correction : Testo commite dans le worktree ses 5 tests prêts (.tmp/testo/t27/test_barre_haut.py : test_t27_accueil_tardif_ne_recouvre_pas_les_cours ×4 [/api/preferences|/api/accueil × réponse|échec] et test_t27_introduction_passee_puis_cours_avant_l_enregistrement), vus rouges sur 090e48f pour la bonne raison (accueil ou « Impossible d'afficher cette page » écrit sur les cours) et verts sur 8977684 ; il les enregistre par revue.mjs tests --sans-rouge (code déjà corrigé, rouge vu hors harnais) ; puis nouvelle demande de revue.
   - Test : Les 5 tests T27 : un appel de l'accueil ou l'enregistrement de « Passer l'introduction » est retenu par le navigateur, le joueur ouvre les cours, la réponse tardive (réussie ou en 500) ne recouvre ni la page des cours ni sa barre, l'adresse reste #/cours.
