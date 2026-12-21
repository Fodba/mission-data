# Journal de Codo-2

Tenu en temps réel par Codo-2 : une ligne « - HH:MM · action » par étape, « - HH:MM · FIN : … » en fin de tâche (voir `coordination/PROTOCOLE.md`).

- 20:12 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 20:12 · lecture du ticket T13 prototype niveau B (Piloto 20:25)
- 20:20 · lu menaces §9-10, spec noyau, ADR-0003, noyau.py, noyau_worker.py, banc.py ; plan : module ctypes `prototypes/niveau_b/confinement.py` (SID, ACE, étiquette, jeton, job, lancement, preuve), sonde lancée dans le jeton, banc d'un jeu sur quelques missions ; copies de l'interpréteur et de site-packages dans .tmp/codo-2/proto-b (ACE impossibles sur le vrai .venv hors de ma zone)
- 20:25 · écrits prototypes/niveau_b/confinement.py (ctypes), sonde.py, mesurer.py ; lancement de « preparer » (copies interpréteur + site-packages, ACE chronométrées)
- 20:27 · « preparer » vert (copie interpréteur 17 s, site-packages 70 s, ACE héritable sur 19 091 entrées en 11,5 s) ; résultats dans .tmp/codo-2/proto-b/resultats.json
- 20:27 · BLOCAGE : le garde-fou signale un écart après cette commande (configuration/codex.json modifié, hors de ma zone ; mon script n'écrit que dans .tmp/codo-2/proto-b et pose des ACE sur mission_data/, prototypes/ et la racine du worktree). Arrêt sans réparation, main rendue.
- 20:27 · FIN : interrompu sur écart du garde-fou. Reprise : rien commité ; prochaines étapes « mesurer demarrage », « sonde », « banc titanic s1.charger s1.graph_distribution s2.baseline s3.cv s3.ensembles s3.sauvegarde », « nettoyer » (retire les ACE du SID commun dans le worktree), rapport docs/securite/prototype-niveau-b.md, commit.
- 20:28 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 20:41 · reprise lue (Piloto 20:40, fausse alerte levée) ; worktree : prototypes/ non suivi (confinement.py, sonde.py, mesurer.py), rien commité ; .tmp/codo-2/proto-b présent (resultats.json, etat.json)
- 20:44 · « mesurer demarrage » : les 3 démarrages meurent en 0xC0000022 (accès refusé à l'initialisation, avant toute sortie) ; preuve lue correcte (intégrité 4096, 3 SID restreignants, 1 privilège, job, sans enfant). Hypothèse : objets du noyau Windows (\Sessions\N\BaseNamedObjects, propre jeton/processus via DACL par défaut) refusés aux SID restreignants ; ajout d'une matrice « variantes » (Tous S-1-1-0, RESTREINT S-1-5-12, connexion, DACL par défaut)
- 20:47 · « variantes » : sans Tous (S-1-1-0) ni RESTREINT (S-1-5-12) → 0xC0000022 ; avec l'un des deux → 0xC0000142, comme le témoin sans SID restreignant. Hypothèse pour 0xC0000142 : CREATE_NO_WINDOW crée quand même un conhost, que le job (1 processus) et la politique sans enfant refusent ; essai DETACHED_PROCESS (aucune console, tubes seuls)
- 20:50 · DETACHED_PROCESS confirmé (témoin passe de 0xC0000142 à « ok »). Matrice : Tous (S-1-1-0) indispensable (sans lui 0xC0000022 ; RESTREINT seul → 0xC0000142) ; DACL par défaut ouverte au SID du noyau indispensable (sans elle, Python meurt : « failed to get random numbers ») ; connexion inutile. Jeton retenu : Users + Tous + commun + noyau, DACL par défaut ; sonde et banc passés dessus
