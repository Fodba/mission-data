#!/usr/bin/env node
// Worktrees des agents : ouverture et fermeture, avec les liaisons vers les
// dossiers lourds que git ignore (node_modules, runtime embarqué…).
//
// Pourquoi : un worktree neuf n'a pas ces dossiers. On les relie par des
// jonctions (liens symboliques de dossier ailleurs que sous Windows) au lieu de
// les recopier. Danger : supprimer récursivement un worktree qui contient une
// jonction peut vider la cible. L'outil retire donc les jonctions une à une,
// sans jamais descendre dedans, avant « git worktree remove », et il refuse de
// continuer si une entrée attendue n'est pas une jonction.
//
// Liaisons : configuration/worktrees.json, propre au projet :
//   { "liaisons": [ { "dossier": "node_modules", "temoin": ".package-lock.json" } ] }
// « dossier » : chemin relatif à la racine, dans le projet. « temoin »
// (facultatif) : fichier de ce dossier dont la présence est revérifiée après la
// fermeture, pour s'assurer que la cible n'a pas été vidée.
//
// Généralisé depuis outils/worktree-panuix.mjs de PanUIX (décision de Fef,
// 2026-12-18).
//
// Usage (Piloto, depuis la racine du projet) :
//   node outils/worktree.mjs ouvrir <sujet>    crée feature/<sujet> depuis dev (ou branche_developpement de zones.json), dans .claude/worktrees/<sujet>, et les jonctions
//   node outils/worktree.mjs ouvrir <sujet> --correction   corrige une version livrée : crée fix/<sujet> depuis main (ou branche_principale)
//   node outils/worktree.mjs fermer <sujet>    retire les jonctions, le worktree, puis la branche si elle est mergée
//   node outils/worktree.mjs liaisons <sujet>  pose les jonctions d'un worktree existant (ex. détaché), à fermer ensuite par « fermer »

import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { brancheDeveloppement, branchePrincipale } from './branches.mjs';
import { barriereOuverture, ticketDeBranche } from '../.claude/hooks/harnais.mjs';
import { barrierePlan, cloreMessages, contradictionsRun, retardsPlan } from '../.claude/hooks/harnais-plan.mjs';
import { mettreEnService } from '../.claude/hooks/harnais-conception.mjs';
import { noterEvenement } from '../.claude/hooks/harnais-bilan.mjs';

const RACINE = process.cwd();

function arreter(message) {
  process.stderr.write(`worktree : ${message}\n`);
  process.exit(1);
}

const etape = (texte) => process.stdout.write(`▶ ${texte}\n`);

function git(...args) {
  try {
    return execFileSync('git', args, { cwd: RACINE, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }).trim();
  } catch (e) {
    throw new Error(String(e.stderr || e.message).trim());
  }
}

function estJonction(p) {
  try {
    return fs.lstatSync(p).isSymbolicLink();
  } catch {
    return false;
  }
}

/** Liaisons déclarées, contrôlées : chacune reste dans le projet. */
function liaisons() {
  const fichier = path.join(RACINE, 'configuration', 'worktrees.json');
  if (!fs.existsSync(fichier)) return [];
  let config;
  try {
    config = JSON.parse(fs.readFileSync(fichier, 'utf8'));
  } catch (e) {
    arreter(`configuration/worktrees.json illisible : ${e.message}`);
  }
  const liste = config.liaisons ?? [];
  if (!Array.isArray(liste)) arreter('configuration/worktrees.json : « liaisons » doit être une liste');
  return liste.map((l) => {
    const dossier = typeof l === 'string' ? l : l?.dossier;
    if (typeof dossier !== 'string' || !dossier || path.isAbsolute(dossier) || path.normalize(dossier).split(/[\\/]/).includes('..')) {
      arreter(`configuration/worktrees.json : liaison hors du projet ou mal formée (${JSON.stringify(l)})`);
    }
    // Témoin écrit depuis le dossier relié ou depuis la racine (« .venv/pyvenv.cfg ») : les projets écrivent les deux,
    // et le second donnait une fausse alerte « .venv semble vidé » à chaque fermeture (2026-12-23).
    const temoin = typeof l === 'object' && typeof l.temoin === 'string' && l.temoin ? path.normalize(l.temoin) : undefined;
    const base = path.normalize(dossier).replace(/[\\/]+$/, '');
    return { dossier: path.normalize(dossier), temoin: temoin?.startsWith(base + path.sep) ? temoin.slice(base.length + 1) : temoin };
  });
}

/**
 * Dossiers reliés ignorés par git dans tous les worktrees (.git/info/exclude) : une version livrée avant le
 * kit n'a pas forcément de .gitignore, et `git add -A` y commitait le contenu de la jonction.
 */
function ignorer(liste) {
  if (!liste.length) return;
  const fichier = path.resolve(RACINE, git('rev-parse', '--git-path', 'info/exclude'));
  const texte = fs.existsSync(fichier) ? fs.readFileSync(fichier, 'utf8') : '';
  const manquent = liste.map(({ dossier }) => `/${dossier.replaceAll('\\', '/').replace(/\/$/, '')}`).filter((x) => !texte.split(/\r?\n/).includes(x));
  if (!manquent.length) return;
  fs.mkdirSync(path.dirname(fichier), { recursive: true });
  fs.writeFileSync(fichier, `${texte}${texte && !texte.endsWith('\n') ? '\n' : ''}${manquent.join('\n')}\n`);
}

function lier(dossierWt, liste) {
  ignorer(liste);
  for (const { dossier } of liste) {
    const lien = path.join(dossierWt, dossier);
    if (estJonction(lien)) continue;
    if (fs.existsSync(lien)) arreter(`${lien} existe et n'est pas une jonction : rien n'a été touché`);
    fs.mkdirSync(path.dirname(lien), { recursive: true });
    fs.symlinkSync(path.join(RACINE, dossier), lien, 'junction');
    etape(`jonction ${path.relative(RACINE, lien)} → ${dossier}`);
  }
}

/** Retire les jonctions ; vérifie d'abord qu'aucune entrée attendue n'est un vrai dossier. */
function delier(dossierWt, liste) {
  for (const { dossier } of liste) {
    const lien = path.join(dossierWt, dossier);
    if (fs.existsSync(lien) && !estJonction(lien)) arreter(`${lien} n'est pas une jonction : rien n'a été supprimé`);
  }
  for (const { dossier } of liste) {
    const lien = path.join(dossierWt, dossier);
    if (!estJonction(lien)) continue;
    // Retire le lien seul, jamais le contenu de la cible.
    if (process.platform === 'win32') fs.rmdirSync(lien);
    else fs.unlinkSync(lien);
    etape(`jonction retirée : ${path.relative(RACINE, lien)}`);
  }
}

const [action, sujet, ...options] = process.argv.slice(2);
const correction = action === 'ouvrir' && options[0] === '--correction';
if (!['ouvrir', 'fermer', 'liaisons'].includes(action) || options.length > (correction ? 1 : 0) || !sujet || !/^[a-z0-9][a-z0-9._-]*$/.test(sujet) || sujet.includes('..')) {
  arreter('usage : node outils/worktree.mjs ouvrir <sujet> [--correction] | fermer <sujet> | liaisons <sujet> (minuscules, chiffres, . _ -)');
}
if (!fs.existsSync(path.join(RACINE, 'configuration', 'plan.md'))) arreter('à lancer depuis la racine du projet');

const liste = liaisons();
const dossierWt = path.join(RACINE, '.claude', 'worktrees', sujet);
const branche = `${correction ? 'fix' : 'feature'}/${sujet}`;
const depart = correction ? branchePrincipale(RACINE) : brancheDeveloppement(RACINE);

try {
  if (action === 'ouvrir') {
    const service = mettreEnService(RACINE);
    if (service) etape(service);
    // Harnais : seulement un ticket du plan, dans le périmètre de la version, plan et pointeur de reprise à jour.
    const raison = barriereOuverture(RACINE, branche) || barrierePlan(RACINE);
    if (raison) {
      noterEvenement(RACINE, { type: 'outil', action: 'worktree ouvrir', ok: false, agent: 'piloto', ticket: ticketDeBranche(RACINE, branche)?.Id || null, texte: raison.slice(0, 160) });
      arreter(raison);
    }
    if (fs.existsSync(dossierWt)) arreter(`${path.relative(RACINE, dossierWt)} existe déjà`);
    for (const { dossier } of liste) {
      if (!fs.existsSync(path.join(RACINE, dossier))) arreter(`${dossier} absent à la racine : l'installer d'abord (aucun worktree créé)`);
    }
    const existe = !!git('branch', '--list', branche);
    git('worktree', 'add', '-q', dossierWt, ...(existe ? [branche] : ['-b', branche, depart]));
    etape(`worktree ${path.relative(RACINE, dossierWt)} (branche ${branche}, ${existe ? 'existante, reprise' : `depuis ${depart}`})`);
    lier(dossierWt, liste);
    // Dit tout de suite ce que la vue Projet afficherait de faux ; retardsPlan bloquera le prochain lancement.
    for (const l of [...retardsPlan(RACINE), ...contradictionsRun(RACINE)]) etape(`⚠ à écrire maintenant : ${l}`);
  } else if (action === 'liaisons') {
    if (!fs.existsSync(dossierWt)) arreter(`${path.relative(RACINE, dossierWt)} n'existe pas`);
    lier(dossierWt, liste);
  } else {
    if (!fs.existsSync(dossierWt)) arreter(`${path.relative(RACINE, dossierWt)} n'existe pas`);
    const ouverte = git('-C', dossierWt, 'branch', '--show-current');
    delier(dossierWt, liste);
    git('worktree', 'remove', dossierWt);
    etape('worktree retiré');
    for (const { dossier, temoin } of liste) {
      if (temoin && !fs.existsSync(path.join(RACINE, dossier, temoin))) arreter(`ALERTE : ${dossier} semble vidé à la racine (${temoin} absent), prévenir Fef`);
    }
    if (!/^(feature|fix)\//.test(ouverte)) {
      etape(`${ouverte ? `branche ${ouverte} gardée` : 'worktree détaché, pas de branche'} : rien d'autre à retirer`);
    } else {
      try {
        git('branch', '-d', ouverte);
      } catch (e) {
        arreter(`branche ${ouverte} gardée (pas encore mergée ?) : ${e.message}`);
      }
      etape(`branche ${ouverte} supprimée`);
      // Le worktree et la branche sont déjà retirés : un souci de messages se signale, il ne fait pas échouer la fermeture.
      const echecs = [];
      let clos = 0;
      try {
        clos = cloreMessages(RACINE, { branche: ouverte, echecs });
      } catch (e) {
        echecs.push(e.message);
      }
      if (echecs.length) etape(`⚠ messages pas passés à « fait », à faire à la main : ${echecs.join(', ')}`);
      if (clos) etape(`${clos} message${clos > 1 ? 's' : ''} de tickets terminés passé${clos > 1 ? 's' : ''} à « fait » (coordination/)`);
    }
  }
} catch (e) {
  arreter(e.message);
}
