# Spécification : scénario et introduction (EF-18, T08 bis)

Exigence de Fef (chat, 2026-12-21) : « Le scénario du jeu doit être clairement et bien introduit. Le joueur ne débarque pas de nulle part […]. Il y arrive par un contexte du métier bien explicité. » Base : `CONCEPTION.md` §Principe de jeu (consultant junior « Dev Data IA » dans un cabinet, dossier client, trois semaines comme le brief, demandes du client ou de la cheffe de projet, soutenances). Personnages existants : `web/js/outils.js:139-147`. Décisions prises ici : D-22 à D-25 ; T17 : D-38 à D-42.

## Le récit en une phrase

Vous êtes consultant junior dans un cabinet de conseil en données ; un client vous confie un fichier et une question ; en trois semaines, encadré par votre cheffe de projet, vous explorez, préparez, modélisez, puis vous rendez une réponse qu'il peut utiliser.

## Personnages et lieu

| Id | Règle |
|---|---|
| R-SC-01 | Le cabinet : **Clairval Conseil** (fictif, D-22), « aide les entreprises et les organisations à décider avec leurs données ». Il apparaît dans l'introduction, la lettre du client, l'ordre de mission, l'épilogue. |
| R-SC-02 | **Inès Garnier**, cheffe de projet : accueille, guide, formule la plupart des missions, commente les transitions. Ton : bienveillant, exigeant, tutoiement exclu (vouvoiement partout). |
| R-SC-03 | **Le client** change avec le dossier : nom, fonction, organisation (R-SC-10). Il remplace le personnage fixe `client` actuel (« Marc Roussel, direction métier ») ; pour un fichier importé sans fiche, « Votre client », fonction « Direction métier ». |
| R-SC-04 | **Le jury** de soutenance : Inès Garnier, **Nadia Dumont**, data scientist senior du cabinet, et le client du dossier. Deux personnes du jury ne portent jamais le même prénom (D-39 : « Claire Dumont » de `web/js/outils.js` devient « Nadia Dumont », initiales « ND », pour ne pas avoir deux Claire face à Claire Vasseur au Titanic). |

## Le parcours d'arrivée

| Id | Étape | Règle |
|---|---|---|
| R-SC-05 | **Premier jour au cabinet** (premier lancement du jeu, ou bouton « Revoir l'introduction » de la barre de l'accueil, D-40) | Trois volets, chacun lisible en moins de 30 s, illustrés, avec « Suivant » et « Passer l'introduction » toujours visibles. **1. Bienvenue chez Clairval Conseil** : qui vous êtes (consultant junior, premier dossier), ce que fait le cabinet, Inès vous accueille. **2. Comment se passe une mission** : un client confie un fichier et une question ; trois semaines (explorer et nettoyer ; préparer et poser un premier modèle ; améliorer, choisir et conclure), une soutenance chaque fin de semaine, puis des missions d'approfondissement. **3. Vos outils** : le carnet (vous écrivez du Python, exécuté dans un bac à sable), les cours (ils partent de zéro : pas besoin d'être développeur), l'entraînement, le barème en une ligne. Dernier bouton : « Choisir mon premier dossier ». Vu une fois par installation (préférence dans `sauvegardes/`). |
| R-SC-06 | **Accueil** | Les exemples se présentent comme des **dossiers clients** : organisation, secteur, question en une phrase, taille (lignes, colonnes) mesurée sur le fichier réel, jamais écrite en dur (D-42 ; `ventes.csv` : 1 096 lignes, 6 colonnes) ; le dépôt d'un CSV s'intitule « Apporter votre propre dossier ». Les parties en cours affichent leur client et leur question. |
| R-SC-07 | **Fiche du dossier** (fichier importé seulement, après l'aperçu EF-02) | Formulaire court, tout facultatif, bouton « Plus tard » : nom du client (80 caractères), secteur (liste : santé, assurance, commerce, industrie, transport, énergie, finance, éducation, sport, public, autre), « une ligne de ce fichier représente… » (80 caractères au plus, D-38 ; exemples : un client, une vente, un jour), décision que le client veut éclairer (liste : fixer un prix, prévoir une demande, repérer un risque, cibler une action, comprendre un phénomène, autre + texte de 120 caractères). Modifiable ensuite depuis la carte. Textes échappés à l'affichage (`R-SEC-09`). |
| R-SC-08 | **Lettre du client** (chaque nouvelle partie, avant le cadrage) | Message signé du client : qui il est, ce que contient le fichier (« chaque ligne est un assuré »), sa question, la décision qu'elle éclairera, ce qu'il attend du cabinet et le délai (trois semaines). En dessous, note d'Inès : ce qu'on fait maintenant (« regardons le fichier ensemble et choisissons ce qu'on va prédire ») et l'annonce honnête du fichier abîmé (EF-04 : « l'export que nous avons reçu est brut : doublons, cases vides… c'est normal, ça fait partie du travail »). Bouton « Passer au cadrage ». Toujours relisible depuis la carte (« Relire le brief du client »). |
| R-SC-09 | **Cadrage** (existant, EF-03) | Inès pose la question : « Quelle colonne le client veut-il prévoir ? ». Pour un exemple, la cible du dossier est suggérée (encadrée), le choix reste libre. |
| R-SC-10 | **Ordre de mission** (nouveau, à la fin du cadrage) | Récapitulatif personnalisé avant la carte : client et question reformulée avec la cible (« Prévoir **charges** — un nombre — pour ajuster les tarifs ») ; ce que le jeu a déduit en mots simples (tâche, tâche annexe, colonnes pièges et pourquoi) ; plan des trois semaines (objectif et soutenance de chacune) ; barème ; bouton « Commencer la semaine 1 ». Relisible depuis la carte. |
| R-SC-11 | **Carte** | En-tête : client, question, semaine en cours. Chaque chapitre a une phrase de récit (table R-SC-14). |
| R-SC-12 | **Transitions** | À la première ouverture d'un chapitre : bulle d'Inès (2 ou 3 phrases) qui le situe dans le récit. Après une soutenance réussie : retour du jury (exactement une phrase par membre, Inès comprise, D-41 ; tirée des résultats du joueur quand c'est possible) et annonce de la suite. Fermables, relisibles depuis le chapitre. |
| R-SC-13 | **Épilogue** (soutenance de la semaine 3 réussie) | « Livraison au client » : lettre de remerciement du client qui reprend la recommandation du joueur, bilan (missions, score, compétences gagnées), invitation aux chapitres d'approfondissement (« le client revient avec d'autres questions »). |

## Récit des chapitres

| Id | Chapitre | Phrase de la carte / bulle d'Inès (modèle) |
|---|---|---|
| R-SC-14 | Semaine 1 | « Le client veut d'abord savoir ce que contient son fichier et s'il est fiable. » |
| | Semaine 2 | « Le fichier est propre : préparons-le pour un modèle et posons une première prévision, simple et honnête. » |
| | Semaine 3 | « Améliorons le modèle, comparons les candidats et rendons une recommandation que le client peut défendre. » |
| | Approfondissement | « Le client a lu notre rapport ; il pose des questions plus pointues. » |
| | Atelier | « Le client veut pouvoir refaire le calcul lui-même : on lui livre un outil propre. » |
| | Non supervisé | « Le client voudrait des groupes parmi ses {lignes} pour adapter son offre. » |
| | En production | « Le modèle tourne chez le client depuis quelques mois : est-il toujours fiable ? » |
| | Séries temporelles | « Le client veut prévoir les prochaines semaines. » |
| | Recommandation | « Le client veut proposer à chacun ce qui lui conviendra le mieux. » |

`{lignes}` : ce que représente une ligne (R-SC-07, R-SC-15), au pluriel ; « observations » sinon.

## Dossiers des exemples

| Id | Règle |
|---|---|
| R-SC-15 | Chaque exemple a un dossier rédigé (`mission_data/dossiers/<exemple>.json`, contenu du jeu) : organisation, secteur, interlocuteur (nom, fonction), ce que représente une ligne, sens de chaque colonne en mots simples (affiché en infobulle sur les en-têtes de colonnes au cadrage et dans l'onglet Données), question, décision, cible suggérée, texte de la lettre. Les fiches de R-SC-07 ont les mêmes champs (sauf colonnes et lettre, calculées). |

| Exemple | Organisation (fictive) | Interlocuteur | Une ligne | Question et décision | Cible suggérée |
|---|---|---|---|---|---|
| `assurance.csv` | Mutuelle Horizon Santé, assurance santé | Marc Roussel, directeur technique | un assuré | Qu'est-ce qui fait varier les frais médicaux annuels d'un assuré, et peut-on les prévoir ? Pour fixer des tarifs justes et explicables (brief « Prédiction des charges d'assurance »). | `charges` |
| `titanic.csv` | Fondation Mémoire de l'Atlantique, musée | Claire Vasseur, conservatrice | un passager du Titanic (1912) | Qui a survécu au naufrage, et pourquoi ? Pour construire le parcours d'une exposition sur des faits vérifiés. Ton sobre : il s'agit de personnes réelles. | `Survived` |
| `ventes.csv` | Fournil Saint-Martin, boulangerie-café | Julien Morel, gérant | une journée d'ouverture | Combien vendra-t-on demain, selon le jour, la météo et les promotions ? Pour produire juste assez et moins jeter. | `ventes` |

## Fichier importé : le contexte métier quand le jeu ne connaît pas le sujet

| Id | Règle |
|---|---|
| R-SC-16 | La lettre et l'ordre de mission sont construits par modèles à partir de la fiche (R-SC-07) et des faits du fichier (nom, lignes, colonnes, cible) ; un champ vide prend une formule neutre (« votre client », « chaque ligne du fichier », « mieux comprendre et prévoir {cible} »). Aucun texte n'invente un fait sur le sujet. |
| R-SC-17 | Le secteur choisi règle seulement le vocabulaire de quelques formules (« clients », « patients », « ventes ») par une table fermée ; pas de contenu métier inventé. |
| R-SC-18 | Les missions gardent leurs textes calculés ; le nom du client remplace « le client » dans l'en-tête des demandes du personnage `client` et des soutenances. |

## Données

- `partie.json` : champ `dossier` (organisation, secteur, ligne, décision, texte libre ; vide si « Plus tard »), drapeaux des transitions vues.
- `sauvegardes/` : préférence « introduction vue » (hors partie).

## À maquetter par Grapho (brief T05)

1. Introduction « Premier jour au cabinet » : trois volets, illustrations (lieu, personnages), boutons Suivant / Passer.
2. Accueil : cartes de dossiers clients (R-SC-06), dépôt « Apporter votre propre dossier », parties en cours avec client et question.
3. Fiche du dossier (R-SC-07), sur l'aperçu du fichier.
4. Lettre du client et note d'Inès (R-SC-08) : un document qui ressemble à un courrier, pas à une boîte de dialogue.
5. Ordre de mission (R-SC-10).
6. Carte : en-tête du dossier, phrase de chapitre, bulle de transition d'Inès, retour du jury, épilogue (R-SC-11 à R-SC-13).
7. Portraits : Inès, la data scientist senior, les trois clients des exemples, un client neutre pour les fichiers importés (même style, locaux, PNG).
8. Infobulles du sens des colonnes (R-SC-15).
9. Erreurs (`docs/specs/erreurs-expliquees.md`) : bloc d'erreur Python (replié et déplié), avertissement, erreur de syntaxe avec ligne surlignée, message du jeu en ligne, bandeau « jeu injoignable », page « onglet d'un lancement précédent », guide des erreurs.

**Corrections de maquette (T17, pour Grapho, appel Codex 2)** : `graphisme/maquettes/accueil-dossier.html` affiche « 365 lignes · 8 colonnes » pour `ventes.csv` → 1 096 lignes · 6 colonnes (D-42) ; retour du jury : une phrase pour Inès, pas deux (D-41) ; data scientist du jury « Nadia Dumont » partout où elle paraît (D-39) ; « Revoir l'introduction » reste dans la barre de l'accueil (D-40, la maquette fait foi).

## Acceptation

| Id | Critère |
|---|---|
| A-SC-01 | Premier lancement (dossier de sauvegardes vide) : l'introduction s'ouvre ; « Passer » mène à l'accueil ; second lancement : elle ne s'ouvre plus ; « Revoir l'introduction », visible à l'accueil, la rouvre. Fiche : « une ligne représente… » de 81 caractères refusé. |
| A-SC-02 | Nouvelle partie sur chacun des 3 exemples : lettre avec organisation, interlocuteur, une ligne, question, décision du tableau ; cible suggérée au cadrage ; ordre de mission avec la cible choisie. |
| A-SC-03 | Fichier importé, fiche laissée vide : lettre et ordre de mission sans champ vide ni `{…}` ; fiche remplie : nom du client présent dans la lettre, l'en-tête de la carte et les demandes du client ; une balise saisie dans la fiche s'affiche en texte. |
| A-SC-04 | Transitions : bulle à la première ouverture de chaque chapitre, pas à la deuxième ; épilogue après la soutenance de semaine 3. |
| A-SC-05 | Critère C-15 de `docs/criteres-comprehension.md` jugé sur captures. |
