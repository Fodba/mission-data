#!/usr/bin/env node
// Lancer une commande (tests, compilation, script) sans lever le garde-fou.
//
// Pourquoi (refus relevés dans les runs, 2026-12-18) : les programmes de test
// écrivent dans le dossier temporaire du système, hors du projet ; en PowerShell,
// régler $env:TEMP à la main était refusé ; une commande longue passée en tâche
// de fond est refusée aux sous-agents ; une sortie trop longue est tronquée par
// Claude Code, qui la range hors du projet.
//
// Ce que fait l'outil :
//   - TEMP, TMP et TMPDIR pointent vers .tmp/<agent>/tmp de la copie principale
//     (même lancé depuis un worktree) ; les variables de configuration/lancer.json
//     et de --env aussi, chemins relatifs résolus dans le projet, jamais en dehors.
//     pytest y range déjà ses dossiers : pas besoin de --basetemp (s'il en faut un, relatif au
//     dossier de --dans, « .tmp/<agent>/pytest » : un chemin absolu est refusé) ;
//   - durée bornée (--duree, en minutes, 9 par défaut : Bash s'arrête à 10) ; au-delà,
//     le programme et ses enfants sont arrêtés par leur identifiant, code 124 ;
//   - sortie complète dans .tmp/<agent>/sorties/<horodatage>.log ; seule la fin
//     est affichée (--lignes, 60 par défaut), avec le chemin du fichier.
//
// configuration/lancer.json (facultatif, propre au projet) :
//   { "env": { "GIN_MACHINE_DIR": ".tmp/{agent}/machine" } }
//
// Usage :
//   node outils/lancer.mjs [--agent <nom>] [--dans <dossier>] [--duree <min>]
//                          [--lignes <n>] [--env NOM=valeur]... -- <commande> [args…]
// Une commande en une seule chaîne (« -- "npm test && npm run lint" ») est donnée
// telle quelle au shell ; en plusieurs mots, chaque mot est protégé.

import { spawn, spawnSync, execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const WINDOWS = process.platform === 'win32';

function usage(message) {
  if (message) process.stderr.write(`lancer : ${message}\n`);
  process.stderr.write(
    'Usage : node outils/lancer.mjs [--agent <nom>] [--dans <dossier>] [--duree <minutes>] [--lignes <n>] [--env NOM=valeur]... -- <commande> [args…]\n',
  );
  process.exit(2);
}

function lireOptions(argv) {
  const o = { agent: 'commun', dans: process.cwd(), duree: 9, lignes: 60, env: [], commande: [] };
  let i = 0;
  for (; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--') {
      o.commande = argv.slice(i + 1);
      break;
    }
    const valeur = () => {
      if (i + 1 >= argv.length) usage(`valeur manquante après ${a}`);
      return argv[++i];
    };
    if (a === '--agent') o.agent = valeur();
    else if (a === '--dans') o.dans = valeur();
    else if (a === '--duree') o.duree = Number(valeur());
    else if (a === '--lignes') o.lignes = Number(valeur());
    else if (a === '--env') o.env.push(valeur());
    else if (a === '--aide' || a === '-h') usage();
    else usage(`option inconnue : ${a}`);
  }
  if (!o.commande.length) usage('aucune commande après « -- »');
  if (!/^[a-z0-9-]+$/i.test(o.agent)) usage(`nom d'agent invalide : ${o.agent}`);
  if (!(o.duree > 0)) usage('--duree attend un nombre de minutes positif');
  if (!(o.lignes >= 0)) usage('--lignes attend un nombre');
  return o;
}

/** Racine de la copie principale, même depuis un worktree (dossier commun de git). */
function racineProjet() {
  try {
    const commun = execFileSync('git', ['rev-parse', '--path-format=absolute', '--git-common-dir'], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
    return path.dirname(path.resolve(commun));
  } catch {
    return path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1')), '..');
  }
}

const cle = (p) => (WINDOWS ? path.resolve(p).toLowerCase() : path.resolve(p));
const dedans = (p, d) => {
  const r = path.relative(cle(d), cle(p));
  return r === '' || (!r.startsWith('..') && !path.isAbsolute(r));
};

function dansProjet(racine, brut, quoi) {
  const p = path.resolve(racine, brut);
  if (!dedans(p, racine)) usage(`${quoi} hors du projet : ${brut}`);
  return p;
}

/** Protège un mot pour la ligne de commande du shell (cmd sous Windows, sh ailleurs). */
function proteger(mot) {
  if (/^[A-Za-z0-9_@%+=:,./\\-]+$/.test(mot)) return mot;
  if (WINDOWS) return `"${mot.replace(/(\\*)"/g, '$1$1\\"').replace(/(\\+)$/, '$1$1')}"`;
  return `'${mot.replace(/'/g, "'\\''")}'`;
}

function horodatage() {
  const d = new Date();
  const z = (n, l = 2) => String(n).padStart(l, '0');
  return `${d.getFullYear()}${z(d.getMonth() + 1)}${z(d.getDate())}-${z(d.getHours())}${z(d.getMinutes())}${z(d.getSeconds())}-${z(d.getMilliseconds(), 3)}`;
}

function arreterArbre(enfant) {
  if (WINDOWS) spawnSync('taskkill', ['/PID', String(enfant.pid), '/T', '/F'], { stdio: 'ignore' });
  else {
    try {
      process.kill(-enfant.pid, 'SIGKILL');
    } catch {
      enfant.kill('SIGKILL');
    }
  }
}

const o = lireOptions(process.argv.slice(2));
const racine = racineProjet();
const dans = dansProjet(racine, path.resolve(process.cwd(), o.dans), 'dossier --dans');
const base = path.join(racine, '.tmp', o.agent);
const tmp = path.join(base, 'tmp');
const sorties = path.join(base, 'sorties');
fs.mkdirSync(tmp, { recursive: true });
fs.mkdirSync(sorties, { recursive: true });

// Cache de npm dans le projet : sinon un audit ou une installation écrit dans celui de la machine.
const env = { ...process.env, TEMP: tmp, TMP: tmp, TMPDIR: tmp };
for (const k of Object.keys(env)) if (/^npm_config_(cache|update_notifier)$/i.test(k)) delete env[k];
Object.assign(env, { npm_config_cache: path.join(racine, '.tmp', 'npm-cache'), npm_config_update_notifier: 'false' });
/**
 * Variables qu'on ne règle pas par lancer (R-GARDE-12, revue de Securo) : elles
 * font exécuter autre chose à git, node, au shell ou à npm, ou déplacent le
 * dossier temporaire que lancer règle lui-même (R-GARDE-37 : éditeur, pager, invite de
 * mot de passe, CDPATH compris). Même liste que
 * VARIABLES_LANCER_REFUSEES dans .claude/hooks/garde-commun.mjs (test commun).
 */
const VARIABLES_REFUSEES = /^(GIT_.*|NODE_OPTIONS|NODE_PATH|BASH_ENV|ENV|SHELLOPTS|PS4|PROMPT_COMMAND|PATH|PATHEXT|COMSPEC|LD_.*|DYLD_.*|PYTHONSTARTUP|PYTHONPATH|PERL5OPT|PERL5LIB|RUBYOPT|NPM_CONFIG_.*|TEMP|TMP|TMPDIR|EDITOR|VISUAL|SSH_ASKPASS|PAGER|LESSOPEN|LESSCLOSE|CDPATH)$/i;
/** Variables GIT_ sans danger : identité, traces, invite, verrous, pager ou éditeur neutres. */
function variableGitPermise(nom, valeur) {
  const n = nom.toUpperCase();
  if (/^GIT_(AUTHOR|COMMITTER)_/.test(n) || /^GIT_TRACE/.test(n) || ['GIT_TERMINAL_PROMPT', 'GIT_OPTIONAL_LOCKS'].includes(n)) return true;
  if (['GIT_PAGER', 'GIT_EDITOR', 'GIT_SEQUENCE_EDITOR'].includes(n)) return ['', 'cat', 'true', ':'].includes(String(valeur ?? '').trim());
  return false;
}

const regler = (nom, valeur, origine) => {
  if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(nom)) usage(`nom de variable invalide (${origine}) : ${nom}`);
  if (VARIABLES_REFUSEES.test(nom) && !(/^GIT_/i.test(nom) && variableGitPermise(nom, valeur))) {
    usage(`variable ${nom} refusée (${origine}) : elle ferait exécuter autre chose à git, node, au shell ou à npm, ou déplacerait le dossier temporaire (réglé par lancer dans .tmp/).`);
  }
  const v = String(valeur).replaceAll('{agent}', o.agent);
  // Une valeur qui ressemble à un chemin est résolue dans le projet.
  env[nom] = /[\\/]/.test(v) || v.startsWith('.') ? dansProjet(racine, v, `${nom} (${origine})`) : v;
};
const fichierConfig = path.join(racine, 'configuration', 'lancer.json');
if (fs.existsSync(fichierConfig)) {
  let config;
  try {
    config = JSON.parse(fs.readFileSync(fichierConfig, 'utf8'));
  } catch (e) {
    usage(`configuration/lancer.json illisible : ${e.message}`);
  }
  for (const [nom, valeur] of Object.entries(config.env || {})) regler(nom, valeur, 'configuration/lancer.json');
}
for (const x of o.env) {
  const i = x.indexOf('=');
  if (i < 1) usage(`--env attend NOM=valeur : ${x}`);
  regler(x.slice(0, i), x.slice(i + 1), '--env');
}

const ligne = o.commande.length === 1 ? o.commande[0] : o.commande.map(proteger).join(' ');
const fichierSortie = path.join(sorties, `${horodatage()}.log`);
const relSortie = path.relative(racine, fichierSortie).split(path.sep).join('/');
const flux = fs.createWriteStream(fichierSortie);
flux.write(`$ ${ligne}\n# dossier : ${dans}\n# TEMP : ${tmp}\n\n`);
process.stdout.write(`▶ lancer : ${ligne}\n  dossier ${path.relative(racine, dans) || '.'} · durée max ${o.duree} min · temporaire .tmp/${o.agent}/tmp\n`);

// Lancé depuis PowerShell, le PATH peut donner un Node trop ancien pour les tests (GMS-D : 18.3, node:test sans describe).
if (Number(process.versions.node.split('.')[0]) < 20) process.stdout.write(`  ⚠ Node ${process.versions.node} (${process.execPath}) : le kit attend Node 20 ou plus. Lance depuis Git Bash, ou écris le chemin du bon Node.\n`);

const fin = [];
let reste = '';
const garder = (morceau) => {
  flux.write(morceau);
  const lignes = (reste + morceau.toString('utf8')).split('\n');
  reste = lignes.pop();
  fin.push(...lignes);
  if (fin.length > o.lignes) fin.splice(0, fin.length - o.lignes);
};

const debut = Date.now();
// Lancé par revue.mjs : son verrou retient aussi ces processus, au cas où revue.mjs serait tué avant eux.
const verrou = process.env.HARNAIS_VERROU;
delete env.HARNAIS_VERROU;
const retenir = (nom, pid) => {
  try {
    if (verrou && path.basename(verrou) === 'tests.verrou' && fs.existsSync(path.join(verrou, 'pid'))) fs.writeFileSync(path.join(verrou, nom), String(pid));
  } catch {
    /* verrou rendu entre-temps */
  }
};
retenir('lanceur', process.pid);
retenir('sortie', relSortie); // revue.mjs y lit combien de tests ont tourné
const enfant = spawn(ligne, { cwd: dans, env, shell: true, detached: !WINDOWS, windowsHide: true });
retenir('enfant', enfant.pid);
enfant.stdout.on('data', garder);
enfant.stderr.on('data', garder);
let depasse = false;
const minuterie = setTimeout(() => {
  depasse = true;
  arreterArbre(enfant);
}, o.duree * 60000);

enfant.on('close', (code, signal) => {
  clearTimeout(minuterie);
  if (reste) fin.push(reste);
  const secondes = Math.round((Date.now() - debut) / 1000);
  const resultat = depasse ? 124 : code ?? 1;
  const verdict = depasse
    ? `✘ arrêté après ${o.duree} min (code 124) : découpe la commande (par exemple un fichier de tests à la fois)`
    : `${resultat === 0 ? '✔' : '✘'} code ${resultat}${signal ? ` (signal ${signal})` : ''} en ${secondes} s`;
  flux.end(`\n# ${verdict}\n`, () => {
    const affiche = o.lignes ? fin.slice(-o.lignes) : [];
    if (affiche.length) process.stdout.write(`… (${affiche.length} dernières lignes)\n${affiche.join('\n')}\n`);
    process.stdout.write(`${verdict} — sortie complète : ${relSortie}\n`);
    process.exit(resultat);
  });
});
enfant.on('error', (e) => {
  clearTimeout(minuterie);
  process.stderr.write(`lancer : impossible de lancer la commande (${e.message})\n`);
  process.exit(1);
});
