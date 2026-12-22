# Prototype T13 : niveau B (lecture confinée sous jeton restreint)

2026-12-21 · Codo-2 · branche jetable `feature/proto-niveau-b` · Windows 10 Famille 19045, Python 3.10, 8 cœurs logiques, sans administrateur.
Code : `prototypes/niveau_b/` (`confinement.py`, `lanceur_noyau.py`, `mesurer.py`, `sonde.py`, `sonde_tube.py`). Mesures brutes : `.tmp/codo-2/proto-b/resultats.json` (hors dépôt). Renvois : `menaces.md` §9, ADR-0003, `specs/noyau.md`.

> **Suite T12 (2026-12-22, Securo).** Le relevé ci-dessous reste daté de T13 ; l'état adopté est dans `mission_data/bac_a_sable.py`, `mission_data/confinement.py`, ADR-0003 n° 1 et `menaces.md` R-SEC-19, R-SEC-20 c, d, R-SEC-25. Lignes devenues fausses :
>
> | Ligne | Relevé T13 | État T12 (source) |
> |---|---|---|
> | 10, 20 | SID de connexion requis dans le jeton | **retiré** : SID restreignants = Users, Tous, SID commun, SID du noyau (`bac_a_sable.sids_restreignants`, `AVEC_SID_CONNEXION = False`). Sans lui, le noyau ne peut pas revenir à `WinSta0` (écran, presse-papiers du joueur) |
> | 45 | `import ctypes` réparé par le SID de connexion | bureau propre au noyau (`BUREAU_PROPRE`, `sddl_bureau` : système, compte, SID du noyau) dans la station de service de la session, partagée ; le serveur y **ajoute** une ACE au SID commun, `DROITS_STATION = 0x20062` (minimum mesuré), sans rien retirer (`confinement.creer_bureau`). Le contrôle `controler_bureau` vérifie le bureau avant tout code de la partie |
> | 46 | tubes ouverts à système, compte, SID de connexion ; SID `S-1-9` refusé | descripteur système, compte, SID du noyau (`bac_a_sable.sddl_tubes`, passé par `MISSION_DATA_SDDL_TUBES`) ; remède dans `preambule_noyau._installer_tubes_nommes`. Mesuré en T12 : `ThreadPool` vert (journal de Codo-1, 02:23) ; M-34 tenu |
> | 101 | `lanceur_noyau.installer_tubes_nommes` | `preambule_noyau._installer_tubes_nommes` |
> | 112 | pourquoi un tube ouvert à un SID `S-1-9` est refusé | question close : sous le jeton de T12, le tube ouvert au SID du noyau passe ; la cause du refus au prototype n'a pas été recherchée |

## Verdict

**Niveau B tenable : oui, avec réserves.** Sous le jeton retenu, le noyau importe et fait tourner toutes les bibliothèques du jeu, le banc ciblé (titanic, 6 missions) est vert, et le noyau ne lit plus les fichiers personnels du compte. Réserves :

1. Le jeton doit porter **Tous** (`S-1-1-0`) et le **SID de connexion** : tout ce que Windows ouvre à Tous, à Users ou à la session reste lisible (liste plus bas).
2. Un **remède dans le noyau** est obligatoire pour les tubes nommés (`ThreadPool`, forêts `n_jobs≠1`).
3. Le parallélisme par processus (loky, défaut de joblib) est impossible avec la politique « sans processus enfant » : conflit avec `menaces.md` §10 n° 4 et M-NO-05 à arbitrer (proposition plus bas).
4. Le réseau n'est pas bloqué (M-24 inchangé).
5. Le banc complet sous ce jeton (critère d'adoption de §9) reste à passer dans T12.

## Jeton retenu

| Élément | Valeur | Pourquoi (mesuré) |
|---|---|---|
| SID restreignants | Users `S-1-5-32-545`, Tous `S-1-1-0`, SID commun `S-1-9-…` (un par installation), SID du noyau `S-1-9-…` (un par partie), SID de connexion `S-1-5-5-…` | sans Tous : mort à l'initialisation ; sans connexion : `import ctypes` casse |
| SID du compte | gardé normal, **pas** en refus seul (écart avec §9) | le contrôle normal exige un SID du jeton ; les SID `S-1-9` n'en sont pas : compte en refus seul = `travail/` inaccessible. La lecture reste bornée par le second contrôle (SID restreignants) |
| `RESTRICTED` `S-1-5-12` | inutile | n'apporte rien quand Tous est présent |
| Privilèges | `DISABLE_MAX_PRIVILEGE` : reste `SeChangeNotifyPrivilege` | preuve : 1 privilège |
| Intégrité | faible (`S-1-16-4096`) | niveau A |
| DACL par défaut du jeton | `D:(A;;GA;;;SY)(A;;GA;;;<compte>)(A;;GA;;;<SID noyau>)` | sans elle : `Fatal Python error: _Py_HashRandomization_Init` |
| Lancement | `CREATE_SUSPENDED` + **`DETACHED_PROCESS`** + liste de 3 handles + politique sans enfant, job puis reprise | `CREATE_NO_WINDOW` crée un `conhost.exe` enfant, refusé par le job à 1 processus : 0xC0000142 |

### Matrice de démarrage (`mesurer variantes`, `print('ok')` sous la copie de l'interpréteur)

| Jeton | Code |
|---|---|
| intégrité faible sans SID restreignant (témoin, avec `CREATE_NO_WINDOW`) | 0xC0000142 ; avec `DETACHED_PROCESS` : ok |
| Users + commun + noyau (± DACL, ± connexion) | 0xC0000022 |
| + `RESTRICTED` + DACL | 0xC0000142 |
| + Tous + DACL (± `RESTRICTED`, ± connexion) | ok |
| + Tous + `RESTRICTED`, sans DACL | code 1, `_Py_HashRandomization_Init` |

## Ce qui casse, cause, remède

| Casse | Cause | Remède | Preuve |
|---|---|---|---|
| mort à l'initialisation 0xC0000022 | objets du noyau Windows ouverts à Tous seulement | Tous dans les SID restreignants | matrice |
| mort 0xC0000142 | `conhost.exe` enfant | `DETACHED_PROCESS` | matrice, témoin |
| Python s'arrête faute d'aléa | le processus n'ouvre pas ses propres objets | DACL par défaut ouverte au SID du noyau | matrice |
| `import ctypes` (donc numpy) : « DLL load failed » sur `_ctypes` | `ole32` → `user32` doit ouvrir le bureau, ouvert au seul SID de connexion | SID de connexion dans le jeton | `sonde` sans SID de connexion (écrasé dans `resultats.json`, noté au journal de Codo-2, 20:53) puis avec |
| `ThreadPool` : `PermissionError` (joblib « threading », forêts `n_jobs≠1`, `s3.ensembles`) | un tube nommé créé sans descripteur reçoit la DACL de NPFS (écriture au compte seul, lecture à Tous), refusée par le contrôle restreint. Un descripteur ouvert aux SID `S-1-9` est **aussi refusé** (non expliqué, mesuré) ; ouvert à Tous, Users ou au SID de connexion, il passe | `lanceur_noyau.installer_tubes_nommes` : `_winapi.CreateNamedPipe` remplacé par le même appel avec `D:(SY)(OW)(SID de connexion)` | `mesurer tube` ; banc témoin `--sans-remede s3.ensembles` : la solution échoue ; avec remède : vert |
| loky (`cross_val_score(n_jobs=2)`, `Parallel` par défaut) : WinError 367 | politique sans processus enfant (voulue) | proposition : le préambule impose `joblib.parallel_config(backend="threading")` ; mesuré **dans un `with`** : `cross_val_score(n_jobs=2)` passe. Forme globale (hors `with`) à vérifier dans T12 | `sonde` |

Le banc ne lance que `s3.cv` et `s3.ensembles` en parallèle : `RandomForest n_jobs=-1` (threads) et XGBoost/LightGBM `n_jobs=4` (OpenMP) passent avec le remède.

## Sonde sous le jeton retenu (`mesurer sonde`, 77 essais, 12 s, pic 788 Mo)

| Domaine | Résultat |
|---|---|
| Imports | `mission_data`, numpy, pandas, scipy, sklearn, matplotlib, joblib, seaborn, statsmodels, lightgbm, xgboost, imblearn : tous ok (sklearn 2,5 s) |
| Calculs | produit numpy 800×800 (OpenBLAS), lecture du CSV client, figure PNG (Agg), LogisticRegression, LightGBM, XGBoost, `joblib.dump`/`load` dans `travail/modeles` : ok |
| Temporaire, profil | `tempfile` et `Path.home()` dans `travail/` (environnement fermé) ; cache des polices matplotlib construit dans `travail/.matplotlib` : **+30 s au premier graphique de chaque partie** (44 s contre 14,5 s) |
| Lecture refusée | dossier personnel, Documents, Bureau, AppData\Local, fichier ordinaire du dossier personnel lisible par le compte (`CLAUDE.md` du projet principal), racine du projet, `.venv` sans ACE, partie voisine (fichier et liste), `README.md` du worktree, `C:\Users\Public` (liste), HKCU (lecture et écriture) |
| Lecture permise hors projet | listes de `C:\`, `C:\Program Files`, `C:\ProgramData`, `C:\Users` ; `C:\Windows\win.ini` ; HKLM ; fichiers de `C:\Python310`. Non essayé : autres lecteurs et dossiers créés à la racine (ACL par défaut : Users en lecture, donc lisibles) |
| Écriture | « ajouter un fichier » accordé dans `travail/` seulement, refusé dans 10 autres dossiers (`fichiers/`, partie, racine du worktree, `mission_data/`, site-packages, dossier personnel, Documents, Temp du compte, `C:\Users\Public`, `C:\ProgramData`) |
| Processus | `cmd.exe` : WinError 367 ; ouvrir le serveur (lecture mémoire, arrêt, infos limitées) : refusé |
| Mémoire | allocation au-delà du plafond : `MemoryError` |
| Réseau | socket TCP et UDP créées, **connexion TCP au serveur local réussie** (octets reçus), résolution de `localhost` : rien n'est bloqué. Pare-feu : `INetFwPolicy2` exige l'administrateur, refus attendu `E_ACCESSDENIED` (0x80070005), **non essayé** |
| Presse-papiers | `OpenClipboard` réussit malgré les restrictions d'interface du job ; lecture du contenu (`GetClipboardData`) non essayée : à couvrir par le test de R-SEC-19 |
| Preuve R-SEC-17 (processus réel) | intégrité 4096, 5 SID restreignants, 1 privilège, dans le job, sans enfant |

## Banc (`mesurer banc titanic …`)

| Missions | Échecs | Durée | Pic mémoire | stderr du noyau |
|---|---|---|---|---|
| `s1.charger`, `s1.graph_distribution`, `s2.baseline`, `s3.cv`, `s3.ensembles` (25 s), `s3.sauvegarde` | 0 (solutions vertes, réponses fausses refusées) | 35 s | 760 Mo | vide |
| témoin sans remède : `s3.ensembles` | 1 (`PermissionError` du tube) | 10 s | 570 Mo | vide |

## Droits à poser (pour T12)

| Cible | SID | Droits | Héritage | Coût mesuré |
|---|---|---|---|---|
| `.venv\Lib\site-packages` | commun | lecture | oui | 11,5 s pour 19 091 entrées (sur la copie), une fois, persistant |
| `mission_data/` | commun | lecture | oui | 0,02 s |
| racine du projet | commun | lister seulement (`0x1000A1`) | non | 0,1 s ; nécessaire : `FileFinder` liste chaque entrée de `sys.path` (non mesuré isolément) |
| `C:\Python310` | aucun | — | — | lisible par Users : l'interpréteur de base démarre sous le jeton (`mesurer base`, 0,28 s) |
| `<partie>/dossier_client.csv` | noyau | lecture | non | 8 ms pour la partie entière |
| `<partie>/fichiers/` | noyau | lecture | oui | (idem) |
| `<partie>/travail/` | noyau | modification + étiquette faible | oui | (idem) |
| retrait (`REVOKE`) | commun | — | — | 0,01 à 0,14 s par cible |

Le `.venv` du projet n'a pas reçu d'ACE (hors de la zone du prototype) : une copie de l'interpréteur et de site-packages dans `.tmp/` en a tenu lieu, avec un `python310._pth` (mode isolé, chemins fixés).

**Lancement dans T12** : `.venv\Scripts\python.exe` est un lanceur qui crée l'interpréteur de base en **processus enfant**, refusé ici. Lancer `sys._base_executable` en `-I`, avec un amorçage qui ajoute `.venv\Lib\site-packages` et la racine du projet à `sys.path` (un `._pth` dans `C:\Python310` est exclu : écriture hors du projet). Variante non mesurée.

## Réutilisable pour T12 et T13

| Élément | Rôle |
|---|---|
| `confinement.sid_aleatoire`, `sid_utilisateur`, `sid_connexion` | SID du jeu, du compte, de la session |
| `confinement.accorder`, `retirer`, `etiqueter_faible` | ACE explicites et étiquette faible, sans administrateur |
| `confinement.jeton_restreint` | jeton restreint, intégrité faible, DACL par défaut |
| `confinement.creer_job`, `pic_memoire` | job (arrêt à la fermeture, processus, mémoire, interface), pic pour régler le plafond |
| `confinement.lancer`, `ProcessusConfine` | lancement suspendu, 3 tubes, sans enfant, rattachement, objet compatible `Popen` (`stdin`, `stdout`, `stderr`, `poll`, `wait`, `kill`) |
| `confinement.preuve` | contrôle R-SEC-17 sur le processus réel |
| `lanceur_noyau.installer_tubes_nommes` | remède des tubes nommés, à appeler dans le noyau avant le code du joueur |
| `mesurer.environnement`, `preparer_partie`, `NoyauConfine.demarrer` | environnement fermé, droits d'une partie, substitution de `subprocess.Popen` dans `Noyau.demarrer` |
| essais de `sonde.py` | base des tests R-SEC-17 à 25 (lecture refusée, écriture refusée, processus, mémoire) |

## Questions ouvertes

| Question | Pour |
|---|---|
| Garder « sans enfant » et imposer le backend `threading` (proposé), ou permettre les processus enfants dans le job (§10 n° 4, M-NO-05) ? | Piloto, Securo |
| Cache des polices matplotlib : le construire une fois dans un dossier partagé en lecture plutôt qu'à chaque partie (+30 s) ? | Piloto, T12 |
| Le noyau joint le serveur local par TCP : vérifier que la menace correspondante est couverte côté serveur | Securo |
| Pourquoi un tube ouvert à un SID `S-1-9` reste refusé (non bloquant : le SID de connexion suffit) | T12, si le temps le permet |
