# Causes de reprise — run du 2026-12-21 au 2026-12-23

Corrections rendues en revue et renvoyées à Codo (Testo, Securo, Concepto), d'après les boîtes `coordination/`. Une ligne par correction, dédoublonnée quand deux relecteurs relèvent le même défaut ; les mineurs sont exclus. Gravité « non notée » : correction renvoyée à Codo dans le ticket sans gravité écrite (la plupart des revues de Testo). Cause : le premier maillon où le défaut aurait pu être arrêté. **Spécification incomplète** : la règle ou le texte manquait et la spec a dû changer. **Test manquant** : la règle était écrite, mais les tests écrits avant le code ne la contrôlaient pas. **Erreur de code** : règle implicite (concurrence, robustesse, régression) qu'aucun test écrit d'avance ne visait. **Contenu inexact** : texte ou chiffre d'un cours. **Environnement** : comportement de Windows ou de Python que personne n'avait mesuré.

| # | Ticket | Correction (fichier) | Relevée par | Gravité | Cause |
|---|---|---|---|---|---|
| 1 | T10 | websockets non gardés (`securite.py:149`, R-SEC-01) | Testo 18:04 | non notée | test manquant |
| 2 | T10 | lecture sans délai, tube jamais vidé (`outils/captures.py:38`) | Testo 18:04 | non notée | erreur de code |
| 3 | T11 | numéros de ligne non échappés, schéma des sorties non fermé (`sorties.js:127,142`, `noyau.py`, R-SEC-23) | Securo 21:58 n° 1 | bloquant | test manquant |
| 4 | T11 | grand entier décodé en temps quadratique (Python 3.10.5, `noyau.py:214`) | Securo 21:58 n° 2 | majeur | environnement |
| 5 | T11 | mémoire de `json.loads` non bornée, `MemoryError` non attrapée (`noyau.py:35,213-216`, R-SEC-22) | Securo 21:58 n° 3 | majeur | test manquant |
| 6 | T11 | figures invalides hors du plafond (`noyau.py:174-203`, R-NO-12 réalignée par D-44) | Securo 23:15 n° 7, Testo 22:53 n° 1 | majeur | spécification incomplète |
| 7 | T12 | station de service partagée, bureau propre contourné (`confinement.py:557`) | Securo 03:40 n° 1, Testo 03:46 n° 1 | majeur | environnement |
| 8 | T12 | propagation des droits par une jonction : test durable exigé (`bac_a_sable.py:277-282`) | Securo 03:40 n° 2 | majeur | test manquant |
| 9 | T12 | `except ErreurNoyau` masque les erreurs d'`injecter` (`partie.py:218-223`) | Testo 03:46 n° 4 | non notée | erreur de code |
| 10 | T12 | variables de la mission jamais posées après « Réessayez » (`partie.py:221`, `serveur.py:317`) | Testo 03:46 n° 5 | non notée | erreur de code |
| 11 | T12 | `SetSecurityInfo` remplace la DACL de la station partagée (Brave, WebView2) (`confinement.py:549-589`) | Securo 04:32 | majeur | environnement |
| 12 | T18 | première carte après « Créer » toujours lente : vrai parcours hors des tests (`partie.py:330`) | Testo 02:32 n° 1 | non notée | test manquant |
| 13 | T18 | `etat` écrit hors du verrou de sauvegarde (`partie.py:349-350`) | Testo 02:32 n° 2 | non notée | erreur de code |
| 14 | T03 | raison affichée sans majuscule ni point (`mission.js:375`) | Testo 02:32 n° 4 | non notée | erreur de code |
| 15 | T20 | nom de client long coupé sans ellipse (`style.css`, `.barre .fil a`) | Testo 06:20 | non notée | test manquant |
| 16 | T23 | droits du SID commun écrits sous deux verrous (`bac_a_sable.py:304,380`) | Testo 15:40 (Securo : mineur) | bloquant | erreur de code |
| 17 | T23 | retour A, B, A : le noyau de la partie lue en dernier est arrêté (`partie.py:177-180`) | Testo 17:00 | non notée | erreur de code |
| 18 | T24 | page abandonnée qui efface le nettoyage de la page ouverte (`mission.js:441-444`, `app.js:80`) | Testo 19:40 | non notée | erreur de code |
| 19 | T09 | référence « 0,62 » non affichée et fausse (0,61) (`categorie.md:43`) | Testo 19:15 | bloquant | contenu inexact |
| 20 | T09 | B1 : médiane calculée avant le découpage (`evaluer.md:29`) | Concepto 20:15 | bloquant | contenu inexact |
| 21 | T09 | B2 : `temperature` (fuite), comparaison d'horizons inéquitable (`temps.md:134-144`) | Concepto 20:15 | bloquant | contenu inexact |
| 22 | T09 | adresse mémoire d'objet dans une sortie (`categorie.md:81`) | Testo 22:15 | majeur | contenu inexact |
| 23 | T09 | M1 : préparation apprise sur tout le fichier (`preparer`, `categorie`, `ensembles`, `nombre`) | Concepto 23:33 | majeur | contenu inexact |
| 24 | T09 | M2 : réglage choisi sur le test (`nombre.md:159,169,176`, `ensembles.md:63`) | Concepto 23:33 | majeur | contenu inexact |
| 25 | T09 | M3 : milliers à l'anglaise (`raconter.md:70-71`, `conclure.md:49`) | Concepto 23:33 | majeur | contenu inexact |
| 26 | T09 | M4 : carte t-SNE qui reçoit la colonne qui la colore (`simplifier.md:50-56`) | Concepto 23:33 | majeur | contenu inexact |
| 27 | T09 | M4 non corrigé à la reprise : texte changé, code inchangé, texte devenu faux (`simplifier.md:51,56`) | Concepto 00:16 | majeur | contenu inexact |
| 28 | T14 | option `non_isole` retirée par D-47 (`aide_bac.py`, `README.md:48`) | Testo 22:05 n° 1 | non notée | spécification incomplète |
| 29 | T14 | modification d'`aide.js` laissée non commitée | Testo 22:05 n° 2 | non notée | erreur de code |
| 30 | T16 | KeyError d'un tableau local : mauvais message (`erreurs.py:474-479`) | Testo, tests a0cb85a | non notée | erreur de code |
| 31 | T16 | M-ER-15 pour une extension refusée, ajouté à la spec après le code (`serveur.py:234`) | Concepto 21:30, Piloto 22:20 | majeur | spécification incomplète |
| 32 | T16 | texte de M-ER-14 réécrit dans la spec (`outils.js:67-72`) | Concepto 21:30 | non notée | spécification incomplète |

| Cause | Toutes | Dont bloquant ou majeur écrit |
|---|---|---|
| Erreur de code | 10 | 1 |
| Contenu inexact | 9 | 9 |
| Test manquant | 6 | 3 |
| Spécification incomplète | 4 | 2 |
| Environnement | 3 | 3 |
| **Total** | **32** | **18** |
