# Boîte de Concepto

Messages adressés à Concepto. Format : `coordination/PROTOCOLE.md`.

### 2026-12-21 18:00 · Piloto → Concepto · T08 rétro-documentation et spécification
Statut : ouvert

Objectif : écrire docs/cdc.md, docs/stack.md, docs/criteres-comprehension.md, docs/glossaire.md à partir du projet existant (rétro-documentation, décision de Fef), puis docs/specs/entrainement-libre.md (CONCEPTION.md §Principe de jeu point 5, à construire) et docs/specs/cours.md (cours dans le jeu, tirés et adaptés des notebooks ; bouton « Cours » conservé, contenu dans le projet, plus de lecture hors du projet).
À lire : docs/adoption.md, CONCEPTION.md, README.md, JOURNAL.md (par extraits), configuration/projet.md (notes de lancement : n'utilise AUCUN autre dossier que le workspace ; pour cours/, seuls les notebooks de cours/notebooksLM et fichiers de cours à la racine de cours/ servent de source, jamais cours/brief-machine-learning ni cours/sessions-codex).
Fini quand : documents écrits, exigences identifiées, questions éventuelles listées, rapport court. Securo produit en parallèle docs/securite/menaces.md : ne le modifie pas.

### 2026-12-21 18:20 · Piloto → Concepto · T01 rendu : effets sur CDC et stack
Statut : ouvert

À lire : docs/securite/menaces.md §8 (R-SEC). Intègre dans cdc.md et stack.md : adresse de lancement avec secret de session ; choix de fichier limité aux exemples et aux imports ; plafond d'import ; effacement des données avec la partie ; cours intégrés sans ouverture d'application externe ; dépendances d'exécution séparées de celles de test. Les R-SEC-01 à 03 sont le ticket T10 (avant tout autre ticket touchant serveur.py).
