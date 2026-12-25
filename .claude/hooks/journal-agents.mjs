#!/usr/bin/env node
// Marques de début et de fin dans les journaux des agents — hooks Claude Code.
//
// Demande de Fef (2026-11-16) : l'alerte de silence de la veille
// (veille-coordination.mjs --silence) doit s'arrêter quand un agent a fini sa
// tâche, et se réarmer quand il en commence une autre. La veille se fie à la
// dernière ligne du journal : « FIN : … » = terminé, sinon actif. Ce hook pose
// ces marques lui-même, sans dépendre de la discipline des agents :
//   - SubagentStart (lancement, ou reprise par SendMessage) : ligne « DÉBUT » ;
//   - SubagentStop : ligne « FIN » si l'agent ne l'a pas écrite ;
//   - TaskStop de Piloto (PostToolUse) : « FIN : arrêté par Piloto ». Claude Code
//     ne déclenche pas SubagentStop pour un agent arrêté ; sans cette marque,
//     l'alerte de silence revenait pour un agent arrêté (Eclosion, 2026-12-01) ;
//   - SessionStart (démarrage ou reprise) : « FIN » pour les agents restés
//     ouverts, morts avec la session précédente.
// Codo a plusieurs instances (codo-1, codo-2…) : l'instance est lue dans la
// consigne de lancement de Piloto (« Tu es Codo-2. … »), notée par le hook
// PreToolUse de l'outil Agent, puis rattachée à l'identifiant de l'agent.
//
// Ce hook ne décide rien : il n'écrit jamais sur la sortie standard.

import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const ROLES = new Set(['concepto', 'testo', 'codo', 'codo-renfort', 'executo', 'securo', 'grapho', 'grapho-releve']);
const UNIQUE = { concepto: 'concepto', testo: 'testo', executo: 'executo', securo: 'securo', grapho: 'grapho', 'grapho-releve': 'grapho' };
const INSTANCE = /\bTu es (Codo-\d+|Concepto|Testo|Ex[ée]cuto|Securo|Grapho)\b/i;
const LIGNE = /^- (\d{2}:\d{2}) · (.*)$/;
const ATTENTE_MAX = 10 * 60000; // un lancement noté sans démarrage depuis 10 min est abandonné

function cle(p) {
  const n = path.resolve(p);
  return process.platform === 'win32' ? n.toLowerCase() : n;
}

function fichierEtat(racine) {
  const h = crypto.createHash('sha1').update(cle(racine)).digest('hex').slice(0, 12);
  return path.join(os.tmpdir(), 'garde-fou-agents', h, 'journaux-agents.json');
}

function lireEtat(racine) {
  try {
    return JSON.parse(fs.readFileSync(fichierEtat(racine), 'utf8'));
  } catch {
    return { attente: [], agents: {} };
  }
}

function ecrireEtat(racine, etat) {
  const f = fichierEtat(racine);
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f, JSON.stringify(etat));
}

/** Nom du journal d'après un texte de consigne (« Tu es Codo-2 » → codo-2), ou null. */
function journalDuTexte(texte) {
  const m = INSTANCE.exec(texte || '');
  return m ? m[1].toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '') : null;
}

/** Première consigne d'une transcription d'agent (JSONL), pour y lire l'instance. */
function journalDeTranscription(fichier) {
  if (!fichier) return null;
  try {
    const debut = fs.readFileSync(fichier.replace(/^~(?=[\\/])/, os.homedir()), 'utf8').slice(0, 20000);
    return journalDuTexte(debut);
  } catch {
    return null;
  }
}

function heure() {
  const d = new Date();
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

function derniereLigne(fichier) {
  try {
    const l = fs.readFileSync(fichier, 'utf8').split(/\r?\n/).filter((x) => LIGNE.test(x));
    return l.length ? LIGNE.exec(l.at(-1))[2] : null;
  } catch {
    return null;
  }
}

function ajouter(racine, journal, texte) {
  const f = path.join(racine, 'journaux', `${journal}.md`);
  fs.mkdirSync(path.dirname(f), { recursive: true });
  let contenu = '';
  try {
    contenu = fs.readFileSync(f, 'utf8');
  } catch {
    /* journal absent : créé */
  }
  const saut = contenu && !contenu.endsWith('\n') ? '\n' : '';
  fs.appendFileSync(f, `${saut}- ${heure()} · ${texte}\n`);
}

/** Pose « FIN : <raison> » si le journal ne se termine pas déjà par FIN ; journal absent : créé seulement si `creer`. */
function fermer(racine, journal, raison, creer = false) {
  const f = path.join(racine, 'journaux', `${journal}.md`);
  if (!creer && !fs.existsSync(f)) return;
  const derniere = derniereLigne(f);
  if (!derniere || !/^FIN\b/.test(derniere)) ajouter(racine, journal, `FIN : ${raison} (marque posée par le garde-fou)`);
}

function traiter(entree) {
  const racine = path.resolve(process.env.CLAUDE_PROJECT_DIR || entree.cwd || process.cwd());
  const etat = lireEtat(racine);
  const maintenant = Date.now();
  etat.attente = (etat.attente || []).filter((x) => maintenant - x.t < ATTENTE_MAX);
  etat.agents = etat.agents || {};
  // Agents en cours (identifiant → début) et arrêts récents (identifiant → fin) :
  // le garde-fou s'en sert pour savoir jusqu'à quand une tâche de fond d'un
  // agent peut avoir écrit (garde-suivi.mjs, agents en parallèle).
  etat.actifs = etat.actifs || {};
  etat.arrets = Object.fromEntries(Object.entries(etat.arrets || {}).filter(([, t]) => maintenant - t < 86400000));
  // Dernier arrêt de chaque agent, avec ses tâches de fond encore en cours à ce moment : elles seules peuvent encore
  // écrire. Gardé quand l'agent est relancé : ses anciennes tâches ne redeviennent pas actives avec lui.
  etat.dernierArret = Object.fromEntries(Object.entries(etat.dernierArret || {}).filter(([, x]) => maintenant - x.t < 86400000));
  const arreter = (id, taches = []) => {
    if (id in etat.actifs || etat.dernierArret[id]) etat.dernierArret[id] = { t: maintenant, taches };
    if (!(id in etat.actifs)) return;
    delete etat.actifs[id];
    etat.arrets[id] = maintenant;
  };

  switch (entree.hook_event_name) {
    case 'PreToolUse': {
      // Piloto lance un agent : on note l'instance annoncée dans sa consigne.
      const t = entree.tool_input || {};
      const type = t.subagent_type;
      if (!ROLES.has(type)) return;
      const journal = journalDuTexte(t.prompt) || UNIQUE[type] || null;
      etat.attente.push({ type, journal, t: maintenant });
      break;
    }
    case 'SubagentStart': {
      const type = entree.agent_type;
      if (!ROLES.has(type)) {
        // Pas de journal, mais une place occupée (agents_paralleles, harnais.mjs).
        etat.actifs[entree.agent_id] = maintenant;
        etat.agents[entree.agent_id] = null;
        break;
      }
      let journal = etat.agents[entree.agent_id];
      if (!journal) {
        const i = etat.attente.findIndex((x) => x.type === type);
        journal = i !== -1 ? etat.attente.splice(i, 1)[0].journal : UNIQUE[type] || null;
      }
      etat.agents[entree.agent_id] = journal;
      etat.actifs[entree.agent_id] = maintenant;
      delete etat.arrets[entree.agent_id];
      if (journal) ajouter(racine, journal, 'DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)');
      break;
    }
    case 'SubagentStop': {
      const type = entree.agent_type;
      const taches = (entree.background_tasks || []).filter((t) => t.status === 'running').map((t) => t.id);
      arreter(entree.agent_id, taches);
      if (!ROLES.has(type)) break;
      const journal = etat.agents[entree.agent_id] || journalDeTranscription(entree.agent_transcript_path) || UNIQUE[type] || null;
      if (!journal) return;
      etat.agents[entree.agent_id] = journal;
      fermer(racine, journal, taches.length ? "l'agent s'est arrêté en attendant sa tâche de fond, il reprendra à sa fin" : "l'agent a rendu la main", true);
      break;
    }
    case 'PostToolUse': {
      // Piloto arrête un agent (TaskStop) : Claude Code ne déclenche pas
      // SubagentStop dans ce cas (constaté sur Eclosion, 2026-12-01). L'identifiant
      // de la tâche est celui de l'agent ; une commande de fond n'a pas de journal.
      if (entree.tool_name !== 'TaskStop') return;
      const id = entree.tool_input?.task_id || entree.tool_input?.shell_id;
      arreter(id);
      for (const x of Object.values(etat.dernierArret)) x.taches = x.taches.filter((t) => t !== id);
      const journal = etat.agents[id];
      if (journal) fermer(racine, journal, 'arrêté par Piloto');
      break;
    }
    case 'SessionStart': {
      // Nouvelle session de Piloto (démarrage ou reprise) : les agents de la
      // session précédente se sont arrêtés avec elle. Après /clear ou /compact,
      // ils continuent : rien à poser.
      if (!['startup', 'resume'].includes(entree.source)) return;
      // Session classique, ou agent ouvert à part par Fef : l'équipe de Piloto continue sans elle.
      if (entree.agent_type && entree.agent_type !== 'piloto') return;
      for (const journal of new Set(Object.values(etat.agents))) {
        if (journal) fermer(racine, journal, 'session de Piloto relancée, agent arrêté avec elle');
      }
      for (const id of Object.keys(etat.actifs)) arreter(id);
      for (const x of Object.values(etat.dernierArret)) if (x.taches.length) Object.assign(x, { t: maintenant, taches: [] });
      break;
    }
    default:
      return;
  }
  ecrireEtat(racine, etat);
}

try {
  const brut = fs.readFileSync(0, 'utf8');
  traiter(brut.trim() ? JSON.parse(brut) : {});
} catch (e) {
  process.stderr.write(`journal-agents : ${e.message}\n`);
}
process.exit(0);
