# T29 · corrections du tour 1

Commit relu : 378ada9ba1a4d541f573ae418f62f5710c33e462. Liste unique de tous les relecteurs (testo).

1. **majeur** · mission_data/web/js/guide.js:61 · testo (cause : test)
   - Constat : Comportement nouveau non testé : groupes « Erreurs » et « Avertissements » de la liste du guide, compteur qui suit la recherche, groupe masqué quand il n'a plus de fiche (guide.js:28-33 et 61-66). Aucun test du dépôt n'ouvre la recherche du guide (grep « liste-guide », « Rechercher dans le guide » : seul test_panneaux_lateraux, qui mesure la hauteur).
   - Correction : Aucune dans le code : Testo écrit le test, enregistré par revue.mjs tests (sans rouge possible, le code existe déjà : témoin de mesure dans le test).
   - Test : Navigateur, #/guide-erreurs à 1280×720 : sans recherche, deux groupes titrés « Erreurs » et « Avertissements », compteur de chacun = nombre de ses liens = nombre de fiches de /api/guide-erreurs avec avertissement faux / vrai ; après une recherche qui ne retient que des erreurs (mot tiré d'une fiche d'erreur), compteur = liens visibles et groupe « Avertissements » masqué ; recherche vidée : comptes initiaux revenus ; recherche sans résultat : aucun groupe visible. Témoin : un compteur faussé à la main est détecté.
2. **majeur** · mission_data/web/js/campagne.js:66 · testo (cause : test)
   - Constat : Comportement nouveau non testé : la tuile d'une mission indisponible porte aria-disabled="true" (l'infobulle title est supprimée) et son nom accessible dit « Indisponible : <raison> ». test_t29_missions_indisponibles_lisibles accepte un cadre différent à la place du libellé et ne vérifie ni l'état désactivé exposé ni l'absence de navigation au clic (campagne.js:122).
   - Correction : Aucune dans le code : Testo écrit le test, enregistré par revue.mjs tests.
   - Test : Page des missions (exemple Mutuelle Horizon Santé), pour chaque mission indisponible de l'API : get_by_role('button', disabled=True) trouve sa tuile, nom accessible contenant « Indisponible : » suivi de la raison de l'API ; clic sur la tuile : adresse inchangée ; une tuile jouable n'est pas désactivée.
