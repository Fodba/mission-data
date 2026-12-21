# Verdict — brief Grapho n° 1

## Décisions

- **Le dossier précède le code.** Le joueur voit d'abord Clairval Conseil, la question et la décision du client. L'introduction a trois volets ; la lettre est un courrier ; l'ordre de mission est un document de travail. Le parcours de la maquette saute volontairement le cadrage déjà existant, signalé entre lettre et ordre.
- **Les écrans sont regroupés par parcours dans des fichiers autonomes.** `introduction.html` (3 volets), `accueil-dossier.html` (accueil, fiche, lettre, ordre), `carte-recit.html` (en-tête, 9 chapitres, transition, jury, épilogue), `colonnes.html` (infobulles), `erreurs.html` (erreur repliable, avertissement, syntaxe, message du jeu, bandeau, ancien onglet, guide), `cours.html` (bibliothèque, lecture, panneau latéral et copie), `entrainement.html` (séance, exercice, bilan), `bac-a-sable.html` (aide, préparation, refus, bandeau non isolé). Les onglets en tête de maquette servent à inspecter les états ; ils ne sont pas un composant du jeu à copier.
- **L'objet central occupe l'écran.** Courrier, carte, carnet d'exercice et page de cours ont la largeur dominante ; l'aide et la navigation restent secondaires. Les noms de colonnes restent à la casse exacte. Un fichier importé ne reçoit aucune interprétation métier inventée.
- **Les erreurs commencent par le français courant.** Les trois gestes de compréhension sont visibles avant le message Python replié. Le guide montre un gabarit d'une fiche à générer depuis le catalogue.

## Écarts et limites connus

1. Les illustrations visibles dans les maquettes sont des silhouettes et compositions CSS provisoires ; les PNG locaux sont définis dans `illustrations.md`, sans être dessinés dans cet appel. Codo ne doit pas intégrer ces substituts comme visuels définitifs.
2. Nombres de lignes des cartes, valeurs de sortie, XP, MAE et progression sont des données de maquette. L'application doit afficher les valeurs calculées de la partie et les sorties pré-calculées des cours. Les questions, noms et rôles des trois clients reprennent la spécification.
3. La bibliothèque montre les 20 titres répartis en six étapes, mais la lecture détaille une seule section représentative ; sa recherche illustre surtout un thème et un mot du lexique. L'implémentation doit indexer aussi tous les libellés de section et de compétence, produire les 93 sections et les fiches du guide depuis leurs catalogues. Les boutons de maquette simulent seulement les changements de vue pertinents.
4. La page du bac à sable illustre un état « réseau ouvert » et adapte son texte si l'on vient du bandeau « noyau non isolé ». Les formulations exactes de la table « Ce qui est garanti » et son alignement avec le README restent à reprendre du document de sécurité de référence lors de l'implémentation de R-NO-13 ; ce document n'était pas dans la liste de lecture de ce brief.

## Question ouverte

- Aucun arbitrage de design n'est nécessaire pour coder ces écrans. Les portraits, lieux et schémas demandent une validation visuelle après dessin ; les chiffres de dossier devront être liés aux données réelles.
