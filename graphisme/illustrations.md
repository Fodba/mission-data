# Cahier des illustrations — Mission Data

## Direction commune

Toutes les images sont des **PNG locaux**, sans SVG ni accès réseau. Dessin éditorial calme : personnages crédibles, gestes de travail, aplats mats et textures de papier très légères ; palette de `tokens.css` (vert pétrole, papier, encre, ambre réservé à l'attention). Les portraits ne ressemblent à aucune personne réelle identifiée. Visages expressifs sans caricature ; diversité d'âges et d'apparences sans codage couleur des rôles. Le musée du Titanic garde un ton sobre, sans imagerie spectaculaire du naufrage.

Concevoir à **2× la taille d'affichage** pour un écran dense. Export sRGB, fond transparent pour les portraits, fond opaque pour les lieux et schémas. Compression PNG sans perte ; vérifier que le plus petit texte des schémas reste ≥ 12 px à l'affichage. Aucun texte essentiel ne doit être peint dans les portraits ou les scènes : il reste du HTML accessible. Les schémas ont titre et légende dans la page, et texte alternatif précis. Source : création originale pour le jeu, à inscrire dans les métadonnées de production ; aucun visuel web à sourcer ici.

Les maquettes HTML emploient des espaces et silhouettes CSS provisoires, sans prétendre être les PNG finaux. Codo peut intégrer les fichiers terminés et générer des **sorties de code** (graphiques de données, captures de résultats, vignettes recadrées) ; il ne doit pas générer les portraits, lieux ou schémas pédagogiques par du code de l'application. Ces derniers demandent un dessin/une illustration validée par Grapho avant intégration.

## Portraits à dessiner

Affichage recommandé : 64 × 64 px dans les transitions, 96 × 96 px dans les courriers/jury ; source PNG 256 × 256 px, transparent. Même cadrage poitrine, même lumière venant de la gauche, même trait.

| Fichier dans `graphisme/visuels/` | Sujet et expression | Usage |
|---|---|---|
| `portrait-ines-garnier.png` | Inès, cheffe de projet ; accueil franc, attentive, légèrement souriante. | Introduction, note, transition, jury. |
| `portrait-data-scientist-senior.png` | Data scientist senior du cabinet ; calme, regard analytique, âge distinct d'Inès. Nom non inventé. | Jury des trois soutenances. |
| `portrait-marc-roussel.png` | Directeur technique de Mutuelle Horizon Santé ; sérieux, accessible. | Lettre et jury du dossier assurance. |
| `portrait-claire-vasseur.png` | Conservatrice de la Fondation Mémoire de l'Atlantique ; posture posée, respect du sujet historique. | Lettre et jury du dossier Titanic. |
| `portrait-julien-morel.png` | Gérant du Fournil Saint-Martin ; tenue de travail discrète, accueil direct. | Lettre et jury du dossier ventes. |
| `portrait-client-neutre.png` | Silhouette humaine ouverte et non genrée, sans métier ou secteur attribué. | Fichier importé sans fiche. |

Une fiche importée renseignée garde ce portrait neutre ; le jeu ne déduit pas le visage d'un nom ou d'un secteur. Pour les petits formats, une forme simple reste lisible ; l'identité est portée par le nom adjacent en HTML.

## Lieux et scènes à dessiner

Source PNG 1600 × 1000 px, affichage maximal 800 × 500 px ; prévoir un recadrage horizontal à 760 × 260 px sans couper le sujet. Aucune inscription dans l'image.

| Fichier | Composition | Usage |
|---|---|---|
| `lieu-clairval-accueil.png` | Table de travail, dossiers, fenêtre, Inès accueillant le joueur hors champ ; aucune interface numérique dominante. | Volet 1 de l'introduction. |
| `scene-trois-semaines.png` | Un même dossier traversant trois étapes : fichier annoté, carnet, lettre de livraison ; temps lisible par la composition. | Volet 2. |
| `scene-outils.png` | Carnet ouvert à côté d'un cours et d'un court exercice, sans code illisible peint dans l'image. | Volet 3. |
| `lieu-mutuelle-horizon.png` | Bureau d'une mutuelle, documents de travail, tonalité santé sobre, aucune promesse médicale. | Bandeau de carte du dossier assurance. |
| `lieu-fondation-atlantique.png` | Salle d'archives ou d'exposition historique, objets documentaires ; aucune scène de catastrophe. | Bandeau du dossier Titanic. |
| `lieu-fournil-saint-martin.png` | Comptoir et préparation d'un café-boulangerie avant ouverture, produits et planning. | Bandeau du dossier ventes. |

Ces scènes apportent le métier sans contenir d'information nécessaire pour jouer. Codo peut produire automatiquement les recadrages et formats optimisés à partir du PNG maître, mais le dessin maître est une tâche d'illustration.

## Schémas des cours à dessiner (R-CO-14)

PNG opaques dans `graphisme/visuels/`, puis copies validées par Codo dans `mission_data/cours/figures/` sous le **même nom**. Source 1400 × 800 px, affichage 700 × 400 px maximum, fond blanc, filets #cfcabe, texte #1a1f26 ; deux couleurs de sens au plus par figure. Chaque schéma accompagne du texte explicatif HTML ; les étiquettes ne remplacent jamais le texte alternatif.

| Fichier | Idée à faire comprendre / texte alternatif initial | Décision de fabrication |
|---|---|---|
| `cours-ligne-colonne.png` | Une ligne = un assuré ; une colonne = une information commune à tous les assurés. | Dessin pédagogique. |
| `cours-cases-vides.png` | Trois cases vides repérées dans un petit tableau, puis choix de les examiner avant traitement. | Dessin pédagogique. |
| `cours-apprentissage-test.png` | Les mêmes lignes séparées une seule fois en apprentissage et test, sans recouvrement. | Dessin pédagogique. |
| `cours-validation-croisee.png` | Cinq plis : chacun sert de validation à tour de rôle, les quatre autres à l'apprentissage. | Dessin pédagogique. |
| `cours-pipeline.png` | Données → préparation apprise sur l'entraînement → modèle → prévision ; test gardé à l'écart avant évaluation. | Dessin pédagogique ; ordre exact à faire relire. |
| `cours-arbre-decision.png` | Deux choix successifs mènent à des groupes de lignes ; les questions sont illustratives, pas des règles métier réelles. | Dessin pédagogique. |
| `cours-erreur-prevision.png` | Valeur réelle, valeur prévue et écart sur trois exemples, dans l'unité du client. | Dessin pédagogique. |
| `cours-derive.png` | Répartition d'une colonne au départ et quelques mois plus tard ; changement visible, sans conclure seul à une perte de qualité. | Dessin pédagogique. |

Un graphique calculé sur un CSV (`matplotlib`) est une **sortie de cours pré-calculée** de R-CO-13, pas l'un de ces schémas. Codo peut produire cette sortie avec le noyau confiné et la charte des figures ; Grapho juge sa lisibilité.

## Livraison à vérifier

Nom exact, dimensions, profil sRGB, fond, contraste du texte inclus, alt associé dans le contenu du cours, source « illustration originale Mission Data », licence interne explicite. Les PNG maîtres restent dans `graphisme/visuels/`. Aucune image n'est chargée depuis le web.
