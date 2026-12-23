# Organisation des phases de développement

Chaque phase a un responsable, des entrées, des livrables et un critère de sortie vérifiable. Piloto ouvre et ferme chaque phase dans `configuration/plan.md` et l'annonce dans la console (`▶ HH:MM · Phase N · …`). À chaque fin de phase : `node outils/verifier-projet.mjs`, commit sur `dev`, entrée dans le journal global (`node outils/journal-global.mjs ajouter`, sans le lire).

| # | Phase | Responsable | Livrables | Critère de sortie |
|---|---|---|---|---|
| 0 | Cadrage | Concepto (+ Fef en mode humain) | besoin clarifié dans `docs/cdc.md` (première version), `docs/decisions-a-valider.md` en mode autonome | périmètre, utilisateurs et critères d'acceptation écrits |
| 1 | Conception | Concepto, Securo | `docs/cdc.md`, `docs/specs/`, `docs/uml/`, `docs/GLOSSAIRE.md`, `docs/adr/`, `docs/stack.md`, `docs/criteres-comprehension.md` ; Securo : `docs/securite/menaces.md` | chaque exigence a un identifiant et un critère vérifiable ; la commande de lancement sans installation est fixée ; niveau `léger` ou `complet` : exigences `R-SEC` écrites et reportées par Concepto si elles changent le CDC ou la stack |
| 2 | Charte et maquettes | Grapho | `graphisme/charte.md`, `graphisme/tokens.css`, `graphisme/maquettes/`, `graphisme/visuels/` | chaque écran principal a une maquette, avec ses états (vide, chargement, erreur) |
| 3 | Plan et tickets | Piloto, Securo | `configuration/plan.md` rempli : tickets, dépendances, répartition entre Codo, ordre, tickets `sensible` | chaque exigence (`R-SEC` comprises) est couverte par au moins un ticket ; niveau `complet` : marquage `sensible` relu par Securo ; `configuration/harnais.json` réglé et périmètre fixé, validés par Fef |
| 4 | Développement | Testo, Codo-N, Securo, Piloto | fonctionnalités mergées dans `dev` (cycle : tests → code → revues sur un même commit → merge, contrôlé par `outils/revue.mjs`) | tous les tickets à l'état `fait` ; points mineurs triés (repris ou reportés) ; niveau `complet` : chaque ticket `sensible` accepté par Securo |
| 5 | Recette | Testo, Exécuto, Grapho, Securo | `recette/rapport-<date>.md`, `recette/captures/<date>/`, verdict de Grapho ; Securo : `recette/securite/rapport-<date>.md` | suite complète et bout en bout verts ; aucun défaut bloquant de rendu ou d'UX ; niveau `léger` ou `complet` : audit de sécurité « livrable » |
| 6 | Livraison | Piloto, Fef | README à jour, rapport de livraison, version prête taguée bêta ; merge sur `main` et tag final (avec l'accord de Fef) | Fef a validé |
| 7 | Rétrospective | Piloto | `journaux/retrospective.md` | propositions d'amélioration du workflow écrites |

## Sécurité : quand Securo intervient

Le niveau est fixé au lancement dans `configuration/projet.md` (champ « Niveau de sécurité ») ; seul Fef le change.

| Niveau | Phase 1 : analyse des menaces | Phase 3 : tickets `sensible` | Phase 4 : revue des tickets `sensible` | Phase 5 : audit |
|---|---|---|---|---|
| `complet` (défaut) | oui | oui | oui | oui |
| `léger` | oui | — | — | oui |
| `aucun` | — | — | — | — |

- **Phase 1** : Securo travaille après la première version de `docs/cdc.md` et de `docs/stack.md`. Ses exigences `R-SEC` sont des règles comme les autres : Testo les cite dans ses tests. Si l'une d'elles change le CDC ou la stack, Piloto la transmet à Concepto.
- **Projet greffé** (ligne « Origine » de `configuration/projet.md`), au niveau `léger` ou `complet` : la phase 1 est passée sans Securo. Tant que `docs/securite/menaces.md` n'existe pas, Piloto fait faire l'analyse des menaces par Securo, sur l'existant, **avant le prochain ticket `sensible`** ; au niveau `léger`, avant la phase 5 au plus tard (décision de Fef, 2026-12-18).
- **Phase 3** : Piloto marque les tickets `sensible` (colonne Sécurité du plan), Securo relit le marquage et propose ses ajouts ou retraits ; Piloto tranche.
- **Phase 4** : Securo relit le même commit que Testo, en parallèle si `agents_paralleles` le permet. Gravités `bloquant` et `majeur` : corrigées avant le merge ; Securo relit les corrections qu'il a demandées, et Testo vérifie que chacune a son test.
- **Phase 5** : un audit « bloqué » (défaut `bloquant`) empêche la livraison, comme un défaut bloquant de rendu.

## Mode de cadrage

Fixé au lancement dans `configuration/projet.md` :

- **humain** : Fef ouvre une session `claude --agent concepto` dans le dossier du projet ; Concepto le questionne (skill `grilling`) et écrit les documents. Piloto reprend la main ensuite ;
- **autonome** : Piloto lance Concepto comme sous-agent ; Concepto décide seul et liste chaque décision prise à la place de Fef dans `docs/decisions-a-valider.md`.

## Points de validation de Fef

- **Obligatoire** : avant tout merge sur `main` (phase 6). Sans sa validation explicite, la livraison reste la version prête, taguée bêta (`vX.Y.Z-beta.N`) sur `dev`. Le garde-fou demande sa confirmation au moment du merge et du tag.
- **Optionnel**, si `configuration/projet.md` le demande : validation des maquettes en fin de phase 2. Piloto continue la phase 3 en attendant.

## Phase 4 en détail : parallélisme et revue

- Chaque fonctionnalité suit le cycle : Piloto crée le worktree, Testo écrit les tests (vus rouges), Codo implémente jusqu'aux tests et aux contrôles automatiques verts, les relecteurs (Testo, et selon le ticket Securo et Concepto) relisent le même commit figé, en parallèle ou l'un après l'autre selon `agents_paralleles`, Piloto merge.
- Une série d'éléments du même genre commence par un exemplaire accepté en revue (consignes de Piloto).
- Chaque étape est contrôlée par `outils/revue.mjs` et le garde-fou (`configuration/harnais.json`) ; les causes de correction sont des champs obligatoires des verdicts, et `etat-run.mjs` en fait le bilan.
- Les Codo travaillent sur des tickets indépendants (colonne « Dépend de » du plan), en parallèle si `agents_paralleles` le permet. Deux tickets qui touchent les mêmes fichiers passent l'un après l'autre.
- Seuls les défauts `bloquant` et `majeur` se corrigent dans le ticket. Les `mineur` sont notés dans `configuration/points-mineurs.md`, puis repris en fin de phase, juste avant la recette, ou reportés à une autre phase (consigne de Fef).
- Pendant la phase : tests ciblés seulement. Suite complète : en fin de phase.
- Jalon intermédiaire de rendu : quand les premiers écrans sont intégrés, Exécuto prend des captures (campagne de Testo) et Grapho les juge (voir le budget ci-dessous), pour corriger la trajectoire tôt plutôt qu'en recette.

## Grapho incarné par Codex : budget d'appels

Le quota de Codex est bien plus faible que celui de Claude. Le budget du projet (6 appels, dans `configuration/codex.json`) se répartit ainsi par défaut, pour 6 appels. Si le budget est différent, Piloto adapte la répartition et la note ici.

| Appel | Phase | Session | Contenu du brief |
|---|---|---|---|
| 1 | 2 | nouvelle | charte, tokens, maquettes de tous les écrans principaux et de leurs états, critères visuels de recette |
| 2 | 2 | reprise | corrections demandées par Piloto ou par Fef, toutes regroupées |
| 3 | 4 | nouvelle | jugement des premiers écrans intégrés, sur captures (`--image`) |
| 4 | 5 | nouvelle | jugement complet du rendu et de l'UX sur les captures de recette |
| 5 | 5 | reprise | vérification finale après corrections, sur nouvelles captures |
| 6 | — | — | réserve, à n'utiliser qu'en cas de besoin |

Règles :

- **Un brief par appel, qui regroupe tout.** Il désigne les fichiers à lire au lieu de les recopier, et dit exactement quoi produire et où. Les consignes permanentes sont dans `AGENTS.md`.
- Le travail mécanique ne coûte pas d'appel Codex : captures (Testo), intégration de la charte et application des corrections de rendu (Codo).
- Les verdicts de Grapho sont écrits pour être appliqués sans le rappeler : écran, défaut, correction attendue, gravité.
- Budget atteint : l'outil d'appel refuse. Piloto demande à Fef ; sans accord, les tâches de Grapho attendent. Un budget atteint n'autorise pas la relève par Claude.

## Relève de Grapho-Codex par Claude

Règle fixée par Fef : Claude ne remplace Codex **que** après une **interruption forcée** de Codex (quota épuisé, panne, erreur) **et** sans **réponse de Fef dans les 15 minutes**. Ensuite, on n'attend plus de retour (sauf message explicite de Fef) et le workflow continue avec le sous-agent `grapho-releve`, jusqu'à ce que Fef demande le retour à Codex. La procédure est dans les consignes de Piloto ; `outils/releve-grapho.mjs` vérifie les conditions et inscrit la relève dans l'historique de la fiche de Grapho.

## Grapho incarné par Claude

Mêmes moments d'intervention, sans contrainte de budget ; Grapho est un sous-agent lancé comme les autres.
