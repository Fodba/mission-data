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
import { ajouterAuProjet, cle, dansZones, dossierEtat, gitLire, gitLireBrut, journalAltere, masquer, noterJournalGarde, zonesDe } from './garde-commun.mjs';

// .git/hooks : un hook git déposé s'exécuterait au prochain commit ou merge,
// hors de tout contrôle. .git/config : alias, core.hooksPath…
const CONFIG = ['.claude/settings.json', '.claude/settings.local.json', '.git/config'];
// memoire-projet : ignorée par git, donc invisible au contrôle des fichiers ; Piloto seul y écrit.
const MEMOIRE = 'memoire-projet';
const DOSSIERS_CONFIG = ['.claude/hooks', '.claude/agents', '.git/hooks', MEMOIRE];

/** Fichier d'une commande au registre : `cmd` (en cours), `fin` (terminée) ou `fond` (tâche de fond). */
function fichierEtat(racine, id, genre = 'cmd') {
  return path.join(dossierEtat(racine), `${genre}-${String(id).replace(/[^A-Za-z0-9_-]/g, '_')}.json`);
}

// ---------------------------------------------------------------------------
// Registre d'activité (agents en parallèle, demande de Fef du 2026-12-01)
//
// Chaque commande shell laisse dans le dossier d'état sa photographie (cmd-…),
// remplacée après coup par sa fenêtre (fin-…, ou fond-… pour une tâche de fond) :
// le temps pendant lequel son agent a pu écrire, dans sa zone. Chaque écriture par un outil de fichiers
// (Write, Edit, NotebookEdit), déjà contrôlée avant l'action, est notée avec son
// auteur (ecr-…). Au contrôle après coup d'un sous-agent, un fichier changé
// hors de sa zone n'est pas imputé à cet agent si :
//   1. un autre agent l'a écrit avec ses outils pendant la commande (exact :
//      écriture notée après l'action, PostToolUse de Write, Edit, NotebookEdit) ;
//   2. il fait partie d'un merge ou d'un commit de Piloto sur dev (exact) ;
//   3. un autre agent actif pouvait l'écrire dans sa propre zone, et la date de
//      modification du fichier tombe dans la fenêtre de cet agent : ligne ℹ
//      dans journaux/garde-fou.md, sans alerte ;
//   4. il a été écrit après la fin de la commande contrôlée : ligne ℹ, sans alerte.
// Sinon l'écart est signalé comme avant.
//
// Le contrôle n'est pas instantané (jusqu'à 20 s relevées sur une machine
// chargée) et les autres agents travaillent pendant ce temps : presque toutes
// les fausses alertes des 21 et 22 décembre 2026 venaient de là. D'où l'ordre
// des lectures dans ecarts() : l'état des fichiers, puis les branches, puis le
// reflog, et le registre EN DERNIER. Une action est toujours inscrite au registre
// avant d'avoir lieu : tout ce que le contrôle a vu y a donc déjà son auteur.
// ---------------------------------------------------------------------------

const MARGE = 100; // ms : la fenêtre [t0, t1] encadre déjà la commande ; dates des fichiers à la ms
const DUREE_MAX_COMMANDE = 15 * 60000; // Bash s'arrête à 10 min : au-delà, commande interrompue
const FENETRE_FOND = 2 * 3600000; // tâche de fond : jusqu'à la fin de son agent, ou la sienne s'il l'attend, 2 h au plus
const CONSERVATION = 6 * 3600000;
const RECENCE_ECRITURE = 15 * 60000; // ms : écritures par outil prises en compte avant le début de la commande

/**
 * Ce qu'un appel à Codex écrit en plus de la zone de Grapho : le compteur
 * d'appels (outils/grapho-codex.mjs) et la conversation, enregistrée par le hook
 * global de Codex.
 */
const ECRITS_CODEX = ['configuration/codex.json', 'sessions-codex/'];

/** Zone dans laquelle une commande peut écrire : null = tout le projet (Piloto au premier plan). */
function zonesActivite(ctx, entree, fond) {
  if (!ctx.principal) return zonesDe(ctx);
  if (!fond) return null;
  // Tâche de fond de Piloto : seul Grapho-Codex écrit ; les autres attendent.
  if (/grapho-codex\.mjs/.test(String(entree.tool_input?.command || ''))) return [...zonesDe({ ...ctx, type: 'grapho' }), ...ECRITS_CODEX];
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
    const annonce = entree.tool_use_id && lireActivites(ctx.racine, Date.now()).ecrs.find((x) => x.prevue && x.outil === entree.tool_use_id);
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

/**
 * Registre utile à une commande commencée à `depuis`. Un fichier trop ancien
 * n'est pas ouvert : relire tout le registre à chaque commande (1 285 fichiers
 * chez ClaudeUI) prenait 2 à 4 s, autant de temps ouvert aux courses.
 */
function lireActivites(racine, depuis) {
  const d = dossierEtat(racine);
  const res = { cmds: [], ecrs: [], agents: {} };
  let noms = [];
  try {
    noms = fs.readdirSync(d);
  } catch {
    return res;
  }
  const lireJson = (n) => {
    try {
      return JSON.parse(fs.readFileSync(path.join(d, n), 'utf8'));
    } catch {
      return null; // disparu, ou en cours d'écriture
    }
  };
  for (const n of noms) {
    const m = /^(cmd|fin|fond|ecr)-(.*)\.json$/.exec(n);
    if (!m) continue;
    const [, genre, reste] = m;
    if (genre === 'ecr') {
      if (Number.parseInt(reste, 10) < depuis - RECENCE_ECRITURE) continue; // heure dans le nom
      const x = lireJson(n);
      if (x) res.ecrs.push({ ...x, nom: n });
      continue;
    }
    if (genre !== 'fond') {
      // Date du fichier = fin de la commande (fin-), ou son début (cmd-, 15 min au plus).
      try {
        if (fs.statSync(path.join(d, n)).mtimeMs < depuis - DUREE_MAX_COMMANDE - 1000) continue;
      } catch {
        /* terminée entre-temps : lue ci-dessous sous son nouveau nom */
      }
    }
    const x = lireJson(n) || (genre === 'cmd' ? lireJson(`fin-${reste}.json`) || lireJson(`fond-${reste}.json`) : null);
    if (x) res.cmds.push({ ...x, id: reste });
  }
  try {
    res.agents = JSON.parse(fs.readFileSync(path.join(d, 'journaux-agents.json'), 'utf8'));
  } catch {
    /* pas de suivi des agents : les tâches de fond des sous-agents n'excusent rien */
  }
  return res;
}

/** Le registre écrit les chemins en minuscules sous Windows (relatif), git et le disque gardent leur casse (README.md). */
const memeRel = (a, b) => a === b || (process.platform === 'win32' && a.toLowerCase() === b.toLowerCase());

/** Fin de la fenêtre d'une commande (ms). */
function finActivite(x, maintenant, agents) {
  if (x.t1) return x.t1;
  if (x.fond) {
    const plafond = x.t0 + FENETRE_FOND;
    if (x.agent === 'piloto') return Math.min(plafond, maintenant);
    // Agent arrêté en attendant cette tâche : elle écrit encore (Claude Code l'a dit à son arrêt).
    const dernier = agents.dernierArret?.[x.agentId];
    if (dernier && x.t0 <= dernier.t) return Math.min(plafond, x.tache && dernier.taches.includes(x.tache) ? maintenant : dernier.t);
    const arret = agents.arrets?.[x.agentId];
    if (arret) return Math.min(plafond, arret);
    if (x.agentId && x.agentId in (agents.actifs || {})) return Math.min(plafond, maintenant);
    return x.t0; // agent inconnu du suivi : aucune fenêtre
  }
  return Math.min(maintenant, x.t0 + DUREE_MAX_COMMANDE);
}

/**
 * La commande `x` du registre a-t-elle pu faire un changement daté de `m` ? Sans
 * date (fichier supprimé, ou seul l'état git changé), elle doit au moins avoir
 * commencé avant `lu`, l'heure à laquelle le contrôle a constaté le changement.
 */
export function dansFenetre(m, x, lu) {
  return m === null ? x.t0 <= lu : m >= x.debut && m <= x.fin;
}

/** Reflog d'une branche : [{ t (ms, à la seconde près), sha }], du plus récent au plus ancien. */
function lireReflog(racine, branche) {
  // Fichier lu en une fois, sans lancer git : « <ancien> <nouveau> <auteur> <heure> <fuseau>\t<message> ».
  try {
    return fs
      .readFileSync(path.join(racine, '.git', 'logs', 'refs', 'heads', branche), 'utf8')
      .split('\n')
      .map((l) => /^[0-9a-f]+ ([0-9a-f]+) .*> (\d+) [+-]\d+/.exec(l))
      .filter(Boolean)
      .map((m) => ({ sha: m[1], t: Number(m[2]) * 1000 }))
      .reverse();
  } catch {
    /* absent ou rangé autrement par git : on le lui demande */
  }
  const sortie = gitLire(racine, 'reflog', 'show', '--date=unix', '--format=%H %gd', '-n', '200', `refs/heads/${branche}`);
  if (!sortie) return [];
  return sortie
    .split(/\r?\n/)
    .map((l) => /^([0-9a-f]+) .*@\{(\d+)\}/.exec(l))
    .filter(Boolean)
    .map((m) => ({ sha: m[1], t: Number(m[2]) * 1000 }));
}

/**
 * Mouvements qui ont mené la branche de `de` à `vers`, du plus récent au plus
 * ancien. On suit les états, pas les heures : le reflog date un merge de son
 * lancement, parfois bien avant que la branche bouge (ClaudeUI, 18:37), et il
 * peut déjà contenir des mouvements postérieurs à l'état lu (ClaudeUI, 18:45).
 * Liste vide si l'un des deux états n'y figure pas : rien n'est alors expliqué.
 */
export function mouvementsEntre(reflog, de, vers) {
  const i = reflog.findIndex((x) => x.sha === vers);
  if (i === -1) return [];
  const j = reflog.findIndex((x, k) => k > i && x.sha === de);
  return j === -1 ? [] : reflog.slice(i, j);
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

/** Fichiers modifiés de la copie principale : chemin relatif → code d'état git ; null si git n'a pas répondu. */
export function statut(racine) {
  const lire = () => gitLireBrut(racine, 'status', '--porcelain=v1', '-z', '--untracked-files=all');
  const sortie = lire() ?? lire(); // un second essai : git peut échouer pendant qu'un autre git écrit l'index
  if (sortie === null) return null; // sans quoi tous les fichiers modifiés sembleraient « annulés ou commités »
  const res = {};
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
    commande: masquer(String(entree.tool_input?.command || '')).replace(/\s+/g, ' ').trim().slice(0, 160),
    // Avant les têtes : un mouvement entre les deux lectures compte comme nouveau, avec son auteur au registre.
    mouvementsDev: ctx.principal ? null : lireReflog(ctx.racine, ctx.brancheDev).length,
    refs: refs(ctx.racine, ctx.branchePrincipale, ctx.brancheDev),
    config: empreinteConfig(ctx.racine),
    statut: ctx.principal ? null : statut(ctx.racine),
  };
  const f = fichierEtat(ctx.racine, entree.tool_use_id);
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f, JSON.stringify(etat));
  // Ménage du registre, à 6 h : une commande peut attendre longtemps un accord, et son contrôle a besoin de ce qui s'est passé depuis.
  try {
    for (const x of fs.readdirSync(path.dirname(f))) {
      if (!/^(cmd|fin|fond|ecr)-/.test(x)) continue;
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
 * `traces` (lignes ℹ, sans alerte). `finCmd` : heure (ms) à laquelle la commande
 * était déjà terminée. L'ordre des lectures compte : voir « Registre d'activité ».
 */
export function ecarts(ctx, avant, traces = [], finCmd = Date.now()) {
  const res = [];
  const debutLecture = Date.now();
  const etat = !ctx.principal && avant.statut ? statut(ctx.racine) : null;
  const finLecture = Date.now();
  const config = empreinteConfig(ctx.racine);
  const apres = refs(ctx.racine, ctx.branchePrincipale, ctx.brancheDev);
  const p = ctx.branchePrincipale;
  const bouge = (b) => !ctx.principal && apres[b] !== avant.refs[b];
  const reflogs = { main: bouge('main') ? lireReflog(ctx.racine, p) : [], dev: ctx.principal ? [] : lireReflog(ctx.racine, ctx.brancheDev) };
  // Mouvements de dev inscrits depuis la photographie, même si la branche est revenue à son
  // point de départ ; null si on ne sait pas les compter (photographie d'une ancienne
  // version, reflog raccourci).
  const nouveauxDev = Number.isInteger(avant.mouvementsDev) && reflogs.dev.length >= avant.mouvementsDev ? reflogs.dev.length - avant.mouvementsDev : null;

  // Autres agents actifs pendant la commande (registre d'activité).
  // Même seuil que « fichier modifié pendant la commande » ci-dessous (dates à la seconde sur certains disques).
  const debutCmd = avant.t0 - 1000;
  const { cmds, ecrs, agents } = ctx.principal ? { cmds: [], ecrs: [], agents: {} } : lireActivites(ctx.racine, debutCmd);
  const maintenant = Date.now();
  const fenetres = cmds
    .filter((x) => x.id !== avant.id && x.t0 !== undefined)
    .map((x) => ({ ...x, debut: x.t0 - MARGE, fin: finActivite(x, maintenant, agents) + MARGE }))
    .filter((x) => x.fin >= debutCmd && x.debut <= maintenant + MARGE);
  const pilotoPremierPlan = fenetres.filter((x) => x.agent === 'piloto' && !x.fond);
  // Écriture d'un autre agent par ses outils, terminée pendant la commande, et
  // pas de modification du fichier depuis.
  const parUnAutre = (e) => !(e.agent === avant.agent && e.agentId === avant.agentId);
  const ecritsParAutres = (rel) => ecrs.some((e) => memeRel(e.rel, rel) && parUnAutre(e) && explique(ctx.racine, e, debutCmd));
  const dates = (rel) => {
    try {
      const s = fs.statSync(path.join(ctx.racine, rel));
      return { m: s.mtimeMs, c: s.ctimeMs };
    } catch {
      return null; // supprimé : seule la fenêtre compte
    }
  };
  const mtime = (rel) => dates(rel)?.m ?? null;
  // Heure du changement vu par le contrôle : modification, sinon changement
  // d'attributs (copie qui garde sa date) ; null si le fichier n'a pas changé depuis
  // le début de la commande (seul son état git a changé : git add) ou n'existe plus.
  const heureDuChangement = (d) => (d && [d.m, d.c].find((t) => t >= debutCmd)) ?? null;
  // Les deux dates, pour qu'un programme ne s'excuse pas en repoussant l'une d'elles.
  const apresLaCommande = (d) => !!d && Math.min(d.m, d.c) > finCmd;
  // Temporaire d'une écriture atomique (x.md.tmp.<n>.<n>) d'un autre agent, déjà renommé.
  const temporaireDUnAutre = (rel, d) => {
    const base = /^(.+)\.tmp\.[\w.-]+$/.exec(rel)?.[1];
    return !!base && !d && ecrs.some((e) => memeRel(e.rel, base) && parUnAutre(e) && e.t >= debutCmd - RECENCE_ECRITURE);
  };

  // Mouvement d'une branche expliqué par les commandes de Piloto `cmdsPiloto` : chaque
  // mouvement entre l'état d'avant et un état laissé par l'une d'elles (celui qu'on a
  // lu, ou un plus récent si Piloto a enchaîné) tombe pendant l'une d'elles. Le reflog
  // est daté à la seconde. Une commande encore en cours n'a pas laissé d'état.
  const parPiloto = (b, cmdsPiloto) => {
    const lu = reflogs[b].findIndex((x) => x.sha === apres[b]);
    const laisses = new Set(cmdsPiloto.filter((x) => x.t1).map((x) => x[`${b}Fin`]));
    if (cmdsPiloto.some((x) => !x.t1)) laisses.add(apres[b]);
    return reflogs[b].slice(0, lu + 1).some((x) => {
      if (!laisses.has(x.sha)) return false;
      const mouvements = b === 'dev' && nouveauxDev !== null ? reflogs.dev.slice(reflogs.dev.indexOf(x), nouveauxDev) : mouvementsEntre(reflogs[b], avant.refs[b], x.sha);
      return mouvements.length > 0 && mouvements.every((d) => cmdsPiloto.some((c) => d.t + 1000 >= c.debut && d.t <= c.fin));
    });
  };

  // main : seulement avec l'accord de Fef, demandé à Piloto pour cette commande (`ask`).
  if (apres.main !== avant.refs.main && !(ctx.principal && avant.decision === 'ask')) {
    const mouvement = `${p} a bougé (${court(avant.refs.main)} → ${court(apres.main)})`;
    if (!ctx.principal && parPiloto('main', pilotoPremierPlan.filter((x) => x.decision === 'ask'))) {
      traces.push(`${mouvement} pendant la commande de ${ctx.type}, attribué à une commande de Piloto soumise à l'accord de Fef.`);
    } else res.push(`${mouvement} sans l'accord de Fef.`);
  }

  // dev : seul Piloto la déplace ; les fichiers de ses commits et merges lui sont attribués exactement.
  let fichiersDePiloto = new Set();
  if (!ctx.principal && apres.dev === avant.refs.dev && nouveauxDev > 0) {
    if (!reflogs.dev.slice(0, nouveauxDev).every((d) => pilotoPremierPlan.some((c) => d.t + 1000 >= c.debut && d.t <= c.fin))) {
      res.push(`${ctx.brancheDev} a bougé puis est revenue à ${court(apres.dev)} pendant une commande de ${ctx.type} : seul Piloto modifie ${ctx.brancheDev}.`);
    }
  } else if (!ctx.principal && apres.dev !== avant.refs.dev) {
    if (parPiloto('dev', pilotoPremierPlan)) {
      const noms = avant.refs.dev && apres.dev ? gitLire(ctx.racine, 'diff', '--name-only', avant.refs.dev, apres.dev) : '';
      fichiersDePiloto = new Set((noms || '').split(/\r?\n/).filter(Boolean));
    } else {
      res.push(`${ctx.brancheDev} a bougé (${court(avant.refs.dev)} → ${court(apres.dev)}) pendant une commande de ${ctx.type} : seul Piloto modifie ${ctx.brancheDev}.`);
    }
  }

  const modifies = [...new Set([...Object.keys(config), ...Object.keys(avant.config)])].filter((k) => config[k] !== avant.config[k]);
  let fautifs = ctx.principal
    ? avant.decision === 'ask'
      ? []
      : modifies.filter((k) => !k.startsWith('.claude/agents/') && !k.startsWith(`${MEMOIRE}/`) && k !== '.git/config')
    : modifies;
  // Retour sur la branche de développement depuis des hooks différents : ceux du disque sont ceux qu'elle porte
  // depuis avant la commande, personne ne les a modifiés (revue E, m3).
  if (fautifs.length && ctx.principal && apres.dev && apres.dev === avant.refs.dev && gitLire(ctx.racine, 'rev-parse', '--abbrev-ref', 'HEAD')?.trim() === ctx.brancheDev) {
    const differents = gitLireBrut(ctx.racine, 'status', '--porcelain', '--untracked-files=all', '--', ...fautifs);
    if (differents !== null) fautifs = fautifs.filter((k) => k.startsWith('.git/') || differents.split(/\r?\n/).some((l) => l.slice(3) === k));
  }
  if (!ctx.principal) {
    // Ce que Piloto avait le droit de faire pendant ce temps (son propre
    // contrôle après coup le juge selon ses règles).
    fautifs = fautifs.filter((k) => {
      const m = mtime(k);
      if (ecrs.some((e) => e.agent === 'piloto' && memeRel(e.rel, k) && explique(ctx.racine, e, debutCmd))) return false;
      const piloto = pilotoPremierPlan.find((x) => (x.decision === 'ask' || k.startsWith('.claude/agents/') || k.startsWith(`${MEMOIRE}/`) || k === '.git/config') && dansFenetre(m, x, finLecture));
      if (!piloto) return true;
      traces.push(`${k} (configuration) modifié pendant la commande de ${ctx.type}, attribué à Piloto (commande en cours, permise pour lui).`);
      return false;
    });
  }
  const memoire = fautifs.filter((k) => k.startsWith(`${MEMOIRE}/`));
  const configs = fautifs.filter((k) => !memoire.includes(k));
  if (configs.length) res.push(`configuration du garde-fou modifiée : ${configs.join(', ')}.`);
  if (memoire.length) res.push(`mémoire de Piloto modifiée : ${memoire.join(', ')}. Lui seul y écrit.`);

  if (!ctx.principal && avant.statut === null && fs.existsSync(path.join(ctx.racine, '.git'))) {
    traces.push(`état des fichiers illisible avant la commande de ${ctx.type} (git n'a pas répondu) : écritures hors zone non contrôlées pour cette commande.`);
  } else if (!ctx.principal && avant.statut && !etat) {
    traces.push(`état des fichiers illisible après la commande de ${ctx.type} (git n'a pas répondu) : écritures hors zone non contrôlées pour cette commande.`);
  } else if (etat) {
    const zones = zonesDe(ctx);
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
      const d = dates(rel);
      if (ecritsParAutres(rel) || fichiersDePiloto.has(rel) || temporaireDUnAutre(rel, d)) continue; // attribution exacte
      const m = heureDuChangement(d);
      const auteurs = [...new Set(fenetres.filter((x) => (x.zones === null || dansZones(rel, x.zones)) && dansFenetre(m, x, d ? finLecture : debutLecture)).map((x) => x.agent))];
      if (auteurs.length) {
        traces.push(`${texte} modifié pendant la commande de ${ctx.type}, attribué à ${auteurs.join(' ou ')} (actif dans sa zone à ce moment).`);
        continue;
      }
      if (apresLaCommande(d)) {
        traces.push(`${texte} modifié après la fin de la commande de ${ctx.type}, pendant son contrôle : auteur inconnu, pas cette commande.`);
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
    ajouterAuProjet(
      ctx.racine,
      'coordination/piloto.md',
      `\n### ${date} ${heure} · Garde-fou → Piloto · Écart après une commande de ${agent}\nStatut : ouvert\n\n` +
        liste.map((e) => `- ${e}`).join('\n') +
        `\n- Commande : \`${commande}\`\n- À faire : suspendre l'agent concerné, ne rien réparer soi-même, prévenir Fef et attendre sa décision.\n`,
    );
    noterJournalGarde(ctx.racine, liste.map((e) => `- ${date} ${heure} · ⚠ ${agent} : ${e} Commande : \`${commande}\`\n`).join(''));
  } catch {
    /* le message à l'agent et à Fef part quand même */
  }
}

/**
 * Commandes de sous-agents ouvertes depuis plus de `minutes`, sans aucune autre action de leur agent depuis : il l'attend,
 * peut-être pour rien (ClaudeUI, 2026-12-24 : 1 h 38). Un agent qui a continué n'est pas bloqué par sa tâche de fond.
 */
export function commandesLongues(racine, minutes, maintenant = Date.now()) {
  const { cmds, ecrs, agents } = lireActivites(racine, 0);
  const seuil = maintenant - minutes * 60000;
  return cmds.filter((x) => x.agentId && x.agentId in (agents.actifs || {}) && !x.t1 && x.decision !== 'ask' && x.t0 < seuil
    && !cmds.some((y) => y.id !== x.id && y.agentId === x.agentId && y.t0 > x.t0) && !ecrs.some((e) => e.agentId === x.agentId && e.t > x.t0));
}

/** Point d'entrée PostToolUse / PostToolUseFailure : sortie JSON du hook, ou null. */
export function controlerApres(ctx, entree) {
  if (!['Bash', 'PowerShell'].includes(entree.tool_name) || !entree.tool_use_id) return null;
  const f = fichierEtat(ctx.racine, entree.tool_use_id);
  let avant;
  try {
    avant = JSON.parse(fs.readFileSync(f, 'utf8'));
  } catch {
    return null; // pas de photographie : commande refusée avant, déjà contrôlée, ou garde-fou absent à ce moment
  }
  avant.id = path.basename(f).slice('cmd-'.length, -'.json'.length);
  // La fenêtre de la commande reste au registre : les contrôles des autres agents
  // savent ainsi que cet agent a pu écrire dans sa zone pendant ce temps. Elle est
  // écrite avant que la photographie disparaisse, pour n'être jamais absente. Une tâche de fond rend la main tout de suite : sa fenêtre court
  // jusqu'à la fin de son agent (voir finActivite).
  // mainFin, devFin : état des branches laissé par une commande de Piloto (attribution exacte de ses merges).
  const { main: mainFin, dev: devFin } = ctx.principal ? refs(ctx.racine, ctx.branchePrincipale, ctx.brancheDev) : {};
  const { t0, agent, agentId, decision } = avant;
  // Trop longue au premier plan, une commande passe d'elle-même en arrière-plan : elle tourne encore, comme une tâche de fond.
  const tache = entree.tool_response?.backgroundTaskId || null;
  const fond = avant.fond || !!tache;
  const bascule = fond && !avant.fond;
  const zones = bascule ? zonesActivite(ctx, entree, true) : avant.zones;
  // Deux fenêtres pour une commande basculée : au premier plan jusqu'ici, avec ses droits d'origine, puis en tâche de fond
  // (Securo, bêta 4, M1 : ce que Piloto avait fait avant était imputé à l'agent qui travaillait en même temps).
  const passage = Date.now();
  if (bascule) fs.writeFileSync(fichierEtat(ctx.racine, entree.tool_use_id, 'fin'), JSON.stringify({ t0, agent, agentId, zones: avant.zones, fond: false, decision, t1: passage, mainFin, devFin }));
  fs.writeFileSync(fichierEtat(ctx.racine, entree.tool_use_id, fond ? 'fond' : 'fin'), JSON.stringify({ t0: bascule ? passage : t0, agent, agentId, zones, fond, commande: avant.commande, ...(tache ? { tache } : {}), decision, t1: fond ? null : Date.now(), mainFin, devFin }));
  fs.rmSync(f, { force: true });

  // Ce hook n'est lancé qu'une fois la commande terminée : son propre démarrage borne
  // la fin. Une tâche de fond, elle, tourne encore : rien n'est « après » elle.
  const finCmd = fond ? Infinity : performance.timeOrigin;
  const traces = [];
  const liste = ecarts(ctx, avant, traces, finCmd);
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
