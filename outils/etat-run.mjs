#!/usr/bin/env node
// État du run, pour la reprise après une coupure de session.
//
// Confronte le plan (configuration/plan.md) à la réalité : worktrees et
// branches, commits d'avance, modifications non commitées, dernière ligne du
// journal de chaque agent, appel Codex resté en cours. Dit quoi relancer et
// signale (⚠) chaque incohérence entre le plan et le dépôt.
//
// Piloto le lance à chaque début de session, avant toute autre action.
//
// Usage : node outils/etat-run.mjs [--racine <dossier>]

import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { brancheDeveloppement } from './branches.mjs';
import { journalAltere } from '../.claude/hooks/garde-commun.mjs';

const EN_COURS = ['tests', 'code', 'sécurité', 'revue', 'corrections'];

function options(argv) {
  const o = { racine: process.cwd() };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--racine') o.racine = argv[++i];
    else throw new Error(`option inconnue : ${argv[i]}`);
  }
  o.racine = path.resolve(o.racine);
  return o;
}

/** Lignes d'un tableau Markdown placé sous le titre `## <titre>`, en objets. */
function tableau(contenu, titre) {
  const lignes = contenu.split(/\r?\n/);
  const debut = lignes.findIndex((l) => l.trim().toLowerCase() === `## ${titre}`.toLowerCase());
  if (debut === -1) return [];
  const rangs = [];
  for (const l of lignes.slice(debut + 1)) {
    if (/^\s*\|/.test(l)) rangs.push(l);
    else if (rangs.length) break;
  }
  const cellules = (l) =>
    l
      .trim()
      .replace(/^\||\|$/g, '')
      .split('|')
      .map((c) => c.trim().replace(/^`|`$/g, ''));
  if (rangs.length < 2) return [];
  const entetes = cellules(rangs[0]);
  return rangs.slice(2).map((l) => Object.fromEntries(cellules(l).map((c, i) => [entetes[i], c])));
}

function git(racine, ...args) {
  try {
    return execFileSync('git', ['-C', racine, ...args], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
  } catch {
    return null;
  }
}

/** Worktrees secondaires : [{ chemin, branche }]. */
function worktrees(racine) {
  const sortie = git(racine, 'worktree', 'list', '--porcelain');
  if (!sortie) return [];
  const res = [];
  for (const bloc of sortie.split(/\r?\n\r?\n/).slice(1)) {
    const chemin = /^worktree (.+)$/m.exec(bloc)?.[1];
    const branche = /^branch refs\/heads\/(.+)$/m.exec(bloc)?.[1] || null;
    if (chemin) res.push({ chemin: path.resolve(chemin), branche });
  }
  return res;
}

const pluriel = (n, un, plusieurs) => `${n} ${n > 1 ? plusieurs : un}`;
const rel = (racine, p) => path.relative(racine, p).split(path.sep).join('/');

function derniereLigne(racine, agent) {
  if (!agent) return null;
  const fichier = path.join(racine, 'journaux', `${agent.toLowerCase()}.md`);
  if (!fs.existsSync(fichier)) return null;
  const lignes = fs
    .readFileSync(fichier, 'utf8')
    .split(/\r?\n/)
    .map((l) => /^- (\d{2}:\d{2} · .+?)\s*$/.exec(l)?.[1])
    .filter(Boolean);
  return lignes.length ? { fichier: rel(racine, fichier), ligne: lignes.at(-1) } : null;
}

/** Fichiers <nom>.kit du projet (hors .git, node_modules et worktrees), triés. */
function fichiersKit(racine) {
  const trouves = [];
  const parcourir = (rel) => {
    let entrees;
    try {
      entrees = fs.readdirSync(path.join(racine, rel), { withFileTypes: true });
    } catch {
      return;
    }
    for (const e of entrees) {
      const p = rel ? `${rel}/${e.name}` : e.name;
      if (e.isDirectory()) {
        if (!['.git', 'node_modules'].includes(e.name) && p !== '.claude/worktrees') parcourir(p);
      } else if (e.name.endsWith('.kit')) trouves.push(p);
    }
  };
  parcourir('');
  return trouves.sort();
}

function main() {
  const { racine } = options(process.argv.slice(2));
  const dev = brancheDeveloppement(racine);
  const sortie = [];
  const ecrire = (l) => sortie.push(l);
  const alerte = (l) => sortie.push(`⚠ ${l}`);

  const fichierPlan = path.join(racine, 'configuration', 'plan.md');
  if (!fs.existsSync(fichierPlan)) {
    process.stdout.write("Pas encore de plan (configuration/plan.md absent) : le projet n'a pas atteint la phase de planification.\n");
    return;
  }
  const contenu = fs.readFileSync(fichierPlan, 'utf8');
  const phases = tableau(contenu, 'Phases');
  const tickets = tableau(contenu, 'Tickets').filter((t) => t.Id);

  // Projet greffé : versions du kit posées à côté (<fichier>.kit), à fusionner par Piloto.
  const aFusionner = fichiersKit(racine);
  if (aFusionner.length) {
    ecrire(`Adoption à faire : ${pluriel(aFusionner.length, 'fichier .kit à fusionner', 'fichiers .kit à fusionner')} (${aFusionner.join(', ')}) — consignes de Piloto, « Adoption d'un projet existant ».`);
  }
  // Changements en cours trouvés à la greffe, remis non commités : Piloto les traite avec Fef.
  const fichierInventaire = path.join(racine, 'journaux', 'changements-avant-greffe.md');
  if (fs.existsSync(fichierInventaire)) {
    const inventaire = fs.readFileSync(fichierInventaire, 'utf8');
    const nombre = /\*\*(\d+) changements? en cours\*\*/.exec(inventaire)?.[1];
    if (/^Statut : à traiter\s*$/m.test(inventaire)) {
      ecrire(`Adoption à faire : ${nombre ?? '?'} changements en cours à traiter (journaux/changements-avant-greffe.md) — à décider avec Fef.`);
    }
  }

  // Résumé
  const enCoursPhase = phases.find((p) => (p['État'] || '').toLowerCase() === 'en cours');
  ecrire(`Phase en cours : ${enCoursPhase ? `${enCoursPhase.Phase} ${enCoursPhase['Intitulé']}` : 'aucune'}`);
  const etatDe = (t) => (t['État'] || '').toLowerCase();
  const compte = (pred) => tickets.filter(pred).length;
  ecrire(
    `${pluriel(tickets.length, 'ticket', 'tickets')} : ${compte((t) => etatDe(t) === 'fait')} faits, ` +
      `${compte((t) => EN_COURS.includes(etatDe(t)))} en cours, ${compte((t) => etatDe(t) === 'à faire')} à faire, ` +
      `${compte((t) => etatDe(t) === 'bloqué')} bloqué`,
  );

  // Points mineurs (consigne de Fef, 2026-12-22) : notés pendant le développement, triés avant la recette.
  const fichierMineurs = path.join(racine, 'configuration', 'points-mineurs.md');
  if (fs.existsSync(fichierMineurs)) {
    const statuts = tableau(fs.readFileSync(fichierMineurs, 'utf8'), 'Points').filter((x) => x['#']).map((x) => (x.Statut || '').toLowerCase());
    const n = (mot) => statuts.filter((s) => s.startsWith(mot)).length;
    const [reportes, repris, corriges] = [n('reporté'), n('repris'), n('corrigé')];
    const aTrier = statuts.length - reportes - repris - corriges;
    if (statuts.length) ecrire(`Points mineurs : ${aTrier} à trier, ${reportes} reporté${reportes > 1 ? 's' : ''}, ${repris} repris, ${corriges} corrigé${corriges > 1 ? 's' : ''} (configuration/points-mineurs.md).`);
    if (aTrier && Number(enCoursPhase?.Phase) >= 5) {
      alerte(`${pluriel(aTrier, 'point mineur pas encore trié', 'points mineurs pas encore triés')} alors que la recette a commencé : reprends-les dans un ticket ou reporte-les (consignes de Piloto, « Points mineurs »).`);
    }
  }

  const wts = worktrees(racine);
  const wtDe = (branche) => wts.find((w) => w.branche === branche);

  // Tickets en cours : ce qu'il y a sur le disque et quoi relancer.
  for (const t of tickets.filter((x) => EN_COURS.includes(etatDe(x)))) {
    const branche = t.Branche || '';
    const agent = t.Agent || '';
    const wt = branche ? wtDe(branche) : null;
    if (branche && !wt) {
      alerte(`${t.Id} : état « ${etatDe(t)} » mais aucun worktree pour ${branche} — recrée-le (git worktree add .claude/worktrees/<sujet> ${branche}) ou corrige le plan.`);
      continue;
    }
    ecrire(`${t.Id} · ${t.Titre} · ${etatDe(t)} · ${agent || 'agent ?'}${branche ? ` · ${branche}` : ''}`);
    if (wt) {
      const avance = Number(git(racine, 'rev-list', '--count', `${dev}..${branche}`) || 0);
      const modifs = (git(wt.chemin, 'status', '--porcelain') || '').split(/\r?\n/).filter(Boolean).length;
      ecrire(
        `   worktree ${rel(racine, wt.chemin)} · ${pluriel(avance, "commit d'avance", "commits d'avance")} sur ${dev} · ` +
          (modifs ? pluriel(modifs, 'fichier modifié non commité', 'fichiers modifiés non commités') : 'aucune modification non commitée'),
      );
    }
    const j = derniereLigne(racine, agent);
    if (j) ecrire(`   ${j.fichier} : ${j.ligne}`);
    if (j && / · FIN\b/.test(j.ligne)) {
      ecrire(`   → ${agent} a fini : lis son dernier message dans coordination/piloto.md, fais avancer le ticket et mets le plan à jour.`);
    } else {
      // Un Codo se relance avec le sous-agent du niveau du ticket (codo ou codo-renfort).
      const niveau = (t.Niveau || '').toLowerCase();
      const sousAgent = /^codo/i.test(agent) && niveau ? ` (sous-agent ${niveau === 'renfort' ? 'codo-renfort' : 'codo'}, niveau ${niveau})` : '';
      ecrire(
        `   → relancer ${agent || "l'agent"}${sousAgent} sur ${t.Id} : ${j ? 'il reprend depuis son journal' : "aucun journal, il repart du ticket"} et l'état du worktree (modifications non commitées comprises).`,
      );
    }
  }

  // Tickets « fait » : la branche doit être dans la branche de développement.
  const merges = git(racine, 'log', dev, '--merges', '--format=%s') || '';
  // Une branche « — » (ou « - ») veut dire : ticket sans branche (remontée de vigie2, 2026-11-12).
  for (const t of tickets.filter((x) => etatDe(x) === 'fait' && x.Branche && !/^[—–-]$/.test(x.Branche.trim()))) {
    const existe = git(racine, 'rev-parse', '--verify', '--quiet', `refs/heads/${t.Branche}`) !== null;
    const mergee = existe
      ? git(racine, 'merge-base', '--is-ancestor', t.Branche, dev) !== null
      : merges.includes(`'${t.Branche}'`) ||
        merges.includes(t.Branche) ||
        // Branche supprimée après un merge au message libre : le dernier commit noté au plan doit être dans dev (remontée de vigie2).
        (/^[0-9a-f]{7,40}$/.test(t['Dernier commit'] || '') &&
          git(racine, 'merge-base', '--is-ancestor', t['Dernier commit'], dev) !== null);
    if (!mergee) alerte(`${t.Id} : marqué « fait » mais ${t.Branche} n'est pas mergée dans ${dev}.`);
  }

  // Worktrees que le plan ne connaît pas.
  const branchesEnCours = new Set(tickets.filter((x) => EN_COURS.includes(etatDe(x))).map((x) => x.Branche));
  for (const w of wts) {
    if (!branchesEnCours.has(w.branche)) {
      alerte(`worktree ${rel(racine, w.chemin)} (${w.branche || 'détaché'}) : aucun ticket en cours ne l'utilise.`);
    }
  }

  // Copie principale : travail de coordination non commité.
  const principal = (git(racine, 'status', '--porcelain') || '').split(/\r?\n/).filter(Boolean).length;
  if (principal) ecrire(`Copie principale (${git(racine, 'rev-parse', '--abbrev-ref', 'HEAD')}) : ${pluriel(principal, 'fichier modifié non commité', 'fichiers modifiés non commités')}.`);

  // Garde-fou : bilan du jour (lignes datées de journaux/garde-fou.md). Un même
  // refus répété par un agent veut dire que sa fiche ne suffit pas : à remonter
  // au kit, qui doit fournir un outil ou corriger une règle.
  const fichierGarde = path.join(racine, 'journaux', 'garde-fou.md');
  // Copie du journal (dossier d'état du garde-fou) : une ligne absente du journal = journal altéré (R-GARDE-17).
  const manquantes = journalAltere(racine);
  if (manquantes.length) alerte(`journal du garde-fou altéré : ${manquantes.length} ligne(s) notée(s) par le garde-fou manquent à journaux/garde-fou.md ou à coordination/piloto.md. Préviens Fef ; ne rien réparer. Première : ${manquantes[0].slice(0, 160)}`);
  if (fs.existsSync(fichierGarde)) {
    const d = new Date();
    const z = (n) => String(n).padStart(2, '0');
    const jour = `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}`;
    const lignes = fs.readFileSync(fichierGarde, 'utf8').split(/\r?\n/).filter((l) => l.startsWith(`- ${jour} `));
    const refus = lignes.map((l) => /· ✋ (\S+) · (\S+) :/.exec(l)).filter(Boolean);
    const alertes = lignes.filter((l) => / · ⚠ /.test(l)).length;
    const traces = lignes.filter((l) => / · ℹ /.test(l)).length;
    if (refus.length || alertes || traces) {
      const compter = (cles) => cles.reduce((m, k) => m.set(k, (m.get(k) || 0) + 1), new Map());
      const parRegle = [...compter(refus.map((m) => m[2]))].sort((a, b) => b[1] - a[1]);
      ecrire(
        `Garde-fou aujourd'hui : ${pluriel(refus.length, 'refus', 'refus')}` +
          (parRegle.length ? ` (${parRegle.map(([r, n]) => `${r} ${n}`).join(', ')})` : '') +
          `, ${pluriel(alertes, 'alerte', 'alertes')}, ${pluriel(traces, 'trace', 'traces')} (journaux/garde-fou.md).`,
      );
      for (const [cle, n] of compter(refus.map((m) => `${m[1]}\t${m[2]}`))) {
        if (n < 3) continue;
        const [agent, regle] = cle.split('\t');
        alerte(`${agent} refusé ${n} fois pour « ${regle} » : la fiche ne suffit pas. Note-le dans journaux/pour-le-kit.md (commande et message), pour que le kit fournisse un outil ou corrige la règle.`);
      }
    }
  }

  // Codex
  const fichierCodex = path.join(racine, 'configuration', 'codex.json');
  if (fs.existsSync(fichierCodex)) {
    const c = JSON.parse(fs.readFileSync(fichierCodex, 'utf8'));
    ecrire(`Codex : ${c.appels}/${c.budget_appels} appels utilisés${c.session ? `, session ${c.session}` : ''}.`);
    if (c.appel_en_cours) {
      const a = c.appel_en_cours;
      alerte(`appel Codex n° ${a.numero} « ${a.objet} » interrompu (lancé le ${a.debut}) : il est compté ; sa réponse est perdue, relance-le seulement si elle est nécessaire.`);
    }
    if (c.releve) {
      ecrire(`Grapho relevé par Claude depuis le ${c.releve.depuis} (${c.releve.raison}) : briefs au sous-agent grapho-releve, sans attendre Fef ; retour à Codex sur son instruction (outils/releve-grapho.mjs --fin).`);
    } else if (c.interruption) {
      const i = c.interruption;
      alerte(
        `Codex interrompu (appel n° ${i.numero} : ${i.raison}) le ${i.date} : règle de relève — Fef prévenu ? ` +
          "Sans réponse de sa part 15 min après l'interruption : node outils/releve-grapho.mjs --debut, puis grapho-releve.",
      );
    }
  }

  process.stdout.write(sortie.join('\n') + '\n');
}

try {
  main();
} catch (e) {
  process.stderr.write(`etat-run : ${e.message}\n`);
  process.exit(1);
}
