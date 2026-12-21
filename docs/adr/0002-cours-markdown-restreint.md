# ADR-0002 : cours en Markdown restreint, rendu par le convertisseur échappé de l'interface

Statut : proposé (Concepto, 2026-12-21, cadrage autonome ; à valider : D-06). Conforme à `R-SEC-14` (Securo).

## Contexte

Fef veut des cours dans le jeu, tirés et adaptés des notebooks, sans lecture hors du projet (décisions n° 5 et 6). L'interface n'a pas d'étape de compilation ; on évite toute nouvelle dépendance et tout HTML interprété (menace M-13 de `docs/securite/menaces.md`). L'interface a déjà un convertisseur Markdown qui échappe le texte : `md()` et `enLigne()` (`web/js/outils.js:48-55`).

## Décision

Un fichier Markdown par cours dans `mission_data/cours/`, avec une syntaxe restreinte (R-CO-06) : titres à ancre explicite, paragraphes, listes, emphase, code, tableaux, encadrés. Le rendu étend `md()` pour cette syntaxe, en gardant l'échappement de tout le texte ; les blocs de code passent par CodeMirror en lecture seule. Le serveur ne fait que servir le texte d'un cours connu, désigné par son identifiant.

## Conséquences

- Contenu relu et versionné comme du texte ; test d'intégrité simple (A-CO-01).
- Pas de figures ni de formules LaTeX (R-CO-07) ; à revoir si les cours en ont besoin (bibliothèque embarquée, nouvel ADR, avis de Securo).
- Rejeté : notebooks `.ipynb` copiés et convertis (contenu non adapté, sorties lourdes, HTML) ; paquet Python `markdown` côté serveur (dépendance, HTML produit à assainir).
