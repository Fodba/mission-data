# T25 · corrections du tour 1

Commit relu : 038414cd65126d7dcbd0788960cb6f804fb8fac3. Liste unique de tous les relecteurs (testo, securo).

1. **majeur** · tests/test_panneaux_lateraux.py:230 · testo (cause : test)
   - Constat : Périmètre élargi par Fef à tous les écrans : ECRANS ne couvre ni le guide des erreurs (#/guide-erreurs, aside collant auquel 038414c applique collerSansCouper, guide.js:45, style.css:231) ni la page d'un cours hors partie (#/cours/<id>, même .sommaire) ; la docstring affirme à tort que les autres écrans n'ont pas de colonne collante. Le critère de rendu « pas de seconde barre de défilement » n'est pas vérifié.
   - Correction : Testo : ajouter les écrans guide-erreurs et cours-hors-partie (sans partie, par request.getfixturevalue) aux 4 tailles, et vérifier que .cote, .panneau-cible, .lateral et l'aside du guide n'ont pas d'overflow propre. Fichier prêt : .tmp/testo/t25/test_panneaux_lateraux.py (33/33 vert sur 038414c). Aucun changement de code demandé à Codo-2.
   - Test : test_t25_chaque_bloc_du_panneau_lateral_est_atteignable[guide-erreurs|cours-hors-partie-<taille>] : chaque bloc lu en entier sans fin de colonne ; assertion defileLuiMeme faux pour les panneaux de PANNEAUX_SANS_DEFILEMENT. Non vu rouge sur 038414c~1 : le panneau du guide tient dans la fenêtre aux 4 tailles (8 cas verts sur une copie à 038414c~1) ; garde contre la régression.
