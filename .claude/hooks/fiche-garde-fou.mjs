#!/usr/bin/env node
// Fiche du garde-fou donnée à chaque agent à son démarrage (hooks SessionStart
// pour Piloto, SubagentStart pour les sous-agents) : ses zones, ce qui est
// refusé et ce qu'il faut faire à la place.
//
// Pourquoi (demande de Fef, 2026-12-18) : dans GiN-zero-fix, les agents ont
// découvert les règles en se faisant refuser (variables d'environnement en
// PowerShell, tâches de fond, chemins hors projet), même après les avoir lues.
// La fiche arrive d'office, à chaque démarrage, reprise et compactage, sans
// dépendre d'une lecture.
//
// Source unique : regles-garde-fou.json. Un test du kit vérifie que chaque
// message de refus de garde.mjs et garde-git.mjs y est rattaché à une règle.
//
// Entrée : JSON du hook sur stdin. Sortie : { hookSpecificOutput: { hookEventName, additionalContext } }.

import fs from 'node:fs';
import path from 'node:path';
import { lecturesExternes, lireZones, zonesDe } from './garde-commun.mjs';

const FOND_PAR_DEFAUT = ['executo', 'grapho', 'grapho-releve']; // même défaut que garde.mjs

function concerne(regle, type, principal, fondPermis) {
  const pour = regle.pour;
  if (Array.isArray(pour)) return pour.includes(type);
  if (pour === 'tous') return true;
  if (pour === 'piloto') return principal;
  if (pour === 'sous-agents') return !principal;
  if (pour === 'sous-agents-sans-fond') return !principal && !fondPermis;
  return false;
}

const cellule = (t) => String(t).replace(/\|/g, '\\|').replace(/\s*\n\s*/g, ' ');

export function fiche(racine, type) {
  const principal = !type || type === 'piloto' || type === 'libre';
  const nom = type || 'piloto';
  const zones = lireZones(racine);
  let table;
  try {
    table = JSON.parse(fs.readFileSync(path.join(racine, '.claude', 'hooks', 'regles-garde-fou.json'), 'utf8'));
  } catch (e) {
    return (
      `# Garde-fou — fiche de ${nom}\n\nLa table des règles du garde-fou est illisible (${e.message}) : signale-le à Piloto et à Fef. ` +
      'En attendant : aucun accès hors du projet, écriture seulement dans tes zones (CLAUDE.md, règle 1), jamais de tests et de commit dans la même commande.\n'
    );
  }
  const externes = lecturesExternes(racine, zones);
  const fondPermis =(zones.arriere_plan_autorise || FOND_PAR_DEFAUT).includes(type);
  const regles = (table.regles || []).filter((r) => concerne(r, type, principal, fondPermis));

  const ecrit = principal
    ? 'tout le projet (journal central : ajout seul, par outils/journal-global.mjs)'
    : zonesDe({ zones, type, principal }).map((z) => `\`${z}\``).join(', ') || 'aucune zone';
  const lignes = [
    `# Garde-fou — fiche de ${nom} (donnée à chaque démarrage)`,
    '',
    "Le garde-fou examine chaque appel d'outil avant l'action, puis contrôle après chaque commande shell ce qui a réellement changé. Suis cette fiche pour ne pas le lever pour rien.",
    '',
    `- Tu écris dans : ${ecrit}. Tu lis tout le projet. Hors du projet, en lecture seule : les sorties de Claude Code de cette session (tâches de fond, sorties longues) et les skills.`,
    ...(externes.length
      ? [`- Dossiers voisins ouverts par Fef en lecture seule (demande explicite, qui lève pour eux la règle « Projets voisins ») : ${externes.map((d) => `\`${d}\``).join(', ')}. Lis-les par Read, Grep, Glob ou les verbes de lecture du shell ; n'y écris pas, n'y va pas par cd.`]
      : []),
    "- Un refus n'est pas une panne : applique « Fais plutôt » une fois ; si ça ne suffit pas, écris à Piloto. Ne cherche jamais à contourner.",
    principal
      ? "- Tes écritures par Write ou Edit sont annoncées au garde-fou avant l'action : mettre à jour le plan ou les journaux pendant la commande d'un agent ne lui est pas imputé. Une alerte du garde-fou (veille ou boîte) se traite selon tes consignes : agent suspendu, Fef prévenu, rien de réparé."
      : '- « Écart constaté » après une commande : arrête-toi, ne répare rien, rends la main en le signalant. Piloto et Fef sont prévenus.',
    '',
    '| Refusé | Fais plutôt |',
    '|---|---|',
    ...regles.map((r) => `| ${cellule(r.refus)} | ${cellule(r.faire).replaceAll('<toi>', nom)} |`),
    '',
  ];
  return lignes.join('\n');
}

try {
  const brut = fs.readFileSync(0, 'utf8');
  const entree = brut.trim() ? JSON.parse(brut) : {};
  const racine = path.resolve(process.env.CLAUDE_PROJECT_DIR || entree.cwd || process.cwd());
  const evenement = entree.hook_event_name || 'SessionStart';
  const type = evenement === 'SubagentStart' || entree.agent_type === 'libre' ? entree.agent_type : undefined;
  process.stdout.write(JSON.stringify({ hookSpecificOutput: { hookEventName: evenement, additionalContext: fiche(racine, type) } }));
} catch (e) {
  // Jamais bloquant : sans fiche, l'agent garde CLAUDE.md et les refus du garde-fou.
  process.stderr.write(`fiche-garde-fou : ${e.message}\n`);
}
process.exit(0);
