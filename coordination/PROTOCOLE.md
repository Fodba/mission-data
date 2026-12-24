# Protocole de coordination

## Les fichiers

- Chaque agent a **sa boîte** : `coordination/<agent>.md` (`piloto.md`, `concepto.md`, `grapho.md`, `testo.md`, `codo-1.md`…). On y écrit pour lui parler.
- `coordination/commun.md` est le fil commun : annonces de Piloto à toute l'équipe, et messages de Fef.
- `coordination/briefs/` contient les briefs envoyés à Grapho quand il est incarné par Codex (ou à sa relève, `grapho-releve`).
- `coordination/passations/` contient les passations écrites avec le skill `collab-handoff` : relève de Grapho (Codex → Claude, puis retour), ou reprise par une nouvelle session.

## Le format d'un message

On ajoute un message **à la fin** de la boîte du destinataire :

```
### 2026-11-11 14:02 · Piloto → Codo-1 · T07 export PDF
Statut : ouvert

Objectif : …
À lire : docs/specs/export.md (R-export-01 à 06), graphisme/maquettes/export.html
Worktree : .claude/worktrees/export-pdf (feature/export-pdf)
Fini quand : les tests de Testo passent, la revue est demandée.
```

- La ligne de titre suit exactement ce format : `### AAAA-MM-JJ HH:MM · Expéditeur → Destinataire · Objet`. C'est elle que la veille détecte pour réveiller Piloto. Pour écrire à tous : `→ Tous`.
- La date et l'heure du titre se lisent (`date '+%Y-%m-%d %H:%M'`) juste avant d'écrire ; la veille signale un titre daté dans le futur.
- `Statut :` vaut `ouvert`, `pris`, `fait` ou `bloqué`. Seul le destinataire le modifie, dès que le message est traité. Exception : quand Piloto ferme le worktree d'un ticket mergé, l'outil passe à `fait` les messages de ce ticket (sauf ceux de Fef, à Fef, du garde-fou, les `bloqué`, et ceux de moins d'un jour à un autre que Piloto). Mets donc l'identifiant du ticket dans l'objet.
- Un message ne se réécrit pas : une suite ou une correction est un nouveau message.
- Corps court. On désigne les fichiers au lieu de les recopier.

## Les journaux d'agents

Chaque agent qui travaille tient `journaux/<agent>.md` en temps réel. Piloto, lui, tient le journal de run (`journaux/run-<date>.md`) :

```
- 14:05 · ticket T07 lu ; worktree prêt
- 14:09 · tests de Testo lancés : 6 rouges (attendu)
- 14:31 · tests ciblés : 6 verts ; commit 3f2a1c9
- 14:32 · FIN : T07 prêt pour revue
```

- Une ligne par action significative, au format `- HH:MM · action`. La veille fait remonter chaque ligne dans la console : c'est ce qui montre que le travail avance. L'heure se lit, elle ne se suppose pas : `echo "- $(date +%H:%M) · action" >> journaux/<agent>.md`.
- La dernière ligne d'une tâche commence par `FIN :` et dit où en est le travail (`FIN : T07 prêt pour revue`). Tant qu'elle manque, un journal immobile depuis 15 minutes déclenche une alerte de silence.
- Les marques automatiques (hook `journal-agents.mjs`) : à chaque lancement ou reprise d'un agent, une ligne `DÉBUT` réarme l'alerte de silence ; quand l'agent rend la main sans avoir écrit son `FIN`, une ligne `FIN` l'arrête. Écris quand même ton propre `FIN :` : c'est lui qui dit ce qui est fait.
- Après une coupure de session, l'agent relancé reprend depuis son journal.

## Le routage

Les sous-agents ne se parlent pas directement : ils écrivent dans les boîtes, et Piloto, réveillé par la veille, relaie le message au destinataire. Fef peut écrire dans n'importe quelle boîte ou dans `commun.md` : son message réveille Piloto de la même façon.
