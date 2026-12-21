# Journal de Codo-2

Tenu en temps réel par Codo-2 : une ligne « - HH:MM · action » par étape, « - HH:MM · FIN : … » en fin de tâche (voir `coordination/PROTOCOLE.md`).

- 20:12 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 20:12 · lecture du ticket T13 prototype niveau B (Piloto 20:25)
- 20:20 · lu menaces §9-10, spec noyau, ADR-0003, noyau.py, noyau_worker.py, banc.py ; plan : module ctypes `prototypes/niveau_b/confinement.py` (SID, ACE, étiquette, jeton, job, lancement, preuve), sonde lancée dans le jeton, banc d'un jeu sur quelques missions ; copies de l'interpréteur et de site-packages dans .tmp/codo-2/proto-b (ACE impossibles sur le vrai .venv hors de ma zone)
- 20:25 · écrits prototypes/niveau_b/confinement.py (ctypes), sonde.py, mesurer.py ; lancement de « preparer » (copies interpréteur + site-packages, ACE chronométrées)
- 20:27 · « preparer » vert (copie interpréteur 17 s, site-packages 70 s, ACE héritable sur 19 091 entrées en 11,5 s) ; résultats dans .tmp/codo-2/proto-b/resultats.json
- 20:27 · BLOCAGE : le garde-fou signale un écart après cette commande (configuration/codex.json modifié, hors de ma zone ; mon script n'écrit que dans .tmp/codo-2/proto-b et pose des ACE sur mission_data/, prototypes/ et la racine du worktree). Arrêt sans réparation, main rendue.
- 20:27 · FIN : interrompu sur écart du garde-fou. Reprise : rien commité ; prochaines étapes « mesurer demarrage », « sonde », « banc titanic s1.charger s1.graph_distribution s2.baseline s3.cv s3.ensembles s3.sauvegarde », « nettoyer » (retire les ACE du SID commun dans le worktree), rapport docs/securite/prototype-niveau-b.md, commit.
