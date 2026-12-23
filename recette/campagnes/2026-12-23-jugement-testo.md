# Jugement de Testo : relevés des campagnes du 2026-12-23

Relevés jugés : `2026-12-23-panneaux-lateraux.md` (T25) et `2026-12-23-cours.md` (T09). Ce document juge les mesures et les comptes, pas le rendu : le jugement visuel revient à Grapho.

## Panneaux latéraux (T25) : écart (1 majeur)

Contrôles faits : 41 fichiers `panneau-*` datés du 2026-12-23 entre 12:18 et 12:19. Commande et délai conformes à la campagne. Pour chaque bloc, la valeur `y` relevée est égale à (haut du panneau + hauteur du panneau − fenêtre). Exemples : `missions` donne un haut à 580 px en 1280x720 comme en 1920x1080, `guide` donne 211 px puis 219 px.

| Question | Verdict | Motif |
|---|---|---|
| (1a) Dernier bloc atteignable | conforme, 15/15 | « lu en entier » sur les 15 lignes. `y` ne dépasse jamais le défilement d'une page ordinaire, donc aucun bloc n'arrive en retard. |
| (1b) Collé par le bas | conforme là où c'est mesurable | Preuve directe seulement pour `missions` en 1280x720 et 1920x1080 : le panneau (1300 px) est plus haut que la fenêtre, et son dernier bloc reste lu dans « suite », 540 et 810 px plus bas. Les autres panneaux collants tiennent dans la fenêtre : « suite : oui » prouve qu'ils restent visibles, mais pas de quel côté ils sont collés, et la règle ne l'exige pas. Pour `guide` 1920, `lettre` 1920 et `cadrage` 1280, la « suite » ne descend que de 2, 28 et 41 px : la preuve est faible mais suffit. |
| (1c) Pas de seconde barre | **écart** | Voir le défaut 1 ci-dessous. Le « non » des 15 lignes ne mesure que l'élément du panneau, pas ce qu'il contient. |
| (2) 4 « suite sans objet » | conformes, tous les 4 attendus | `cadrage` et `missions` en 900x600 sont `static` (règle `@media (max-width: 1050px)`), tout comme `cours` en 900x600 (`.sommaire` passe en `static` à `max-width: 900px`, style.css:1009). Ces panneaux défilent avec la page, ce que le contrat T25 accepte. `cadrage` en 1920x1080 est collant, mais la page ne défile pas (max 0). |

### Défauts

1. **majeur**, cause `test` (le mien) : un panneau de `PANNEAUX_SANS_DEFILEMENT` a très probablement une seconde barre de défilement. Dans le guide des erreurs, `.liste-guide` (style.css:902, `max-height: 60vh; overflow: auto`, venu de T16) est contenu dans `.guide > aside`. À chaque taille, le panneau moins la liste bornée donne le même reste : 479 − 360 = 551 − 432 = 767 − 648 = 119 px. La liste est donc bloquée à 60vh à chaque taille et défile seule. C'est une déduction faite sur les mesures, pas une mesure directe. Ni `test_panneaux_lateraux.py` (l.143 et l.286, qui ne lisent que l'élément du panneau) ni le script de captures ne l'ont vu.
   - Correction attendue : la liste du guide suit le défilement de la page, sans barre propre (aside collé par `collerSansCouper`), ou une autre décision de Piloto ou Grapho.
   - Test attendu, vu rouge : le critère « pas de seconde barre » de `test_panneaux_lateraux.py` vérifie aussi les **descendants** (`overflow` `auto` ou `scroll` avec `scrollHeight > clientHeight + 1`) des 4 panneaux de `PANNEAUX_SANS_DEFILEMENT`, aux 4 tailles. Je l'écris quand Piloto ouvre le ticket.

### Points à juger (Grapho ou Piloto)

- `missions` en 900x600 : une seule colonne. « Comment jouer » et « Compétences » n'apparaissent qu'à 6520 px sur 6597, après tous les chapitres. Le contrat T25 l'accepte (le panneau défile avec la page), mais c'est la gêne que Fef avait signalée, cette fois en fenêtre étroite. Est-ce un défaut de rendu ?

### Fait dans le script (mon propre angle mort, corrigé sur le moment)

- `recette/scripts/captures_panneaux_lateraux.py` : la ligne `mesure` relève maintenant la barre propre du panneau **ou de n'importe quel élément qu'il contient**, sous la forme `oui (<balise.classe>)`. La syntaxe Python et JS est vérifiée, mais Edge n'a pas été lancé. La prochaine campagne confirmera ou démentira le défaut 1 par une mesure directe.

## Cours (T09) : conforme

| Contrôle | Verdict |
|---|---|
| Nombre de captures | 26/26, exactement les 13 noms × 2 largeurs (1280x900, 900x900) de la campagne du 2026-12-22 19:15 et de la docstring. |
| Fichiers à jour | les 26 `cours-*` sont datés du 2026-12-23 12:20 : ce ne sont pas des restes d'un ancien essai. |
| État attendu avant chaque capture | Chaque capture attend son état (`expect` ou `scroll_into_view_if_needed`, qui échoue si l'élément manque). Code 0, aucune `ERREUR` ni `Traceback`. |
| Limites (à regarder par Grapho) | `cours-cellule` n'attend pas la sortie de la cellule. `cours-fin-section` n'attend que `.dans-le-jeu`, pas « Le piège » ni « À retenir ». Les captures sont dans `recette/captures/2026-12-22/`, comme le demandait la commande, alors qu'elles ont été prises le 23. |
