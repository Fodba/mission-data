# T26 · corrections du tour 1

Commit relu : bef5b42080cd9ef1f3ece99cc9f4f81f7f80d810. Liste unique de tous les relecteurs (testo, securo).

1. **majeur** · tests/test_partie.py:47 · testo (cause : test)
   - Constat : test_score_indice_et_essai attend un gain de 70 (100 - 20 - 10) ; le jeu donne 80, ce qui est conforme à R-ER-15 : une soumission sans `reponse` (M-ER-01) n'est pas un essai raté et ne coûte rien. Test périmé depuis T16, rouge sur dev comme ici (vu rouge à 11:29 : assert 80 == 70).
   - Correction : Testo corrige le test : gain et xp attendus 80, commentaire « 100 - 20 (indice) ; la soumission sans reponse n'est pas comptée (R-ER-15) », et vérifie que le nombre d'essais n'a pas bougé après M-ER-01. Aucun changement de code.
   - Test : tests/test_partie.py::test_score_indice_et_essai (R-ER-15) : gain 80, xp 80, essais inchangés après la soumission sans reponse ; enregistré par revue.mjs tests --sans-rouge (le code est déjà conforme)
