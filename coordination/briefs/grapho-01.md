# Brief Grapho n° 1 — Charte globale et maquettes des écrans nouveaux (T05, première moitié)

## Contexte en deux lignes

Mission Data est un jeu existant (95 missions, interface web locale) dont seul le carnet de code a une charte (`graphisme/charte-sorties.md`). Fef veut une charte globale et des maquettes pour TOUS les écrans ; le public n'est pas forcément développeur ; le joueur doit arriver par un contexte métier explicité ; les erreurs sont expliquées. Cet appel : charte globale + écrans nouveaux. Un second appel jugera les écrans existants sur captures.

## À lire

- `docs/cdc.md`, `docs/criteres-comprehension.md` (C-01 à C-16)
- `docs/specs/scenario-intro.md` (surtout « À maquetter par Grapho »), `docs/specs/erreurs-expliquees.md`, `docs/specs/cours.md`, `docs/specs/noyau.md` (bandeau « noyau non isolé », page d'aide « Ce que le bac à sable protège », R-NO-13), `docs/specs/entrainement-libre.md`
- `graphisme/charte-sorties.md`, `graphisme/maquettes/sorties.html`, `graphisme/verdict-apres.md`
- `mission_data/web/style.css`, `mission_data/web/index.html` (état actuel de l'interface)
- `CONCEPTION.md` (principe de jeu : consultant junior, dossier client)

## À produire

1. `graphisme/charte.md` : charte globale (palette, typographies, espacements, composants, états, ton éditorial) qui englobe et prolonge `charte-sorties.md` ; jeu et non tableau de bord ; l'objet principal (carte, lettre, carnet, cours) occupe l'écran, l'interface reste discrète ; accessibilité (contraste, clavier).
2. Maquettes HTML autonomes (ouvrables depuis le disque, `<html lang="fr">`, sans réseau) dans `graphisme/maquettes/`, pour : introduction « Premier jour au cabinet » ; accueil (cartes de dossiers, dépôt de fichier, parties en cours) ; fiche du dossier ; lettre du client et note d'Inès (un courrier, pas une boîte de dialogue) ; ordre de mission ; carte avec en-tête de dossier, bulle de transition, retour du jury, épilogue ; infobulles du sens des colonnes ; erreurs (bloc d'erreur Python replié/déplié, avertissement, erreur de syntaxe avec ligne surlignée, message du jeu en ligne, bandeau « jeu injoignable », page « onglet d'un lancement précédent », guide des erreurs) ; cours (bibliothèque avec recherche, lecture d'un cours-notebook avec lexique en infobulles, panneau latéral depuis une mission, bouton « Copier dans mon carnet ») ; entraînement libre (séance, exercice, bilan) ; bandeau « noyau non isolé » et page « Ce que le bac à sable protège ».
3. Cahier des illustrations `graphisme/illustrations.md` : liste, style, tailles et noms des PNG à produire (portraits d'Inès, du data scientist senior, des 3 clients et d'un client neutre ; lieux ; schémas des cours) ; style commun, locaux, sans SVG (R-CO-14) ; ce que Codo peut générer et ce qui exige un dessin.
4. `graphisme/verdict-brief-1.md` : tes décisions, les écarts avec les spécifications, ce que tu n'as pas pu trancher (court).

## Images jointes

Aucune.

## Critère de fin

Charte, maquettes des écrans listés, cahier des illustrations écrits dans `graphisme/` ; pas de maquette pour les écrans existants (carte hors en-tête, carnet, compétences, soutenance) : ils sont jugés au second appel.
