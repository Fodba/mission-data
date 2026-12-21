# Décisions à valider par Fef

> **Validées par Fef (chat, 2026-12-21)** : D-01 à D-05, D-08 à D-14 (« le reste ok »), Q-01 à Q-03 (pare-feu accepté, niveau B obligatoire, plafonds acceptés). **Refusées** : D-06 et D-07 (cours). D-10 : niveau B désormais obligatoire.

Prises à la place de Fef en cadrage autonome. Chacune s'applique en attendant sa réponse ; la plus prudente a été retenue quand il y avait le choix. Les décisions de sécurité de Securo sont dans `docs/securite/menaces.md` §7 ; les 5 décisions d'origine dans `JOURNAL.md` §Décisions.

| Id | Décision | Où | Raison | Si Fef refuse |
|---|---|---|---|---|
| D-01 | Point décimal dans les données affichées (`39.14`), virgule dans l'interface (décision de Grapho, 2026-12-18). | ENF-04 | le joueur doit voir les valeurs comme pandas les affiche | tout en virgule : touche `rendu.py` et `sorties.js` |
| D-02 | L'entraînement ne donne pas d'XP et plafonne la maîtrise à 80 % ; seules les missions mènent à 100 %. | R-EL-30, R-EL-31 | l'entraînement retravaille, il ne remplace pas la mission ; l'XP reste comparable d'une partie à l'autre | changer les deux constantes |
| D-03 | Noyau d'entraînement séparé, un seul pour tout le jeu. | ADR-0001 | ne jamais fausser une vérification de mission ; mémoire limitée | même noyau, noms réservés (moins sûr) |
| D-04 | 29 gabarits couvrant 12 domaines sur 13 ; pas d'exercice pour « Communication métier » (renvoi à la mission et au cours). | §Gabarits, R-EL-09 | ces compétences se jugent par décisions et constats, pas par un calcul court | ajouter des exercices de décision |
| D-05 | Séance de 5 exercices ; point faible = maîtrise effective < 60 % après au moins une mission touchée. | R-EL-02, R-EL-03 | séance de 10 minutes environ ; pas de « point faible » sur une compétence jamais abordée | changer les seuils |
| D-06 | ~~Cours en Markdown restreint, sans figures ni LaTeX~~ **refusée par Fef (2026-12-21)** : à reconcevoir (notebook du jeu, public non développeur, voir spécification T09 révisée). | ADR-0002 (révisé) | — | — |
| D-07 | ~~Une section de cours par compétence, dans l'ordre du notebook d'origine~~ **refusée par Fef (2026-12-21)** : cours organisés par notion/thème, version du jeu des notebooks. | R-CO-01, R-CO-05 (révisés) | — | — |
| D-08 | Depuis une mission, le cours s'ouvre en panneau latéral, sans quitter le carnet. | R-CO-21 | lire et coder en même temps, comme dans un vrai poste de travail | ouverture pleine page |
| D-09 | Dépendances d'exécution et de test séparées (`requirements-dev.txt`). | `docs/stack.md`, `R-SEC-15` | le joueur n'installe pas pytest ni Playwright | statu quo |
| D-10 | Bac à sable : niveau A obligatoire (écriture, processus, mémoire confinés) ; niveau B (lecture confinée) seulement si un prototype passe le banc. Mécanisme : Securo, `menaces.md` §7 n° 1, §9. | ENF-12, ADR-0003 | seul moyen sans administrateur ni installation sous Windows Famille | voir Q-02 |
| D-11 | Hors Windows ou si le confinement échoue : aucun code exécuté ; option `--noyau-non-isole` (bandeau permanent, non mémorisée, absente de `lancer.bat`). | R-NO-02 à R-NO-04, `menaces.md` §7 n° 3 | « pas de confinement prouvé, pas d'exécution » : la promesse faite au joueur reste vraie | exécution non confinée par défaut hors Windows, avec bandeau |
| D-12 | Plus de pickle du noyau vers le serveur ; objets du joueur interrogés dans le noyau ; objet d'un autre type : essai non compté (M-NO-06). | R-NO-10, R-NO-11, `menaces.md` §7 n° 5 | sinon le bac à sable se contourne par le serveur ; ne pas pénaliser un joueur pour un type que le jeu ne sait pas lire | compter l'essai comme raté |
| D-13 | Dossier de travail du noyau d'entraînement distinct de `travail/` et vidé à chaque démarrage. | R-NO-05, R-EL-12 | un exercice ne doit pas pouvoir déposer un fichier qu'une mission relit ; rien à garder entre deux exercices | dossier partagé (moins sûr) |
| D-14 | Page d'aide « Ce que le bac à sable protège », même texte que le `README.md`, réserves comprises. | R-NO-13, `R-SEC-26` | la décision de Fef dit « isolé du reste du système » : le réseau et (au niveau A) la lecture ne le sont pas, le joueur doit le savoir | texte dans le `README.md` seulement |

| D-15 | Fichiers extérieurs rangés dans `sauvegardes/<pid>/fichiers/` (pas dans `travail/`, où le serveur n'écrit jamais, `R-SEC-24`) ; ajout par bouton (csv, tsv, txt, json, 100 Mo) ou copie manuelle dans le dossier ; nom d'origine nettoyé ; variable `FICHIERS`. | R-NO-16, EF-16, ADR-0003 n° 4 | réponse de Fef à Q-02 (« il suffit de les copier dans le dossier ») ; le code du joueur garde un nom lisible | autres extensions (Excel exclu du périmètre) ; pas de copie manuelle |
| D-16 | Si le niveau B bloque une bibliothèque au prototype : droits de lecture ajoutés sur des dossiers du projet seulement, sinon retour à Fef ; jamais d'exécution au niveau A seul. | R-NO-02, ADR-0003 n° 2 | réponse de Fef à Q-02 (« isolé ») | — |

| D-17 | Cours : sorties **pré-calculées** dans le noyau confiné par un outil de génération, affichées sans exécution à la lecture ; pont vers la pratique : « Copier dans mon carnet ». | R-CO-13, R-CO-15, ADR-0002 | résultat toujours juste et instantané, lisible sans partie ni Windows ; pas de noyau de plus en mémoire (ENF-08) ; la pratique se fait sur le fichier du joueur | « mode essai » : cellules modifiables exécutées dans le noyau d'entraînement |
| D-18 | Schémas des cours en PNG dessinés par Grapho ; diapositives de `cours/` reprises seulement si lisibles et conformes à la charte ; pas de SVG. | R-CO-14 | cohérence visuelle ; un SVG peut porter du script | reprise directe des diapositives |
| D-19 | 20 thèmes en 6 étapes (table de R-CO-01), compétences réparties sans doublon ; T01 « Comprendre la demande du client » porte `prep.roles`. | R-CO-01, R-CO-02 | suit l'ordre de la mission plutôt que celui des notebooks ; thèmes de 1 à 10 compétences | autre découpage |
| D-20 | Le message d'origine de Python reste consultable, replié sous l'explication, avec « la dernière ligne est la plus utile ». | R-ER-02 | le joueur rencontrera ces messages hors du jeu : il apprend à les lire | message d'origine masqué |
| D-21 | Frontière « pas de solution » : une explication peut proposer une commande de diagnostic, une syntaxe générale ou un nom existant (« Vouliez-vous dire `age` ? »), jamais le code corrigé. Une soumission impossible à évaluer (`reponse` absente, erreur) n'est pas comptée. | R-ER-05, R-ER-15 | aider sans faire à la place ; ne pas pénaliser une fausse manœuvre | suggestions de noms retirées ; essai compté |
| D-22 | Cabinet fictif nommé **Clairval Conseil** ; vouvoiement partout. | R-SC-01, R-SC-02 | un lieu nommé rend le récit concret ; nom neutre, sans lien avec une marque connue | autre nom |
| D-23 | Trois dossiers d'exemple fictifs : Mutuelle Horizon Santé (assurance), Fondation Mémoire de l'Atlantique (Titanic, ton sobre), Fournil Saint-Martin (ventes) ; le client change avec le dossier. | R-SC-03, R-SC-15 | le contexte métier dépend du fichier ; « Marc Roussel » reste l'interlocuteur de l'assurance | client unique pour tous les dossiers |
| D-24 | Fichier importé : fiche du dossier facultative (4 champs, listes fermées + texte court) ; sans fiche, formules neutres ; aucun fait métier inventé. | R-SC-07, R-SC-16, R-SC-17 | le jeu ne peut pas deviner le sujet d'un CSV quelconque ; ne pas bloquer un joueur pressé | fiche obligatoire |
| D-25 | Introduction vue une fois par installation, relisible ; nouvel écran « Ordre de mission » à la fin du cadrage. | R-SC-05, R-SC-10 | ne pas imposer le récit à chaque partie ; la cible choisie doit être reformulée en question du client avant la première mission | introduction à chaque nouvelle partie |

## Questions tranchées par Fef (chat, 2026-12-21 19:42)

| Id | Question | Réponse | Effet |
|---|---|---|---|
| Q-01 | Règle de pare-feu sortante posée une fois en administrateur ? | « ok » | R-NO-15, ADR-0003 n° 3 ; interpréteur réservé au noyau (Securo) |
| Q-02 | « Isolé » inclut-il la lecture des fichiers personnels ? | « Isolé. Et pour les fichiers autres, il suffit de les copier dans le dossier. » | niveau B obligatoire (R-NO-02, D-16) ; fichiers de la partie (D-15) |
| Q-03 | Plafonds mémoire et processus ? | « ok » | R-NO-18 |
