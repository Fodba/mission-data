#!/usr/bin/env node
// Heures lues, jamais supposées (consigne de Fef, 2026-12-22) — hook Claude Code.
//   - Stop, SubagentStop : une réponse finale qui annonce une heure que l'agent n'a
//     lue nulle part (ni l'horloge à 5 min près) lui revient, à corriger. Une seule
//     fois par réponse (stop_hook_active) : ce contrôle ne bloque jamais une session.
//   - PostToolUse, session principale : l'heure exacte est donnée à Piloto, une fois
//     par minute au plus. Claude Code ne permet pas de retenir le texte affiché entre
//     deux actions (« ▶ HH:MM · … ») : on lui évite donc d'avoir à deviner.
// Les journaux et les messages sont contrôlés avant l'écriture, par garde.mjs.
// En cas de doute (transcription illisible, erreur), le hook laisse passer.

import fs from 'node:fs';
import path from 'node:path';
import { dossierEtat } from './garde-commun.mjs';
import { actuelle, dateDe, heureDe, heuresAnnoncees, heuresLues } from './garde-heures.mjs';

const PAUSE = 60000; // ms entre deux heures données à Piloto

function finDeReponse(entree) {
  if (entree.stop_hook_active) return null;
  const suspectes = heuresAnnoncees(entree.last_assistant_message).filter((heure) => !actuelle({ heure }));
  if (!suspectes.length) return null;
  const lues = heuresLues(entree.agent_transcript_path || entree.transcript_path);
  if (!lues) return null;
  const inventees = suspectes.filter((h) => !lues.has(h));
  if (!inventees.length) return null;
  return {
    decision: 'block',
    reason:
      `[garde-fou] Heure non lue dans ta réponse : ${inventees.join(', ')} (il est ${heureDe(new Date())}). Tu ne l'as vue dans aucune sortie de commande, aucun fichier ni aucun message. ` +
      "Lis-la (date, horodatage du fichier ou du commit) ou retire-la, puis redonne ta réponse corrigée. Si ce n'est pas une heure réelle (exemple, horaire du produit), redonne la réponse telle quelle.",
  };
}

function donnerHeure(entree, racine) {
  if (entree.agent_id || (entree.agent_type && entree.agent_type !== 'piloto')) return null;
  const f = path.join(dossierEtat(racine), 'heure-donnee');
  try {
    if (Date.now() - fs.statSync(f).mtimeMs < PAUSE) return null;
  } catch {
    /* première fois */
  }
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f, '');
  const d = new Date();
  return { hookSpecificOutput: { hookEventName: 'PostToolUse', additionalContext: `[heure] ${dateDe(d)} ${heureDe(d)}` } };
}

try {
  const entree = JSON.parse(fs.readFileSync(0, 'utf8') || '{}');
  const racine = path.resolve(process.env.CLAUDE_PROJECT_DIR || entree.cwd || process.cwd());
  const sortie = entree.hook_event_name === 'PostToolUse' ? donnerHeure(entree, racine) : finDeReponse(entree);
  if (sortie) process.stdout.write(JSON.stringify(sortie));
} catch (e) {
  process.stderr.write(`heures-lues : ${e.message}\n`);
}
process.exit(0);
