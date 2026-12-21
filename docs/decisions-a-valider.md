# Décisions à valider par Fef

Prises à la place de Fef en cadrage autonome. Chacune s'applique en attendant sa réponse ; la plus prudente a été retenue quand il y avait le choix. Les décisions de sécurité de Securo sont dans `docs/securite/menaces.md` §7 ; les 5 décisions d'origine dans `JOURNAL.md` §Décisions.

| Id | Décision | Où | Raison | Si Fef refuse |
|---|---|---|---|---|
| D-01 | Point décimal dans les données affichées (`39.14`), virgule dans l'interface (décision de Grapho, 2026-12-18). | ENF-04 | le joueur doit voir les valeurs comme pandas les affiche | tout en virgule : touche `rendu.py` et `sorties.js` |
| D-02 | L'entraînement ne donne pas d'XP et plafonne la maîtrise à 80 % ; seules les missions mènent à 100 %. | R-EL-30, R-EL-31 | l'entraînement retravaille, il ne remplace pas la mission ; l'XP reste comparable d'une partie à l'autre | changer les deux constantes |
| D-03 | Noyau d'entraînement séparé, un seul pour tout le jeu. | ADR-0001 | ne jamais fausser une vérification de mission ; mémoire limitée | même noyau, noms réservés (moins sûr) |
| D-04 | 29 gabarits couvrant 12 domaines sur 13 ; pas d'exercice pour « Communication métier » (renvoi à la mission et au cours). | §Gabarits, R-EL-09 | ces compétences se jugent par décisions et constats, pas par un calcul court | ajouter des exercices de décision |
| D-05 | Séance de 5 exercices ; point faible = maîtrise effective < 60 % après au moins une mission touchée. | R-EL-02, R-EL-03 | séance de 10 minutes environ ; pas de « point faible » sur une compétence jamais abordée | changer les seuils |
| D-06 | Cours en Markdown restreint, sans figures ni LaTeX (formules en Unicode). | ADR-0002, R-CO-06, R-CO-07 | aucune dépendance, aucun HTML interprété (`R-SEC-14`) | embarquer une bibliothèque de formules (nouvel ADR) |
| D-07 | Une section de cours par compétence (93 sections dans 14 cours), dans l'ordre du notebook d'origine ; cours adaptés et reformulés, source citée, pas de copie de cellule de plus de 10 lignes. | R-CO-03, R-CO-05 | lien direct compétence → section ; contenu propre au jeu ; prudence sur la reprise de contenu de formation dans un dépôt | cours par notebook entier |
| D-08 | Depuis une mission, le cours s'ouvre en panneau latéral, sans quitter le carnet. | R-CO-11 | lire et coder en même temps, comme dans un vrai poste de travail | ouverture pleine page |
| D-09 | Dépendances d'exécution et de test séparées (`requirements-dev.txt`). | `docs/stack.md`, `R-SEC-15` | le joueur n'installe pas pytest ni Playwright | statu quo |
