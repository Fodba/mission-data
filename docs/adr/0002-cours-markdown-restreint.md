# ADR-0002 : cours = notebooks du jeu par thème, sources Markdown restreint, sorties pré-calculées

Statut : accepté pour le principe (Fef, chat, 2026-12-21 : D-06 et D-07 refusées, « un "notebook" (version du jeu) repris et adapté par notion/thème », public non développeur) ; choix techniques proposés par Concepto : D-17 à D-19. Remplace la version du 2026-12-21 (Markdown sans figures, une section par compétence dans l'ordre des notebooks d'origine). Avis de Securo demandé sur les images (`R-SEC-14`).

## Contexte

Le jeu doit contenir ses propres cours, organisés par notion, lisibles par quelqu'un qui ne programme pas : texte, code expliqué, **résultat du code** et figures, comme un notebook. Contraintes : aucune lecture hors du projet ; aucun HTML interprété ni ressource distante (menace M-13) ; aucune nouvelle dépendance ; interface sans compilation ; code exécuté seulement dans le noyau confiné (ENF-12) ; un seul noyau d'entraînement en mémoire (ENF-08). L'interface a déjà un convertisseur Markdown qui échappe le texte (`md()`, `web/js/outils.js`) et un rendu des sorties du noyau (`web/js/sorties.js`).

## Décision

1. **Un cours par thème** (20, `docs/specs/cours.md` R-CO-01), indépendant de l'ordre et du découpage des notebooks d'origine ; une section par compétence ; lexique du joueur commun à tous les cours.
2. **Source** : un fichier Markdown restreint par thème (`mission_data/cours/<id>.md`) : titres à ancre explicite, paragraphes, listes, emphase, tableaux, encadrés, termes `[[…]]`, images `![alt](nom.png)` locales, cellules ```` ```python ````. Pas de `.ipynb` dans le jeu : le format JSON des notebooks mêle HTML et sorties lourdes, se relit mal et ne se teste pas ligne à ligne.
3. **Sorties pré-calculées** (D-17) : un outil de génération exécute les cellules de chaque cours dans le noyau confiné et enregistre les sorties au format d'échange (R-NO-10) avec l'empreinte du code ; le jeu les affiche par le même rendu que les missions. Aucune exécution à la lecture.
4. **Rendu** : `md()` étendu, tout texte échappé ; cellules en CodeMirror lecture seule ; sorties par `sorties.js` ; images construites par le DOM, `src` limité aux dossiers `figures/` et `sorties/` du cours.
5. **Schémas** dessinés par Grapho en PNG (D-18). Formules en texte Unicode, traduites en mots.

## Conséquences

- Le joueur voit toujours un résultat juste, instantané, même sans partie, hors Windows ou noyau arrêté (R-CO-25).
- Une modification de code sans régénération est détectée (sortie périmée = test rouge) ; régénérer demande Windows (noyau confiné).
- La pratique se fait sur **son** fichier, en mission ou en entraînement ; le pont est « Copier dans mon carnet » (R-CO-15).
- Volume de rédaction important (20 thèmes, 93 sections, lexique) : ticket de niveau renfort, relecture A-CO-06.
- Les images dans les cours changent `R-SEC-14` (« sans image ») : Securo doit les admettre ou poser ses conditions.

## Rejeté

- **Exécuter les cellules à la lecture** (dans le noyau d'entraînement ou un noyau dédié) : un noyau de plus en mémoire (ENF-08) ou un conflit avec les exercices ; attente au démarrage ; résultat dépendant de l'état du noyau ; cours illisibles hors Windows. À reconsidérer si Fef veut un « mode essai » (D-17).
- **Notebooks d'origine convertis** : refusé par Fef (D-07), contenu non adapté au public.
- **Bibliothèque de rendu Markdown ou LaTeX embarquée** (marked, KaTeX) : dépendance et HTML produit à assainir pour un gain faible.
- **Figures SVG** : un SVG peut porter du script ; PNG seulement.
