# Points mineurs

Consigne de Fef : pendant le développement, seuls les défauts `bloquant` et `majeur` se corrigent. Les défauts `mineur` sont notés ici, puis repris juste avant la recette, ou dans une autre phase de développement. Piloto tient cette liste ; les relecteurs lui signalent leurs mineurs dans leur verdict.

## Points

| # | Ticket | Origine | Fichier | Constat | Correction attendue | Test attendu | Statut |
|---|---|---|---|---|---|---|---|
| M1 | T27 | testo | `mission_data/web/js/mission.js:424` | La garde de page de T24 reste écrite à la main deux fois dans mission.js (:424 et :452, `location.hash !== page`) alors que T27 introduit `gardeDePage` (outils.js:20), dont le commentaire cite T24 : deux écritures de la même règle. | Remplacer les deux gardes de mission.js par `gardeDePage()`. | Tests T24 de test_barre_haut.py verts ; grep : aucun `location.hash !== page` hors de outils.js. | noté |

| M-T09 | T09 | Concepto, A-CO-06 (20:15 et 23:33) | `mission_data/cours/*.md` | Mineurs C1 à C5 sur 20 thèmes : Le piège sans le message du jeu (R-CO-05), ouverture sans le dossier client (R-CO-04), plusieurs notions par ligne (R-CO-06), termes absents du lexique (R-CO-07), « Comment lire ce résultat » incomplet ; détail par thème dans `coordination/piloto.md` (messages de Concepto, 20:15 et 23:33) ; renvois de `erreurs-expliquees.md` lignes 41 et 44 vers des sections hors sujet | Reprise groupée des cours avant la recette | A-CO-06 relancé sur les thèmes repris | noté |

| M-T14 | T14 | Testo, relecture finale | `mission_data/web/js/aide.js:32-33` | Le routeur de T24 protège le nettoyage, pas l affichage : si le joueur quitte l aide avant la réponse de `/api/aide/bac-a-sable`, elle s affiche par-dessus l écran d arrivée (rare, sans perte de données) ; démarrage du serveur à froid 71 s pour une fixture de 60 s (tests de page échouent sous charge) | Remettre la garde `location.hash !== adresse` après l await ; fixture à 120 s | Retarder la route de l aide, naviguer ailleurs, l écran d arrivée reste | noté |

| M-T16 | T16 | Securo, revue de sécurité de 5adddbe (00:26) | voir le message | 2 mineurs de sécurité de T16 et 2 remarques sur le plan, détail dans `coordination/piloto.md` (message de Securo du 2026-12-23 00:26) | selon le message | selon le message | noté |
| M-T27 | T27 | Codo-2 | `mission_data/web/css/style.css` (barre du haut) | Entre 761 et ~780 px, le titre de la page peut encore tomber à 0 px dans une partie ; cas non testé | mineur | non testé | noté |
| M-T26a | T26 | Codo-1 | `mission_data/web/js/accueil.js` (M-ER-14, M-ER-15) | Sur l'accueil, le bouton « Choisir un autre fichier » est un lien `#/` qui ne fait rien (on y est déjà) | mineur | non testé | noté |

Statuts : `noté` (à trier avant la recette), `repris : Txx` (ticket de reprise), `reporté : <phase ou version>`, `corrigé`.
