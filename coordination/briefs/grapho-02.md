# Brief Grapho n° 02 — Jugement des captures : panneaux latéraux (T25) et cours (T09)

## Contexte en deux lignes

Phase 4. T25 (panneaux latéraux atteignables) et T09 (cours dans le jeu) sont mergés sur `dev` ; Exécuto a pris les captures. Fef ne valide pas les maquettes ; tu juges le rendu et l'UX de ce qui est construit.

## À lire

- `recette/campagnes/2026-12-23-panneaux-lateraux.md` (41 captures, 15 lignes `mesure …`) et `recette/campagnes/2026-12-23-cours.md` (26 captures).
- `docs/criteres-comprehension.md` (critères touchant les cours et la page des missions).
- Captures : `recette/captures/2026-12-23/panneau-*.png` (états `debut`, `fin`, `suite` ; 900x600, 1280x720, 1920x1080) et `recette/captures/2026-12-22/cours-*-1280x900.png` (+ `-900x900`). Parcours-les depuis le disque ; seules les images jointes ci-dessous sont envoyées en pièce jointe.

## À produire

1. **Panneaux latéraux (T25)** : pour chaque écran (lettre du client, cadrage, page des missions, guide des erreurs, cours hors partie), jugement par taille : la dernière carte du panneau est-elle atteignable et lisible ? pas de seconde barre de défilement gênante ? le panneau reste-t-il collé proprement (`suite`) ? colonne principale écrasée ou recouverte ? Pire taille : 900x600.
2. **Cours (T09)** : jugement sur les 13 vues (bibliothèque, lecture, lexique, infobulle, panneau en mission, schéma, figure, carnet, cellule…) : lisibilité, hiérarchie, vocabulaire expliqué pour un public non développeur, rendu à 900 px de large.
3. Verdict par écran : « satisfait / partiel / non satisfait », avec la capture qui le prouve, et défauts classés `bloquant` / `majeur` / `mineur` (CLAUDE.md règle 11). Un défaut de rendu ≠ un défaut de test : ne propose pas de code.
4. Écris le rapport dans `graphisme/jugements/2026-12-23-panneaux-et-cours.md` (court : tableau + défauts).

## Images jointes

T25 à 900x600, état `fin` : lettre, cadrage, missions, guide des erreurs, cours hors partie. Cours : bibliothèque, lecture, panneau (en mission), lexique, figure (1280x900).

## Critère de fin

Chaque écran listé a un verdict et une capture de preuve ; défauts classés ; aucun fichier de code touché.
