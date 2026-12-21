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
| D-06 | ~~Cours en Markdown restreint, sans figures ni LaTeX~~ **refusée par Fef (2026-12-21)** : à reconcevoir (notebook du jeu, public non développeur, voir spécification T09 révisée). | ADR-0002 | — | — |
| D-07 | ~~Une section de cours par compétence, dans l'ordre du notebook d'origine~~ **refusée par Fef (2026-12-21)** : cours organisés par notion/thème, version du jeu des notebooks. | R-CO-03, R-CO-05 | — | — |
| D-08 | Depuis une mission, le cours s'ouvre en panneau latéral, sans quitter le carnet. | R-CO-11 | lire et coder en même temps, comme dans un vrai poste de travail | ouverture pleine page |
| D-09 | Dépendances d'exécution et de test séparées (`requirements-dev.txt`). | `docs/stack.md`, `R-SEC-15` | le joueur n'installe pas pytest ni Playwright | statu quo |
| D-10 | Bac à sable : niveau A obligatoire (écriture, processus, mémoire confinés) ; niveau B (lecture confinée) seulement si un prototype passe le banc. Mécanisme : Securo, `menaces.md` §7 n° 1, §9. | ENF-12, ADR-0003 | seul moyen sans administrateur ni installation sous Windows Famille | voir Q-02 |
| D-11 | Hors Windows ou si le confinement échoue : aucun code exécuté ; option `--noyau-non-isole` (bandeau permanent, non mémorisée, absente de `lancer.bat`). | R-NO-02 à R-NO-04, `menaces.md` §7 n° 3 | « pas de confinement prouvé, pas d'exécution » : la promesse faite au joueur reste vraie | exécution non confinée par défaut hors Windows, avec bandeau |
| D-12 | Plus de pickle du noyau vers le serveur ; objets du joueur interrogés dans le noyau ; objet d'un autre type : essai non compté (M-NO-06). | R-NO-10, R-NO-11, `menaces.md` §7 n° 5 | sinon le bac à sable se contourne par le serveur ; ne pas pénaliser un joueur pour un type que le jeu ne sait pas lire | compter l'essai comme raté |
| D-13 | Dossier de travail du noyau d'entraînement distinct de `travail/` et vidé à chaque démarrage. | R-NO-05, R-EL-12 | un exercice ne doit pas pouvoir déposer un fichier qu'une mission relit ; rien à garder entre deux exercices | dossier partagé (moins sûr) |
| D-14 | Page d'aide « Ce que le bac à sable protège », même texte que le `README.md`, réserves comprises. | R-NO-13, `R-SEC-26` | la décision de Fef dit « isolé du reste du système » : le réseau et (au niveau A) la lecture ne le sont pas, le joueur doit le savoir | texte dans le `README.md` seulement |

## Questions pour Fef (bac à sable, T11)

En attendant la réponse, l'hypothèse indiquée s'applique.

| Id | Question | Hypothèse prudente appliquée |
|---|---|---|
| Q-01 | Le réseau n'est pas coupé pour le code du joueur (impossible sans administrateur). Acceptez-vous de poser **une fois**, en administrateur, une règle de pare-feu sortante sur une copie de l'interpréteur réservée au noyau (`menaces.md` §7 n° 2) ? | non : réseau non coupé, dit au joueur (R-NO-13) |
| Q-02 | « Isolé du reste du système » inclut-il la **lecture** des fichiers personnels ? Si oui, le niveau B devient obligatoire, et s'il échoue au prototype, il faudra choisir entre une exécution plus limitée (bibliothèques natives) et la réserve affichée. | prototype du niveau B tenté ; s'il échoue, niveau A avec réserve affichée |
| Q-03 | Plafonds du noyau : mémoire = min(2 Go, moitié de la mémoire physique), processus = cœurs + 2 (`menaces.md` §7 n° 4). Conviennent-ils à vos fichiers les plus gros ? | ces valeurs, ajustées sur le banc |
