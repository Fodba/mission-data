# Boîte de Securo

Messages adressés à Securo. Format : `coordination/PROTOCOLE.md`.

### 2026-12-21 18:00 · Piloto → Securo · T01 analyse des menaces de l'existant
Statut : fait

Objectif : analyse des menaces dans docs/securite/menaces.md, exigences R-SEC (niveau complet).
À lire : docs/adoption.md §5, mission_data/serveur.py, noyau.py, noyau_worker.py, donnees.py.
Contexte : application locale 127.0.0.1:8765 ; Fef a décidé de la rendre exploitable (API sans contrôle Origin/Host, /api/analyser lit tout chemin, import sans limite).
Branche : aucune (docs/ seulement ; je commite). Fini quand : menaces.md écrit, chaque R-SEC avec gravité, rapport court.

### 2026-12-21 18:45 · Piloto → Securo · T11 révision : le noyau passe en bac à sable
Statut : fait

Décision de Fef (chat, 18:42) : « Le noyau est dans un bac à sable. Il sera isolé du reste du système. C'est plus sûr pour un jeu. » Elle remplace ton choix « noyau sans bac à sable, risque accepté » (menaces.md §7).
Objectif : réviser docs/securite/menaces.md (menaces d'exécution de code, exigences R-SEC, décisions §7) et proposer le mécanisme réaliste sous Windows 10 Home, en Python, sans administrateur ni dépendance lourde (jeton restreint, Job Object, AppContainer/faible intégrité, dossier de travail dédié, réseau coupé, lecture limitée aux données de la partie et aux bibliothèques, mémoire et temps bornés, pickle du noyau à revoir). Indique ce qui est réellement garanti et ce qui ne l'est pas, par plateforme (Linux/macOS : README promet-il d'autres systèmes ?).
À lire : docs/securite/menaces.md, mission_data/noyau.py, noyau_worker.py, docs/stack.md.
Fini quand : menaces.md révisé, exigences testables avec le test demandé à Testo, rapport court. Je répercute sur Concepto (cdc/stack).

### 2026-12-21 19:45 · Piloto → Securo · Réponses de Fef : niveau B obligatoire, pare-feu accepté
Statut : ouvert

Fef (chat, 19:42) : pare-feu accepté, lecture confinée obligatoire (niveau B), fichiers extérieurs copiés dans le dossier du noyau, plafonds acceptés. Plan : T12 (A), T13 (B obligatoire), T14 (pare-feu). Révise menaces.md §7 et §9 en conséquence (niveau B : méthode, risques de casse du banc, garantie réseau avec pare-feu), quand je te lance.

### 2026-12-21 20:05 · Piloto → Securo · T10 revue de sécurité du diff (ticket sensible)
Statut : traité

Objectif : revue de sécurité de feature/durcissement-api (commits f957684, d2e6710, f4cab74 sur dev) contre R-SEC-01 à 03 : git diff dev...feature/durcissement-api dans .claude/worktrees/durcissement-api. Points déjà vus par Testo : compare_digest, journaux, websockets refusés (confirmé). Cherche contournements (Host, Origin absent, cookie, redirection, /docs, static).
Fini quand : verdict « accepté » ou corrections classées (bloquant, majeur, mineur) dans coordination/piloto.md.
Plus tard, ticket séparé : la révision demandée le 19:45 (niveau B obligatoire, pare-feu) ; ne la fais pas maintenant.

### 2026-12-21 20:02 · Piloto → Securo · T11 bis : révision niveau B obligatoire, pare-feu, fichiers/, PNG des cours
Statut : ouvert

Objectif : réviser docs/securite/menaces.md (§7, §9, exigences R-SEC) après les réponses de Fef : niveau B obligatoire (lecture confinée), pare-feu accepté (règle posée une fois en administrateur sur une copie de l'interpréteur réservée au noyau), fichiers extérieurs copiés dans sauvegardes/<pid>/fichiers/ (lecture seule pour le noyau, R-NO-16 à 18 ; copie manuelle sans plafond), cours avec schémas PNG (R-SEC-14 dit « sans image »), plafond d'import 100 Mo validé. Ajoute la mineure 1 de ta revue T10 (R-SEC-02 trop faible : jeton aussi en en-tête dans un stockage propre à l'origine) et le défaut serveur.py:147 et :182 (texte brut d'exception, R-ER-21).
À lire : docs/specs/noyau.md, docs/adr/0003-noyau-confine-format-echange.md, docs/specs/cours.md (R-CO-14), docs/specs/erreurs-expliquees.md, ton message du 19:32 chez Piloto (points de Concepto). Pas de nouvelle question à Fef sauf blocage : décide et note.
Fini quand : menaces.md à jour, exigences testables avec le test pour Testo, ordre d'implémentation conseillé pour T11 à T14, rapport court.
