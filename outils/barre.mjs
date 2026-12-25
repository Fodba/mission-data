#!/usr/bin/env node
// Barre d'état du projet (demande de Fef, 2026-12-24 : voir les appels à Codex comme les sous-agents). Claude Code ne
// permet pas d'ajouter un programme externe à sa liste de sous-agents ; il rafraîchit en revanche cette barre toutes les
// `refreshInterval` secondes, même quand la session attend.
//
// Affiche d'abord la barre personnelle de l'utilisateur (~/.claude/settings.json), que celle d'un projet remplacerait,
// puis une ligne par appel à Codex en cours. Ne lit que des fichiers du projet, n'écrit rien. Une erreur n'affiche rien.
//
// ClaudeUI relaie la barre du projet dans ses propres sessions : rien à y changer.

import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const RACINE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const LARGEUR = 160;
const PATIENCE = 5000; // ms laissées à la barre personnelle

const lire = (f) => {
  try {
    return fs.readFileSync(f, 'utf8');
  } catch {
    return '';
  }
};
const lireJson = (f) => {
  try {
    return JSON.parse(lire(f).replace(/^\uFEFF/, '')) || {};
  } catch {
    return {}; // absent, ou en cours d'écriture
  }
};
/** Texte venu d'un fichier : sans séquence de terminal ni saut de ligne. */
const net = (t) => String(t ?? '').replace(/\u001b\[[0-9;?]*[A-Za-z]/g, '').replace(/[\u0000-\u001f\u007f-\u009f]+/g, ' ').replace(/[\u200b-\u200f\u202a-\u202e\u2066-\u2069]/g, '').trim();
const vivant = (pid) => {
  try {
    process.kill(pid, 0);
    return true;
  } catch (e) {
    return e.code === 'EPERM';
  }
};

/**
 * bash de Git sous Windows, par son chemin complet, comme Claude Code : le nom seul désignerait celui de WSL, ou un
 * bash.exe posé dans le projet (Securo, bêta 7, n3). null : aucun, le shell du système servira.
 */
function shell() {
  if (process.platform !== 'win32') return ['/bin/bash', '/usr/bin/bash', '/bin/sh'].find((f) => fs.existsSync(f)) || null;
  const deGit = (process.env.Path || process.env.PATH || '').split(';').filter((d) => path.isAbsolute(d) && !path.resolve(d).toLowerCase().startsWith(RACINE.toLowerCase()) && fs.existsSync(path.join(d, 'git.exe')));
  return [process.env.CLAUDE_CODE_GIT_BASH_PATH, ...deGit.flatMap((d) => [path.join(d, '..', 'bin', 'bash.exe'), path.join(d, '..', '..', 'bin', 'bash.exe')]), 'C:\\Program Files\\Git\\bin\\bash.exe'].find((f) => f && path.isAbsolute(f) && fs.existsSync(f)) || null;
}

/** Barre de l'utilisateur, avec la même entrée ; vide s'il n'en a pas. */
function personnelle(entree) {
  const reglage = lireJson(path.join(process.env.CLAUDE_CONFIG_DIR || path.join(os.homedir(), '.claude'), 'settings.json')).statusLine;
  if (reglage?.type !== 'command' || typeof reglage.command !== 'string' || /outils[\\/]barre\.mjs/.test(reglage.command)) return '';
  const bash = shell();
  return new Promise((fin) => {
    const p = bash ? spawn(bash, ['-c', reglage.command], { windowsHide: true }) : spawn(reglage.command, { shell: true, windowsHide: true });
    let s = '';
    const rendre = () => fin(s);
    p.stdout.on('data', (d) => (s += d));
    p.stderr.resume();
    p.stdin.on('error', () => {});
    p.on('error', rendre);
    p.on('close', rendre);
    // Bloquée : rendue telle quelle, et arrêtée avec ses enfants pour ne pas s'empiler toutes les dix secondes.
    setTimeout(() => {
      if (process.platform === 'win32') spawn(path.join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'taskkill.exe'), ['/PID', String(p.pid), '/T', '/F'], { stdio: 'ignore', detached: true, windowsHide: true }).unref();
      else p.kill('SIGKILL');
      rendre();
    }, PATIENCE).unref();
    p.stdin.end(entree);
  });
}

/** « ▶ Grapho (Codex) · appel 3/10 · 4 min · objet · dernière étape », ou null. */
async function codex() {
  const c = lireJson(path.join(RACINE, 'configuration', 'codex.json'));
  const a = c.appel_en_cours;
  if (!a || !Number.isInteger(a.pid) || !vivant(a.pid)) return null;
  const etape = /^- \d{2}:\d{2} · (.*)$/.exec(lire(path.join(RACINE, 'journaux', 'grapho.md')).trimEnd().split(/\r?\n/).at(-1) || '')?.[1];
  const { masquer } = await import('../.claude/hooks/garde-commun.mjs');
  const minutes = Math.floor((Date.now() - a.depuis) / 60000);
  const morceaux = ['▶ Grapho (Codex)', `appel ${Number(a.numero) || '?'}/${Number(c.budget_appels) || '?'}`, minutes >= 0 && `${minutes} min`, net(masquer(net(a.objet))), net(masquer(net(etape)))];
  return morceaux.filter(Boolean).join(' · ').slice(0, LARGEUR);
}

try {
  let entree = '';
  for await (const d of process.stdin) entree += d;
  const lignes = [(await personnelle(entree)).trimEnd(), await codex()].filter(Boolean);
  process.stdout.write(lignes.length ? `${lignes.join('\n')}\n` : '', () => process.exit(0));
} catch {
  /* une barre absente ne gêne rien */
}
