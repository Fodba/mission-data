// Garde-fou des projets agentiques : contrôle après coup des commandes shell.
//
// Avant une commande Bash ou PowerShell, noterAvant() photographie l'état du
// projet : branches main et dev, empreinte de la configuration du garde-fou
// (.claude/hooks, .claude/agents, réglages), fichiers modifiés de la copie
// principale. Après la commande (PostToolUse ou PostToolUseFailure),
// controlerApres() compare et signale ce qui a changé sans être permis, même
// si c'est un programme lancé par la commande qui l'a fait :
//   - main a avancé sans que Fef l'ait accepté ;
//   - un sous-agent a fait bouger dev, modifié la configuration ou écrit hors
//     de sa zone (sauf ce qu'un autre agent actif a pu écrire dans sa propre
//     zone : voir « Registre d'activité ») ;
//   - Piloto a modifié le garde-fou ou les réglages sans l'accord de Fef.
// L'écart est inscrit dans journaux/garde-fou.md, envoyé à Piloto
// (coordination/piloto.md, ce qui le réveille par la veille), montré à Fef et
// renvoyé à l'agent fautif. Rien n'est défait automatiquement.

import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { cle, dansZones, dossierEtat, gitLire, gitLireBrut, journalAltere, noterJournalGarde, zonesDe } from './garde-commun.mjs';

// .git/hooks : un hook git déposé s'exécuterait au prochain commit ou merge,
// hors de tout contrôle. .git/config : alias, core.hooksPath…
const CONFIG = ['.claude/settings.json', '.claude/settings.local.json', '.git/config'];
const DOSSIERS_CONFIG = ['.claude/hooks', '.claude/agents', '.git/hooks'];

function fichierEtat(racine, id) {
  return path.join(dossierEtat(racine), `cmd-${String(id).replace(/[^A-Za-z0-9_-]/g, '_')}.json`);
}

// ---------------------------------------------------------------------------
// Registre d'activité (agents en parallèle, demande de Fef du 2026-12-01)
//
// Chaque commande shell laisse dans le dossier d'état sa photographie (cmd-…),
// complétée après coup par l'heure de fin : c'est la fenêtre pendant laquelle
// son agent a pu écrire, dans sa zone. Chaque écriture par un outil de fichiers
// (Write, Edit, NotebookEdit), déjà contrôlée avant l'action, est notée avec son
// auteur (ecr-…). Au contrôle après coup d'un sous-agent, un fichier changé
// hors de sa zone n'est pas imputé à cet agent si :
//   1. un autre agent l'a écrit avec ses outils pendant la commande (exact :
//      écriture notée après l'action, PostToolUse de Write, Edit, NotebookEdit) ;
//   2. il fait partie d'un merge ou d'un commit de Piloto sur dev (exact) ;
//   3. un autre agent actif pouvait l'écrire dans sa propre zone, et la date de
//      modification du fichier tombe dans la fenêtre de cet agent : ligne ℹ
//      dans journaux/garde-fou.md, sans alerte.
// Sinon l'écart est signalé comme avant.
// ---------------------------------------------------------------------------

const MARGE = 100; // ms : la fenêtre [t0, t1] encadre déjà la commande ; dates des fichiers à la ms
const DUREE_MAX_COMMANDE = 15 * 60000; // Bash s'arrête à 10 min : au-delà, commande interrompue
const FENETRE_FOND = 2 * 3600000; // tâche de fond : jusqu'à la fin de son agent, 2 h au plus
const CONSERVATION = 6 * 3600000;
const RECENCE_ECRITURE = 15 * 60000; // ms : écritures par outil prises en compte avant le début de la commande

/** Zone dans laquelle une commande peut écrire : null = tout le projet (Piloto au premier plan). */
function zonesActivite(ctx, entree, fond) {
  if (!ctx.principal) return zonesDe(ctx);
  if (!fond) return null;
  // Tâche de fond de Piloto : seul Grapho-Codex écrit (graphisme/) ; les autres attendent.
  if (/grapho-codex\.mjs/.test(String(entree.tool_input?.command || ''))) return zonesDe({ ...ctx, type: 'grapho' });
  return [...(ctx.zones.communes || [])];
}

/**
 * Empreinte d'un contenu, aux variations près que l'outil de fichiers ou le
 * système peuvent introduire sans en changer le sens : BOM, fins de ligne CRLF,
 * guillemets et apostrophes typographiques (l'outil Edit garde le style du fichier).
 */
export function empreinte(texte) {
  if (texte === null || texte === undefined) return null;
  const n = String(texte)
    .replace(/^\uFEFF/, '')
    .replace(/\r\n?/g, '\n')
    .replace(/[\u2018\u2019]/g, "'")
    .replace(/[\u201C\u201D]/g, '"');
  return crypto.createHash('sha1').update(n).digest('hex');
}

function empreinteFichier(racine, rel) {
  try {
    return empreinte(fs.readFileSync(path.join(racine, rel), 'utf8'));
  } catch {
    return null;
  }
}

/**
 * Contenu que l'outil va produire, calculé avant l'action : celui du Write, ou
 * le fichier après le remplacement de l'Edit (comparaison aux variations de
 * `empreinte` près, comme l'outil). null si on ne peut pas le prévoir.
 */
export function contenuAttendu(entree, chemin) {
  const t = entree.tool_input || {};
  if (entree.tool_name === 'Write') return typeof t.content === 'string' ? t.content : null;
  if (entree.tool_name !== 'Edit' || typeof t.old_string !== 'string' || typeof t.new_string !== 'string') return null;
  let texte;
  try {
    texte = fs.readFileSync(chemin, 'utf8').replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n');
  } catch {
    return null;
  }
  const ancien = t.old_string.replace(/\r\n?/g, '\n');
  const nouveau = t.new_string.replace(/\r\n?/g, '\n');
  if (t.replace_all) return texte.includes(ancien) ? texte.split(ancien).join(nouveau) : null;
  let i = texte.indexOf(ancien);
  if (i === -1) {
    // L'outil retrouve un passage aux guillemets près : même longueur, positions identiques.
    const q = (x) => x.replace(/[\u2018\u2019]/g, "'").replace(/[\u201C\u201D]/g, '"');
    i = q(texte).indexOf(q(ancien));
  }
  return i === -1 ? null : texte.slice(0, i) + nouveau + texte.slice(i + ancien.length);
}

/**
 * Écriture par un outil de fichiers, notée avec son auteur et l'empreinte du
 * contenu qu'elle produit :
 *   - annoncée au PreToolUse (`prevue`), une fois permise, avec le contenu
 *     attendu (Write, Edit) : ferme la course de GiN-zero-fix (2026-12-17), où
 *     le contrôle après coup d'un sous-agent passait avant le PostToolUse de Piloto ;
 *   - confirmée au PostToolUse : même empreinte que l'annonce s'il y en a une
 *     (pas celle du fichier à ce moment, qu'un programme a pu réécrire entre-temps),
 *     sinon celle du fichier (NotebookEdit, écriture soumise à l'accord de Fef).
 * Un fichier n'est excusé que s'il a exactement ce contenu (voir explique).
 */
export function noterEcriture(ctx, entree, rel, prevue = false, attendu = null) {
  const d = dossierEtat(ctx.racine);
  fs.mkdirSync(d, { recursive: true });
  let e = prevue ? empreinte(attendu) : null;
  if (!prevue) {
    const annonce = entree.tool_use_id && lireActivites(ctx.racine).ecrs.find((x) => x.prevue && x.outil === entree.tool_use_id);
    e = annonce ? annonce.empreinte : empreinteFichier(ctx.racine, rel);
  }
  if (!e) return;
  const nom = `ecr-${Date.now()}-${crypto.randomBytes(4).toString('hex')}.json`;
  fs.writeFileSync(
    path.join(d, nom),
    JSON.stringify({ agent: ctx.principal ? 'piloto' : ctx.type, agentId: entree.agent_id || null, rel, t: Date.now(), prevue, outil: entree.tool_use_id || null, empreinte: e }),
  );
}

/**
 * L'écriture notée `e` explique-t-elle l'état actuel du fichier, pour une
 * commande commencée à `debutCmd` ? Oui seulement si le fichier a exactement le
 * contenu produit par l'outil : toute autre écriture (programme d'un sous-agent,
 * avant ou après celle de l'outil) reste signalée.
 */
function explique(racine, e, debutCmd) {
  return !!e.empreinte && e.t >= debutCmd - RECENCE_ECRITURE && empreinteFichier(racine, e.rel) === e.empreinte;
}

function lireActivites(racine) {
  const d = dossierEtat(racine);
  const res = { cmds: [], ecrs: [], agents: {} };
  let noms = [];
  try {
    noms = fs.readdirSync(d);
  } catch {
    return res;
  }
  for (const n of noms) {
    if (!/^(cmd|ecr)-.*\.json$/.test(n)) continue;
    try {
      const x = JSON.parse(fs.readFileSync(path.join(d, n), 'utf8'));
      (n.startsWith('cmd-') ? res.cmds : res.ecrs).push({ ...x, nom: n });
    } catch {
      /* fichier en cours d'écriture : ignoré */
    }
  }
  try {
    res.agents = JSON.parse(fs.readFileSync(path.join(d, 'journaux-agents.json'), 'utf8'));
  } catch {
    /* pas de suivi des agents : les tâches de fond des sous-agents n'excusent rien */
  }
  return res;
}

/** Fin de la fenêtre d'une commande (ms). */
function finActivite(x, maintenant, agents) {
  if (x.t1) return x.t1;
  if (x.fond) {
    const plafond = x.t0 + FENETRE_FOND;
    if (x.agent === 'piloto') return Math.min(plafond, maintenant);
    const arret = agents.arrets?.[x.agentId];
    if (arret) return Math.min(plafond, arret);
    if (x.agentId && x.agentId in (agents.actifs || {})) return Math.min(plafond, maintenant);
    return x.t0; // agent inconnu du suivi : aucune fenêtre
  }
  return Math.min(maintenant, x.t0 + DUREE_MAX_COMMANDE);
}

/** Déplacements de la branche de développement inscrits au reflog depuis `depuis` : [{ t (ms, à la seconde près), sha }], du plus récent au plus ancien. */
function deplacementsDev(racine, depuis, developpement) {
  const sortie = gitLire(racine, 'reflog', 'show', '--date=unix', '--format=%H %gd', '-n', '50', `refs/heads/${developpement}`);
  if (!sortie) return [];
  return sortie
    .split(/\r?\n/)
    .map((l) => /^([0-9a-f]+) .*@\{(\d+)\}/.exec(l))
    .filter(Boolean)
    .map((m) => ({ sha: m[1], t: Number(m[2]) * 1000 }))
    .filter((x) => x.t >= depuis - 1000);
}

/** Empreinte de la configuration du garde-fou : chemin relatif → hash (ou absent). */
function empreinteConfig(racine) {
  const res = {};
  const hacher = (rel) => {
    try {
      res[rel] = crypto.createHash('sha1').update(fs.readFileSync(path.join(racine, rel))).digest('hex');
    } catch {
      /* absent */
    }
  };
  for (const rel of CONFIG) hacher(rel);
  for (const d of DOSSIERS_CONFIG) {
    const parcourir = (relDossier) => {
      let entrees;
      try {
        entrees = fs.readdirSync(path.join(racine, relDossier), { withFileTypes: true });
      } catch {
        return;
      }
      for (const e of entrees) {
        const rel = `${relDossier}/${e.name}`;
        if (e.isDirectory()) parcourir(rel);
        else if (!rel.endsWith('.sample')) hacher(rel);
      }
    };
    parcourir(d);
  }
  return res;
}

/** Fichiers modifiés de la copie principale : chemin relatif → code d'état git. */
export function statut(racine) {
  const sortie = gitLireBrut(racine, 'status', '--porcelain=v1', '-z', '--untracked-files=all');
  const res = {};
  if (!sortie) return res;
  const parts = sortie.split('\0').filter(Boolean);
  for (let i = 0; i < parts.length; i++) {
    const xy = parts[i].slice(0, 2);
    res[parts[i].slice(3)] = xy;
    if (/[RC]/.test(xy)) i++; // renommage : le chemin d'origine suit
  }
  return res;
}

/** Têtes de la branche principale (main) et de celle de développement (dev, ou develop… d'un projet greffé). */
function refs(racine, principale, developpement) {
  return {
    main: gitLire(racine, 'rev-parse', '--verify', '--quiet', `refs/heads/${principale}`),
    dev: gitLire(racine, 'rev-parse', '--verify', '--quiet', `refs/heads/${developpement}`),
  };
}

/** Avant une commande shell : photographie de l'état. */
export function noterAvant(ctx, entree, decision) {
  if (!entree.tool_use_id) return;
  const fond = !!entree.tool_input?.run_in_background;
  const etat = {
    t0: Date.now(),
    agent: ctx.principal ? 'piloto' : ctx.type,
    agentId: entree.agent_id || null,
    zones: zonesActivite(ctx, entree, fond),
    fond,
    decision,
    refs: refs(ctx.racine, ctx.branchePrincipale, ctx.brancheDev),
    config: empreinteConfig(ctx.racine),
    statut: ctx.principal ? null : statut(ctx.racine),
  };
  const f = fichierEtat(ctx.racine, entree.tool_use_id);
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f, JSON.stringify(etat));
  // Ménage du registre : au-delà de 6 h, plus aucune fenêtre n'est ouverte.
  try {
    for (const x of fs.readdirSync(path.dirname(f))) {
      if (!/^(cmd|ecr)-/.test(x)) continue;
      const p = path.join(path.dirname(f), x);
      if (Date.now() - fs.statSync(p).mtimeMs > CONSERVATION) fs.rmSync(p, { force: true });
    }
  } catch {
    /* sans importance */
  }
}

const court = (sha) => (sha ? sha.slice(0, 8) : 'absente');

function horodatage() {
  const d = new Date();
  const z = (n) => String(n).padStart(2, '0');
  return { date: `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}`, heure: `${z(d.getHours())}:${z(d.getMinutes())}` };
}

/**
 * Après une commande shell : écarts entre ce qui a changé et ce qui était
 * permis. Les attributions incertaines à un autre agent actif sont ajoutées à
 * `traces` (lignes ℹ, sans alerte).
 */
export function ecarts(ctx, avant, traces = []) {
  const res = [];
  const apres = refs(ctx.racine, ctx.branchePrincipale, ctx.brancheDev);
  const p = ctx.branchePrincipale;
  const maintenant = Date.now();

  if (apres.main !== avant.refs.main && !(ctx.principal && avant.decision === 'ask')) {
    res.push(`${p} a bougé (${court(avant.refs.main)} → ${court(apres.main)}) sans l'accord de Fef.`);
  }

  // Autres agents actifs pendant la commande (registre d'activité).
  // Même seuil que « fichier modifié pendant la commande » ci-dessous (dates à la seconde sur certains disques).
  const debutCmd = avant.t0 - 1000;
  const { cmds, ecrs, agents } = ctx.principal ? { cmds: [], ecrs: [], agents: {} } : lireActivites(ctx.racine);
  const fenetres = cmds
    .filter((x) => x.nom !== avant.nom && x.t0 !== undefined)
    .map((x) => ({ ...x, debut: x.t0 - MARGE, fin: finActivite(x, maintenant, agents) + MARGE }))
    .filter((x) => x.fin >= debutCmd && x.debut <= maintenant + MARGE);
  const pilotoPremierPlan = fenetres.filter((x) => x.agent === 'piloto' && !x.fond);
  // Écriture d'un autre agent par ses outils, terminée pendant la commande, et
  // pas de modification du fichier depuis.
  const ecritsParAutres = (rel) => {
    const m = mtime(rel);
    return ecrs.some((e) => e.rel === rel && explique(ctx.racine, e, debutCmd) && !(e.agent === avant.agent && e.agentId === avant.agentId));
  };
  const mtime = (rel) => {
    try {
      return fs.statSync(path.join(ctx.racine, rel)).mtimeMs;
    } catch {
      return null; // supprimé : seule la fenêtre compte
    }
  };
  const dansFenetre = (m, x) => m === null || (m >= x.debut && m <= x.fin);

  // dev : seul Piloto la déplace. Excusé si chaque déplacement inscrit au reflog
  // tombe pendant une commande de Piloto ; les fichiers de ce merge sont alors
  // attribués exactement.
  let fichiersDePiloto = new Set();
  if (!ctx.principal && apres.dev !== avant.refs.dev) {
    // Le reflog est daté à la seconde : chaque déplacement doit tomber dans une
    // commande de Piloto, et l'état actuel de dev doit être celui qu'une commande
    // de Piloto a laissé en finissant (ou une commande de Piloto encore en cours).
    const deplacements = deplacementsDev(ctx.racine, avant.t0, ctx.brancheDev);
    const pendantPiloto = (t) => pilotoPremierPlan.some((x) => t + 1000 >= x.debut && t <= x.fin);
    const laisseParPiloto = pilotoPremierPlan.some((x) => (x.t1 ? x.devFin === apres.dev : true));
    const parPiloto = deplacements.length > 0 && deplacements[0].sha === apres.dev && deplacements.every((d) => pendantPiloto(d.t)) && laisseParPiloto;
    if (parPiloto) {
      const noms = avant.refs.dev && apres.dev ? gitLire(ctx.racine, 'diff', '--name-only', avant.refs.dev, apres.dev) : '';
      fichiersDePiloto = new Set((noms || '').split(/\r?\n/).filter(Boolean));
    } else {
      res.push(`${ctx.brancheDev} a bougé (${court(avant.refs.dev)} → ${court(apres.dev)}) pendant une commande de ${ctx.type} : seul Piloto modifie ${ctx.brancheDev}.`);
    }
  }

  const config = empreinteConfig(ctx.racine);
  const modifies = [...new Set([...Object.keys(config), ...Object.keys(avant.config)])].filter((k) => config[k] !== avant.config[k]);
  let fautifs = ctx.principal
    ? avant.decision === 'ask'
      ? []
      : modifies.filter((k) => !k.startsWith('.claude/agents/') && k !== '.git/config')
    : modifies;
  if (!ctx.principal) {
    // Ce que Piloto avait le droit de faire pendant ce temps (son propre
    // contrôle après coup le juge selon ses règles).
    fautifs = fautifs.filter((k) => {
      const m = mtime(k);
      if (ecrs.some((e) => e.agent === 'piloto' && e.rel === k && explique(ctx.racine, e, debutCmd))) return false;
      const piloto = pilotoPremierPlan.find((x) => (x.decision === 'ask' || k.startsWith('.claude/agents/') || k === '.git/config') && dansFenetre(m, x));
      if (!piloto) return true;
      traces.push(`${k} (configuration) modifié pendant la commande de ${ctx.type}, attribué à Piloto (commande en cours, permise pour lui).`);
      return false;
    });
  }
  if (fautifs.length) res.push(`configuration du garde-fou modifiée : ${fautifs.join(', ')}.`);

  if (!ctx.principal && avant.statut) {
    const zones = zonesDe(ctx);
    const etat = statut(ctx.racine);
    const suspects = [];
    for (const [rel, xy] of Object.entries(etat)) {
      if (rel.startsWith('.claude/')) continue; // couvert par l'empreinte de la configuration
      let change = avant.statut[rel] !== xy;
      if (!change) {
        const m = mtime(rel);
        change = m !== null && m >= avant.t0 - 1000;
      }
      if (change && !dansZones(rel, zones)) suspects.push({ rel, texte: rel });
    }
    for (const rel of Object.keys(avant.statut)) {
      if (!(rel in etat) && !rel.startsWith('.claude/') && !dansZones(rel, zones)) suspects.push({ rel, texte: `${rel} (annulé ou commité)` });
    }
    const hors = [];
    for (const { rel, texte } of suspects) {
      if (ecritsParAutres(rel) || fichiersDePiloto.has(rel)) continue; // attribution exacte
      const m = mtime(rel);
      const auteurs = [...new Set(fenetres.filter((x) => (x.zones === null || dansZones(rel, x.zones)) && dansFenetre(m, x)).map((x) => x.agent))];
      if (auteurs.length) {
        traces.push(`${texte} modifié pendant la commande de ${ctx.type}, attribué à ${auteurs.join(' ou ')} (actif dans sa zone à ce moment).`);
        continue;
      }
      hors.push(texte);
    }
    if (hors.length) {
      const liste = hors.slice(0, 10).join(', ') + (hors.length > 10 ? ` et ${hors.length - 10} autre(s)` : '');
      res.push(`fichiers modifiés hors de la zone de ${ctx.type} (${zones.join(', ')}) : ${liste}. Aucun autre agent actif ne pouvait les écrire à ce moment.`);
    }
  }
  return res;
}

/** Attributions à un autre agent actif : lignes ℹ dans journaux/garde-fou.md, sans alerte. */
function tracer(ctx, entree, traces) {
  if (!traces.length) return;
  const { date, heure } = horodatage();
  const commande = String(entree.tool_input?.command || '').replace(/\s+/g, ' ').slice(0, 120);
  try {
    noterJournalGarde(ctx.racine, traces.map((t) => `- ${date} ${heure} · ℹ ${t} Pas d'alerte. Commande : \`${commande}\`\n`).join(''));
  } catch {
    /* trace seulement */
  }
}

function signaler(ctx, entree, liste) {
  const { date, heure } = horodatage();
  const agent = ctx.principal ? 'Piloto' : ctx.type;
  const commande = String(entree.tool_input?.command || '').replace(/\s+/g, ' ').slice(0, 200);
  try {
    // Message à Piloto d'abord : la ligne ⚠ du journal (et de sa copie) suppose son message.
    const boite = path.join(ctx.racine, 'coordination', 'piloto.md');
    fs.mkdirSync(path.dirname(boite), { recursive: true });
    fs.appendFileSync(
      boite,
      `\n### ${date} ${heure} · Garde-fou → Piloto · Écart après une commande de ${agent}\nStatut : ouvert\n\n` +
        liste.map((e) => `- ${e}`).join('\n') +
        `\n- Commande : \`${commande}\`\n- À faire : suspendre l'agent concerné, ne rien réparer soi-même, prévenir Fef et attendre sa décision.\n`,
    );
    noterJournalGarde(ctx.racine, liste.map((e) => `- ${date} ${heure} · ⚠ ${agent} : ${e} Commande : \`${commande}\`\n`).join(''));
  } catch {
    /* le message à l'agent et à Fef part quand même */
  }
}

/** Point d'entrée PostToolUse / PostToolUseFailure : sortie JSON du hook, ou null. */
export function controlerApres(ctx, entree) {
  if (!['Bash', 'PowerShell'].includes(entree.tool_name) || !entree.tool_use_id) return null;
  const f = fichierEtat(ctx.racine, entree.tool_use_id);
  let avant;
  try {
    avant = JSON.parse(fs.readFileSync(f, 'utf8'));
  } catch {
    return null; // pas de photographie : commande refusée avant, ou garde-fou absent à ce moment
  }
  if (avant.controle) return null; // déjà contrôlée (PostToolUse et PostToolUseFailure)
  avant.nom = path.basename(f);
  // La photographie reste au registre avec son heure de fin : les contrôles des
  // autres agents savent ainsi que cet agent a pu écrire dans sa zone pendant ce
  // temps. Une tâche de fond rend la main tout de suite : sa fenêtre court
  // jusqu'à la fin de son agent (voir finActivite).
  // devFin : état de dev laissé par une commande de Piloto (attribution exacte de ses merges).
  const devFin = ctx.principal ? refs(ctx.racine, ctx.branchePrincipale, ctx.brancheDev).dev : undefined;
  fs.writeFileSync(f, JSON.stringify({ ...avant, controle: true, t1: avant.fond ? null : Date.now(), devFin }));

  const traces = [];
  const liste = ecarts(ctx, avant, traces);
  // Journal du garde-fou altéré (lignes de la copie absentes, ni gardées par git) : signalé une fois par ligne.
  const vu = path.join(dossierEtat(ctx.racine), 'garde-fou.signale');
  let dejaVues = new Set();
  try {
    dejaVues = new Set(fs.readFileSync(vu, 'utf8').split(/\r?\n/));
  } catch {
    /* première fois */
  }
  // Lignes déjà signalées écartées d'avance : pas de lecture git à chaque commande après une vraie altération.
  // Le stash n'excuse que les lignes mises de côté par une commande git stash de Piloto (T17).
  const stashDePiloto = ctx.principal && /\bstash\b/.test(String(entree.tool_input?.command || ''));
  const nouvelles = journalAltere(ctx.racine, { ignorer: dejaVues, stashDePiloto });
  if (nouvelles.length) {
    fs.appendFileSync(vu, nouvelles.map((l) => `${l}\n`).join(''));
    liste.push(`journal du garde-fou altéré : ${nouvelles.length} ligne(s) notée(s) par le garde-fou manquent à journaux/garde-fou.md, ou leur message à coordination/piloto.md (copie : ${path.join(dossierEtat(ctx.racine), 'garde-fou.log')}).`);
  }
  tracer(ctx, entree, traces);
  if (!liste.length) return null;
  signaler(ctx, entree, liste);

  const texte = `[garde-fou] Écart constaté après la commande : ${liste.join(' ')}`;
  const consigne = `${texte} Ne tente pas de réparer toi-même : arrête-toi et rends la main en signalant cet écart. Piloto et Fef sont prévenus.`;
  if (entree.hook_event_name === 'PostToolUseFailure') {
    return { systemMessage: texte, hookSpecificOutput: { hookEventName: 'PostToolUseFailure', additionalContext: consigne } };
  }
  return { decision: 'block', reason: consigne, systemMessage: texte };
}
