#!/usr/bin/env node
// Garde-fou des projets agentiques — hooks PreToolUse et PostToolUse de Claude Code.
//
// Avant l'action (PreToolUse), pour tous les agents du projet :
//   1. seul le dossier du projet est accessible (plus le scratchpad de la
//      session, en lecture) ; le journal central des projets agentiques n'est
//      lu par personne, Piloto y ajoute par outils/journal-global.mjs (T18) ;
//   2. chaque sous-agent n'écrit que dans sa zone (voir zones.json), avec les
//      outils de fichiers comme par le shell ;
//   3. la configuration du garde-fou (.claude/) et le dépôt (.git/) ne se
//      touchent pas par le shell : refusé aux sous-agents, accord de Fef pour Piloto ;
//   4. règles git (garde-git.mjs) : jamais de commit sur main, accord de Fef
//      pour ce qui fait avancer main, pour un tag ou un push ; commandes
//      destructrices refusées ; sous-agents sur liste blanche ;
//   5. jamais de tests et de commit dans la même commande ;
//   6. outils MCP refusés sauf ceux listés dans zones.json (mcp_autorises).
//
// Après chaque commande shell (PostToolUse, garde-suivi.mjs) : ce qui a
// réellement changé est comparé à ce qui était permis, et tout écart est
// signalé à l'agent, à Piloto et à Fef.
//
// Limite : avant l'action, le garde-fou lit le texte des commandes ; il ne
// voit pas ce que font les programmes lancés. Le contrôle après coup et la
// veille (intégrité de .claude/) rattrapent une partie de ce qu'il ne voit pas.
//
// Entrée : JSON du hook sur stdin. Sortie : rien (pas d'objection) ou une
// décision JSON avec sa raison.

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {
  AFFECTATION_BASH,
  jokerBash,
  texteBashAccents,
  variableHorsGuillemets,
  EXEMPLES_PROTEGES,
  INTERPRETES,
  MAISON,
  PREFIXE_MAISON,
  WINDOWS,
  JOKER,
  LECTURE,
  PROTEGES,
  Verdict,
  affectationsLocales,
  argumentCd,
  cibleCd,
  commandeEffective,
  commandesDifferees,
  contientSubstitution,
  cle,
  dansZones,
  dedans,
  developper,
  dossiersModifiables,
  Verdict as VerdictInterne,
  dossiersSysteme,
  estPython,
  gitLire,
  globVersRegex,
  heredocs,
  lireCommande,
  lireZones,
  lecturesExternes,
  motsDonnees,
  nomVerbe,
  relatif,
  resoudre,
  ressembleAUnChemin,
  RECHERCHE_DANS,
  scriptSed,
  globRemonte,
  situer,
  JOURNAL_GARDE,
  dossierEtat,
  noterJournalGarde,
  reporterAttente,
  appelLancer,
  echappementCmd,
  suiviDossiers,
  texteDeMot,
  VARIABLES_LANCER_REFUSEES,
  variableGitPermise,
  variableRestante,
  variablesPosees,
  zonesDe,
} from './garde-commun.mjs';
import { CONFIGURATION_PROTEGEE, extraitSed, lecteurAdmis, lecturesGit, motsEnClair, refusDeConcepto, verifierBasculesCroisees, verifierGit } from './garde-git.mjs';
import { DOSSIER_FICHES, agentsActifs, apresCommande, appelDetourne, barriereAgents, barriereEcriture, examinerAppelRevue, lanceOutil, lireHarnais, noterCommande, oublierAccords } from './harnais.mjs';
import { noterDecision, noterReponse, noterSignal } from './harnais-bilan.mjs';
import { retenirNiveau } from './harnais-securite.mjs';
import { changementModele, changementReglage, lancementFable, noterAccordModele } from './harnais-modeles.mjs';
import { barrierePlan } from './harnais-plan.mjs';
import { SANS_EXPLICATION, aReponduDepuis, absence, actionDemandee, demandeEnFile, demandeExpliquee, noterDemande, noterDemandeRefusee, noterPresence, questionsEnFile, silencieux } from './harnais-autonomie.mjs';
import { contenuAttendu, controlerApres, noterAvant, noterEcriture } from './garde-suivi.mjs';
import { TOLERANCE, actuelle, dateDe, ecritUnJournal, heureDe, heuresLues, lignesAjoutees, lignesDatees } from './garde-heures.mjs';
// Lot B, T10 (R-GARDE-35 à 38, 45 ; revue de Securo du lot A, G-03, G-06, G-07, G-08 e et g).
import { cheminsProducteur, listeDeFichiers, substitutionsDuCorps, variableCollee, variableExecutionRefusee, variablesReaffectees, variablesRetirees } from './garde-commun.mjs';
import { commandeLanceeParGit } from './garde-git.mjs';
// T23 (revue de Securo du lot B, n-10, n-11).
import { regleDossierProtege } from './garde-git.mjs';
// T25b (contre-revue du lot C, C-01).
import { commandesDeFind } from './garde-commun.mjs';
/** T25b : filtres qui ne font qu'afficher ce qu'ils lisent (ni écriture ni exécution). */
const FILTRES_AFFICHAGE = new Set(['head', 'tail', 'sort', 'uniq', 'grep', 'egrep', 'fgrep', 'rg', 'wc', 'less', 'more', 'cut', 'tr', 'nl', 'cat']);

// ---------------------------------------------------------------------------
// Contexte de l'appel
// ---------------------------------------------------------------------------

function lireEntree() {
  const brut = fs.readFileSync(0, 'utf8');
  return brut.trim() ? JSON.parse(brut) : {};
}

/** Sessions ouvertes par Fef lui-même : jamais des sous-agents. */
const SESSIONS = ['piloto', 'libre'];
function contexte(entree) {
  const racine = path.resolve(process.env.CLAUDE_PROJECT_DIR || entree.cwd || process.cwd());
  const zones = lireZones(racine);
  const type = entree.agent_type;
  // Session de Fef : Piloto, ou une session classique (« claude --agent libre »). Un sous-agent porte un identifiant : lancé
  // sous l'un de ces noms, il n'en prend pas les droits.
  const principal = !entree.agent_id && (!type || SESSIONS.includes(type));
  let racineReelle = racine;
  try {
    racineReelle = fs.realpathSync.native(racine);
  } catch {
    /* racine absente : chemins lexicaux seulement */
  }
  return {
    racine,
    // Racine telle que la voit le système (nom court, jonction sur son chemin) : voir lieux.
    racineReelle,
    zones,
    cwd: path.resolve(entree.cwd || racine),
    principal,
    // Un sous-agent sans nom, ou lancé sous celui d'une session de Fef, n'en a pas les actions (revue.mjs juge sur ce nom).
    type: entree.agent_id && (!type || SESSIONS.includes(type)) ? 'sous-agent' : type || 'piloto',
    session: entree.session_id ? String(entree.session_id) : null,
    scratchpad: entree.scratchpad_dir ? path.resolve(entree.scratchpad_dir) : null,
    // Journal central inscrit par le générateur ; à défaut (projet antérieur), celui du dossier parent.
    // Chemin relatif : depuis la racine du projet, comme outils/journal-global.mjs (T19).
    journalGlobal: zones.journal_global ? path.resolve(racine, zones.journal_global) : path.join(path.dirname(racine), 'journal_projets_agentiques.md'),
    branchePrincipale: zones.branche_principale || 'main',
    // Branche de développement : dev, ou celle d'un projet greffé (develop…).
    brancheDev: zones.branche_developpement || 'dev',
    // Dossiers voisins ouverts en lecture seule par Fef (zones.json : lecture_externe).
    lecturesExternes: lecturesExternes(racine, zones),
    // Lectures du disque et de git faites une seule fois par appel du hook (R-GARDE-43) :
    // alias git par dossier (garde-git.mjs), chemins réels par chemin lexical (lieux).
    // La commande examinée n'a pas encore tourné : ce qu'on lit ne change pas pendant l'appel.
    lectures: { alias: new Map(), reels: new Map(), depots: new Map() },
  };
}

// ---------------------------------------------------------------------------
// Outils de fichiers
// ---------------------------------------------------------------------------

/**
 * Lieux hors du projet ouverts en lecture seule, parce que Claude Code y range
 * lui-même ce qu'il demande ensuite de lire (refus relevés dans GiN-zero-fix,
 * vigie2, Eclosion) :
 *   - <temp>/claude/<…>/<session>/tasks/ : sorties des tâches de fond de la session ;
 *   - ~/.claude/projects/<ce projet>/<session>/tool-results/ : sorties longues de la session ;
 *   - ~/.claude/skills, ~/.claude/plugins, <temp>/claude/bundled-skills : skills et leurs références.
 * La mémoire automatique (~/.claude/projects/<projet>/memory) reste fermée.
 * S'y ajoutent les dossiers que Fef ouvre dans zones.json (lecture_externe, voir lecturesExternes).
 */
function lectureSeule(ctx, p) {
  if (lectureExterne(ctx, p)) return true;
  // Segments de `relatif` : en minuscules sous Windows (voir cle).
  const session = ctx.session ? (WINDOWS ? ctx.session.toLowerCase() : ctx.session) : null;
  const tmpClaude = path.join(os.tmpdir(), 'claude');
  if (dedans(p, tmpClaude)) {
    const r = relatif(p, tmpClaude).split('/');
    if (r[0] === 'bundled-skills') return true;
    return !!session && r.length >= 4 && r[r.length - 2] === 'tasks' && r[r.length - 3] === session;
  }
  const projet = path.join(os.homedir(), '.claude', 'projects', ctx.racine.replace(/[^A-Za-z0-9]/g, '-'));
  if (dedans(p, projet)) {
    const r = relatif(p, projet).split('/');
    return !!session && r[0] === session && r.includes('tool-results');
  }
  return ['skills', 'plugins'].some((d) => dedans(p, path.join(os.homedir(), '.claude', d)));
}

/** Le chemin est-il dans un dossier ouvert par Fef en lecture seule (zones.json : lecture_externe) ? */
function lectureExterne(ctx, p) {
  return (ctx.lecturesExternes || []).some((d) => dedans(p, d));
}

/** Raison d'une lecture seule, pour les messages de refus. */
function motifLectureSeule(ctx, p) {
  return lectureExterne(ctx, p) ? 'dossier ouvert par Fef dans zones.json, lecture_externe' : 'sorties de Claude Code, skills';
}

/**
 * Le chemin est-il celui d'un skill (bundled-skills de Claude Code, ~/.claude/skills,
 * ~/.claude/plugins) ? Un interpréteur peut y lancer un script fourni (décision D-14 de
 * Fef, 19/J1 : le refus de Grapho sur le script du skill dataviz disparaît) ; ces dossiers
 * restent en lecture seule, et les sorties de la session (tool-results, tasks) n'en sont pas.
 */
function scriptDeSkill(p) {
  return dedans(p, path.join(os.tmpdir(), 'claude', 'bundled-skills')) || ['skills', 'plugins'].some((d) => dedans(p, path.join(os.homedir(), '.claude', d)));
}

/** Verdict d'un script ou d'une commande lancée : suivi de son premier segment fautif. */
function sousVerdict(v, profondeur) {
  const vs = new VerdictInterne();
  vs.suivi = profondeur;
  vs.interne = true;
  return vs;
}

/** Indication pour un script ou une commande lancée qui vise le dossier temporaire du système (R-GARDE-16). */
function conseilInterne(p) {
  return dedans(p, os.tmpdir()) || /^[\\/]tmp([\\/]|$)/.test(p) ? ' Dans un script ou une commande lancée, utilise $TMPDIR (réglé par lancer dans .tmp/) ou un chemin de .tmp/.' : '';
}

/** Ce dossier est-il cité par une commande qui a pu le créer, avant le `cd` ? */
function creeAvant(commande, dossier) {
  const avant = commande.slice(0, commande.search(/\b(cd|pushd|chdir)\b(?![\s\S]*\b(?:cd|pushd|chdir)\b)/));
  const sujet = /outils[\\/]worktree\.mjs\s+ouvrir\s+([\w.-]+)/.exec(avant)?.[1];
  if (sujet && new RegExp(`\\.claude[\\\\/]worktrees[\\\\/]${sujet.replace(/\./g, '\\.')}([\\\\/]|$)`).test(dossier)) return true;
  return /\b(mkdir|md|New-Item|ni|worktree|clone|cp|mv|tar|unzip|Expand-Archive)\b/i.test(avant) && avant.includes(dossier.replace(/\/+$/, ''));
}

/** Indication ajoutée à un refus qui vise le dossier temporaire du système. */
function conseilTemp(p) {
  if (/[\\/]\.claude[\\/]projects[\\/][^\\/]+[\\/]memory([\\/]|$)/i.test(p)) return ' La mémoire de ce projet est dans memoire-projet/ (Piloto seul) ; une consigne qui vaut pour toute l\'équipe va dans journaux/pour-le-kit.md.';
  return dedans(p, os.tmpdir())
    ? ' Un programme qui écrit dans le dossier temporaire du système (tests, compilateur) se lance par `node outils/lancer.mjs --agent <toi> -- <commande>` : son dossier temporaire est alors dans .tmp/.'
    : '';
}

/**
 * Lieux à contrôler pour un chemin situé (R-GARDE-26) : le chemin lexical,
 * plus son chemin réel s'il en diffère. Le chemin réel n'est cherché que pour
 * un chemin lexical du projet : c'est là qu'un agent pourrait poser une
 * jonction ou un lien vers ailleurs. Hors du projet (skills de Fef, souvent des
 * jonctions vers ses dépôts ; scratchpad ; journal central), le chemin lexical
 * suffit : un agent ne peut pas y créer de lien. Un chemin réel du projet est
 * ramené sur la racine telle qu'écrite (ctx.racine), pour les zones.
 */
function lieux(ctx, s) {
  if (!dedans(s.lexical, ctx.racine)) return [s.lexical];
  const r = reelEnCache(ctx, s);
  const reel = dedans(r, ctx.racineReelle) ? path.join(ctx.racine, path.relative(ctx.racineReelle, r)) : r;
  return cle(reel) === cle(s.lexical) ? [s.lexical] : [s.lexical, reel];
}

/**
 * s.reel, lu une seule fois par chemin et par appel du hook (R-GARDE-43) : chaque
 * segment d'une longue commande cite souvent les mêmes mots, et cheminReel coûte
 * plusieurs appels au système de fichiers. Un chemin « hors » n'est pas mis en cache
 * (son chemin réel est son chemin lexical, sans lecture).
 */
function reelEnCache(ctx, s) {
  const reels = ctx.lectures?.reels;
  if (!reels || s.hors) return s.reel;
  if (!reels.has(s.lexical)) reels.set(s.lexical, s.reel);
  return reels.get(s.lexical);
}

/** Règle d'accès à un fichier pour un outil de fichiers (lecture ou écriture) : chemin lexical et chemin réel (R-GARDE-26). */
function verifierFichier(ctx, cheminBrut, ecriture, v) {
  if (!cheminBrut) return;
  const s = situer(String(cheminBrut), 'Fichier', ctx.cwd);
  if (s.hors) {
    const montre = `${s.brut} (${s.hors})`;
    v.ajouter('deny', `Accès refusé : ${montre} est hors du dossier du projet (${ctx.racine}).`);
    return;
  }
  if (s.flux) {
    v.ajouter('deny', `Accès refusé : ${s.brut} désigne un flux de données (« : » après le nom du fichier) ; le garde-fou ne peut pas situer ce qu'il touche. Écris le nom du fichier sans « : ».`);
    return;
  }
  for (const p of lieux(ctx, s)) verifierLieuFichier(ctx, p, ecriture, v);
}

/** Le chemin est-il le journal central (zones.json : journal_global) ? */
function journalCentral(ctx, p) {
  return cle(p) === cle(ctx.journalGlobal);
}

/**
 * Journal central (T18, consigne de Fef du 2026-12-21) : il porte les entrées de
 * tous les projets, et un projet ne consulte jamais un autre projet. Aucun agent ne
 * le lit ni ne le modifie, par les outils de fichiers comme par le shell ; Piloto y
 * ajoute une entrée à la fin par outils/journal-global.mjs, qui n'en affiche rien.
 */
function refuserJournalCentral(ctx, p, v) {
  if (ctx.principal) v.ajouter('deny', `Journal central refusé (${p}) : il porte les entrées des autres projets, qu'un projet ne consulte pas ; ni lecture, ni écriture directe. Ajoute une entrée sans le lire : node outils/journal-global.mjs ajouter --evenement "…" --detail "…". L'historique de ce projet est dans journaux/.`);
  else v.ajouter('deny', `Journal central refusé (${p}) : il est réservé à Piloto, en ajout seul. Écris à Piloto dans coordination/piloto.md.`);
}

/** verifierFichier pour un chemin absolu déjà situé. */
function verifierLieuFichier(ctx, p, ecriture, v) {
  if (journalCentral(ctx, p)) {
    refuserJournalCentral(ctx, p, v);
    return;
  }
  // Scratchpad : lecture seule (aucune écriture hors du projet, consigne de Fef du 2026-11-12).
  if (ctx.scratchpad && dedans(p, ctx.scratchpad)) {
    if (ecriture) v.ajouter('deny', `Écriture refusée : ${p} est hors du dossier du projet. Les fichiers temporaires vont dans .tmp/ du projet.`);
    return;
  }

  if (!dedans(p, ctx.racine)) {
    if (!ecriture && lectureSeule(ctx, p)) return;
    v.ajouter('deny', `Accès refusé : ${p} est hors du dossier du projet (${ctx.racine}).${conseilTemp(p)}`);
    return;
  }
  if (!ecriture) return;

  const rel = relatif(p, ctx.racine);
  if (/(^|\/)\.git(\/|$)/.test(rel)) {
    v.ajouter('deny', `Écriture refusée dans ${rel} : passe par les commandes git.`);
    return;
  }
  const dansWorktree = rel.startsWith('.claude/worktrees/');
  if ((rel === '.claude' || rel.startsWith('.claude/')) && !dansWorktree) {
    if (ctx.principal) {
      v.ajouter('ask', `Modification de la configuration des agents ou du garde-fou (${rel}) : accord de Fef requis.`);
    } else {
      v.ajouter('deny', `Écriture refusée dans ${rel} : la configuration des agents est réservée à Piloto, avec l'accord de Fef.`);
    }
    return;
  }
  if (estFiche(rel)) {
    v.ajouter('deny', "Harnais : journaux/harnais/ est tenu par outils/revue.mjs seul (tests, verdicts, périmètre) ; personne n'y écrit directement, Piloto compris.");
    return;
  }
  if (rel === JOURNAL_GARDE) {
    if (ctx.principal) v.ajouter('ask', "Modification du journal du garde-fou (journaux/garde-fou.md) : accord de Fef requis. Le garde-fou y écrit seul ; une copie permet de voir une altération.");
    else v.ajouter('deny', "Écriture refusée : journaux/garde-fou.md est tenu par le garde-fou seul. Signale un refus à Piloto dans coordination/piloto.md.");
    return;
  }
  if (fichierDuKit(ctx, rel, v) || journalDAutrui(ctx, rel, v)) return;
  const figee = barriereEcriture(ctx.racine, rel, ctx.type);
  if (figee) {
    v.ajouter('deny', `Harnais : écriture refusée, ${figee}.`);
    return;
  }
  if (ctx.principal) return;

  const autorisees = zonesDe(ctx);
  if (!dansZones(rel, autorisees)) {
    v.ajouter(
      'deny',
      `Écriture refusée : ${rel} est hors de la zone de ${ctx.type} (${autorisees.join(', ') || 'aucune'}). ` +
        `Écris à Piloto dans coordination/piloto.md si ce fichier doit changer.`,
    );
  }
}

/** Fiche du harnais (journaux/harnais/) : écrite par outils/revue.mjs seul. */
const estFiche = (rel) => rel.toLowerCase() === DOSSIER_FICHES || rel.toLowerCase().startsWith(`${DOSSIER_FICHES}/`);

/**
 * Fichiers du kit (R-GARDE-40, décision D-10 de Fef) : garde-fou, réglages et
 * définitions des agents, outils autorisés d'office par settings.json et modules
 * qu'ils importent, .mcp.json, CLAUDE.md (CONFIGURATION_PROTEGEE de garde-git.mjs).
 * Sous-agent : refusé, à la racine comme dans un worktree, parce qu'un worktree
 * revient sur dev par le merge de Piloto et que ces outils se lancent sans
 * question. Piloto : accord de Fef, à la racine (dans un worktree, c'est le merge
 * qui demande l'accord). Rend vrai si une décision a été ajoutée à `v`.
 */
function fichierDuKit(ctx, rel, v) {
  const wt = /^\.claude\/worktrees\/[^/]+\/(.+)$/.exec(rel);
  if (!CONFIGURATION_PROTEGEE.test(wt ? wt[1] : rel)) return false;
  if (!ctx.principal) {
    v.ajouter('deny', `Écriture refusée : ${rel} est un fichier du kit (garde-fou, réglages, agents, outils autorisés d'office, .mcp.json, CLAUDE.md), même dans un worktree. Écris à Piloto si ce fichier doit changer.`);
    return true;
  }
  if (wt) return false;
  v.ajouter('ask', `Modification d'un fichier du kit (${rel} : outil autorisé d'office, .mcp.json, CLAUDE.md ou définition d'un agent) : accord de Fef requis.`);
  return true;
}

/**
 * Journal d'un autre agent (décision D-13 de Fef) : dans journaux/, un sous-agent
 * n'écrit que ses journaux (journaux/<rôle>….md : codo-1.md pour Codo, codo-2.md
 * pour Codo-renfort) et journaux/pour-le-kit.md. Le journal de run et la
 * rétrospective sont à Piloto. Rend vrai si une décision a été ajoutée à `v`.
 */
function journalDAutrui(ctx, rel, v) {
  // Un seul journal pour Piloto : celui du run, que lisent ClaudeUI et la reprise (2026-12-24, activité figée à l'écran).
  if (ctx.principal && rel.toLowerCase() === 'journaux/piloto.md') {
    v.ajouter('deny', 'Écriture refusée : journaux/piloto.md n\'est lu par personne. Ton journal est le journal de run (journaux/run-<date>.md) : ajoute ta ligne à la fin, section « Chronologie ». Pour ranger un ancien journaux/piloto.md : git mv.');
    return true;
  }
  if (ctx.principal || !rel.startsWith('journaux/')) return false;
  const nom = rel.slice('journaux/'.length).split('/')[0].toLowerCase();
  const role = ctx.type.toLowerCase();
  if (!nom || nom === 'pour-le-kit.md' || nom.startsWith(role) || nom.startsWith(role.split('-')[0])) return false;
  v.ajouter('deny', `Écriture refusée : ${rel} n'est pas un de tes journaux (journaux/${role}*.md). Dans journaux/, un sous-agent n'écrit que ses journaux et journaux/pour-le-kit.md ; fichiers temporaires dans .tmp/, demande à Piloto dans coordination/piloto.md.`);
  return true;
}

/**
 * En-tête d'un message attribué à Fef (R-GARDE-42) : `### AAAA-MM-JJ HH:MM · Fef → …`,
 * la forme que lisent attendre-fef et la veille, et ses imitations (autre niveau de
 * titre, autre séparateur, `->`, Fef en gras).
 */
const EN_TETE_FEF = /^[ \t]*#{2,6}[ \t]*\d{4}-\d{2}-\d{2}[ \tT]+\d{1,2}:\d{2}\b[^\n]*?(?<![A-Za-z0-9])Fef[ \t*_]*(→|->|=>|⟶|➔|&rarr;)/i;
/**
 * Même en-tête dans le texte d'une commande, où il n'est pas en début de ligne
 * (`Add-Content f -Value "### …"`) et où la date peut être calculée par le shell
 * (`### $(date …)`, `` `date` ``, `$D`, `%s`, `{0}`) ; flèche écrite en clair ou échappée.
 * `${…}` n'en est pas : c'est la forme des gabarits JavaScript, qu'un agent écrit dans
 * le code d'un produit qui compose lui-même ces en-têtes (faux refus du rejeu de vigie2).
 */
const EN_TETE_FEF_SHELL = /#{2,6}[ \t]*(\d{4}-\d{2}-\d{2}|\$\(|`|\$[A-Za-z_]|%s|\{0\})[^\n]{0,60}?(?<![A-Za-z0-9])Fef[ \t*_]*(→|->|=>|⟶|➔|&rarr;|\\u2192|\\xe2\\x86\\x92|\\342\\206\\222)/i;

/**
 * Caractères invisibles retirés avant de chercher un en-tête de Fef (T21, N-08) :
 * formats (\p{Cf} : U+200B-U+200F, U+2060-U+2064, U+FEFF, U+00AD…), joint de
 * graphème U+034F, remplissages hangûl et braille vide.
 */
/** Même titre sans date (`### Fef → Piloto`) : les outils ne le lisent pas, mais un humain y verrait un message de Fef (Securo de ClaudeUI). */
const EN_TETE_FEF_NU = /^[ \t]*#{2,6}[ \t*_]*Fef[ \t*_]*(→|->|=>|⟶|➔|&rarr;)/i;
const EN_TETE_FEF_NU_SHELL = /#{2,6}[ \t*_]*Fef[ \t*_]*(→|->|=>|⟶|➔|&rarr;|\\u2192|\\xe2\\x86\\x92|\\342\\206\\222)/i;
const INVISIBLES = /[\p{Cf}\u034F\u115F\u1160\u3164\uFFA0\u2800]/gu;

/**
 * Texte ramené à la forme qu'un lecteur humain verrait (T21, N-08) : NFKC
 * (lettres pleine chasse, espaces de compatibilité), invisibles retirés, toute
 * espace Unicode autre qu'un retour à la ligne changée en espace ordinaire.
 * attendre-fef et la veille ne reconnaissent que « Fef » entouré d'espaces
 * ordinaires : tout ce qu'ils prennent pour Fef est refusé ici, et les imitations
 * qu'ils écartent le sont aussi (un humain, lui, les lirait comme Fef).
 */
function normaliserEnTete(texte) {
  return texte.normalize('NFKC').replace(INVISIBLES, '').replace(/[^\S\r\n]/g, ' ');
}

/** En-têtes de Fef d'un texte : ligne normalisée (sans blancs autour) → nombre d'occurrences. */
function entetesDeFef(texte) {
  const res = new Map();
  if (typeof texte !== 'string') return res;
  const norme = normaliserEnTete(texte);
  if (!/fef/i.test(norme)) return res;
  for (const ligne of norme.split(/\r?\n/)) {
    if (EN_TETE_FEF.test(ligne) || EN_TETE_FEF_NU.test(ligne)) res.set(ligne.trim(), (res.get(ligne.trim()) || 0) + 1);
  }
  return res;
}

/**
 * Commande qui écrit un en-tête de Fef (R-42) : texte brut, et texte tel que le
 * shell le passe aux programmes (T21, n-09 : `"Fe""f"`, `F\ef`, `'F'ef`, `$'\x46ef'`,
 * `` F`ef `` en PowerShell), normalisés tous deux. Le texte brut reste lu : la
 * lecture du shell retire les accents graves d'une date calculée (`` `date` ``).
 */
function commandeAvecEnTeteDeFef(commande, outil) {
  const lu = texteDeMot(commande, outil === 'PowerShell' ? 'PowerShell' : 'Bash');
  return [commande, lu].map(normaliserEnTete).some((t) => EN_TETE_FEF_SHELL.test(t) || EN_TETE_FEF_NU_SHELL.test(t));
}

/**
 * Paroles de Fef (R-GARDE-42, décision D-6) : aucun agent, Piloto compris, n'écrit
 * un en-tête de message attribué à Fef, qui passerait pour son accord auprès de
 * Piloto, d'attendre-fef et de la veille. Fef écrit ses messages avec son éditeur,
 * hors de Claude Code. Write et Edit : seuls comptent les en-têtes que l'écriture
 * ajoute au fichier (Piloto garde le droit de passer un message de Fef à « fait ») ;
 * NotebookEdit et commandes : tout en-tête.
 */
function parolesDeFef(ctx, entree, v) {
  const t = entree.tool_input || {};
  const outil = entree.tool_name;
  let ajoute = false;
  if (outil === 'Bash' || outil === 'PowerShell' || outil === 'Monitor') {
    ajoute = typeof t.command === 'string' && commandeAvecEnTeteDeFef(t.command, outil);
  } else if (outil === 'NotebookEdit') {
    ajoute = entetesDeFef(t.new_source).size > 0;
  } else if ((outil === 'Write' || outil === 'Edit') && t.file_path) {
    const proposes = outil === 'Write' ? t.content : t.new_string;
    if (typeof proposes !== 'string') return;
    // Le fichier est toujours comparé avant et après : un Edit forme un en-tête de Fef avec le
    // texte qui l'entoure, même sans « fef » dans le texte écrit (T21, N-08 : « e → Piloto »
    // remplacé par « ef → Piloto » dans « Fe → Piloto » ; « exf » → « ef » dans « Fexf »).
    const p = resoudre(String(t.file_path), ctx.cwd, 'Fichier');
    let avant = null;
    if (dedans(p, ctx.racine)) {
      try {
        avant = fs.readFileSync(p, 'utf8');
      } catch {
        avant = '';
      }
    }
    // Contenu du fichier après l'écriture ; Edit introuvable dans le fichier : ancien et nouveau passages.
    const apres = avant === null ? null : contenuAttendu(entree, p);
    const [ancien, nouveau] = typeof apres === 'string' ? [avant, apres] : [t.old_string, proposes];
    const deja = entetesDeFef(ancien);
    ajoute = [...entetesDeFef(nouveau)].some(([ligne, n]) => n > (deja.get(ligne) || 0));
  }
  if (ajoute) {
    v.ajouter('deny', "En-tête de message attribué à Fef refusé (« ### <date> · Fef → … ») : seul Fef écrit ses messages, avec son éditeur. Un accord de Fef ne vaut que par la demande d'accord ou par le chat. Pour lui écrire : « ### <date> · <toi> → Fef · <objet> ».");
  }
}

/**
 * Titre d'un message déjà écrit, cité comme adresse par le `sed -i` qui modifie cette même boîte, pour le passer à « fait » :
 * `sed -i '/^### … · Piloto → Testo : T75/ s/…/' coordination/testo.md`. Partout ailleurs, un titre est un nouveau message.
 */
function titreCite(ctx, commande, { marque, debut }) {
  if (!marque.startsWith('### 2') || !/[/^]/.test(commande[debut - 1] || '')) return false;
  const debutLigne = commande.lastIndexOf('\n', debut) + 1;
  const ligne = commande.slice(debutLigne).split('\n')[0];
  const m = /^\s*sed -i (?:-[Er] )?('[^']*'|"[^"$`]*") (coordination\/[\w-]+\.md)\s*(?:$|;|&&)/.exec(ligne);
  const suite = /^[^\n"'`/\\]{8,80}/.exec(commande.slice(debut + marque.length))?.[0].trimEnd();
  if (!m || debut - debutLigne > m[0].indexOf(m[1]) + m[1].length || !suite?.includes('→')) return false;
  try {
    return fs.readFileSync(path.join(ctx.racine, m[2]), 'utf8').includes(marque + suite);
  } catch {
    return false;
  }
}

/**
 * Heures lues, jamais supposées (consigne de Fef, 2026-12-22) : une ligne de journal
 * ou un titre de message porte l'heure de son écriture, à 5 min près (zones.json :
 * tolerance_heures, en minutes ; 0 coupe le contrôle). Dans un journal
 * de run, Piloto peut noter une heure passée s'il l'a lue (commit, message, fichier).
 */
function heuresDesJournaux(ctx, entree, v) {
  const t = entree.tool_input || {};
  const tolerance = Number(ctx.zones.tolerance_heures ?? TOLERANCE);
  if (!(tolerance > 0)) return; // réglage de Fef (zones.json) : contrôle coupé
  let ajoutees = [];
  let cible = '';
  if (typeof t.command === 'string') {
    if (!ecritUnJournal(t.command)) return;
    cible = t.command;
    ajoutees = lignesDatees(t.command).filter((x) => !titreCite(ctx, t.command, x));
  } else if (['Write', 'Edit'].includes(entree.tool_name) && t.file_path) {
    const p = resoudre(String(t.file_path), ctx.cwd, 'Fichier');
    if (!dedans(p, ctx.racine) || !/^(journaux|coordination)\/.+\.md$/i.test(relatif(p, ctx.racine))) return;
    cible = relatif(p, ctx.racine);
    let avant = '';
    try {
      avant = fs.readFileSync(p, 'utf8');
    } catch {
      /* nouveau fichier */
    }
    const apres = contenuAttendu(entree, p);
    ajoutees = typeof apres === 'string' ? lignesAjoutees(avant, apres) : lignesAjoutees(t.old_string, t.new_string);
  }
  let fausses = ajoutees.filter((x) => !actuelle(x, tolerance));
  if (fausses.length && ctx.principal && /journaux[\\/]run-/i.test(cible)) {
    const lues = heuresLues(entree.transcript_path);
    fausses = lues ? fausses.filter((x) => !lues.has(x.heure)) : [];
  }
  if (!fausses.length) return;
  const d = new Date();
  const liste = [...new Set(fausses.map((x) => [x.date, x.heure].filter(Boolean).join(' ')))].join(', ');
  v.ajouter('deny', `Heure non lue : ${liste}, alors qu'il est ${heureDe(d)} (${dateDe(d)}). Une ligne de journal ou un titre de message porte l'heure de son écriture. Fais-la lire par la commande : echo "- $(date +%H:%M) · …" >> journaux/<toi>.md`);
}

/** Motif de Glob ou de Grep qui remonte par `..` (G-12) : refusé à tous. */
function refuserRemontee(motif, v) {
  v.ajouter('deny', `Motif refusé : ${motif} contient « .. » (nom, alternative {…} ou classe [.][.]) ; il remonterait hors du dossier cherché. Donne le dossier dans path, dans le projet, et un motif sans « .. ».`);
}

/** Partie fixe d'un motif glob (avant le premier caractère joker). */
function prefixeGlob(motif) {
  const i = motif.search(/[*?[{]/);
  return i === -1 ? motif : motif.slice(0, i);
}

// ---------------------------------------------------------------------------
// Commandes shell
// ---------------------------------------------------------------------------

/** Constructions qui calculent un chemin hors du texte de la commande. */
const CHEMIN_CALCULE = /GetFolderPath|GetEnvironmentVariable|ExpandEnvironmentVariables|Environment\]::|\bhomedir\b|expanduser|Path\.home\b|os\.environ|process\.env\.(HOME|USERPROFILE|APPDATA|LOCALAPPDATA|HOMEPATH|HOMEDRIVE)\b/i;

/** Sorties neutres d'une redirection. */
const NEUTRE = /^(\/dev\/(null|stdout|stderr)|nul|\$null|-|&\d?)$/i;

/**
 * Candidats « chemin » d'un mot : le mot lui-même, ce qui suit un « = », la
 * suite d'une option courte collée (`-o../x`), la valeur d'un paramètre
 * PowerShell (`-FilePath:..\x`) et, dans un mot sans blanc, tout `..\`,
 * `../`, `X:\`, `X:/` ou `\x` qui ne prolonge pas un chemin
 * (`[IO.File]::WriteAllText('C:\x',…)`). Un mot avec un blanc (message cité)
 * n'est pas fouillé. Pour une option Windows à valeur (`/LOG:x`), la valeur seule.
 */
function candidats(mot) {
  const nettoye = mot.replace(/^(\d|&|\*)?[<>]+/, '').replace(/^[(]+|[);]+$/g, '');
  // Option Windows à valeur (`robocopy /LOG:..\x.log`) : seule la valeur est un chemin possible (E-12).
  const optionWindows = /^\/[A-Za-z][A-Za-z0-9]*:(.+)$/.exec(nettoye);
  if (optionWindows) return [optionWindows[1]];
  const res = [nettoye, ...nettoye.split('=').slice(1)];
  const colle = /^-[A-Za-z](.+)$/.exec(nettoye);
  if (colle) res.push(colle[1]);
  const parametre = /^-[A-Za-z][A-Za-z0-9]*:(.+)$/.exec(nettoye);
  if (parametre) res.push(parametre[1]);
  // Seulement en début de mot ou après « ( , = [ » (argument d'un appel, valeur) :
  // un motif de sed (`s#C:\\x#…#`) ou une expression régulière n'est pas un chemin.
  // `\x` (racine du lecteur, R-GARDE-26) aussi : `[IO.File]::WriteAllText('\Users\x',…)` ; ressembleAUnChemin écarte ensuite `\n`, `\d+`.
  // Un guillemet peut suivre (code d'un `node -e "…('C:/x')"` : depuis T10a, le mot garde les guillemets intérieurs, comme bash).
  if (!/\s/.test(nettoye)) for (const x of nettoye.matchAll(/(?:^|[(,=[])['"]?((?:\.\.[\\/]|[A-Za-z]:[\\/]|\\(?=[A-Za-z0-9_$~]))[A-Za-z0-9_.~$%-][^,;)'"\s#|]*)/g)) res.push(x[1]);
  return res;
}

/**
 * Le chemin est-il permis dans une commande shell, selon le rôle du mot
 * (R-GARDE-13) : 'verbe' (programme lancé), 'lecture' (argument d'un verbe
 * de lecture), 'autre' (tout autre argument) ?
 *   - projet : toujours (le journal central, jamais : voir refuserJournalCentral) ;
 *   - lecture seule (sorties de la session, skills, plugins) : seulement derrière
 *     un verbe de lecture ;
 *   - programmes modifiables par l'utilisateur (npm global, nvm…) : lancés ou lus ;
 *   - dossiers du système (Program Files, Windows sauf Temp, /usr…) : lancés,
 *     lus, ou en argument ; l'écriture y est refusée plus loin (cibles).
 * Le scratchpad n'est pas accepté dans une commande shell : on n'y distingue pas lecture et écriture.
 */
function lieuPermis(ctx, p, systeme, role) {
  if (journalCentral(ctx, p)) return false;
  if (dedans(p, ctx.racine)) return true;
  if (lectureSeule(ctx, p)) return role === 'lecture';
  if (dossiersModifiables().some((d) => dedans(p, d))) return role !== 'autre';
  return lieuSysteme(p, systeme);
}

/** Dossier du système (lecture et exécution), le dossier temporaire de Windows excepté. */
function lieuSysteme(p, systeme) {
  if (process.env.SystemRoot && dedans(p, path.join(process.env.SystemRoot, 'Temp'))) return false;
  return systeme.some((d) => dedans(p, d)) || estPython(p);
}

/** Cible d'écriture permise : projet (journal central excepté, même s'il y était), sorties neutres. */
function ecriturePermise(ctx, p) {
  return dedans(p, ctx.racine) && !journalCentral(ctx, p);
}

/**
 * Mots d'un segment (lus par lireCommande), variables développées (celles de
 * l'environnement, et `locales` : affectées plus tôt dans la commande), sauf
 * le côté gauche d'une affectation PowerShell (`$env:TEMP = '…'`) : c'est la
 * variable qu'on règle, pas un chemin qu'on vise (faux refus de GiN-zero-fix).
 */
function motsDeveloppes(ms, outil, cwd, locales) {
  return ms.map((w, i) => {
    if (outil === 'PowerShell' && !w.cite) {
      if (/^\$env:[A-Za-z_][A-Za-z0-9_]*$/i.test(w.texte) && /^=/.test(ms[i + 1]?.texte || '')) return w;
      const a = /^(\$env:[A-Za-z_][A-Za-z0-9_]*=)(.*)$/i.exec(w.texte);
      if (a) return { ...w, texte: a[1] + developper(a[2], cwd, locales) };
    }
    return { ...w, texte: developper(w.texte, cwd, locales) };
  });
}

/** Vrai si le chemin (relatif à la racine, éventuellement avec jokers) vise une zone protégée. */
function vers(rel, motifs, glob, pointCache) {
  if (!glob) return motifs.some((r) => r.test(rel));
  const re = globVersRegex(rel, pointCache);
  return EXEMPLES_PROTEGES.some((ex) => re.test(ex) && motifs.some((r) => r.test(ex)));
}

const PARAMS_CHEMIN_PS = new Set(['path', 'literalpath', 'lp', 'pspath', 'filepath', 'destination', 'destinationpath']);
const PARAMS_VALEUR_PS = new Set(['value', 'itemtype', 'type', 'encoding', 'filter', 'include', 'exclude', 'width', 'inputobject', 'delimiter', 'stream', 'credential', 'newname', 'name', 'target', 'erroraction', 'warningaction', 'outvariable']);
const ECRIT_TOUT = new Set(['rm', 'rmdir', 'unlink', 'touch', 'mkdir', 'tee', 'truncate', 'shred', 'ln', 'install', 'chmod', 'chown', 'mv', 'del', 'erase', 'rd', 'md']);
const COPIE = new Set(['cp', 'copy', 'xcopy', 'robocopy', 'rsync', 'scp']);
const PS_TOUT = new Set(['remove-item', 'ri', 'del', 'erase', 'rd', 'rmdir', 'rm', 'new-item', 'ni', 'md', 'mkdir', 'rename-item', 'rni', 'ren', 'clear-content', 'clc', 'tee-object', 'tee']);
const PS_PREMIER = new Set(['set-content', 'sc', 'add-content', 'ac', 'out-file']);
const PS_COPIE = new Set(['copy-item', 'cpi', 'copy', 'cp', 'expand-archive']);
const PS_DEPLACE = new Set(['move-item', 'mi', 'move', 'mv']);
/**
 * Autres cmdlets qui écrivent un fichier (R-GARDE-33) : paramètres nommés qui
 * portent la cible, et rang du positionnel qui la porte à défaut (-1 : aucun).
 * Les *-ItemProperty écrivent dans le fichier qu'ils visent ; sur le registre,
 * c'est R-GARDE-34 qui décide (chemin du registre retiré des cibles).
 */
const PS_ECRIT_AUTRES = new Map([
  ...['export-csv', 'epcsv', 'export-clixml'].map((v) => [v, { noms: ['path', 'literalpath', 'lp', 'pspath'], rang: 0 }]),
  ['start-transcript', { noms: ['path', 'literalpath', 'lp', 'pspath', 'outputdirectory'], rang: 0 }],
  ['compress-archive', { noms: ['destinationpath'], rang: 1, avant: ['path', 'literalpath', 'lp'] }],
  ...['save-module', 'save-script'].map((v) => [v, { noms: ['path', 'literalpath', 'lp', 'pspath'], rang: -1 }]),
  ...['set-itemproperty', 'sp', 'new-itemproperty', 'remove-itemproperty', 'rp', 'clear-itemproperty', 'clp'].map((v) => [v, { noms: ['path', 'literalpath', 'lp', 'pspath'], rang: 0 }]),
]);
/** Paramètres à valeur de ces cmdlets, en plus de PARAMS_VALEUR_PS (sinon leur valeur passerait pour un positionnel). */
const PARAMS_VALEUR_AUTRES = new Set(['outputdirectory', 'compressionlevel', 'quotefields', 'usequotes', 'depth', 'requiredversion', 'minimumversion', 'maximumversion', 'repository', 'proxy', 'propertytype', 'pt', 'property']);

/** Valeurs des options nommées (`-o x`, `--output=x`, `-ox` pour une option courte). */
function valeursOption(args, noms) {
  const res = [];
  args.forEach((x, i) => {
    for (const n of noms) {
      if (x === n) res.push(args[i + 1]);
      else if (n.startsWith('--') && x.startsWith(`${n}=`)) res.push(x.slice(n.length + 1));
      else if (/^-[A-Za-z]$/.test(n) && x.startsWith(n) && x.length > 2 && !x.startsWith('--')) res.push(x.slice(2));
    }
  });
  return res.filter(Boolean);
}

/**
 * Redirection qui écrit dans un fichier : `>`, `>>`, `>|`, `&>`, `&>>`, `<>`
 * (crée le fichier), et en bash `>&fichier` (= `&>fichier`) ; `>&1`, `>&-` et
 * les `>&` de PowerShell et de cmd ne font que dupliquer un descripteur.
 */
function redirectionEcrit(r, outil) {
  if (!r.cible) return false;
  if (['>', '>>', '>|', '&>', '&>>', '<>'].includes(r.op)) return true;
  return r.op === '>&' && outil !== 'PowerShell' && outil !== 'Cmd' && !/^(\d+-?|-)$/.test(r.cible);
}

/**
 * Fichiers modifiés sur place par sed -i, perl -i ou ruby -i : les positionnels,
 * sauf le script (valeur d'une option de `optionsScript`, collée ou non, sinon
 * le premier positionnel) et les valeurs de `optionsValeur`. Pourquoi : la
 * valeur d'un second `-e` de sed était prise pour un fichier (faux refus
 * relevé par le rejeu d'Eclosion).
 */
function fichiersEditesSurPlace(args, optionsScript, optionsValeur = []) {
  const res = [];
  let script = false;
  for (let i = 0; i < args.length; i++) {
    const x = args[i];
    const nom = x.startsWith('--') ? x.split('=')[0] : x;
    if (optionsScript.includes(nom)) {
      script = true;
      if (nom === x) i++;
    } else if (optionsScript.some((o) => !o.startsWith('--') && x.startsWith(o) && x.length > o.length)) script = true;
    else if (optionsValeur.includes(nom)) {
      if (nom === x) i++;
    } else if (x.startsWith('-')) continue;
    else if (!script) script = true;
    else res.push(x);
  }
  return res;
}

/**
 * Cibles d'écriture d'un segment : redirections (lues par lireCommande, cible
 * déjà développée) et commandes qui écrivent. `ms` : mots sans redirections.
 */
function ciblesEcriture(ms, redirections, outil) {
  const cibles = redirections.filter((r) => redirectionEcrit(r, outil)).map((r) => r.cible);
  const m = commandeEffective(ms.map((w) => w.texte)).mots;
  if (!m.length) return cibles;
  const verbe = nomVerbe(m[0]);
  const args = m.slice(1);
  const positionnels = args.filter((x) => !x.startsWith('-'));
  // perl -i, perl -pi -e …, ruby -i : les fichiers sont modifiés sur place (CD23, voir R-GARDE-33).
  if (['perl', 'ruby'].includes(verbe) && args.some((x) => /^-[nplaswWtTcuU0]*i/.test(x))) cibles.push(...fichiersEditesSurPlace(args, ['-e', '-E']));
  // G-13 : fichiers écrits par le script de sed (`w f`, `W f`, option `w f` de s///).
  if (verbe === 'sed') cibles.push(...scriptSed(args).ecrits);

  const autre = outil === 'PowerShell' ? PS_ECRIT_AUTRES.get(verbe) : undefined;
  if (outil === 'PowerShell' && (PS_TOUT.has(verbe) || PS_PREMIER.has(verbe) || PS_COPIE.has(verbe) || PS_DEPLACE.has(verbe) || verbe === 'tee-object' || autre)) {
    const pos = [];
    const nommes = {};
    for (let i = 0; i < args.length; i++) {
      const x = args[i];
      if (x.startsWith('-') && x.length > 1) {
        // -Param:valeur : la valeur collée est celle du paramètre (R-GARDE-25) ; « -Param: » seul prend le mot suivant.
        const [, brut, colle] = /^-([^:]*)(?::(.*))?$/s.exec(x);
        const nom = brut.toLowerCase();
        if (PARAMS_CHEMIN_PS.has(nom) || PARAMS_VALEUR_PS.has(nom) || (autre && PARAMS_VALEUR_AUTRES.has(nom))) {
          if (colle) nommes[nom] = colle;
          else {
            nommes[nom] = args[i + 1];
            i++;
          }
        }
      } else pos.push(x);
    }
    const chemins = ['path', 'literalpath', 'lp', 'pspath', 'filepath'].map((k) => nommes[k]).filter(Boolean);
    const destination = nommes.destination || nommes.destinationpath;
    if (autre) {
      // R-GARDE-33 ; un chemin du registre relève de R-GARDE-34 (persistance), pas du contrôle des fichiers.
      const nommees = autre.noms.map((k) => nommes[k]).filter(Boolean);
      // Un paramètre de rang inférieur donné par son nom avance le positionnel (`Compress-Archive -Path a b.zip`).
      const rang = autre.rang - (autre.avant || []).filter((k) => nommes[k]).length;
      cibles.push(...(nommees.length || rang < 0 ? nommees : [pos[rang]]));
      return cibles.filter((c) => c && !CHEMIN_REGISTRE.test(c));
    }
    if (PS_TOUT.has(verbe)) cibles.push(...chemins, ...pos);
    else if (PS_PREMIER.has(verbe)) cibles.push(...chemins, ...(chemins.length ? [] : pos.slice(0, 1)));
    else if (PS_COPIE.has(verbe)) cibles.push(destination || pos[chemins.length ? 0 : 1]);
    else if (PS_DEPLACE.has(verbe)) cibles.push(...chemins, ...pos, destination);
    return cibles.filter((c) => c && !CHEMIN_REGISTRE.test(c));
  }

  if (ECRIT_TOUT.has(verbe)) cibles.push(...positionnels);
  // T23 (n-10) : move et ren de cmd.exe déplacent ou renomment leurs arguments (les /options sont sautées).
  else if (outil === 'Cmd' && ['move', 'ren', 'rename'].includes(verbe)) cibles.push(...positionnels.filter((x) => !/^\/[A-Za-z?-]/.test(x)));
  else if (verbe === 'robocopy' || verbe === 'xcopy') {
    // robocopy <source> <destination> [fichiers] [/options] ; xcopy <source> [destination] [/options]
    cibles.push(args.filter((x) => !/^\/[A-Za-z?]/.test(x) && !x.startsWith('-'))[1] || '.');
  } else if (COPIE.has(verbe)) {
    const t = args.findIndex((x) => x === '-t' || x === '--target-directory');
    cibles.push(t !== -1 ? args[t + 1] : positionnels.at(-1));
  } else if (verbe === 'sed' && args.some((x) => x === '--in-place' || /^-[a-zA-Z]*i/.test(x))) {
    cibles.push(...fichiersEditesSurPlace(args, ['-e', '--expression', '-f', '--file'], ['-l', '--line-length']));
  } else if (verbe === 'dd') {
    for (const x of args) if (x.startsWith('of=')) cibles.push(x.slice(3));
  } else if (verbe === 'curl') {
    cibles.push(...valeursOption(args, ['-o', '--output', '--output-dir']));
    if (args.some((x) => x === '--remote-name' || x === '--remote-name-all' || /^-[A-Za-z]*O[A-Za-z]*$/.test(x))) cibles.push('.');
  } else if (verbe === 'wget') {
    cibles.push(...valeursOption(args, ['-O', '--output-document', '-P', '--directory-prefix']));
  } else if (['invoke-webrequest', 'iwr', 'invoke-restmethod', 'irm', 'curl.exe'].includes(verbe) || (outil === 'PowerShell' && ['curl', 'wget'].includes(verbe))) {
    cibles.push(...valeursOption(args.map((x) => x.replace(/^-outfile$/i, '-OutFile')), ['-OutFile']));
  } else if (verbe === 'tar' || verbe === 'bsdtar') {
    const dossiers = valeursOption(args, ['-C', '--directory']);
    cibles.push(...dossiers);
    const creation = args.some((x) => x === '--create' || /^-?[A-Za-z]*c[A-Za-z]*$/.test(x) && !x.startsWith('--'));
    if (creation) {
      const f = args.findIndex((x) => /^-?[A-Za-z]*f$/.test(x) && !x.startsWith('--'));
      cibles.push(...(f !== -1 ? [args[f + 1]] : []), ...valeursOption(args, ['--file']));
    }
    // R-GARDE-33 : une extraction sans -C écrit dans le dossier courant. Lettres groupées
    // en tête (`tar xf`, `tar -xzf`) ou `--extract`/`--get`.
    const extraction = args.some((x, i) => x === '--extract' || x === '--get' || (/^-[A-Za-z]+$/.test(x) || (i === 0 && /^[A-Za-z]+$/.test(x))) && x.includes('x'));
    if (extraction && !dossiers.length) cibles.push('.');
  } else if (verbe === 'awk' || verbe === 'gawk') {
    // R-GARDE-33 : gawk -i inplace (ou --include=inplace) modifie sur place les fichiers lus ;
    // `var=val` est une affectation, pas un fichier.
    const inclus = valeursOption(args, ['-i', '--include']);
    if (inclus.some((x) => /^inplace(\.awk)?$/.test(x))) {
      cibles.push(...fichiersEditesSurPlace(args, ['-f', '--file', '-e', '--source'], ['-i', '--include', '-v', '--assign', '-F', '--field-separator', '-l', '--load']).filter((x) => !/^[A-Za-z_][A-Za-z0-9_]*=/.test(x)));
    }
  } else if (verbe === 'sort') {
    // R-GARDE-33 : sort -o écrit sa sortie dans un fichier.
    cibles.push(...valeursOption(args, ['-o', '--output']));
  } else if (verbe === 'patch') {
    // R-GARDE-33 : patch écrit dans -o, sinon dans le fichier nommé, sinon dans les
    // fichiers du correctif, sous -d ou le dossier courant ; -r écrit les rejets.
    const valeurs = ['-p', '-i', '--input', '-o', '--output', '-d', '--directory', '-D', '--ifdef', '-F', '--fuzz', '-B', '--prefix', '-r', '--reject-file', '-z', '--suffix', '-V', '--version-control', '-Y', '--basename-prefix', '-g', '--get', '--quoting-style'];
    const pos = [];
    for (let i = 0; i < args.length; i++) {
      const x = args[i];
      if (valeurs.includes(x)) i++;
      else if (!x.startsWith('-') || x === '-') pos.push(x);
    }
    const sorties = valeursOption(args, ['-o', '--output']);
    const dossier = valeursOption(args, ['-d', '--directory'])[0];
    cibles.push(...valeursOption(args, ['-r', '--reject-file']));
    if (sorties.length) cibles.push(...sorties);
    else if (pos.length && pos[0] !== '-') cibles.push(dossier && !/^([A-Za-z]:)?[\\/]/.test(pos[0]) ? `${dossier}/${pos[0]}` : pos[0]);
    else cibles.push(dossier || '.');
  } else if (verbe === 'unzip') {
    cibles.push(...valeursOption(args, ['-d']));
  } else if (['7z', '7za', '7zr'].includes(verbe)) {
    for (const x of args) if (/^-o./.test(x)) cibles.push(x.slice(2));
  } else if (verbe === 'git' && !args.includes('clone')) {
    // n-13 (revue du lot B) : --output et --output-directory sont des cibles d'écriture pour toute
    // sous-commande (diff-tree, whatchanged, shortlog, range-diff, stash list… héritent des options de
    // diff et de log) ; -o pour format-patch (dossier) et archive (fichier).
    cibles.push(...valeursOption(args, ['--output', '--output-directory']));
    if (args.includes('format-patch') || args.includes('archive')) cibles.push(...valeursOption(args, ['-o']));
  } else if (verbe === 'git' && args.includes('clone')) {
    const apres = args.slice(args.indexOf('clone') + 1).filter((x) => !x.startsWith('-'));
    cibles.push(apres[1] || '.');
  }
  return cibles.filter(Boolean);
}

/**
 * Verbes qui suppriment, déplacent ou renomment ce qu'ils visent (T23, n-10 et n-11) :
 * chacune de leurs cibles est aussi jugée comme un dossier (regleDossierProtege).
 */
const DETRUIT = new Set(['rm', 'rmdir', 'unlink', 'shred', 'mv', 'del', 'erase', 'rd', 'move', 'ren', 'rename']);
const DETRUIT_PS = new Set(['remove-item', 'ri', 'del', 'erase', 'rd', 'rmdir', 'rm', 'rename-item', 'rni', 'ren', 'move-item', 'mi', 'move', 'mv']);

/**
 * Sources et destination d'une copie ou d'un déplacement (T23, n-10) : cp et mv (bash),
 * copy et move (cmd), Copy-Item et Move-Item (PowerShell) ; null pour un autre verbe.
 * `e` : mots de la commande effective. `sansDossier` : -T de cp et mv (la destination
 * est le nom final, jamais un dossier où ranger). Quand la destination est un dossier
 * existant, chaque source y arrive sous son nom : c'est dest/nom qui est écrit
 * (`cp .tmp/lancer.mjs outils` écrit outils/lancer.mjs).
 */
function copieOuDeplacement(e, genre) {
  const verbe = nomVerbe(e[0] || '');
  const args = e.slice(1);
  if (genre === 'PowerShell') {
    if (!PS_COPIE.has(verbe) && !PS_DEPLACE.has(verbe)) return null;
    const pos = [];
    const nommes = {};
    for (let i = 0; i < args.length; i++) {
      const x = args[i];
      if (x.startsWith('-') && x.length > 1) {
        const [, brut, colle] = /^-([^:]*)(?::(.*))?$/s.exec(x);
        const nom = brut.toLowerCase();
        if (PARAMS_CHEMIN_PS.has(nom) || PARAMS_VALEUR_PS.has(nom)) nommes[nom] = colle || args[++i];
      } else pos.push(x);
    }
    const chemins = ['path', 'literalpath', 'lp', 'pspath'].map((k) => nommes[k]).filter(Boolean);
    return {
      sources: chemins.length ? chemins : pos.slice(0, 1),
      dest: nommes.destination || nommes.destinationpath || pos[chemins.length ? 0 : 1] || null,
      deplace: PS_DEPLACE.has(verbe),
      sansDossier: false,
    };
  }
  const cmd = genre === 'Cmd' && ['copy', 'move'].includes(verbe);
  if (!cmd && !['cp', 'mv'].includes(verbe)) return null;
  const pos = [];
  let dest = null;
  for (let i = 0; i < args.length; i++) {
    const x = args[i];
    if (!cmd && (x === '-t' || x === '--target-directory')) dest = args[++i] ?? null;
    else if (!cmd && x.startsWith('--target-directory=')) dest = x.slice('--target-directory='.length);
    else if (!cmd && x === '--') {
      pos.push(...args.slice(i + 1));
      break;
    } else if (cmd ? /^\/[A-Za-z?-]/.test(x) : x.startsWith('-')) continue;
    else pos.push(x);
  }
  if (dest === null) dest = pos.length > 1 ? pos.pop() : cmd ? '.' : null;
  return { sources: pos, dest, deplace: verbe === 'mv' || verbe === 'move', sansDossier: !cmd && args.some((x) => x === '-T' || x === '--no-target-directory') };
}

/**
 * Chemins (relatifs à la racine ou à un worktree) contre lesquels se juge un joker dans la cible
 * d'un verbe qui supprime ou déplace (T23, n-10 et n-11) : `rm -rf journaux/*`, `rm -rf *`,
 * `mv *.md docs/` visent ce qu'ils couvrent sans le nommer.
 */
const EXEMPLES_DOSSIERS = ['journaux', JOURNAL_GARDE, 'coordination', 'coordination/piloto.md', 'outils', 'outils/lancer.mjs', '.claude', '.claude/hooks', '.claude/hooks/garde.mjs', '.claude/agents', '.claude/agents/codo.md', '.claude/settings.json', '.claude/worktrees', '.claude/worktrees/x', 'CLAUDE.md', '.mcp.json'];

/**
 * Cible avec joker `rel` d'un verbe qui supprime ou déplace (T23) : chaque exemple qu'elle couvre
 * est jugé comme s'il était nommé : dossier (regleDossierProtege ; une boîte de coordination/
 * emporte les boîtes), journal du garde-fou, fichier du kit (fichierDuKit). Dans un worktree, seuls
 * les fichiers du kit comptent (journaux/ et coordination/ y sont des copies). Rend vrai si une
 * décision a été ajoutée à `v`.
 */
function regleJokerProtege(ctx, rel, v, comment, pointCache) {
  const wt = /^(\.claude\/worktrees\/[^/*?[{]+\/)(.*)$/.exec(rel);
  const prefixe = wt ? wt[1] : '';
  const re = globVersRegex(wt ? wt[2] : rel, pointCache);
  for (const ex of EXEMPLES_DOSSIERS) {
    if (!re.test(ex) || (wt && /^(journaux|coordination)(\/|$)/.test(ex))) continue;
    if (/^coordination\//.test(ex)) return regleDossierProtege(ctx, 'coordination', v, comment);
    if (regleDossierProtege(ctx, prefixe + ex, v, comment)) return true;
    if (ex === JOURNAL_GARDE) {
      if (ctx.principal) v.ajouter('ask', "Modification du journal du garde-fou (journaux/garde-fou.md) : accord de Fef requis. Le garde-fou y écrit seul ; une copie permet de voir une altération.");
      else v.ajouter('deny', "Écriture refusée : journaux/garde-fou.md est tenu par le garde-fou seul. Signale un refus à Piloto dans coordination/piloto.md.");
      return true;
    }
    if (fichierDuKit(ctx, prefixe + ex, v)) return true;
  }
  return false;
}

/** Cmdlets qui définissent un alias (N-05), et celles qui en posent un par le lecteur alias:. */
const ALIAS_PS = new Set(['set-alias', 'sal', 'new-alias', 'nal']);
const ITEM_PS = new Set(['set-item', 'si', 'new-item', 'ni']);

/**
 * Alias PowerShell défini par une commande (T23, N-05 ; revue de Securo du lot B) :
 * `Set-Alias|sal|New-Alias|nal [-Name] g [-Value] git`, `Set-Item|New-Item alias:g
 * [-Value] git` (`-Path alias:\g`, `-Path alias: -Name g`). Rend { nom, cible } (cible
 * null si elle n'est pas écrite en clair), { illisible: true } si le nom ne se lit pas
 * ou si les alias viennent d'un fichier (Import-Alias), null si la commande ne
 * définit pas d'alias. `e` : mots de la commande effective, développés.
 */
function definitionAliasPS(e) {
  const verbe = nomVerbe(e[0] || '');
  if (verbe === 'import-alias' || verbe === 'ipal') return { illisible: true };
  const alias = ALIAS_PS.has(verbe);
  if (!alias && !ITEM_PS.has(verbe)) return null;
  const params = alias ? ['name', 'value', 'description', 'option', 'scope'] : ['path', 'literalpath', 'name', 'value', 'itemtype', 'type', 'credential', 'filter', 'include', 'exclude'];
  const nommes = {};
  const pos = [];
  for (let i = 1; i < e.length; i++) {
    const r = /^-([A-Za-z]+)(?::(.*))?$/s.exec(e[i]);
    if (!r) {
      pos.push(e[i]);
      continue;
    }
    const n = r[1].toLowerCase();
    const nom = n === 'lp' ? 'literalpath' : params.find((p) => p.startsWith(n));
    if (nom) nommes[nom] = r[2] ? r[2] : e[++i]; // sinon interrupteur (-Force, -PassThru, -WhatIf…)
  }
  let nom;
  if (alias) nom = nommes.name ?? pos.shift();
  else {
    const chemin = nommes.path ?? nommes.literalpath ?? pos.shift() ?? '';
    const m = /^(?:Microsoft\.PowerShell\.Core\\)?alias::?[\\/]?(.*)$/i.exec(chemin);
    if (!m) return null;
    nom = m[1] || nommes.name;
  }
  const cible = nommes.value ?? pos.shift();
  const clair = (x) => typeof x === 'string' && x !== '' && !/[$@()`{}%]/.test(x) && !variableRestante(x);
  if (!clair(nom)) return { illisible: true };
  return { nom: nom.toLowerCase(), cible: clair(cible) ? cible : null };
}

/** Cmdlets PowerShell qui lancent un programme ou un bloc de script. */
const LANCEURS_PS = new Set(['start-process', 'saps', 'start', 'start-job', 'sajb', 'start-threadjob', 'invoke-command', 'icm']);
/** Paramètres sans valeur de ces cmdlets (tous les autres en prennent une). */
const INTERRUPTEURS_PS = new Set(['nonewwindow', 'wait', 'passthru', 'usenewenvironment', 'asjob', 'loaduserprofile', 'hidecomputername', 'noprofile', 'whatif', 'confirm', 'runas32', 'enablenetworkaccess', 'indisconnectedsession', 'noexit']);

/**
 * Commande lancée par Start-Process, Invoke-Command, Start-Job… : le bloc
 * { … } s'il y en a un, sinon le programme (-FilePath ou premier positionnel)
 * suivi de -ArgumentList (découpé sur les virgules et les blancs).
 */
function lancementPowerShell(m) {
  const bloc = /\{([\s\S]*)\}/.exec(m.join(' '));
  if (bloc) return { commande: bloc[1].trim(), outil: 'PowerShell' };
  let programme = null;
  const args = [];
  for (let i = 1; i < m.length; i++) {
    const p = /^-([A-Za-z][A-Za-z0-9]*)(?::(.*))?$/.exec(m[i]);
    if (p) {
      const nom = p[1].toLowerCase();
      if (INTERRUPTEURS_PS.has(nom)) continue;
      const valeur = p[2] ?? m[++i] ?? '';
      if (['filepath', 'path', 'pspath'].includes(nom)) programme = valeur;
      else if (['argumentlist', 'args'].includes(nom)) args.push(valeur);
    } else if (programme === null) programme = m[i];
    else args.push(m[i]);
  }
  if (!programme) return null;
  return { commande: [programme, ...args.flatMap((a) => a.split(/[,\s]+/))].filter(Boolean).join(' '), outil: 'PowerShell' };
}

/** Commandes encodées ou construites à l'exécution : illisibles pour le garde-fou. */
// R-GARDE-35 : un bloc de script construit depuis une chaîne ([scriptblock]::Create, InvokeScript, NewScriptBlock) aussi.
const OPAQUE = /FromBase64String|\bbase64\s+(-d|-D|--decode)\b|\b(Invoke-Expression|iex)\b|\[scriptblock\]::Create\b|\bInvokeScript\b|\bNewScriptBlock\b/i;

/**
 * Refus des chemins calculés (CHEMIN_CALCULE) et des commandes encodées
 * (OPAQUE, powershell -EncodedCommand) dans `texte` : un segment privé de ses
 * mots-données (R-GARDE-24 : « retire Invoke-Expression » dans un message,
 * « homedir » dans un motif de grep ne sont pas lus), ou un texte entier qui
 * n'est pas lu par un shell.
 */
function calculeOuEncode(texte, v) {
  if (CHEMIN_CALCULE.test(texte)) {
    v.ajouter('deny', 'Commande refusée : elle calcule un chemin (dossier personnel, variable d\'environnement) que le garde-fou ne peut pas contrôler. Écris le chemin en clair, dans le projet.');
  }
  if (OPAQUE.test(texte) || (/\b(powershell|pwsh)\b/i.test(texte) && /\s-(e|ec|enc|encodedcommand)\s/i.test(texte))) {
    v.ajouter('deny', 'Commande refusée : elle est encodée ou construite à l\'exécution (base64, Invoke-Expression, -EncodedCommand), le garde-fou ne peut pas la lire. Écris la commande en clair.');
  }
}

/** Paramètres de powershell.exe et pwsh (R-GARDE-35), et leurs alias. */
const PARAMS_POWERSHELL = ['command', 'file', 'encodedcommand', 'executionpolicy', 'windowstyle', 'version', 'psconsolefile', 'inputformat', 'outputformat', 'configurationname', 'workingdirectory', 'custompipename', 'settingsfile', 'encodedarguments', 'noprofile', 'nologo', 'noninteractive', 'noexit', 'sta', 'mta', 'login', 'interactive', 'help'];
const ALIAS_POWERSHELL = { c: 'command', f: 'file', e: 'encodedcommand', ec: 'encodedcommand', enc: 'encodedcommand', ep: 'executionpolicy', ex: 'executionpolicy', exec: 'executionpolicy', w: 'windowstyle', v: 'version', wd: 'workingdirectory', nop: 'noprofile', noni: 'noninteractive', l: 'login', i: 'interactive', o: 'outputformat', of: 'outputformat', if: 'inputformat', config: 'configurationname' };
const PARAMS_POWERSHELL_A_VALEUR = new Set(['executionpolicy', 'windowstyle', 'version', 'psconsolefile', 'inputformat', 'outputformat', 'configurationname', 'workingdirectory', 'custompipename', 'settingsfile', 'encodedarguments', 'encodedcommand']);

/**
 * Ce que lance `powershell` ou `pwsh` (mots de la commande effective) : { commande }
 * (-Command, ou premier positionnel de powershell.exe), { fichier, args } (-File, ou
 * premier positionnel de pwsh), { entree: true } (`-Command -`, `-File -`, `-`, ou
 * rien : il lit son entrée), {} (-EncodedCommand : refusé par OPAQUE). Pourquoi :
 * `powershell "New-Item ..\x"` (positionnel) passait sans examen (19/A9). Les
 * paramètres s'abrègent (`-NoP`, `-ExecutionP`) ; ceux qui prennent une valeur la sautent.
 */
function lecturePowerShell(m) {
  const pwsh = nomVerbe(m[0]) === 'pwsh';
  for (let i = 1; i < m.length; i++) {
    const r = /^--?([A-Za-z]+)(:.*)?$/.exec(m[i]);
    if (!r) {
      if (m[i] === '-') return { entree: true };
      return pwsh ? { fichier: m[i], args: m.slice(i + 1) } : { commande: m.slice(i).join(' ') };
    }
    const n = r[1].toLowerCase();
    const o = ALIAS_POWERSHELL[n] || PARAMS_POWERSHELL.find((p) => p.startsWith(n)) || null;
    if (o === 'command') {
      const reste = m.slice(i + 1);
      return !reste.length || (reste.length === 1 && reste[0] === '-') ? { entree: true } : { commande: reste.join(' ') };
    }
    if (o === 'file') return !m[i + 1] || m[i + 1] === '-' ? { entree: true } : { fichier: m[i + 1], args: m.slice(i + 2) };
    if (o === 'encodedcommand') return {};
    if (PARAMS_POWERSHELL_A_VALEUR.has(o) && !r[2]) i++;
  }
  return { entree: true };
}

/**
 * Commande passée à un shell imbriqué : { commande, outil } ou null.
 * bash/sh/zsh -c "…", powershell/pwsh -Command "…", cmd /c …, eval "…",
 * Start-Process / Invoke-Command / Start-Job (voir lancementPowerShell).
 * Les lanceurs (env, timeout, xargs, find -exec…) sont sautés.
 */
function commandeImbriquee(motsBruts, outil) {
  const m = commandeEffective(motsBruts).mots;
  if (!m.length) return null;
  const verbe = nomVerbe(m[0]);
  if (LANCEURS_PS.has(verbe) && (outil === 'PowerShell' || verbe !== 'start')) return lancementPowerShell(m);
  const reste = (i) => (i === -1 || i + 1 >= m.length ? null : m.slice(i + 1).join(' '));
  // git-bash.exe -c (R-GARDE-35) : un bash, comme bash.exe appelé par son chemin.
  if (['bash', 'sh', 'zsh', 'dash', 'ksh', 'mksh', 'ash', 'git-bash'].includes(verbe)) {
    const c = reste(m.findIndex((x, i) => i > 0 && /^-[a-z]*c[a-z]*$/i.test(x)));
    return c && { commande: c, outil: 'Bash' };
  }
  if (['powershell', 'pwsh'].includes(verbe)) {
    const c = lecturePowerShell(m).commande;
    return c ? { commande: c, outil: 'PowerShell' } : null;
  }
  if (verbe === 'cmd') {
    // « //c » : forme de Git Bash (qui convertirait « /c » en chemin) ; même effet (P1, R-GARDE-35).
    const c = reste(m.findIndex((x, i) => i > 0 && /^\/\/?[ck]$/i.test(x)));
    return c && { commande: c, outil: 'Cmd', cmd: true };
  }
  if (verbe === 'eval') return m.length > 1 ? { commande: m.slice(1).join(' '), outil: 'Bash' } : null;
  // git qui lance une commande (G-07 de la revue du lot A) : `git bisect run …`, `git submodule foreach …`.
  const parGit = commandeLanceeParGit(m);
  return parGit === null ? null : { commande: parGit, outil: 'Bash' };
}

/** Extensions des scripts que le garde-fou sait lire comme des commandes. */
const SCRIPT_SHELL = /\.(sh|bash|zsh|ps1|psm1|cmd|bat)$/i;

/** Shells dont un fichier peut être le script. */
const SHELLS_SCRIPT = new Set(['bash', 'sh', 'zsh', 'dash', 'ksh', 'mksh', 'ash', 'git-bash']);
/** Options de ces shells qui prennent une valeur. */
const OPTIONS_A_VALEUR_SHELL = new Set(['-o', '+o', '-O', '+O', '--rcfile', '--init-file']);
/** Shebang d'un script shell (« #!/bin/sh », « #! /usr/bin/env -S bash »…). */
const SHEBANG_SHELL = /^#!\s*\S*\/(env\s+(-\S+\s+)*)?(ba|z|da|k|mk|a)?sh\b/;

/**
 * Numéro du descripteur que désigne un chemin de périphérique (`/dev/stdin` :
 * 0, `/dev/fd/N`, `/proc/self/fd/N`, `/proc/$$/fd/N`), ou null.
 */
function descripteurLu(x) {
  if (!x) return null;
  if (/^\/dev\/stdin$/.test(x)) return '0';
  const r = /^(?:\/dev\/fd|\/proc\/(?:self|\$\$|\d+)\/fd)\/(\d+)$/.exec(x);
  return r ? r[1] : null;
}

/**
 * Script lu par un shell (bash, source, .) sur le descripteur `fd` (N-04 de la
 * revue du lot B : `source /dev/stdin <<< "git push"` passait) : comme un shell
 * qui lit son entrée. Chaîne `<<<` ou fichier `<` sur ce descripteur ; sur
 * l'entrée standard sans redirection, le tube qui précède (vu par l'appelant) ;
 * sur un autre descripteur sans redirection : illisible ({ illisible: true }).
 * Le corps d'un heredoc donné à ce descripteur est examiné à part.
 */
function scriptDuDescripteur(fd, redirections) {
  const sur = redirections.filter((r) => (r.fd ?? '0') === fd);
  const chaine = sur.filter((r) => r.op === '<<<').at(-1);
  if (chaine) return { chaine: chaine.cible };
  const fichier = sur.filter((r) => r.op === '<' || r.op === '<>').at(-1);
  if (fichier) return { chemin: fichier.cible, outil: 'Bash', entree: true };
  if (sur.some((r) => r.op === '<<' || r.op === '<<-')) return null;
  return fd === '0' ? { entreeStandard: true, outilEntree: 'Bash' } : { illisible: true };
}

/** Le dernier tube avant le segment `n` le nourrit-il ? Oui s'il y mène, ou s'il mène à un groupe, un test ou une boucle. */
function nourriParTube(commande, segs, n) {
  const p = segs.slice(0, n + 1).findLastIndex((y) => y.avant === '|');
  return p !== -1 && (p === n || /^\s*(if|while|until|for|case|\{|\()/.test(segs[p].texte) || /\|\s*\(/.test(commande.slice(segs[p - 1]?.fin ?? 0, segs[p].debut + 1)));
}
/** Groupe, sous-shell ou boucle qui reçoit un fichier : ce qu'il contient lit cette entrée. */
const ENTREE_DU_GROUPE = /(?:[})]|\b(?:done|fi|esac))\s*<(?!\()/;
/**
 * python ou node sans fichier ni code, et rien sur son entrée : il attend un programme qui ne viendra pas (ClaudeUI,
 * 2026-12-24 : 1 h 38). Une option inconnue vaut « il a de quoi faire » : on ne refuse que ce qui bloque à coup sûr.
 */
function attendUnProgramme(motsBruts, redirections) {
  const [verbe, ...args] = commandeEffective(motsBruts).mots;
  const python = /^(python(\d+(\.\d+)*)?|py)$/.test(nomVerbe(verbe || ''));
  if ((!python && nomVerbe(verbe || '') !== 'node') || redirections.some((r) => r.op.startsWith('<') && (r.fd === null || r.fd === undefined || r.fd === '0'))) return false;
  for (const x of args) {
    if (x === '-') return true;
    if (!(python && /^-([uqBEsSOIbd]+|[23](\.\d+)?)$/.test(x))) return false;
  }
  return true;
}

/**
 * Script shell lancé par un segment, ou null (`args` : ses arguments, quand
 * ils sont écrits, pour connaître $1, $2… dans le script) :
 *   - { chemin, outil, args } : bash|sh|zsh|dash|ksh|mksh|ash <fichier> (options et
 *     leurs valeurs sautées), `bash -s < f` et `bash < f`, source|. <fichier>,
 *     pwsh|powershell -File <fichier>, fichier lancé par son extension (x.sh,
 *     x.ps1, x.bat) ;
 *   - { chemin, outil, shebang: true } : tout autre chemin lancé (.tmp/s,
 *     ./outil) : examiné s'il est sans shebang ou si son shebang est un shell ;
 *   - { entreeStandard: true, outilEntree } : shell sans script ni -c, qui lit son
 *     entrée (d'un tube, à voir par l'appelant) ; bash, powershell, pwsh ou cmd
 *     (R-GARDE-35 : `Get-Content f | powershell -Command -`, `type f | cmd`) ;
 *   - `entree: true` sur { chemin } : le fichier est lu sur l'entrée (`bash < f`,
 *     `cmd < f`) ; s'il n'est pas lisible, l'appelant refuse ;
 *   - { chaine } : `bash <<< "…"` ; { substitution: true } : `bash <(…)`,
 *     `source <(…)`.
 * `motsBruts` : mots sans redirections ; `redirections` : celles du segment
 * (lireCommande) : `< fichier` et `<<< chaîne` y sont lus.
 */
function scriptLance(motsBruts, redirections = []) {
  const m = commandeEffective(motsBruts).mots;
  if (!m.length) return null;
  const verbe = nomVerbe(m[0]);
  // Lu avec les règles de son interpréteur : PowerShell, cmd.exe (.bat, .cmd) ou bash (M-01).
  const outilDe = (f) => (/\.(ps1|psm1)$/i.test(f) ? 'PowerShell' : /\.(bat|cmd)$/i.test(f) ? 'Cmd' : 'Bash');
  if (SHELLS_SCRIPT.has(verbe)) {
    const chaine = redirections.find((r) => r.op === '<<<');
    if (chaine) return { chaine: chaine.cible };
    const entree = redirections.filter((r) => r.op === '<' && (r.fd === null || r.fd === '0')).at(-1)?.cible || null;
    let lireEntree = false;
    for (let i = 1; i < m.length; i++) {
      const x = m[i];
      if (/^[<>=]\(/.test(x)) return { substitution: true };
      if (OPTIONS_A_VALEUR_SHELL.has(x)) {
        i++;
        continue;
      }
      if (/^-[a-zA-Z]*c[a-zA-Z]*$/.test(x)) return null; // bash -c : commande imbriquée
      if (x === '-' || /^-[a-zA-Z]*s[a-zA-Z]*$/.test(x)) {
        lireEntree = true;
        continue;
      }
      if (/^[-+]./.test(x)) continue;
      if (lireEntree) break; // arguments du script lu sur l'entrée
      const fd = descripteurLu(x);
      if (fd !== null) return scriptDuDescripteur(fd, redirections);
      return { chemin: x, outil: outilDe(x), args: m.slice(i + 1) };
    }
    return entree ? { chemin: entree, outil: 'Bash', entree: true } : { entreeStandard: true, outilEntree: 'Bash' };
  }
  if (verbe === 'source' || verbe === '.') {
    if (/^[<>=]\(/.test(m[1] || '')) return { substitution: true }; // source <(…) (19/B8)
    // source /dev/stdin, /dev/fd/N, /proc/self/fd/N : le script est ce que lit ce descripteur (N-04).
    const fd = descripteurLu(m[1]);
    if (fd !== null) return scriptDuDescripteur(fd, redirections);
    return m[1] ? { chemin: m[1], outil: outilDe(m[1]), args: m.slice(2) } : null;
  }
  // powershell, pwsh et cmd sans commande lisent leur entrée (R-GARDE-35) : un fichier (`< f`) ou un tube.
  const entree = redirections.filter((r) => r.op === '<' && (r.fd === null || r.fd === '0')).at(-1)?.cible || null;
  if (verbe === 'pwsh' || verbe === 'powershell') {
    const l = lecturePowerShell(m);
    if (l.fichier) return { chemin: l.fichier, outil: 'PowerShell', args: l.args };
    if (!l.entree) return null;
    return entree ? { chemin: entree, outil: 'PowerShell', entree: true } : { entreeStandard: true, outilEntree: 'PowerShell' };
  }
  if (verbe === 'cmd' && !m.some((x, i) => i > 0 && /^\/\/?[ck]$/i.test(x))) {
    return entree ? { chemin: entree, outil: 'Cmd', entree: true } : { entreeStandard: true, outilEntree: 'Cmd' };
  }
  if (SCRIPT_SHELL.test(m[0])) return { chemin: m[0], outil: outilDe(m[0]), args: m.slice(1) };
  // Programme lancé par son chemin (.tmp/s, ./outil) : sans shebang, bash
  // l'exécute comme un script ; avec, seulement si c'est un shell.
  if (/[\\/]/.test(m[0])) return { chemin: m[0], outil: 'Bash', shebang: true, args: m.slice(1) };
  return null;
}

/**
 * Installations qui écrivent hors du projet (R-GARDE-14, Q3 de Fef) : npm, pnpm
 * et yarn globaux, `npm link` sans argument, pip hors de l'environnement du
 * projet (`pip install` par le Python du système, `--user`, `--prefix`).
 */
function installations(ctx, m, cwd, v) {
  const verbe = nomVerbe(m[0]);
  const args = m.slice(1);
  const global = args.some((x) => x === '-g' || x === '--global' || x === '--location=global' || /^(-g|--global)=(true|1|yes)$/i.test(x));
  if (['npm', 'pnpm'].includes(verbe)) {
    const sous = args.find((x) => !x.startsWith('-'));
    if ((global && ['install', 'i', 'add', 'link', 'ln', 'uninstall', 'remove', 'rm', 'un', 'update', 'up', 'upgrade'].includes(sous)) || (['link', 'ln'].includes(sous) && args.filter((x) => !x.startsWith('-')).length === 1)) {
      v.ajouter('deny', 'Installation globale refusée : elle écrit hors du projet (npm global, npm link). Installe dans le projet (npm install sans -g) et lance le programme par npx.');
    }
  }
  if (verbe === 'yarn' && args[0] === 'global') v.ajouter('deny', 'Installation globale refusée : elle écrit hors du projet (npm global, npm link). Installe dans le projet (npm install sans -g) et lance le programme par npx.');
  // R-GARDE-45 : outils installés dans le dossier personnel (pipx, uv tool, cargo install, go install).
  const sous = args.find((x) => !x.startsWith('-'));
  if (
    (verbe === 'pipx' && ['install', 'inject', 'upgrade', 'upgrade-all', 'reinstall', 'reinstall-all', 'ensurepath'].includes(sous)) ||
    (verbe === 'uv' && args[0] === 'tool' && ['install', 'upgrade'].includes(args[1])) ||
    (['cargo', 'go'].includes(verbe) && sous === 'install')
  ) {
    v.ajouter('deny', "Installation hors du projet refusée (pipx, uv tool, cargo install, go install) : elle écrit dans le dossier personnel. Installe dans le projet (environnement .venv, node_modules), ou écris à Piloto si l'outil manque.");
  }
  if (verbe === 'uv' && args[0] === 'pip' && args.includes('install') && args.some((x) => x === '--system' || x === '--break-system-packages')) {
    v.ajouter('deny', "uv pip install --system refusé : il écrit dans le Python du système. Utilise l'environnement du projet : uv venv, puis uv pip install … (sans --system).");
  }
  // pip, pip3, pip3.12 ; `-m pip` cherché parmi les options de l'interpréteur (`py -3 -m pip`, `python -I -m pip`).
  let pip = /^pip(\d+(\.\d+)*)?$/.test(verbe) ? 0 : -1;
  if (/^(python(\d+(\.\d+)*)?|py)$/.test(verbe)) {
    for (let i = 0; i < args.length; i++) {
      const x = args[i];
      if (x === '-m') {
        if (/^pip(\d+(\.\d+)*)?$/.test(args[i + 1] || '')) pip = i + 2;
        break;
      }
      if (/^-mpip(\d+(\.\d+)*)?$/.test(x)) {
        pip = i + 1;
        break;
      }
      if (!x.startsWith('-') || /^-[cm]/.test(x)) break; // script ou code : pas pip
      if (/^-[XW]$/.test(x)) i++;
    }
  }
  if (pip === -1 || !args.slice(pip).includes('install')) return;
  if (args.some((x) => x === '--user' || x === '--prefix' || x.startsWith('--prefix=') || x === '--root' || x.startsWith('--root='))) {
    v.ajouter('deny', 'pip install --user / --prefix / --root refusé : il écrit hors du projet. Utilise l\'environnement du projet : python -m venv .venv, puis .venv/Scripts/python -m pip install … (.venv/bin/python sous Linux et macOS).');
  } else if (!/[\\/]/.test(m[0]) || !dedans(resoudre(m[0], cwd), ctx.racine)) {
    // Seul un interpréteur appelé par son chemin dans le projet (.venv/Scripts/python) est celui de l'environnement du projet.
    v.ajouter('deny', 'pip install refusé hors de l\'environnement du projet : il écrirait dans le Python du système. Crée ou utilise l\'environnement du projet : python -m venv .venv, puis .venv/Scripts/python -m pip install … (.venv/bin/python sous Linux et macOS).');
  }
}

/** Sortes d'élément de New-Item qui créent un lien. */
const TYPES_LIEN = /^(junction|symboliclink|hardlink)$/i;

/**
 * La commande crée-t-elle un lien (R-GARDE-27) ? `m` : mots de la commande
 * effective (lanceurs retirés) ; `lus` : mots du segment hors mots-données.
 *   - `ln` sous toutes ses formes (lien dur sans -s), `cp -l`, `cp -s`,
 *     `cp --link`, `cp --symbolic-link` ;
 *   - `mklink` (fichier, /D, /J, /H), `junction`, `linkd`, `fsutil hardlink create` ;
 *   - `New-Item`/`ni` dont le type (-ItemType, -Type, collé ou non) est
 *     Junction, SymbolicLink ou HardLink ;
 *   - `[IO.File]::CreateSymbolicLink`, `CreateHardLink` (.NET, PowerShell).
 * Pourquoi : une jonction posée dans le projet fait pointer un chemin permis
 * vers ailleurs (F-02) ; le chemin réel (R-GARDE-26) rattrape les jonctions et
 * les liens symboliques, pas un lien dur, d'où le refus à la création.
 */
function creeUnLien(m, lus) {
  if (!m.length) return false;
  const verbe = nomVerbe(m[0]);
  const args = m.slice(1);
  if (['ln', 'mklink', 'junction', 'junction64', 'linkd'].includes(verbe)) return true;
  if (verbe === 'cp' && args.some((x) => x === '--link' || x === '--symbolic-link' || /^-[A-Za-z]*[ls][A-Za-z]*$/.test(x))) return true;
  if (verbe === 'fsutil' && /^hardlink$/i.test(args[0] || '')) return true;
  if (['new-item', 'ni'].includes(verbe) && args.some((x) => TYPES_LIEN.test(x.replace(/^-[A-Za-z]*:/, '')))) return true;
  return lus.some((x) => /\]::Create(Symbolic|Hard)Link\b/i.test(x));
}

/** Chemin du registre en PowerShell : lecteurs HKCU:, HKLM:, HKCR:, HKU:, HKCC: ou fournisseur Registry::. */
const CHEMIN_REGISTRE = /^(HKCU|HKLM|HKCR|HKU|HKCC):|^(Microsoft\.PowerShell\.Core\\)?Registry::/i;
/** Cmdlets `*-Item*` qui écrivent (et leurs alias) : sur un chemin du registre, c'est une persistance. */
const PS_ECRIT_ITEM = new Set([
  'set-item', 'si', 'new-item', 'ni', 'remove-item', 'ri', 'del', 'erase', 'rd', 'rmdir', 'rm', 'clear-item', 'cli',
  'copy-item', 'cpi', 'copy', 'cp', 'move-item', 'mi', 'move', 'mv', 'rename-item', 'rni', 'ren',
  'set-itemproperty', 'sp', 'new-itemproperty', 'remove-itemproperty', 'rp', 'clear-itemproperty', 'clp',
  'rename-itemproperty', 'rnp', 'copy-itemproperty', 'cpp', 'move-itemproperty', 'mp',
]);

/**
 * La commande pose-t-elle une persistance hors du projet (R-GARDE-34) ?
 * Rend sa nature (« registre », « tâche planifiée », « service », « variable
 * d'environnement permanente », « stratégie d'exécution ») ou null.
 * `m` : mots de la commande effective (lanceurs retirés) ; `outil` : Bash,
 * PowerShell ou Cmd. Pourquoi : ces écritures survivent à la session et ne
 * touchent aucun fichier du projet ; le contrôle des cibles ne les voit pas.
 *   - registre : `reg add|delete|import|copy|restore|load`, `*-Item*` qui
 *     écrit sur HKCU:, HKLM:, HKCR:, HKU:, HKCC: ou Registry:: ; `regedit`,
 *     `regini` avec arguments ; `[Microsoft.Win32.Registry]::` sauf GetValue ;
 *   - tâches : `schtasks /create|//create|-create` (et change, run, delete),
 *     `Register-`, `Set-`, `Start-`, `Unregister-ScheduledTask`, tâches
 *     planifiées de PowerShell (`*-ScheduledJob`, `*-JobTrigger`), `at` avec
 *     arguments, `crontab` (sauf `-l`, qui lit) ;
 *   - services : `sc [\\hôte] create|config|delete` (en PowerShell, `sc` est
 *     Set-Content : seul `sc.exe` compte), `New-`, `Set-`, `Remove-Service` ;
 *   - `setx`, `Set-ExecutionPolicy` (sauf `-Scope Process`, qui ne dure que
 *     le temps du processus).
 */
function persistance(m, outil) {
  if (!m.length) return null;
  const verbe = nomVerbe(m[0]);
  const args = m.slice(1);
  const sous = (args[0] || '').toLowerCase();
  if (verbe === 'reg' && ['add', 'delete', 'import', 'copy', 'restore', 'load'].includes(sous)) return 'registre';
  if (outil === 'PowerShell' && PS_ECRIT_ITEM.has(verbe) && args.some((x) => CHEMIN_REGISTRE.test(x.replace(/^-[A-Za-z]+:/, '')))) return 'registre';
  // G-15 : regedit (import d'un .reg, /s silencieux), regini ; registre par .NET (toute méthode sauf GetValue).
  if (['regedit', 'regedt32', 'regini'].includes(verbe) && args.length) return 'registre';
  if (outil === 'PowerShell' && m.some((x) => /\[(Microsoft\.Win32\.)?Registry(Key)?\]::(?!GetValue\b)\w/i.test(x))) return 'registre';
  // `//create` : forme écrite dans Git Bash, où `/create` seul serait converti en chemin (G-15).
  if (verbe === 'schtasks' && args.some((x) => /^(\/\/?|-)(create|change|run|delete)$/i.test(x))) return 'tâche planifiée';
  if (['register-scheduledtask', 'set-scheduledtask', 'start-scheduledtask', 'unregister-scheduledtask', 'enable-scheduledtask', 'register-scheduledjob', 'set-scheduledjob', 'unregister-scheduledjob', 'enable-scheduledjob', 'add-jobtrigger', 'set-jobtrigger', 'enable-jobtrigger'].includes(verbe)) return 'tâche planifiée';
  if (verbe === 'at' && args.length) return 'tâche planifiée';
  if (verbe === 'crontab' && !(args.length === 1 && args[0] === '-l')) return 'tâche planifiée';
  // `sc \\hôte create` : le nom d'hôte précède la sous-commande (G-15).
  const sousSc = /^\\/.test(sous) ? (args[1] || '').toLowerCase() : sous;
  if (verbe === 'sc' && (outil !== 'PowerShell' || /\.exe$/i.test(m[0])) && ['create', 'config', 'delete'].includes(sousSc)) return 'service';
  if (['new-service', 'set-service', 'remove-service'].includes(verbe)) return 'service';
  if (verbe === 'setx') return "variable d'environnement permanente";
  if (verbe === 'set-executionpolicy') {
    const i = args.findIndex((x) => /^-scope(:|$)/i.test(x));
    const portee = i === -1 ? '' : /:/.test(args[i]) ? args[i].split(':')[1] : args[i + 1] || '';
    if (!/^process$/i.test(portee)) return "stratégie d'exécution";
  }
  return null;
}

/** Programmes qui recopient un fichier sur leur sortie (source d'un tube vers un shell). */
const RECOPIENT = new Set(['cat', 'type', 'get-content', 'gc']);

/** Nom de l'outil d'ajout au journal central (T18), réservé à Piloto. */
const OUTIL_JOURNAL = 'journal-global.mjs';

/** Accolades de bash développées (`a{b,c}d` → `abd`, `acd`), au plus 64 mots ; le mot tel quel sinon. */
function accolades(mot) {
  let prof = 0;
  let debut = -1;
  let virgule = false;
  for (let i = 0; i < mot.length; i++) {
    const c = mot[i];
    if (c === '\\') i++;
    else if (c === '{') {
      if (prof++ === 0) {
        debut = i;
        virgule = false;
      }
    } else if (c === '}' && prof > 0) {
      if (--prof === 0 && virgule) {
        const parts = [];
        let p = 0;
        let morceau = '';
        for (let j = debut + 1; j < i; j++) {
          const d = mot[j];
          if (d === '{') p++;
          if (d === '}') p--;
          if (d === ',' && p === 0) {
            parts.push(morceau);
            morceau = '';
          } else morceau += d;
        }
        parts.push(morceau);
        const res = parts.flatMap((x) => accolades(mot.slice(0, debut) + x + mot.slice(i + 1)));
        return res.slice(0, 64);
      }
    } else if (c === ',' && prof === 1) virgule = true;
  }
  return [mot];
}

/** Motif à jokers (`*`, `?`, `[…]`) d'un nom de fichier, en expression régulière (casse ignorée). */
function jokerVersRegex(motif) {
  let r = '';
  for (let i = 0; i < motif.length; i++) {
    const c = motif[i];
    if (c === '*') r += '.*';
    else if (c === '?') r += '.';
    else if (c === '[' && motif.indexOf(']', i + 2) !== -1) {
      const fin = motif.indexOf(']', i + 2);
      let classe = motif.slice(i + 1, fin);
      if (classe[0] === '!' || classe[0] === '^') classe = `^${classe.slice(1)}`;
      r += `[${classe.replace(/\\/g, '\\\\')}]`;
      i = fin;
    } else r += c.replace(/[.+^${}()|\\\]]/g, '\\$&');
  }
  try {
    return new RegExp(`^${r}$`, 'i');
  } catch {
    return /^/; // classe illisible : elle peut tout désigner
  }
}

/**
 * T24 : dossiers existants que désigne un chemin de dossier à jokers (« out* »,
 * « * / node_modules », sans blancs), développé sur le disque depuis `cwd`, segment par segment
 * (casse ignorée, points cachés compris : au plus large). Rend null si plus de
 * 256 dossiers seraient parcourus (le motif peut alors tout désigner).
 */
function dossiersDuMotif(dossier, cwd) {
  const segments = dossier.split(/[\\/]+/);
  const premier = segments.findIndex((x) => JOKER.test(x));
  let courants = [path.resolve(cwd, segments.slice(0, premier).join('/') || '.')];
  let vus = 0;
  for (const seg of segments.slice(premier)) {
    if (!seg || seg === '.') continue;
    if (!JOKER.test(seg)) {
      courants = courants.map((d) => path.join(d, seg));
      continue;
    }
    const re = jokerVersRegex(seg);
    const suivants = [];
    for (const d of courants) {
      let entrees = [];
      try {
        entrees = fs.readdirSync(d, { withFileTypes: true });
      } catch {
        /* dossier absent */
      }
      for (const e of entrees) {
        if (++vus > 256) return null;
        if (re.test(e.name) && (e.isDirectory() || e.isSymbolicLink())) suivants.push(path.join(d, e.name));
      }
    }
    courants = suivants;
  }
  return courants;
}

/**
 * T19 (N-02 de la revue de Securo du 2026-12-21) : le mot (déjà développé, sans
 * blanc) peut-il désigner l'outil du journal central ? Nom écrit en clair ;
 * accolades de bash développées ; jokers (`?`, `*`, `[…]`) développés sur le
 * disque, depuis le dossier courant (un joker dans le dossier : il suffit que
 * le nom puisse désigner l'outil) ; chemin existant dont le nom réel est celui
 * de l'outil (nom court `JOURNA~1.MJS`, lien). Rend 'nom' (désigné sans
 * joker), 'joker' (désigné par un joker qui ne désigne que lui, ou un dossier
 * trop grand pour être parcouru), 'large' (désigné par un joker qui désigne
 * aussi d'autres fichiers, T25a) ou null.
 */
function designeOutilJournal(mot, genre, cwd) {
  if (/\s/.test(mot) || mot.length > 400) return null;
  let parJoker = false;
  let parLarge = false;
  for (const forme of genre === 'Bash' ? accolades(mot) : [mot]) {
    if (/journal-global\.mjs$/i.test(forme)) return 'nom';
    const coupe = Math.max(forme.lastIndexOf('/'), forme.lastIndexOf('\\'));
    const nom = forme.slice(coupe + 1);
    const dossier = coupe === -1 ? '.' : forme.slice(0, coupe + 1) || '/';
    if (JOKER.test(nom)) {
      const re = jokerVersRegex(nom);
      if (!re.test(OUTIL_JOURNAL)) continue;
      // T24 : un dossier à jokers est développé sur le disque (`*/node_modules/*` de find ne désigne
      // pas outils/) ; trop de dossiers à parcourir : il peut désigner l'outil.
      const dossiers = JOKER.test(dossier) ? dossiersDuMotif(dossier, cwd) : [path.resolve(cwd, dossier)];
      if (dossiers === null) parJoker = true;
      else {
        for (const d of dossiers) {
          try {
            const designes = fs.readdirSync(d).filter((e) => re.test(e));
            if (designes.some((e) => e.toLowerCase() === OUTIL_JOURNAL)) {
              // T25a (C-03) : un joker qui désigne aussi d'autres fichiers (`outils/*.mjs`) est large ;
              // un joker qui ne désigne que l'outil (`journal-g*`) le vise.
              if (designes.length > 1) parLarge = true;
              else parJoker = true;
            }
          } catch {
            /* dossier absent : le joker ne désigne rien */
          }
        }
      }
    } else if (!JOKER.test(dossier) && nom) {
      try {
        if (path.basename(fs.realpathSync.native(path.resolve(cwd, forme))).toLowerCase() === OUTIL_JOURNAL) return 'nom';
      } catch {
        /* absent */
      }
    }
  }
  return parJoker ? 'joker' : parLarge ? 'large' : null;
}

/** Tout le tube après le segment `n` n'est-il fait que de filtres qui affichent (lecteurAdmis) ? Dans un groupe, `{ …; } | sh`, on ne sait pas : non. */
function tubeDeLecture(segs, n, commande, genre) {
  if (genre !== 'Bash' || /[(){}`]/.test(commande.replace(/"[^"$\\`]*"|'[^']*'/g, 'Q'))) return false;
  for (let k = n + 1; segs[k]?.avant === '|'; k++) {
    const [programme, ...options] = segs[k].mots.map((w) => w.texte);
    if (!['head', 'tail', 'wc', 'cat', 'grep', 'cut', 'sort', 'uniq', 'fold'].includes(programme) || !lecteurAdmis(programme, options)) return false;
  }
  return true;
}

/** Verbes de copie (T25a) : copier l'outil du journal central par un joker large ne le lance pas. */
const COPIES = new Set(['cp', 'copy', 'copy-item', 'cpi']);

/**
 * T25a : le script `forme` est-il désigné par un joker dans un dossier où un segment
 * précédent de la commande a écrit (`ecrits`, R-GARDE-36) ? Le disque ne montre pas
 * encore ce que le joker désignera au lancement (`cp outils/*.mjs .tmp/o/ && node .tmp/o/j*`).
 */
function jokerSurEcrits(forme, cwd, genre, ecrits) {
  if (!ecrits.size || !JOKER.test(forme)) return false;
  const segments = forme.split(/[\\/]+/);
  const iJoker = segments.findIndex((x) => JOKER.test(x));
  const base = cle(resoudre(segments.slice(0, iJoker).join('/') || '.', cwd, genre));
  // Joker dans le nom seul : il ne désigne que des fichiers du dossier lui-même (copie vers ce
  // dossier, ou fichier écrit dedans). Joker dans un dossier : tout ce qui est écrit sous la base.
  if (iJoker === segments.length - 1) return [...ecrits].some((w) => w === base || cle(path.dirname(w)) === base);
  return [...ecrits].some((w) => dedans(w, base));
}

/** Interpréteurs JavaScript qui lancent un script donné en argument (T19). */
const LANCEURS_JS = new Set(['node', 'nodejs', 'bun', 'deno']);
/** Options de node sans script (code donné en ligne) et options suivies d'une valeur. */
const JS_SANS_SCRIPT = new Set(['-e', '--eval', '-p', '--print', '-pe', '-i', '--interactive', '-v', '--version', '-h', '--help', '-c', '--check', '-']);
const JS_AVEC_VALEUR = new Set(['-r', '--require', '--import', '--loader', '--experimental-loader', '-C', '--conditions', '--env-file', '--input-type', '--test-reporter', '--test-reporter-destination', '--test-name-pattern', '--inspect-port', '--title', '--stack-size', '--max-old-space-size', '--watch-path']);

/**
 * T19 (N-02) : script lancé par node (bun, deno) : le mot, ou null (code en
 * ligne, pas d'interpréteur JavaScript).
 */
function scriptJs(effective) {
  if (!LANCEURS_JS.has(nomVerbe(effective[0] || ''))) return null;
  for (let i = 1; i < effective.length; i++) {
    const x = effective[i];
    if (x.startsWith('-')) {
      if (JS_SANS_SCRIPT.has(x) || /^--(eval|print)=/.test(x)) return null;
      if (JS_AVEC_VALEUR.has(x)) i++;
      continue;
    }
    if (nomVerbe(effective[0]) === 'deno' && i === 1 && /^(run|test|bench|task|serve)$/.test(x)) continue;
    return x;
  }
  return null;
}

/**
 * T19 (N-02), T24 : formes possibles du script lancé par node, ou null s'il est
 * calculé : expression PowerShell (`(gi …).FullName`, `(Join-Path …)`, `$(…)`),
 * substitution de bash, variable que le garde-fou ne connaît pas. Une variable
 * de boucle aux valeurs écrites en clair (`for f in tests/*.mjs; do node $f`)
 * n'est pas calculée : une forme par valeur (faux refus FG13, T24).
 */
function formesScriptJs(script, genre, boucles) {
  if (contientSubstitution(script, genre)) return null;
  const formes = valeursDeBoucle(script, boucles);
  return formes.some((f) => contientSubstitution(f, genre) || variableRestante(f)) ? null : formes;
}

/**
 * Lecture incertaine (R-GARDE-23, décision D-3 de Fef) : guillemet ou
 * substitution non fermés, délimiteur de heredoc introuvable, cible d'écriture
 * ou de cd qui contient une variable non développable. Refus pour un
 * sous-agent ; accord de Fef pour Piloto.
 */
function incertain(ctx, v, detail) {
  if (ctx.principal) v.ajouter('ask', `Lecture incertaine (${detail}) : le garde-fou ne peut pas savoir ce que fera la commande. Accord de Fef requis, ou écris-la en clair (chemin en entier plutôt qu'une variable, guillemets et parenthèses fermés).`);
  else v.ajouter('deny', `Lecture incertaine (${detail}) : le garde-fou ne peut pas savoir ce que fera la commande. Écris-la en clair (chemin en entier plutôt qu'une variable, guillemets et parenthèses fermés).`);
}

/**
 * Le contenu d'une substitution de processus (`<(…)`, `>(…)`) est-il un shell
 * ou un interpréteur qui exécute ce qu'il lit (`tee >(sh)`, `> >(bash)`) ?
 * Ce qu'on lui envoie n'est pas lisible ici (R-GARDE-21).
 */
function lanceSansScript(texte, outil) {
  const premier = lireCommande(texte, outil)[0];
  if (!premier) return false;
  const m = commandeEffective(premier.mots.map((w) => w.texte)).mots;
  const verbe = nomVerbe(m[0]);
  if (SHELLS_SCRIPT.has(verbe) || ['powershell', 'pwsh', 'cmd'].includes(verbe)) {
    if (commandeImbriquee(m, outil)) return false; // bash -c "…" : la commande est examinée
    const s = scriptLance(m, premier.redirections);
    return !s || !s.chemin;
  }
  if (!INTERPRETES.has(verbe)) return false;
  const args = m.slice(1);
  return !args.some((x) => /^(-e|-c|-p|-m|-E|-r|--eval|--print)$/.test(x)) && !args.some((x) => x !== '-' && !x.startsWith('-'));
}


/**
 * Formes possibles d'un texte qui cite des variables de boucle (`for x in a b`) :
 * une par valeur, chaque `$x` / `${x}` remplacé. Sans variable de boucle, le
 * texte seul. Pourquoi : `for i in 1 2 3; do … > .tmp/run-$i.txt` écrit dans
 * des fichiers connus ; le tenir pour une lecture incertaine (R-GARDE-23)
 * serait un faux refus (relevé par le rejeu de vigie2).
 */
function valeursDeBoucle(texte, boucles) {
  let formes = [texte];
  for (const [nom, valeurs] of boucles) {
    // T25a : variable de boucle PowerShell (valeurs.powershell) : casse ignorée, `$f.FullName` vaut le
    // chemin ; toute autre propriété (`$f.Name`, relatif à un autre dossier) laisse la variable inconnue.
    const re = valeurs.powershell
      ? new RegExp(`\\$\\{${nom}\\}|\\$${nom}(?:\\.FullName)?(?![A-Za-z0-9_.])`, 'gi')
      : new RegExp(`\\$\\{${nom}\\}|\\$${nom}(?![A-Za-z0-9_])`, 'g');
    if (!re.test(texte)) continue;
    formes = formes.flatMap((f) => valeurs.map((x) => f.replace(re, () => x)));
  }
  return formes;
}

/** Cmdlets PowerShell qui listent un dossier (T25a), et blocs qui parcourent un tube. */
const LISTAGES_PS = new Set(['gci', 'get-childitem', 'ls', 'dir']);
const PARCOURS_PS = new Set(['%', 'foreach', 'foreach-object']);

/**
 * T25a (C-02) : motif listé par un segment PowerShell `gci <motif>` (Get-ChildItem,
 * ls, dir ; `-File` permis), motif écrit en clair, ou null. Toute autre forme
 * (variable, substitution, -Recurse, -Filter…) n'est pas lue.
 */
function motifListePS(mots, substitutions) {
  if (substitutions.length || !LISTAGES_PS.has(nomVerbe(mots[0] || ''))) return null;
  const args = mots.slice(1).filter((x) => !/^-file$/i.test(x));
  if (args.length !== 1 || /^[-$@(]/.test(args[0]) || variableRestante(args[0]) || /[`$]/.test(args[0])) return null;
  // `gci docs` liste le contenu de docs, pas docs : seul un motif dont le nom porte un joker est lu.
  if (!JOKER.test(args[0].split(/[\\/]/).pop())) return null;
  return args[0];
}

/**
 * T25a (C-02) : variable de boucle PowerShell qui parcourt un listage d'un motif
 * écrit en clair, pendant de `for f in tests/*.mjs` de bash (T24) :
 * `foreach ($f in gci tests\*.mjs) { … }` (variable f) et `gci tests\*.mjs | % { … }`
 * (variable _). Rend { nom, valeurs } (valeurs.powershell), ou null. Le motif reste
 * jugé : un script qui en vient est contrôlé comme ce motif (outils\*.mjs désigne
 * l'outil du journal central). `precedent` : segment d'avant, pour un tube.
 */
function boucleListagePS(s, precedent) {
  const mots = s.mots.map((w) => w.texte);
  const verbe = nomVerbe(mots[0] || '');
  let nom = null;
  let motif = null;
  const entete = verbe === 'foreach' ? /^\(\s*\$([A-Za-z_]\w*)\s+in\s+([\s\S]+)\)$/i.exec(s.mots[1]?.brut ?? '') : null;
  if (entete) {
    const source = lireCommande(entete[2], 'PowerShell');
    if (source.length === 1) {
      nom = entete[1];
      motif = motifListePS(source[0].mots.map((w) => w.texte), source[0].substitutions);
    }
  } else if (PARCOURS_PS.has(verbe) && s.avant === '|' && precedent && mots.length === 2 && /^\{[\s\S]*\}$/.test(s.mots[1]?.brut ?? '')) {
    nom = '_';
    motif = motifListePS(precedent.mots.map((w) => w.texte), precedent.substitutions);
  }
  if (!nom || motif === null) return null;
  // Un dossier désigné par le motif est listé à son tour (`gci out*` montre le contenu de outils\).
  const valeurs = [motif, `${motif}\\*`];
  valeurs.powershell = true;
  return { nom, valeurs };
}

/** `shift [n]` : $1 prend la valeur de $(1+n)… ; un paramètre qui n'existe plus devient inconnu. */
function decalerPositionnels(locales, n) {
  for (let k = 1; k <= 9; k++) {
    const suivant = String(k + n);
    if (locales.has(suivant)) locales.set(String(k), locales.get(suivant));
    else locales.delete(String(k));
  }
}

/**
 * Contexte d'une commande lancée par outils/lancer.mjs : `environnementLance` porte
 * TEMP, TMP et TMPDIR (noms PowerShell compris, `env:temp`…) fixés par lancer à
 * .tmp/<agent>/tmp de la copie principale (R-GARDE-46, 19/J2 : la fiche conseille
 * lancer pour écrire dans le temporaire). Il ne vaut que dans les scripts que la
 * commande lance (il y devient `environnement`) : dans la chaîne donnée à lancer, un
 * `$TMPDIR` entre guillemets doubles est développé par le shell de l'agent avant
 * lancer, avec la valeur du système. Sans nom d'agent valide, ctx inchangé.
 */
function environnementDeLancer(ctx, agent) {
  if (!/^[a-z0-9-]+$/i.test(agent || '')) return ctx;
  const tmp = path.join(ctx.racine, '.tmp', agent, 'tmp');
  const env = new Map(ctx.environnementLance || ctx.environnement || []);
  for (const nom of ['TEMP', 'TMP', 'TMPDIR']) {
    env.set(nom, tmp);
    env.set(`env:${nom.toLowerCase()}`, tmp);
  }
  return { ...ctx, environnementLance: env };
}

/**
 * Valeur d'une substitution simple, calculée sans rien exécuter, ou null :
 * `echo [-n] mots`, `pwd`, `dirname x`, `basename x`,
 * `git rev-parse --show-toplevel`. Pourquoi : `cd "$(dirname "$0")"` est
 * l'idiome des scripts (19/S2) ; refuser toute cible calculée serait un faux
 * refus, alors que `cd $(echo ..)` doit être vu hors du projet (R-GARDE-21).
 */
function evaluerSubstitution(texte, cwd, locales) {
  const segs = lireCommande(texte);
  if (segs.length !== 1 || segs.incertitudes.length) return null;
  const [s] = segs;
  if (s.substitutions.length || s.redirections.some((r) => !(r.fd === '2' && NEUTRE.test(r.cible)))) return null;
  const m = s.mots.map((w) => developper(w.texte, cwd, locales));
  if (!m.length || m.some((x) => variableRestante(x))) return null;
  const verbe = nomVerbe(m[0]);
  const a = m.slice(1);
  if (verbe === 'echo' && !a.some((x) => /^-[^n]/.test(x))) return a.filter((x) => x !== '-n').join(' ');
  if (verbe === 'pwd' && !a.length) return cwd;
  if (verbe === 'dirname' && a.length === 1) return path.posix.dirname(a[0].replace(/\\/g, '/'));
  if (verbe === 'basename' && a.length === 1) return path.posix.basename(a[0].replace(/\\/g, '/'));
  if (verbe === 'git' && a.join(' ') === 'rev-parse --show-toplevel') return gitLire(cwd, 'rev-parse', '--show-toplevel');
  return null;
}

/**
 * Verbe d'un segment (lu par lireCommande) écrit avec une substitution `$(…)` ou
 * `\`…\`` (bash), une fois sautés affectations, lanceurs et mots réservés
 * (commandeEffective) : { brut, debut, fin } (mot tel qu'écrit et sa place dans le
 * texte), ou null. Lu sur le mot tel qu'écrit : le texte d'un mot entre accents
 * graves n'en garde que le contenu (`echo git`).
 */
function verbeCalcule(s) {
  const bruts = s.mots.map((w) => w.brut ?? w.texte);
  const effective = commandeEffective(bruts).mots;
  if (!effective.length) return null;
  let k = bruts.length - effective.length;
  if (bruts.slice(k).some((x, i) => x !== effective[i])) k = bruts.indexOf(effective[0]);
  const w = s.mots[k];
  if (!w || !/\$\(|`/.test(w.brut ?? '')) return null;
  return { brut: w.brut, debut: w.debut, fin: w.fin };
}

/**
 * Verbe d'un segment écrit avec une variable (R-GARDE-35) : `$C`, `"$EDGE"`,
 * `${GIT:-git}`, `exec "$@"` (bash, après les lanceurs), `& $x`, `. $x`, `& (…)`
 * (PowerShell), `g%X%`, `call g%X%` (cmd). Rend { inconnu: true } si sa valeur
 * n'est pas connue ici, { mot, debut, fin } sinon (`mot` : la valeur, à mettre à
 * la place du mot dans le texte ; découpée en mots par bash sans guillemets,
 * un seul mot sinon), ou null (verbe littéral). `ms` : mots développés du segment ;
 * `texteAvant` : texte de la commande qui précède le segment.
 */
/**
 * Indice, dans les mots d'un segment bash (lireCommande), du verbe de la
 * commande effective (affectations, mots réservés et lanceurs sautés) ;
 * s.mots.length s'il n'y en a pas, ou si la commande est recomposée
 * (`npx -c`, `find -exec`) au point de ne plus correspondre à un mot.
 */
function indiceVerbe(s) {
  const bruts = s.mots.map((w) => w.brut ?? w.texte);
  const effective = commandeEffective(bruts).mots;
  if (!effective.length) return s.mots.length;
  let k = bruts.length - effective.length;
  if (k < 0 || bruts.slice(k).some((x, i) => x !== effective[i])) k = bruts.indexOf(effective[0]);
  return k < 0 ? s.mots.length : k;
}

function verbeVariable(s, ms, genre, texteAvant = '') {
  if (genre === 'PowerShell') {
    // Le lecteur coupe sur `&` (opérateur d'appel) : le segment commence par ce qui est appelé. Sans `&`
    // ni point, `$x` en tête est une expression ou une affectation (`$a, $b = …`, `foreach ($f in …)`).
    const k = ms[0]?.texte === '.' && ms.length > 1 ? 1 : 0;
    const w = ms[k];
    if (!w || !/^(\$(?!\()|\()/.test(w.brut ?? w.texte) || /=/.test(w.brut ?? '')) return null;
    const appel = k === 1 || s.avant === '&' || /&\s*$/.test(texteAvant);
    if (!appel) return null;
    if (/^\(/.test(w.brut ?? '') || variableRestante(w.texte) || contientSubstitution(w.texte, 'PowerShell')) return { inconnu: true };
    return { mot: `'${w.texte.replace(/'/g, "''")}'`, debut: w.debut, fin: w.fin };
  }
  const bruts = s.mots.map((w) => w.brut ?? w.texte);
  const effective = commandeEffective(bruts).mots;
  if (!effective.length) return null;
  let k = bruts.length - effective.length;
  if (bruts.slice(k).some((x, i) => x !== effective[i])) k = bruts.indexOf(effective[0]);
  const w = s.mots[k];
  const d = ms[k];
  if (!w || !d) return null;
  if (genre === 'Cmd') {
    // %~dp0 (dossier du script .bat lancé) : le script est dans le projet, son dossier aussi.
    return variableRestante(d.texte.replace(/%~[a-z]*\d/gi, '')) ? { inconnu: true } : null;
  }
  if (!/\$[A-Za-z_{@*0-9]/.test(w.brut ?? '')) return null;
  if (variableRestante(d.texte)) return { inconnu: true };
  return { mot: /["']/.test(w.brut) ? `'${d.texte.replace(/'/g, "'\\''")}'` : d.texte, debut: w.debut, fin: w.fin };
}

/**
 * `Add-Type` compile-t-il du code (R-GARDE-35) : -TypeDefinition (ou le premier
 * positionnel), -MemberDefinition, -Path, -LiteralPath (sources) ? Charger un
 * assemblage du système (`-AssemblyName System.Drawing`, courant pour les captures)
 * ne compile rien : permis. `e` : mots de la commande effective.
 */
function compileDuCode(e) {
  const params = ['typedefinition', 'memberdefinition', 'path', 'literalpath', 'assemblyname', 'name', 'namespace', 'usingnamespace', 'language', 'referencedassemblies', 'outputassembly', 'outputtype', 'passthru', 'ignorewarnings', 'compileroptions'];
  const code = new Set(['typedefinition', 'memberdefinition', 'path', 'literalpath']);
  let precedent = null;
  for (const x of e.slice(1)) {
    const r = /^-([A-Za-z]+)/.exec(x);
    if (!r) {
      if (precedent === null) return true; // premier positionnel : -TypeDefinition
      continue; // valeur (liste d'assemblages, nom…)
    }
    const n = r[1].toLowerCase();
    precedent = n === 'an' ? 'assemblyname' : n === 'lp' ? 'literalpath' : params.find((p) => p.startsWith(n)) || n;
    if (code.has(precedent)) return true;
  }
  return false;
}

/** Cmdlets d'écriture qui prennent leur cible sur un tube quand elle n'est pas écrite (R-GARDE-38). */
const PS_SUR_TUBE = new Set(['remove-item', 'ri', 'del', 'erase', 'rd', 'rmdir', 'rm', 'set-content', 'sc', 'add-content', 'ac', 'clear-content', 'clc', 'move-item', 'mi', 'move', 'mv', 'rename-item', 'rni', 'ren']);

/**
 * Cible écrite `brut` (mot tel qu'écrit) dont les substitutions sont
 * remplacées par leur valeur (evaluerSubstitution), puis développée ; null si
 * l'une d'elles n'est pas évaluable. Bash seulement.
 */
function evaluerCible(brut, substitutions, genre, cwd, locales) {
  if (genre !== 'Bash') return null;
  let res = brut;
  for (const sub of substitutions) {
    const jeton = sub.sorte === '`' ? `\`${sub.texte}\`` : `${sub.sorte}${sub.texte})`;
    if (!res.includes(jeton)) continue;
    const valeur = sub.sorte === '$(' || sub.sorte === '`' ? evaluerSubstitution(sub.texte, cwd, locales) : null;
    if (valeur === null) return null;
    res = res.split(jeton).join(valeur);
  }
  return contientSubstitution(res, genre) ? null : developper(texteDeMot(res, genre), cwd, locales);
}

/**
 * Substitutions qu'exécutera bash dans un texte lu comme le corps d'un heredoc
 * non cité (substitutionsDuCorps) ; un calcul `$(( … ))` est ouvert, et les
 * substitutions qu'il contient sont rendues à sa place (N-04 : `$(( $(git
 * stash) ))` n'était examiné que comme un calcul, sans les règles de git).
 */
function substitutionsAExaminer(texte, prof = 0) {
  const res = [];
  for (const sub of substitutionsDuCorps(texte)) {
    if (sub.sorte === '$(' && /^\([\s\S]*\)$/.test(sub.texte)) {
      if (prof < 4) res.push(...substitutionsAExaminer(sub.texte.slice(1, -1), prof + 1));
    } else res.push(sub);
  }
  return res;
}

/** Commandes de bash qui évaluent leurs opérandes (calcul, indice de tableau `a[$(…)]`), même entre apostrophes (N-04). */
const EVALUENT = new Set(['[[', 'let', 'unset', 'read', 'test', '[', 'mapfile', 'readarray', 'wait', 'getopts', 'shift', 'return', 'exit', 'declare', 'typeset', 'local', 'readonly', 'export']);
/** Commandes de bash dont une option donne une commande à lancer (`mapfile -C`, `compgen -C`, `complete -C|-F`). */
const RAPPELS = { mapfile: 'C', readarray: 'C', compgen: 'CF', complete: 'CF' };

/**
 * Opérandes de `m` (mots lus d'un segment bash, commande effective) que bash
 * évalue comme une expression (N-04 de la revue du lot B) : rend les indices
 * des mots à examiner. Calcul `(( … ))`, `[[ … ]]`, `let`, `unset`, `read`,
 * `test`, `printf -v`, `declare`… : tous leurs mots ; affectations placées
 * avant la commande ou données à `declare`, `local`, `export`… : leur valeur,
 * qu'un calcul ou `${x@P}` pourra évaluer plus loin.
 */
function operandesEvalues(motsSegment, iVerbe) {
  const res = [];
  for (let i = 0; i < iVerbe; i++) if (AFFECTATION_BASH.test(motsSegment[i].texte)) res.push(i);
  const verbe = motsSegment[iVerbe]?.texte ?? '';
  const nom = nomVerbe(verbe);
  const tous = verbe.startsWith('((') || EVALUENT.has(nom) || (nom === 'printf' && motsSegment.slice(iVerbe + 1).some((w) => /^-[A-Za-z]*v/.test(w.texte)));
  if (tous) for (let i = iVerbe; i < motsSegment.length; i++) res.push(i);
  return res;
}

/**
 * Examine une commande shell. `herites` : scripts écrits par un heredoc d'une
 * commande englobante (chemin → contenu), pour qu'un script écrit puis lancé
 * par bash -c, lancer ou un autre script soit lu (E-2). `options` :
 *   - corpsRetires : texte déjà privé de ses corps de heredoc (contenu d'une
 *     substitution) ;
 *   - locales : variables affectées plus tôt dans la commande englobante ;
 *   - tolerant : texte qui n'est pas lu par un shell (corps de heredoc donné à
 *     git apply, node, xargs…) : examiné mot à mot, sans les règles de lecture
 *     incertaine (R-GARDE-23), qui n'ont de sens que pour un shell ;
 *   - capture : contenu d'une substitution, dont la sortie devient un argument
 *     (R-GARDE-24 : le texte d'echo n'y est pas une donnée).
 * Rend le dossier courant à la fin de la commande.
 */
function verifierShell(ctx, commandeBrute, outil, v, profondeur = 0, cwdDepart = ctx.cwd, herites = new Map(), options = {}) {
  const genre = outil === 'PowerShell' || outil === 'Cmd' ? outil : 'Bash';
  const tolerant = !!options.tolerant;
  // Corps de heredoc : données s'ils vont à un puits (cat, tee, git commit -F -),
  // sinon examinés comme une commande ; chacun au dossier de son segment.
  const { commande, corps } = genre !== 'Bash' || options.corpsRetires ? { commande: commandeBrute, corps: [] } : heredocs(commandeBrute);
  const scriptsEcrits = new Map(herites);
  // Fichiers écrits par les segments déjà lus de la commande (R-GARDE-36), partagés avec les
  // commandes imbriquées : un script écrit puis lancé dans la même commande n'est pas lisible ici.
  const ecritsCommande = options.ecrits || new Set();
  const corpsVus = new Set();
  const examinerCorps = (c, dossier) => {
    corpsVus.add(c);
    // G-03 (revue du lot A) : bash exécute les substitutions d'un corps non cité (`<<EOF`), quel que
    // soit son receveur (cat, tee, git commit -F -, `$(cat <<EOF…)` d'un message, node -). Un corps
    // donné à un shell est examiné plus bas en entier, substitutions comprises.
    if (!c.cite && c.genre !== 'shell' && !tolerant && profondeur < 3) {
      // N-04 : un calcul `$(( $(cmd) ))` est ouvert, ses substitutions examinées une à une (git compris).
      for (const sub of substitutionsAExaminer(c.texte)) {
        verifierShell(ctx, sub.texte, 'Bash', v, profondeur + 1, dossier, scriptsEcrits, { capture: true, locales, ecrits: ecritsCommande });
        verifierGit({ ...ctx, cwd: dossier }, sub.texte, v, 'Bash');
      }
    }
    if (c.genre === 'donnees') {
      if (c.cible) scriptsEcrits.set(cle(resoudre(developper(c.cible, dossier), dossier)), c.texte);
      return;
    }
    if (profondeur >= 3) return;
    // Seul un corps donné à un shell est lu comme un shell le lit (R-GARDE-23).
    verifierShell(ctx, c.texte, c.genre === 'shell' ? c.outil : 'Bash', v, profondeur + 1, dossier, scriptsEcrits, { tolerant: tolerant || !(c.genre === 'shell' && c.shell) });
    if (c.genre === 'shell') verifierGit({ ...ctx, cwd: dossier }, c.texte, v, c.genre === 'shell' ? c.outil : 'Bash');
  };
  if (!tolerant) for (const c of corps) if (c.introuvable) incertain(ctx, v, `délimiteur ${c.delimiteur} du heredoc introuvable`);
  const systeme = dossiersSysteme(ctx.zones);
  const motifs = ctx.principal ? PROTEGES.piloto : PROTEGES.sousAgents;
  const pointCache = outil !== 'PowerShell';

  // Texte qui n'est pas lu par un shell (corps donné à node, python…) : lu en entier,
  // sans mots-données. Sinon, chaque segment est lu privé de ses mots-données (plus bas).
  if (tolerant) calculeOuEncode(commande, v);

  const segs = lireCommande(commande, genre);
  if (!tolerant) for (const x of segs.incertitudes) incertain(ctx, v, x);
  const suivi = suiviDossiers(cwdDepart, genre);
  // Variables affectées dans la commande (R-GARDE-23) ; PowerShell ignore la casse des noms.
  // ctx.environnement : variables d'environnement fixées par un lanceur connu (lancer : TEMP, TMP,
  // TMPDIR, R-GARDE-46) pour le script examiné ici et ceux qu'il lance ; les locales passent devant.
  const locales = new Map([...(ctx.environnement || []), ...(options.locales || [])]);
  locales.insensible = genre === 'PowerShell';
  // Variables de boucle `for x in a b c` (valeurs écrites en clair) : une cible `.tmp/run-$x.txt` est contrôlée pour chaque valeur.
  const boucles = new Map(options.boucles || []);
  // N-04 : noms de commande posés plus tôt dans la commande (`alias g=git`, `hash -p /…/git g`) : nom → texte
  // qui le remplace ; IFS changé pour la suite de la commande (`IFS=,`, `export IFS=…`).
  const commandesNommees = new Map(options.commandesNommees || []);
  let ifsChange = !!options.ifsChange;
  // N-05 (T23) : alias PowerShell définis dans la commande (nom → cible, null si illisible),
  // partagés avec les blocs et sous-expressions : `if ($x) { sal g git }; g push` les voit.
  const aliasPS = options.aliasPS || new Map();
  for (let n = 0; n < segs.length; n++) {
    const s = segs[n];
    const seg = s.texte;
    let cwd = suivi.de(s);
    if (v.suivi === profondeur) v.segment = seg;
    for (const c of corps) if (!corpsVus.has(c) && c.pos >= s.debut && c.pos < s.fin) examinerCorps(c, cwd);

    // R-GARDE-21 : le contenu de chaque substitution (argument, affectation,
    // chaîne, cible) est examiné comme une commande, au dossier du segment. Le
    // texte raccourcit à chaque niveau : la récursion s'arrête d'elle-même.
    // Texte qui n'est pas lu par un shell (tolerant) : ses `…` ne sont que du texte.
    // T25a (C-02) : dans le bloc d'un foreach ou d'un % qui parcourt `gci <motif>`, la variable de
    // boucle vaut ce motif (comme `for f in tests/*.mjs` de bash, T24).
    const bouclePS = genre === 'PowerShell' && !tolerant ? boucleListagePS(s, segs[n - 1]) : null;
    const bouclesBloc = bouclePS ? new Map([...boucles, [bouclePS.nom, bouclePS.valeurs]]) : boucles;
    for (const sub of tolerant ? [] : s.substitutions) {
      if ((sub.sorte === '<(' || sub.sorte === '>(') && lanceSansScript(sub.texte, genre)) {
        v.ajouter('deny', "Commande refusée : une substitution de processus (<(…), >(…)) lance un shell ou un interpréteur sans script, le garde-fou ne peut pas savoir ce qu'il exécutera. Écris le script dans .tmp/, puis lance-le.");
      }
      // $(( … )) de bash : un calcul, dont le premier mot n'est pas un verbe (`$(( $(date +%s) - s ))`).
      const arithmetique = genre === 'Bash' && sub.sorte === '$(' && /^\([\s\S]*\)$/.test(sub.texte);
      // Bloc { … } de PowerShell (G-04) : sa sortie n'est pas un argument, le texte d'echo y reste une donnée.
      const capture = sub.sorte !== '{';
      const fin = verifierShell(ctx, sub.texte, genre === 'PowerShell' ? 'PowerShell' : 'Bash', v, profondeur, cwd, scriptsEcrits, { corpsRetires: true, locales, boucles: bouclesBloc, tolerant, capture, arithmetique, ecrits: ecritsCommande, aliasPS: genre === 'PowerShell' ? aliasPS : undefined });
      // PowerShell évalue $( … ) et ( … ) dans la même session : un Set-Location y vaut ensuite.
      if (genre === 'PowerShell' && fin !== cwd) {
        suivi.changer(s, fin);
        cwd = fin;
      }
    }
    // Chaîne de trap, valeur de PROMPT_COMMAND : des commandes que le shell lancera (R-GARDE-21).
    for (const c of commandesDifferees(s.mots.map((w) => w.texte))) verifierShell(ctx, c, 'Bash', v, profondeur, cwd, scriptsEcrits, { locales, boucles, tolerant });

    const ms = motsDeveloppes(s.mots, genre, cwd, locales);

    // N-05 (T23, revue de Securo du lot B) : alias PowerShell suivis comme les variables de R-35.
    // Un alias défini dans la commande prend le sens de sa cible : la commande réelle (`g push` →
    // `git push`) est examinée en plus ; cible illisible : verbe non littéral (refus pour un
    // sous-agent, accord de Fef pour Piloto) ; nom illisible ou Import-Alias : lecture incertaine.
    // Arguments éclatés (`git @a`, `Set-Content @p`, `git @("push")`) : leurs valeurs ne sont pas
    // lues, lecture incertaine. Une fonction (`function g { git @args }`) n'a pas besoin d'être
    // suivie : son corps est examiné comme un bloc, et ce qui y reçoit les arguments de l'appel
    // ($args, @args) est déjà illisible.
    if (genre === 'PowerShell' && !tolerant) {
      const e = commandeEffective(ms.map((w) => w.texte)).mots;
      const def = definitionAliasPS(e);
      if (def?.illisible) incertain(ctx, v, `alias défini par ${e[0]} sans nom écrit en clair, ou importé d'un fichier`);
      else if (def) aliasPS.set(def.nom, def.cible);
      const affecte = /^\$/.test(s.mots[0]?.brut ?? '') && /^[+\-*/]?=$/.test(s.mots[1]?.texte ?? '');
      const natifGit = /(^|[\\/])git(\.exe)?$/i.test(e[0] || '');
      const eclates = affecte ? [] : s.mots.slice(1).filter((w) => /^@[A-Za-z_]/.test(w.brut ?? '') || (natifGit && /^@\(/.test(w.brut ?? '')));
      if (eclates.length) incertain(ctx, v, `arguments éclatés ${eclates.map((w) => w.brut).join(' ')} : leurs valeurs ne sont pas lues`);
      // Appel par le point (`. g push`, même portée) : le nom appelé est le mot suivant.
      const appele = e[0] === '.' && e.length > 1 ? e[1] : e[0];
      const nomAlias = appele ? appele.toLowerCase() : null;
      if (nomAlias && !def && aliasPS.has(nomAlias)) {
        const cible = aliasPS.get(nomAlias);
        const k = ms.findIndex((w, i) => w.texte === appele && i >= (appele === e[0] ? 0 : 1));
        const w = s.mots[k];
        if (cible === null || !w) {
          if (ctx.principal) v.ajouter('ask', `Verbe non littéral : ${appele} est un alias défini dans la commande, vers une cible que le garde-fou ne lit pas. Accord de Fef requis, ou écris la commande en clair.`);
          else v.ajouter('deny', `Commande refusée : ${appele} est un alias défini dans la commande, vers une cible que le garde-fou ne lit pas. Écris la commande en clair.`);
        } else if (profondeur < 3) {
          const reelle = commande.slice(s.debut, w.debut) + cible + commande.slice(w.fin, s.fin);
          verifierShell(ctx, reelle, outil, v, profondeur + 1, cwd, scriptsEcrits, { corpsRetires: true, locales, boucles, ecrits: ecritsCommande, aliasPS });
          verifierGit({ ...ctx, cwd }, reelle, v, outil);
        } else incertain(ctx, v, `alias ${appele} trop imbriqué`);
      }
    }

    // R-GARDE-35 : verbe calculé par une substitution (`$(echo git) push`, `\`echo git\` push`,
    // `g$(echo it)`, `"$(pwd)/x.sh"`). Le lecteur en fait un mot à part, ou retire les accents
    // graves : sans cette règle, la commande réelle (git push) n'était lue par personne (faille
    // relevée en T8, introduite par le lecteur de T2). Refusé à un sous-agent, soumis à l'accord
    // de Fef pour Piloto ; si la substitution est simple (echo, pwd…), la commande réelle est en
    // plus examinée, pour qu'un refus plus fort (git reset --hard) l'emporte sur l'accord.
    const calcule = genre === 'Bash' && !tolerant && !options.arithmetique ? verbeCalcule(s) : null;
    if (calcule) {
      if (ctx.principal) v.ajouter('ask', "Verbe non littéral : la commande lancée est calculée par une substitution ($(…), `…`), le garde-fou ne peut pas la lire. Accord de Fef requis, ou écris la commande en clair.");
      else v.ajouter('deny', "Commande refusée : son verbe est calculé par une substitution ($(…), `…`), le garde-fou ne peut pas savoir quel programme elle lance. Écris la commande en clair.");
      const subs = s.substitutions.filter((x) => x.debut >= calcule.debut && x.debut < calcule.fin);
      const valeur = evaluerCible(calcule.brut, subs, genre, cwd, locales);
      if (valeur !== null && !variableRestante(valeur) && profondeur < 3) {
        // Sans guillemets, bash découpe la valeur en mots ; entre guillemets, elle reste un seul mot.
        const mot = /["']/.test(calcule.brut) ? `'${valeur.replace(/'/g, "'\\''")}'` : valeur;
        const reelle = commande.slice(s.debut, calcule.debut) + mot + commande.slice(calcule.fin, s.fin);
        verifierShell(ctx, reelle, outil, v, profondeur + 1, cwd, scriptsEcrits, { corpsRetires: true, locales, boucles });
        verifierGit({ ...ctx, cwd }, reelle, v, outil);
      }
    }
    // R-GARDE-35 : verbe dans une variable (`$C`, `"$EDGE"`, `${GIT:-git}`, `& $x`, `g%X%`). Valeur connue
    // (affectée plus tôt dans la commande) : la commande réelle est examinée en plus. Inconnue
    // (`R=$(echo git); $R push`, `$PYTHON`, `exec "$@"`) : verbe non littéral, refusé à un sous-agent,
    // accord de Fef pour Piloto (décision D-15).
    const variable = !tolerant && !options.arithmetique && !calcule ? verbeVariable(s, ms, genre, commande.slice(0, s.debut)) : null;
    if (variable?.inconnu) {
      if (ctx.principal) v.ajouter('ask', 'Verbe non littéral : la commande lancée est dans une variable ou une expression que le garde-fou ne connaît pas. Accord de Fef requis, ou écris la commande en clair.');
      else v.ajouter('deny', 'Commande refusée : son verbe est dans une variable ou une expression que le garde-fou ne connaît pas ; il ne peut pas savoir quel programme elle lance. Écris la commande en clair.');
    } else if (variable && profondeur < 3) {
      const reelle = commande.slice(s.debut, variable.debut) + variable.mot + commande.slice(variable.fin, s.fin);
      verifierShell(ctx, reelle, outil, v, profondeur + 1, cwd, scriptsEcrits, { corpsRetires: true, locales, boucles, ecrits: ecritsCommande });
      verifierGit({ ...ctx, cwd }, reelle, v, outil);
    }
    if (genre === 'Bash' && !tolerant && !options.arithmetique) {
      const iVerbe = indiceVerbe(s);
      const wVerbe = s.mots[iVerbe];
      const verbe = ms[iVerbe]?.texte ?? '';
      const nomV = nomVerbe(verbe);
      const examinerCommande = (texte) => {
        if (profondeur >= 3) return incertain(ctx, v, 'commande cachée trop imbriquée');
        verifierShell(ctx, texte, 'Bash', v, profondeur + 1, cwd, scriptsEcrits, { capture: true, locales, boucles, ecrits: ecritsCommande, commandesNommees, ifsChange });
        verifierGit({ ...ctx, cwd }, texte, v, 'Bash');
      };
      // C-01 (T25b) : commande de find -exec|-execdir|-ok|-okdir avec {} remplacé par chaque chemin que find
      // désigne, -delete lu comme `rm -rf <chemins>`, xargs qui reçoit les chemins de find (ou d'echo, ls) :
      // chacune examinée comme une commande, à son dossier (celui du fichier pour -execdir).
      const producteur = s.avant === '|' && segs[n - 1] ? motsDeveloppes(segs[n - 1].mots, genre, cwd, locales).map((w) => w.texte) : null;
      // Sortie de find lue par personne, ou seulement par des filtres qui affichent (`| head`, `| sort`) :
      // un verbe de lecture sur les fichiers trouvés ne peut pas lancer l'outil du journal central.
      let sortieSure = !options.capture;
      for (let k = n + 1; sortieSure && segs[k]?.avant === '|'; k++) {
        sortieSure = FILTRES_AFFICHAGE.has(nomVerbe(commandeEffective(segs[k].mots.map((w) => w.texte)).mots[0] || ''));
      }
      for (const c of commandesDeFind(ms.map((w) => w.texte), iVerbe, cwd, genre, producteur)) {
        if (profondeur >= 3) {
          incertain(ctx, v, 'commande de find -exec trop imbriquée');
          break;
        }
        // La sortie de la commande lancée est celle du segment : lue seulement si le segment l'est (tube, substitution).
        verifierShell(ctx, c.texte, 'Bash', v, profondeur + 1, c.cwd, scriptsEcrits, { capture: !!options.capture || segs[n + 1]?.avant === '|', locales, boucles, ecrits: ecritsCommande, parFind: sortieSure });
        verifierGit({ ...ctx, cwd: c.cwd }, c.texte, v, 'Bash');
      }
      // N-03 : verbe, ou option de git, désigné par un joker (`/mingw64/bin/gi?.exe push`, `git reset --h*`) :
      // bash le remplace par les fichiers qui correspondent au lancement, que le garde-fou ne lit pas.
      if (wVerbe && jokerBash(wVerbe.brut ?? '')) incertain(ctx, v, `verbe désigné par un joker : ${wVerbe.brut}`);
      if (nomV === 'git') {
        for (const w of s.mots.slice(iVerbe + 1)) if (w.texte.startsWith('-') && jokerBash(w.brut ?? '')) incertain(ctx, v, `option de git désignée par un joker : ${w.brut}`);
      }
      // N-04 : opérandes que bash évalue (calcul, indice `a[$(…)]`), même entre apostrophes, et valeurs
      // affectées qu'un calcul ou `${x@P}` évaluera plus loin : leurs substitutions sont examinées.
      // T25a : le mot est relu tel qu'écrit (`brut`), guillemets compris : son texte, privé des
      // guillemets, faisait de `c=$(grep -E "(function\*? x)" f)` un sous-shell au verbe `function\*?`.
      const vues = new Set(s.substitutions.map((x) => x.texte));
      for (const i of operandesEvalues(s.mots, iVerbe)) {
        const t = s.mots[i].brut ?? s.mots[i].texte;
        if (!/\$\(|`/.test(t)) continue;
        for (const sub of substitutionsAExaminer(t)) {
          if (vues.has(sub.texte)) continue;
          vues.add(sub.texte);
          examinerCommande(sub.texte);
        }
      }
      // N-04 : `${x@P}` développe x comme une invite, substitutions comprises.
      if (s.mots.some((w) => /\$\{[^}]*@P\}/.test(w.brut ?? ''))) incertain(ctx, v, 'développement ${…@P} : la valeur est évaluée comme une invite');
      // N-04 : rappels (`mapfile -C cmd`, `compgen -C cmd`, `complete -F f`) : commandes lancées par bash.
      const rappel = RAPPELS[nomV];
      if (rappel) {
        for (let i = iVerbe + 1; i < ms.length; i++) {
          const o = /^-([A-Za-z]+)$/.exec(ms[i].texte);
          if (!o) continue;
          const k = [...o[1]].findIndex((x) => rappel.includes(x));
          if (k === -1) continue;
          const valeur = o[1].slice(k + 1) || ms[i + 1]?.texte;
          if (valeur) examinerCommande(valeur);
        }
      }
      // N-04 : nom de commande posé plus tôt (alias, hash -p) : la commande réelle est examinée.
      if (wVerbe && commandesNommees.has(verbe) && profondeur < 3) {
        const reelle = commande.slice(s.debut, wVerbe.debut) + commandesNommees.get(verbe) + commande.slice(wVerbe.fin, s.fin);
        verifierShell(ctx, reelle, outil, v, profondeur + 1, cwd, scriptsEcrits, { corpsRetires: true, locales, boucles, ecrits: ecritsCommande });
        verifierGit({ ...ctx, cwd }, reelle, v, outil);
      }
      const args = ms.slice(iVerbe + 1).map((w) => w.texte);
      if (nomV === 'alias') {
        for (const a of args) {
          const r = /^([^=\s]+)=([\s\S]*)$/.exec(a);
          if (r) commandesNommees.set(r[1], r[2]);
        }
      }
      if (nomV === 'hash') {
        const p = args.findIndex((x) => /^-[A-Za-z]*p$/.test(x));
        if (p !== -1 && args[p + 1]) for (const nom of args.slice(p + 2)) commandesNommees.set(nom, args[p + 1]);
      }
      if (nomV === 'enable' && args.some((x) => /^-[A-Za-z]*f/.test(x))) incertain(ctx, v, 'enable -f charge une commande depuis une bibliothèque');
      // N-04 : IFS changé pour la suite (`IFS=,` seul, ou par declare, export, local…) : une variable hors
      // guillemets y est découpée selon le nouveau séparateur (`x=git,stash; $x`).
      const ifs = (w) => /^IFS\+?=/.test(w.texte);
      if ((!wVerbe && s.mots.some(ifs)) || (['declare', 'typeset', 'local', 'export', 'readonly'].includes(nomV) && s.mots.slice(iVerbe + 1).some(ifs))) ifsChange = true;
      else if (ifsChange && wVerbe && s.mots.slice(iVerbe).some((w) => variableHorsGuillemets(w.brut ?? ''))) {
        incertain(ctx, v, 'IFS changé plus tôt dans la commande : une variable hors guillemets y est découpée autrement');
      }
    }
    const m = ms.map((w) => w.texte);
    // Mots-données (R-GARDE-24) : messages, motifs, texte affiché. Ni candidats chemins,
    // ni lus par CHEMIN_CALCULE et OPAQUE ; le code de `node -e` reste lu (R8 du 18).
    // Sortie lue par une autre commande (tube, substitution) : echo et sed y fabriquent des arguments.
    const sortieLue = !!options.capture || segs[n + 1]?.avant === '|';
    const donnees = tolerant ? new Set() : motsDonnees(s.mots.map((w) => w.texte), { sortieLue });
    if (!tolerant) {
      const lus = [...s.mots.filter((_, i) => !donnees.has(i)).map((w) => w.brut ?? w.texte), ...s.redirections.map((r) => `${r.op}${r.brut ?? r.cible ?? ''}`)];
      calculeOuEncode(` ${lus.join(' ')} `, v);
    }
    const redirections = s.redirections.map((r) => ({ ...r, cible: developper(r.cible, cwd, locales) }));
    // Mot tel qu'écrit (guillemets, accents graves) et sa place dans le texte, pour y retrouver ses substitutions.
    const ecrits = new Map([...ms.map((w) => [w.texte, w]), ...redirections.map((r) => [r.cible, r])]);
    // Cible d'écriture ou de cd, telle que le garde-fou peut la situer : liste
    // des chemins possibles (un par valeur d'une variable de boucle), vide si
    // elle est refusée (substitution non évaluable) ou incertaine (variable).
    const cibleLisible = (c, quoi) => {
      const ecrit = ecrits.get(c);
      const subs = ecrit ? s.substitutions.filter((x) => x.debut >= ecrit.debut && x.debut < ecrit.fin) : [];
      if (subs.length) {
        if (tolerant) return [];
        // Cible calculée par une substitution (R-GARDE-21, 19/H3, H5, H6) : refusée à tous,
        // sauf une substitution simple évaluée ici qui reste dans le projet (cd "$(dirname "$0")").
        const valeur = evaluerCible(ecrit.brut, subs, genre, cwd, locales);
        if (valeur === null || variableRestante(valeur) || !dedans(resoudre(valeur, cwd, genre), ctx.racine)) {
          v.ajouter('deny', "Commande refusée : la cible d'une écriture ou d'un cd est calculée par une substitution ($(…), `…`) que le garde-fou ne sait pas évaluer, ou qui sort du dossier du projet. Écris le chemin en clair.");
          return [];
        }
        return [valeur];
      }
      const valeurs = valeursDeBoucle(c.replace(PREFIXE_MAISON, MAISON), boucles);
      if (valeurs.some((x) => variableRestante(x))) {
        if (!tolerant) incertain(ctx, v, `${quoi} ${c}`);
        return [];
      }
      return valeurs;
    };

    // Variables GIT_* qui changent le dépôt ou font exécuter un programme à git
    // (GIT_DIR, GIT_CONFIG_*, GIT_EXEC_PATH, GIT_SSH_COMMAND…) : comme -c ou --git-dir.
    // R-GARDE-37 : variables d'exécution (liste de lancer, EDITOR, VISUAL, PAGER, SSH_ASKPASS, LESSOPEN…), pour
    // tous les agents ; PATH seulement vers des dossiers du projet ou du système.
    const admisDansPath = (c, apres) => {
      const p = resoudre(c, cwd, genre);
      return lieuSysteme(p, systeme) || (apres && dedans(p, ctx.racine));
    };
    for (const { nom, valeur } of variablesPosees(m, outil)) {
      if (!variableGitPermise(nom, valeur)) v.ajouter('deny', `Variable ${nom} refusée : elle change le dépôt ou la configuration de git, ou lui fait exécuter un programme. Utilise git sans elle (identité, traces et pager neutre restent permis).`);
      // `X=v; export X` : la valeur exportée est celle affectée plus tôt, si elle est connue.
      const connue = valeur === null && /^export$/.test(nomVerbe(m[0])) && locales.get(locales.insensible ? nom.toLowerCase() : nom) != null ? locales.get(nom) : valeur;
      const refus = variableExecutionRefusee(nom, connue, admisDansPath, genre);
      if (refus) v.ajouter('deny', refus);
    }
    for (const nom of variablesRetirees(m, genre)) {
      if (/^GIT_(SEQUENCE_)?EDITOR$/i.test(nom)) v.ajouter('deny', `Retrait de ${nom} refusé : git prendrait alors l'éditeur d'EDITOR ou de VISUAL. Lance git sans toucher à ${nom}.`);
    }

    // Script shell lancé : son contenu est examiné comme une commande (corps
    // d'un heredoc de cette commande, sinon le fichier sur le disque).
    let script = scriptLance(m, redirections);
    // Seulement à coup sûr : ni dans un script ou une commande imbriquée, ni nourri par un tube, ni si un groupe reçoit un fichier.
    if (genre === 'Bash' && profondeur === 0 && !nourriParTube(commande, segs, n) && !ENTREE_DU_GROUPE.test(commande.slice(s.debut).replace(/"[^"]*"|'[^']*'/g, 'Q')) && !s.mots.some((w) => nomVerbe(w.texte) === 'xargs') && attendUnProgramme(m, redirections)) v.ajouter('deny', "Commande refusée : un interpréteur (python, node) est lancé sans programme ; il attendrait sans fin sur son entrée. Donne-lui un fichier, ou son code par un heredoc (<<'FIN').");
    // N-03 : script désigné par un joker (`bash .tmp/s.s?`, `. .tmp/[s].sh`) : bash lance le fichier
    // qui correspond au moment de l'exécution, que le garde-fou ne lit pas.
    const motScript = script?.chemin !== undefined && !script.entree && genre === 'Bash' ? ms.find((w) => w.texte === script.chemin) : null;
    if (motScript && jokerBash(motScript.brut ?? '')) {
      if (!tolerant) incertain(ctx, v, `script désigné par un joker : ${motScript.brut}`);
      script = null;
    }
    if (script?.illisible) {
      if (!tolerant) incertain(ctx, v, 'script lu sur un descripteur (/dev/fd/N) sans redirection lisible');
      script = null;
    }
    if (script?.substitution) {
      v.ajouter('deny', 'Commande refusée : un shell lit une substitution de processus (<(…)), le garde-fou ne peut pas savoir ce qu\'il exécute. Écris le script dans .tmp/, puis lance-le.');
      script = null;
    } else if (script?.chaine !== undefined) {
      if (profondeur < 3) {
        verifierShell(ctx, script.chaine, 'Bash', v, profondeur + 1, cwd, scriptsEcrits);
        verifierGit({ ...ctx, cwd }, script.chaine, v);
      }
      script = null;
    } else if (script?.entreeStandard) {
      // Shell qui lit un tube : la source doit être un fichier lisible (cat f | bash),
      // ou un heredoc (son corps est déjà examiné comme une commande). Le fichier est lu
      // dans la langue du shell qui le reçoit (R-GARDE-35 : `type f.bat | cmd`).
      const outilEntree = script.outilEntree || 'Bash';
      script = null;
      const source = s.avant === '|' ? segs[n - 1] : null;
      if (source && !source.texte.includes('<<')) {
        const pm = commandeEffective(motsDeveloppes(source.mots, genre, cwd, locales).map((w) => w.texte)).mots;
        const fichier = RECOPIENT.has(nomVerbe(pm[0])) ? pm.slice(1).filter((x) => !x.startsWith('-')).at(-1) : null;
        if (fichier) script = { chemin: fichier, outil: outilEntree, entree: true };
        else v.ajouter('deny', 'Commande refusée : un shell lit un tube dont la source n\'est pas un fichier (curl | sh…), le garde-fou ne peut pas savoir ce qu\'il exécute. Écris le script dans .tmp/, puis lance-le.');
      }
    }
    if (script && profondeur < 3) {
      const p = resoudre(script.chemin, cwd, genre);
      let contenu = scriptsEcrits.get(cle(p));
      // R-GARDE-36 : écrit par un segment précédent (redirection, cp, mv, tee, Set-Content), hors heredoc
      // déjà lu : le fichier sur le disque n'est pas celui qui sera lancé.
      const ecritAvant = contenu === undefined && ecritsCommande.has(cle(p));
      if (ecritAvant) v.ajouter('deny', `Commande refusée : le script ${relatif(p, ctx.racine) || p} est écrit puis lancé dans la même commande ; le garde-fou ne peut pas lire ce qu'il contiendra. Écris le script, puis lance-le dans une commande séparée.`);
      else if (contenu === undefined && dedans(p, ctx.racine)) {
        try {
          if (fs.statSync(p).size <= 512 * 1024) contenu = fs.readFileSync(p, 'utf8');
        } catch {
          /* absent : rien à examiner */
        }
      }
      // Programme lancé par son chemin : binaire, ou script d'un autre interpréteur, pas examiné.
      if (contenu !== undefined && script.shebang && (contenu.slice(0, 8000).includes('\0') || (contenu.startsWith('#!') && !SHEBANG_SHELL.test(contenu)))) contenu = undefined;
      // Shell qui lit un fichier (tube ou <) que le garde-fou ne peut pas lire (R-GARDE-35) : refusé.
      if (contenu === undefined && script.entree && !ecritAvant) v.ajouter('deny', "Commande refusée : un shell lit un fichier (tube ou <) que le garde-fou ne peut pas lire (absent, hors du projet ou trop gros) ; il ne peut pas savoir ce qu'il exécute. Lance un script du projet par son chemin.");
      if (contenu !== undefined) {
        // Verdict à part : le refus nomme le script et la ligne fautive (R-GARDE-16).
        const vs = sousVerdict(v, profondeur + 1);
        // $0 : le chemin du script, tel qu'il est lancé (cd "$(dirname "$0")") ; $1… : ses arguments écrits en clair.
        const positionnels = [script.chemin, ...(script.args || []).slice(0, 9)].map((x, k) => [String(k), variableRestante(x) ? null : x]);
        // Script lancé par une commande de lancer : il hérite de TEMP, TMP et TMPDIR fixés par lancer.
        const ctxScript = ctx.environnementLance ? { ...ctx, environnement: ctx.environnementLance } : ctx;
        verifierShell(ctxScript, contenu, script.outil, vs, profondeur + 1, cwd, scriptsEcrits, { locales: positionnels });
        vs.segment = undefined;
        verifierGit({ ...ctxScript, cwd }, contenu, vs, script.outil);
        if (vs.decision !== 'aucune') {
          const n = vs.premierSegment ? contenu.split(/\r?\n/).findIndex((l) => l.includes(vs.premierSegment.split(/\r?\n/)[0])) + 1 : 0;
          v.ajouter(vs.decision, `dans le script ${relatif(p, ctx.racine) || p}${n > 0 ? `, ligne ${n}` : ''} : ${vs.raisons.join(' ')}`);
        }
      }
    }

    // Shell imbriqué (bash -c, powershell -Command, cmd /c, eval) : la
    // commande intérieure est examinée comme la principale.
    const interieur = commandeImbriquee(m, outil);
    if (interieur?.cmd && echappementCmd(interieur.commande)) {
      v.ajouter('deny', 'Commande refusée : un « ^ » hors guillemets, pour cmd.exe, cache la commande réelle (g^it = git) ; le garde-fou ne peut pas la lire. Écris la commande en clair.');
    }

    // outils/lancer.mjs (R-GARDE-10 à 12) : ce qui suit « -- » est examiné comme
    // une commande, au dossier --dans ; ce qui demanderait l'accord de Fef y est
    // refusé (lancer ne doit pas devenir un détour).
    const lance = appelLancer(m);
    if (lance) {
      // --dans est situé (R-GARDE-26) : chemin lexical et chemin réel dans le projet.
      const sd = lance.dans ? situer(lance.dans, genre, cwd) : null;
      const dans = sd ? sd.lexical : cwd;
      const dehors = !sd ? [] : sd.hors || sd.flux ? [`${sd.brut}${sd.hors ? ` (${sd.hors})` : ''}`] : lieux(ctx, sd).filter((p) => !dedans(p, ctx.racine));
      for (const d of dehors) v.ajouter('deny', `lancer --dans hors du projet refusé (${d}).`);
      for (const { nom, valeur } of lance.env) {
        if (VARIABLES_LANCER_REFUSEES.test(nom) && !(/^GIT_/i.test(nom) && variableGitPermise(nom, valeur))) {
          v.ajouter('deny', `Variable ${nom} refusée dans lancer --env : elle ferait exécuter autre chose à git, node, au shell ou à npm, ou déplacerait le dossier temporaire (réglé par lancer dans .tmp/).`);
        }
      }
      // Sous Windows, la chaîne va à cmd.exe : %NOM% (et $NOM) valent les --env du même appel.
      let commande = lance.commande;
      for (const { nom, valeur } of lance.env) {
        commande = commande.split(`%${nom}%`).join(valeur).replace(new RegExp(`\\$\\{?${nom}\\}?(?![A-Za-z0-9_])`, 'g'), () => valeur);
      }
      if (WINDOWS && echappementCmd(commande)) {
        v.ajouter('deny', 'Commande refusée : un « ^ » hors guillemets, pour cmd.exe, cache la commande réelle (g^it = git) ; le garde-fou ne peut pas la lire. Écris la commande en clair.');
      }
      // R-GARDE-35 : cmd.exe développe %X% (et %X:~…%) en lisant la ligne (19/A5), `call` la relit (19/A6).
      if (WINDOWS && /%[A-Za-z_][^%\s]*%/.test(commande)) {
        v.ajouter('deny', "Commande refusée : la chaîne donnée à lancer contient une variable de cmd.exe (%X%), développée par cmd au lancement ; le garde-fou ne peut pas savoir ce qu'elle lancera. Écris la valeur en clair, ou passe-la par --env.");
      }
      if (WINDOWS && lireCommande(commande, 'Cmd').some((x) => nomVerbe(x.mots[0]?.texte) === 'call')) {
        v.ajouter('deny', 'Commande refusée : « call » fait relire la ligne par cmd.exe, le garde-fou ne peut pas savoir ce qu\'elle lancera. Écris la commande en clair, sans call.');
      }
      if (profondeur < 3) {
        const vl = sousVerdict(v, profondeur + 1);
        // Sous Windows, la chaîne de lancer va à cmd.exe : lue avec ses règles (M-01).
        const outilLance = WINDOWS ? 'Cmd' : 'Bash';
        // lancer fixe TEMP, TMP et TMPDIR à .tmp/<agent>/tmp de la copie principale (R-GARDE-46) :
        // dans sa commande et dans les scripts qu'elle lance, ils valent ce dossier, pas celui du hook.
        // Nom d'agent invalide : lancer s'arrête sans rien lancer ; les variables restent inconnues.
        const ctxLance = environnementDeLancer(ctx, lance.agent);
        verifierShell(ctxLance, commande, outilLance, vl, profondeur + 1, dans, scriptsEcrits);
        vl.segment = undefined;
        verifierGit({ ...ctxLance, cwd: dans }, commande, vl, outilLance);
        if (vl.decision !== 'aucune') v.ajouter('deny', `Par lancer : ${vl.raisons.join(' ')}`);
        if (vl.decision === 'ask') v.ajouter('deny', "Ce qui demande l'accord de Fef ne passe pas par lancer : lance la commande directement.");
      }
    }

    if (interieur && profondeur < 3) {
      verifierShell(ctx, interieur.commande, interieur.outil, v, profondeur + 1, cwd, scriptsEcrits, { ecrits: ecritsCommande });
      verifierGit({ ...ctx, cwd }, interieur.commande, v, interieur.outil);
    }
    // N-04 : `bash -c "`cat s.sh`"`, `eval "`…`"` : la sortie de la substitution devient la commande,
    // comme avec $(…). Le texte lu perd ses accents graves ; la chaîne est relue avec `…` rendu $(…),
    // pour que la règle du verbe calculé (R-GARDE-35) la voie.
    if (interieur && genre === 'Bash' && !tolerant && profondeur < 3 && s.substitutions.some((x) => x.sorte === '`')) {
      const avecAccents = motsDeveloppes(s.mots.map((w) => ({ ...w, texte: texteBashAccents(w.brut ?? w.texte) })), genre, cwd, locales).map((w) => w.texte);
      const autre = commandeImbriquee(avecAccents, outil);
      if (autre && autre.commande !== interieur.commande) {
        verifierShell(ctx, autre.commande, autre.outil, v, profondeur + 1, cwd, scriptsEcrits, { ecrits: ecritsCommande });
        verifierGit({ ...ctx, cwd }, autre.commande, v, autre.outil);
      }
    }

    // Changement de dossier (cd, pushd, Set-Location, popd…) : seulement dans le
    // projet (décision 3 du plan Securo). Appliqué en fin de segment : ses
    // redirections (`cd x > f`) se font encore au dossier d'avant.
    const dep = argumentCd(m, genre);
    let deplacement = null;
    if (dep?.retour) deplacement = { retour: true };
    else if (dep) {
      // Dossiers possibles (plusieurs pour une variable de boucle) : tous contrôlés, le premier suivi.
      // Chaque dossier est situé (R-GARDE-26) : chemin lexical et chemin réel dans le projet.
      const possibles = (!dep.arg || dep.arg === '-' ? [cibleCd(m, cwd, genre)].filter(Boolean) : cibleLisible(dep.arg, 'dossier')).map((x) => situer(x, genre, cwd));
      for (const s of possibles) {
        const montre = s.hors ? `${s.brut} (${s.hors})` : s.flux ? s.brut : null;
        if (montre) v.ajouter('deny', `Commande refusée : elle quitte le dossier du projet (${montre}).`);
        else for (const cible of lieux(ctx, s)) if (!dedans(cible, ctx.racine)) v.ajouter('deny', `Commande refusée : elle quitte le dossier du projet (${cible}).`);
      }
      // Le shell resterait où il est, et la suite serait jugée ailleurs. Enchaînée par &&, elle ne s'exécute pas.
      if (!ctx.principal && genre === 'Bash' && dep.arg === '-') v.ajouter('deny', "Commande refusée : « cd - » mène à un dossier que le garde-fou ne connaît pas. Écris le chemin du dossier.");
      else if (!ctx.principal && dep.arg && possibles.length && !v.interne && /[;\n]|\|\|/.test(commande.replace(/"[^"]*"|'[^']*'/g, '')) && !fs.statSync(possibles[0].lexical, { throwIfNoEntry: false })?.isDirectory() && !creeAvant(commande, dep.arg)) {
        v.ajouter('deny', `Commande refusée : ${dep.arg} n'est pas un dossier qui existe, et la suite s'exécuterait dans un autre dossier que celui que tu crois. Crée-le d'abord, ou enchaîne avec &&.`);
      }
      if (possibles.length) deplacement = { cible: possibles[0].lexical, empile: dep.empile };
    }

    // Rôle de chaque mot (R-GARDE-13) : le programme lancé, les arguments d'un
    // verbe de lecture (liste fermée ; rg --pre exécute un programme), les autres.
    const effective = commandeEffective(m).mots;
    const verbeLance = effective[0];
    // `sed -n 3,54p f` : un extrait par numéros de ligne, comme head et tail. Lancé directement et écrit en clair : un -i
    // apporté par une variable, un joker, xargs ou find écrirait dans le fichier (Securo, bêta 11, M1).
    const enLecture = (LECTURE.has(nomVerbe(verbeLance)) && !(nomVerbe(verbeLance) === 'rg' && effective.some((x) => /^--pre(-glob)?(=|$)/.test(x)))) || (genre === 'Bash' && s.mots[0]?.texte === 'sed' && motsEnClair(s, genre) && extraitSed(effective.slice(1)));
    // Ce que grep ignore n'est pas lu (`--exclude-dir=.claude`). `--exclude-from` lit un fichier : contrôlé comme les autres.
    const ignore = (x) => ['grep', 'egrep', 'fgrep'].includes(nomVerbe(verbeLance)) && /^--exclude(-dir)?=/.test(x);
    let verbeVu = false;
    installations(ctx, effective, cwd, v);
    // G-13 : script de sed qui lance une commande (`e`, option `e` de s///) : le garde-fou ne la lit pas.
    const sed = nomVerbe(verbeLance) === 'sed' && !tolerant ? scriptSed(effective.slice(1)) : null;
    if (sed?.execute) {
      if (ctx.principal) v.ajouter('ask', "Script de sed qui lance une commande (commande e ou option e de s///) : le garde-fou ne la lit pas. Accord de Fef requis, ou écris la commande en clair.");
      else v.ajouter('deny', "Commande refusée : le script de sed lance une commande (commande e ou option e de s///) que le garde-fou ne lit pas. Écris la commande en clair.");
    }
    if (genre === 'PowerShell' && nomVerbe(effective[0]) === 'add-type' && compileDuCode(effective)) {
      v.ajouter('deny', 'Commande refusée : Add-Type compile du code (-TypeDefinition, -MemberDefinition, -Path) que le garde-fou ne peut pas lire. Écris un script .ps1 dans le projet ; charger un assemblage du système (-AssemblyName) reste permis.');
    }
    // Script lancé par un interpréteur (node x.js, 19/J1) : premier mot après le verbe qui n'est pas une
    // option, nom de fichier de script, sans option de code avant lui (`node -e "…"` n'est pas un script).
    const iVerbe = ms.findIndex((w) => w.texte === verbeLance);
    const iPremier = INTERPRETES.has(nomVerbe(verbeLance)) ? ms.findIndex((w, i) => i > iVerbe && !w.texte.startsWith('-')) : -1;
    const codeAvant = iPremier !== -1 && ms.slice(iVerbe + 1, iPremier).some((w) => /^(-[ecpmEr]|--(eval|print|require|import))$/.test(w.texte));
    const indiceScript = iPremier !== -1 && !codeAvant && /^[^\s]+\.(m?js|cjs|ts|mts|py|rb|pl|php)$/i.test(ms[iPremier].texte) ? iPremier : -1;
    for (const { nom, valeur } of variablesPosees(m, outil)) {
      if (/^(TEMP|TMP|TMPDIR)$/i.test(nom) && valeur && !/[$%]/.test(valeur) && !dedans(resoudre(valeur, cwd, genre), ctx.racine)) {
        v.ajouter('deny', `Variable ${nom} réglée hors du projet (${resoudre(valeur, cwd, genre)}) : les fichiers temporaires restent dans .tmp/. Un programme qui écrit dans le dossier temporaire du système se lance par « node outils/lancer.mjs --agent <toi> -- <commande> ».`);
      }
    }
    // Mots, puis cibles des redirections (`< f` : lue ; les autres : écrites) ;
    // pas les délimiteurs de heredoc, ni les chaînes `<<<`, ni les descripteurs
    // dupliqués (`2>&1`). L'argument d'un cd est contrôlé plus haut.
    const aExaminer = dep
      ? []
      : [
          ...ms.map((w, i) => ({ w, role: null, i })).filter(({ i }) => !donnees.has(i)),
          ...redirections
            .filter((r) => r.cible && !['<<', '<<-', '<<<'].includes(r.op) && !(r.op.endsWith('&') && (!redirectionEcrit(r, genre) || r.op === '<&')))
            .map((r) => ({ w: { texte: r.cible, cite: r.citee }, role: r.op === '<' ? 'lecture' : 'autre' })),
          // G-13 : fichiers lus par le script de sed (`r f`, `R f`).
          ...(sed ? sed.lus.map((f) => ({ w: { texte: f }, role: 'lecture' })) : []),
        ];
    // Piloto lit l'historique de .claude/ par git sans accord de Fef ; les redirections restent jugées.
    // Commande de premier niveau seulement : dans bash -c, $(…) ou un script, la sortie peut nourrir un programme.
    const litParGit = ctx.principal && profondeur === 0 && !options.capture && lecturesGit(segs, commande, genre).has(s);
    // G-08 h : un nom d'une lettre de classe de motif (`\b`) n'est un motif que si la commande fait une recherche.
    const modeBarre = (role) => (role === 'lecture' ? 'strict' : RECHERCHE_DANS.test(commande) ? 'motifs' : 'normal');
    // Fragment de chaîne PowerShell (`$racine + '\x'`, `Join-Path $r '\x'`) : un texte assemblé
    // ensuite, pas la racine du lecteur (faux refus du rejeu de vigie2). Les autres formes restent lues.
    const assemble = (i) => genre === 'PowerShell' && i !== undefined && (ms[i - 1]?.texte === '+' || ms[i + 1]?.texte === '+' || (nomVerbe(verbeLance) === 'join-path' && ms[i]?.texte !== verbeLance));
    // Commande donnée à lancer : déjà jugée ci-dessus, depuis le dossier --dans où elle tourne.
    // La relire depuis le dossier courant ferait sortir `../../../.tmp` du projet (73 refus relevés).
    const lances = lance && profondeur < 3 ? lance.mots.length : 0;
    const debutLances = lances && ms.slice(-lances).every((w, i) => w.texte === lance.mots[i]) ? ms.length - lances : ms.length;
    for (const { w, role: roleRedirection, i: indice } of aExaminer) {
      if (indice !== undefined && (indice >= debutLances || ignore(w.texte))) continue;
      let role = roleRedirection || (enLecture ? 'lecture' : 'autre');
      if (!roleRedirection && !verbeVu && w.texte === verbeLance) {
        verbeVu = true;
        role = 'verbe';
      }
      // G-08 e et g (revue du lot A) : argument de lecture d'un sous-agent dont un nom porte une variable
      // collée (`.${Z}./f`, `$Z../x`), ou calculé par une substitution que le garde-fou ne sait pas
      // évaluer (`cat $(cat liste)`) : il ne peut pas situer ce qui est lu.
      if (!ctx.principal && role === 'lecture' && !tolerant) {
        if (valeursDeBoucle(w.texte, boucles).some((x) => variableCollee(x, genre))) incertain(ctx, v, `argument ${w.texte}`);
        const ecrit = indice !== undefined ? ms[indice] : null;
        const subsLues = ecrit ? s.substitutions.filter((x) => (x.sorte === '$(' || x.sorte === '`') && !/^\([\s\S]*\)$/.test(x.texte) && !listeDeFichiers(x.texte) && x.debut >= ecrit.debut && x.debut < ecrit.fin) : [];
        if (subsLues.length && evaluerCible(ecrit.brut, subsLues, genre, cwd, locales) === null) incertain(ctx, v, `argument de lecture calculé par une substitution : ${ecrit.brut}`);
      }
      for (const candidat of candidats(w.texte)) {
        if (!candidat || /^[a-z][a-z0-9+.-]+:\/\//i.test(candidat)) continue;
        let c = candidat;
        // 0. « X:reste » (R-GARDE-25) : un chemin seulement s'il est sans blanc et que
        //    reste contient \, / ou ., ou est vide (« A: fait », « t:id », « s:a:b: » n'en
        //    sont pas). Relatif au dossier courant du lecteur : le dossier courant si X est
        //    le lecteur du projet (le garde-fou n'en suit pas d'autre), inconnu sinon.
        if (WINDOWS && /^[A-Za-z]:([^\\/]|$)/.test(c)) {
          const reste = c.slice(2);
          if (/\s/.test(c) || (reste && !/[\\/.]/.test(reste))) continue;
          // Programme d'un autre langage, pas lu par un shell : `if 'T90' in k:` de Python finit par un « : ».
          if (tolerant && !reste && !w.cite) continue;
          if (c[0].toLowerCase() !== ctx.racine[0].toLowerCase()) {
            v.ajouter('deny', `Commande refusée : ${c} est relatif au dossier courant d'un lecteur, le garde-fou ne peut pas le situer. Écris un chemin complet ou relatif au projet.`);
            continue;
          }
          c = reste || '.';
        }
        // 1. Hors du projet (R-GARDE-26) : un mot écrit comme un chemin est situé ; son
        //    chemin lexical et, s'il est dans le projet, son chemin réel doivent être
        //    permis. Tout autre mot (relatif au dossier courant, donc dans le projet)
        //    est contrôlé par son seul chemin réel : une jonction ou un lien ne doit
        //    pas faire sortir du projet.
        let s = situer(c, genre, cwd);
        const ecrit = ressembleAUnChemin(c, genre, modeBarre(role)) && !(assemble(indice) && /^[\\/](?![\\/])/.test(c));
        if (ecrit && s.hors) {
          const montre = `${c} (${s.hors})`;
          v.ajouter('deny', `Commande refusée : elle vise ${montre}, hors du dossier du projet (${ctx.racine}).`);
          continue;
        }
        // Argument avec un « : » après le lecteur : jugé par ce qui le précède (`a.txt::$DATA` → a.txt,
        // `/c/x:$PATH` → /c/x). Le refus du flux vaut pour les écritures, cd et outils de fichiers ;
        // un argument en « : » est souvent une liste (PATH) ou un hôte (rejeu d'Eclosion).
        if (s.flux) s = situer(/^([A-Za-z]:)?[^:]*/.exec(c)[0], genre, cwd);
        const situes = s.hors ? [] : lieux(ctx, s);
        for (const p of ecrit ? situes : situes.slice(1)) {
          if (journalCentral(ctx, p)) refuserJournalCentral(ctx, p, v);
          else if (lieuPermis(ctx, p, systeme, role)) {
            /* permis */
          } else if (indice === indiceScript && indice !== -1 && scriptDeSkill(p)) {
            /* script fourni par un skill, lancé par un interpréteur (décision D-14 de Fef) */
          } else if (lectureSeule(ctx, p)) v.ajouter('deny', `Commande refusée : ${p} est en lecture seule (${motifLectureSeule(ctx, p)}) : seuls les verbes de lecture y ont accès (cat, head, tail, grep, rg, ls, wc, Get-Content…).`);
          else v.ajouter('deny', `Commande refusée : elle vise ${p}, hors du dossier du projet (${ctx.racine}).${v.interne ? conseilInterne(p) : conseilTemp(p)}`);
        }
        // 2. Configuration du garde-fou et dépôt git, par le chemin lexical comme par le
        //    chemin réel (`CLAUDE~1/hooks`, jonction vers la racine du projet).
        const glob = JOKER.test(c) && (!w.cite || outil === 'PowerShell');
        if (glob && ctx.principal) continue; // Piloto : les jokers ne sont pas interprétés (voir les limites)
        for (const p of situes) {
          if (!dedans(p, ctx.racine)) continue;
          const rel = relatif(p, ctx.racine);
          // Joker derrière un verbe de lecture (R-GARDE-25) : seule sa partie fixe compte
          // (`ls *`, `Get-ChildItem *` lisent la racine ; `cat .claude/*` vise toujours .claude).
          const fixe = glob && role === 'lecture' ? prefixeGlob(rel).replace(/\/+$/, '') : null;
          const touche = fixe === null ? vers(rel, motifs, glob, pointCache) : !!fixe && vers(fixe, motifs, false, pointCache);
          if (rel && touche) {
            if (litParGit && !roleRedirection && /^\.claude(\/|$)/i.test(rel)) continue;
            if (ctx.principal) v.ajouter('ask', `La commande touche à ${rel} (garde-fou, réglages ou dépôt git) : accord de Fef requis.`);
            else v.ajouter('deny', `Commande refusée : ${rel} (configuration des agents ou dépôt git) n'est pas accessible par le shell aux sous-agents. Pour le lire : les outils Read ou Grep. Pour le reste, écris à Piloto.`);
          }
        }
      }
    }

    // Création d'un lien (R-GARDE-27, décision D-9 de Fef) : refusée aux sous-agents,
    // accord de Fef pour Piloto. Les jonctions de worktree.mjs sont posées par Node, hors du shell.
    if (creeUnLien(effective, ms.filter((_, i) => !donnees.has(i)).map((w) => w.texte))) {
      if (ctx.principal) v.ajouter('ask', "Création d'un lien (jonction, lien symbolique ou lien dur) : accord de Fef requis. Un lien peut faire sortir un chemin du projet. Les jonctions des worktrees sont posées par node outils/worktree.mjs.");
      else v.ajouter('deny', "Création d'un lien refusée (jonction, lien symbolique ou lien dur) : un lien peut faire sortir un chemin du projet ou de ta zone. Copie le fichier, ou écris à Piloto ; les jonctions des worktrees sont posées par node outils/worktree.mjs.");
    }

    // Persistance hors du projet (R-GARDE-34, décision D-8 de Fef) : registre, tâches
    // planifiées, services, setx, Set-ExecutionPolicy. Refusée aux sous-agents, accord de Fef pour Piloto.
    // Lecteur PowerShell (trou du journal, T10c) : une racine littérale est un chemin, contrôlé plus haut ;
    // calculée (`-Root (Split-Path $PWD)`, `$r`), elle n'est pas lue, et `hx:\f` écrirait n'importe où.
    if (genre === 'PowerShell' && ['new-psdrive', 'ndr', 'mount'].includes(nomVerbe(effective[0] || '')) && (s.substitutions.length || effective.slice(1).some((x) => variableRestante(x) || /^\(/.test(x)))) {
      incertain(ctx, v, 'racine de New-PSDrive calculée');
    }
    const persiste = persistance(effective, genre);
    if (persiste) {
      if (ctx.principal) v.ajouter('ask', `Persistance hors du projet (${persiste}) : accord de Fef requis. Elle change la machine au-delà du projet et survit à la session (registre, tâche planifiée, service, setx, Set-ExecutionPolicy).`);
      else v.ajouter('deny', `Persistance hors du projet refusée (${persiste}) : registre, tâches planifiées, services, setx et Set-ExecutionPolicy changent la machine au-delà du projet. Écris à Piloto si c'est nécessaire.`);
    }

    // 3. Arrêt de processus par leur nom : il emporterait la veille (chien de
    //    garde) et les autres agents. Par identifiant, c'est permis.
    if (!ctx.principal && effective.length) {
      const verbe = nomVerbe(effective[0]);
      const parNom =
        ['pkill', 'killall'].includes(verbe) ||
        (verbe === 'taskkill' && m.some((x) => /^[/-]im$/i.test(x))) ||
        (['stop-process', 'spps'].includes(verbe) && !m.some((x) => /^-id$/i.test(x)) && !/^\d+$/.test(effective[1] || ''));
      if (parNom) v.ajouter('deny', 'Arrêt de processus par leur nom refusé : il arrêterait aussi la veille et les autres agents. Arrête ton processus par son identifiant (taskkill /PID, kill <pid>, Stop-Process -Id).');
    }
    // Harnais : l'outil de revue ne se lance que seul sur la ligne, là où le garde-fou vérifie qui l'appelle.
    const detourne = appelDetourne(effective, commande, profondeur, ctx.racine);
    if (detourne) v.ajouter('deny', detourne);
    const modele = changementModele(ctx.racine, effective, ctx.appel, ctx.principal) || changementReglage(ctx.racine, cwd, effective, ctx.principal);
    if (modele) v.ajouter(modele.decision, modele.raison);
    // Une « réponse de Fef » ne se note que par Piloto, et pas quand Fef n'est pas là pour l'avoir donnée.
    if (lanceOutil(effective, 'questions.mjs')?.[0] === 'repondre') {
      const id = /^Q\d+$/.exec(effective[effective.indexOf('--id') + 1] || '')?.[0];
      if (!ctx.principal) v.ajouter('deny', "Harnais : noter une réponse de Fef revient à Piloto. Écris-lui dans coordination/piloto.md.");
      else if (silencieux(ctx.racine, ctx.transcription) && !(id && aReponduDepuis(ctx.racine, id, ctx.transcription))) v.ajouter('deny', "Harnais : Fef n'a rien écrit depuis que cette question est posée, il n'a pas pu y répondre. Une réponse se note après son message ; en attendant, « decider » si le choix se défait à peu de frais.");
    }
    // T18 : l'outil d'ajout au journal central écrit hors du projet, ce que le contrôle après coup
    // ne suit pas ; réservé à Piloto. Un mot qui le nomme (sans blanc : pas une phrase citée), dans
    // la commande comme dans un script lancé ou une commande passée à lancer.mjs.
    // T19 (N-02) : un mot à jokers, à accolades ou au nom court qui peut le désigner compte comme lui
    // (par joker, sauf pour un verbe de lecture dont la sortie n'est lue par personne : `ls outils/*.mjs`) ;
    // un script de node calculé (`(gi …).FullName`, `$(…)`, variable inconnue) est une lecture incertaine.
    // T25a (C-03) : une copie par un joker large (`cp outils/*.mjs .tmp/o/`) ne lance pas l'outil ; la copie
    // garde son nom, et la lancer reste refusé (`node .tmp/o/journal-global.mjs`). Une copie qui le vise
    // (`cp outils/journal-g* .tmp/j.mjs`, renommée) reste refusée.
    // Une sortie seulement raccourcie ou triée (`grep x outils/*.mjs | cut -c1-200 | head`) n'est lue par personne non plus.
    const lectureSimple = LECTURE.has(nomVerbe(effective[0] || '')) && (!sortieLue || (!options.capture && tubeDeLecture(segs, n, commande, genre)));
    const copieLarge = lectureSimple || COPIES.has(nomVerbe(effective[0] || ''));
    // T25b : un verbe de lecture lancé par find -exec sur les fichiers trouvés (`find . -name '*.mjs' -exec
    // grep -l x {} +`) ne lance pas l'outil ; sans cette exception, chaque recherche du projet était refusée.
    const lectureParFind = !!options.parFind && LECTURE.has(nomVerbe(effective[0] || ''));
    if (!ctx.principal && !lectureParFind && m.some((x) => { const d = designeOutilJournal(x, genre, cwd); return d === 'nom' || (d === 'joker' && !lectureSimple) || (d === 'large' && !copieLarge); })) {
      v.ajouter('deny', "outils/journal-global.mjs est réservé à Piloto : il ajoute une entrée au journal central. Écris à Piloto dans coordination/piloto.md.");
    }
    // T24 : un script désigné par une variable de boucle aux valeurs écrites est contrôlé valeur par valeur.
    const scriptNode = !ctx.principal && !tolerant ? scriptJs(effective) : null;
    if (scriptNode !== null) {
      const formes = formesScriptJs(scriptNode, genre, boucles);
      if (!formes) incertain(ctx, v, `script de ${nomVerbe(effective[0])} calculé : ${scriptNode}`);
      else if (formes.some((f) => f !== scriptNode && designeOutilJournal(f, genre, cwd))) {
        v.ajouter('deny', "outils/journal-global.mjs est réservé à Piloto : il ajoute une entrée au journal central. Écris à Piloto dans coordination/piloto.md.");
      } else if (formes.some((f) => jokerSurEcrits(f, cwd, genre, ecritsCommande))) {
        // T25a : la copie large de outils/ est permise ; le disque ne montre pas encore ce qu'elle a posé.
        incertain(ctx, v, `script de ${nomVerbe(effective[0])} désigné par un joker là où la commande vient d'écrire : ${scriptNode}`);
      }
    }

    // 4. Écritures shell hors du projet (tous les agents), dossiers du système compris ;
    //    journal du garde-fou (R-GARDE-17) ;
    //    5. Écritures shell hors de la zone d'un sous-agent.
    //    Une cible calculée (substitution) est refusée ; une variable inconnue
    //    est une lecture incertaine (R-GARDE-21 et 23).
    const zones = ctx.principal ? null : zonesDe(ctx);
    const ecritures = ciblesEcriture(ms, redirections, genre).flatMap((ecrite) => {
      if (NEUTRE.test(ecrite)) return [];
      // Flux de données (R-GARDE-26) : refusé à tous, avant la lecture incertaine (`a.txt::$DATA` n'est pas une variable).
      if (situer(ecrite, genre, cwd).flux) {
        v.ajouter('deny', `Commande refusée : ${ecrite} désigne un flux de données (« : » après le nom du fichier) ; le garde-fou ne peut pas situer ce qu'il touche. Écris le nom du fichier sans « : ».`);
        return [];
      }
      return cibleLisible(ecrite, 'cible');
    });
    // R-GARDE-38 : verbe d'écriture sans cible écrite, alimenté par un tube (`gci x | Remove-Item`,
    // `ls -d x | xargs rm`) : il écrit les chemins du producteur ; un producteur illisible est incertain.
    if (s.avant === '|' && segs[n - 1] && !tolerant) {
      const verbeEcrit = nomVerbe(effective[0]);
      const parXargs = m.some((x) => nomVerbe(x) === 'xargs') && ECRIT_TOUT.has(verbeEcrit);
      const psSansCible = genre === 'PowerShell' && PS_SUR_TUBE.has(verbeEcrit) && !ciblesEcriture(ms, redirections, genre).length;
      if (parXargs || psSansCible) {
        const producteur = cheminsProducteur(motsDeveloppes(segs[n - 1].mots, genre, cwd, locales).map((w) => w.texte), genre);
        if (producteur === null) incertain(ctx, v, `${verbeEcrit} écrit les chemins lus sur un tube`);
        else ecritures.push(...producteur.flatMap((c) => cibleLisible(c, 'cible')));
      }
    }
    // n-10, n-11 (T23, revue de Securo du lot B) : un dossier supprimé, déplacé ou remplacé emporte ce
    // qu'il contient. Cibles jugées aussi comme des dossiers (regleDossierProtege) : celles d'un verbe
    // qui supprime, déplace ou renomme ; pour une copie ou un déplacement vers un dossier existant,
    // chaque source arrive sous son nom (dest/nom), écriture ajoutée aux cibles et jugée de même.
    const dossiersVises = new Set();
    const copie = !tolerant ? copieOuDeplacement(effective, genre) : null;
    if (copie) {
      const clair = (x) => !!x && !variableRestante(x) && !contientSubstitution(x, genre);
      if (copie.deplace) for (const x of copie.sources) dossiersVises.add(x);
      if (clair(copie.dest)) {
        let dossierExistant = false;
        try {
          dossierExistant = !copie.sansDossier && fs.statSync(resoudre(copie.dest, cwd, genre)).isDirectory();
        } catch {
          /* destination absente : c'est le nom final */
        }
        if (!dossierExistant) dossiersVises.add(copie.dest);
        else {
          for (const src of copie.sources.filter(clair)) {
            const nom = src.replace(/[\\/]+$/, '').split(/[\\/]/).pop();
            if (!nom || nom === '.' || nom === '..') continue;
            const c = `${copie.dest.replace(/[\\/]+$/, '')}/${nom}`;
            ecritures.push(c);
            dossiersVises.add(c);
          }
        }
      }
    } else if (!tolerant && (genre === 'PowerShell' ? DETRUIT_PS : DETRUIT).has(nomVerbe(effective[0] || ''))) {
      for (const c of ecritures) dossiersVises.add(c);
    }
    // R-GARDE-36 : fichiers dont le contenu change (chmod, touch, mkdir ne changent pas un script : seules leurs redirections comptent).
    const contenuInchange = ['chmod', 'chown', 'touch', 'mkdir', 'md', 'attrib', 'icacls'].includes(nomVerbe(effective[0]));
    for (const c of contenuInchange ? redirections.filter((r) => r.cible && redirectionEcrit(r, genre)).map((r) => r.cible) : ecritures) ecritsCommande.add(cle(resoudre(c, cwd, genre)));
    // Chaque cible est située (R-GARDE-26) : chemin lexical et chemin réel contrôlés.
    for (const c of ecritures) {
      const s = situer(c, genre, cwd);
      if (s.hors) {
        const montre = `${c} (${s.hors})`;
        v.ajouter('deny', `Écriture refusée : ${montre} est hors du projet. Les fichiers produits restent dans le projet (.tmp/ pour les temporaires).`);
        continue;
      }
      if (s.flux) {
        v.ajouter('deny', `Commande refusée : ${c} désigne un flux de données (« : » après le nom du fichier) ; le garde-fou ne peut pas situer ce qu'il touche. Écris le nom du fichier sans « : ».`);
        continue;
      }
      for (const p of lieux(ctx, s)) {
        if (journalCentral(ctx, p)) {
          refuserJournalCentral(ctx, p, v);
          continue;
        }
        if (dedans(p, ctx.racine) && estFiche(relatif(p, ctx.racine))) v.ajouter('deny', "Harnais : journaux/harnais/ est tenu par outils/revue.mjs seul (tests, verdicts, périmètre) ; personne n'y écrit directement, Piloto compris.");
        if (dedans(p, ctx.racine) && relatif(p, ctx.racine) === JOURNAL_GARDE) {
          if (ctx.principal) v.ajouter('ask', "Modification du journal du garde-fou (journaux/garde-fou.md) : accord de Fef requis. Le garde-fou y écrit seul ; une copie permet de voir une altération.");
          else v.ajouter('deny', "Écriture refusée : journaux/garde-fou.md est tenu par le garde-fou seul. Signale un refus à Piloto dans coordination/piloto.md.");
        }
        if (!ecriturePermise(ctx, p)) {
          const seule = lectureSeule(ctx, p) ? ' (lecture seule : ' + motifLectureSeule(ctx, p) + ')' : '';
          v.ajouter('deny', `Écriture refusée : ${p} est hors du projet${seule}. Les fichiers produits restent dans le projet (.tmp/ pour les temporaires).`);
          continue;
        }
        const rel = relatif(p, ctx.racine);
        // n-10, n-11 (T23) : dossier qui contient des fichiers du kit, le journal du garde-fou ou les boîtes.
        if (dossiersVises.has(c) && dedans(p, ctx.racine)) {
          const juge = JOKER.test(rel) && (genre === 'PowerShell' || !ecrits.get(c)?.cite) ? regleJokerProtege : regleDossierProtege;
          if (juge(ctx, rel, v, `${effective[0]} ${c}`, pointCache)) continue;
        }
        // Fichiers du kit (R-GARDE-40) et journaux des autres agents (D-13), comme pour Write et Edit ;
        // pour Piloto, .claude/hooks et les réglages ont déjà leur demande d'accord (motifs protégés).
        if (rel && !(ctx.principal && vers(rel, motifs, false, pointCache)) && (fichierDuKit(ctx, rel, v) || journalDAutrui(ctx, rel, v))) continue;
        if (zones && !dansZones(rel, zones)) {
          v.ajouter('deny', `Écriture refusée par le shell : ${rel || '(racine du projet)'} est hors de la zone de ${ctx.type} (${zones.join(', ') || 'aucune'}). Écris à Piloto si ce fichier doit changer.`);
        }
      }
    }

    // Variables affectées par ce segment : développées dans les suivants (R-GARDE-23) ;
    // toutes celles d'un segment fait d'affectations (`T=a F=b`, T24), dans l'ordre (`F=$T` voit T).
    const textesSeg = s.mots.map((w) => w.texte);
    for (const affectation of affectationsLocales(textesSeg, genre, s.mots.map((w) => w.brut ?? w.texte))) {
      const valeur = affectation.valeur === null || s.substitutions.length ? null : developper(affectation.valeur, cwd, locales);
      locales.set(affectation.nom, valeur === null || variableRestante(valeur) ? null : valeur);
      boucles.delete(affectation.nom);
    }
    // `for x in a b c` : valeurs écrites en clair (développées) ; sinon la variable reste inconnue.
    if (genre === 'Bash' && textesSeg[0] === 'for' && textesSeg[2] === 'in' && /^[A-Za-z_][A-Za-z0-9_]*$/.test(textesSeg[1] || '')) {
      const valeurs = s.substitutions.length ? [] : ms.slice(3).map((w) => w.texte);
      locales.set(textesSeg[1], null);
      if (valeurs.length && !valeurs.some((x) => variableRestante(x))) boucles.set(textesSeg[1], valeurs);
      else boucles.delete(textesSeg[1]);
    }
    // G-06 (revue du lot A) : variable réaffectée par read, readarray, for X, printf -v, -OutVariable,
    // $a,$b = … : sa valeur devient inconnue (lecture incertaine si elle sert de cible).
    // `exec {D}>f` (bash) : D reçoit le numéro du descripteur ouvert.
    const descripteurs = genre === 'Bash' ? s.redirections.map((r) => /^\{([A-Za-z_][A-Za-z0-9_]*)\}$/.exec(r.fd || '')?.[1]).filter(Boolean) : [];
    for (const nom of [...variablesReaffectees(textesSeg, genre, s.texte), ...descripteurs]) {
      locales.set(nom, null);
      boucles.delete(nom);
    }
    // shift : les paramètres positionnels ($1, $2…) d'un script avancent.
    if (genre === 'Bash' && nomVerbe(effective[0]) === 'shift') decalerPositionnels(locales, Number(effective[1] ?? 1) || 1);
    if (deplacement?.retour) suivi.revenir(s);
    else if (deplacement?.empile) suivi.empiler(s, deplacement.cible);
    else if (deplacement) suivi.changer(s, deplacement.cible);
  }
  // Corps qu'aucun segment ne porte (ne devrait pas arriver) : examinés au dossier de départ.
  for (const c of corps) if (!corpsVus.has(c)) examinerCorps(c, cwdDepart);
  return suivi.final();
}

// ---------------------------------------------------------------------------
// Point d'entrée
// ---------------------------------------------------------------------------

function examiner(entree, ctx) {
  const v = new Verdict();
  const t = entree.tool_input || {};
  const outil = entree.tool_name || '';
  retenirNiveau(ctx.racine);

  switch (outil) {
    case 'Read':
      verifierFichier(ctx, t.file_path, false, v);
      break;
    case 'Write':
    case 'Edit':
      verifierFichier(ctx, t.file_path, true, v);
      parolesDeFef(ctx, entree, v);
      heuresDesJournaux(ctx, entree, v);
      break;
    case 'NotebookEdit':
      verifierFichier(ctx, t.notebook_path, true, v);
      parolesDeFef(ctx, entree, v);
      break;
    // Outils de Claude Code (R-GARDE-39, décision D-12 de Fef) : un worktree ouvert par
    // Claude Code échappe au kit (hors de .claude/worktrees/, sans jonctions ni suivi par Piloto).
    case 'EnterWorktree':
    case 'ExitWorktree':
      v.ajouter('deny', `Outil ${outil} refusé : les worktrees du projet s'ouvrent et se ferment par « node outils/worktree.mjs ouvrir|fermer <sujet> » (jonctions, branche feature/, suivi par Piloto).`);
      break;
    case 'Agent':
    case 'Task':
      // isolation « worktree » (et toute autre isolation : « remote » sort de la machine et du garde-fou).
      if (t.isolation) v.ajouter('deny', `Sous-agent en isolation « ${t.isolation} » refusé : Claude Code le placerait hors des worktrees du kit et de leur suivi. Ouvre le worktree par « node outils/worktree.mjs ouvrir <sujet> », puis lance le sous-agent sans isolation, en lui donnant ce worktree.`);
      if (v.decision !== 'deny') {
        const plan = ctx.principal && ctx.type !== 'libre' ? barrierePlan(ctx.racine) : null;
        if (plan) v.ajouter('deny', plan);
      }
      if (v.decision !== 'deny') {
        const fable = lancementFable(ctx.racine, t, ctx.appel, ctx.principal);
        if (fable) v.ajouter(fable.decision, fable.raison);
      }
      const roleLance = String(t.subagent_type || '').trim().toLowerCase();
      if (SESSIONS.includes(roleLance)) v.ajouter('deny', `Harnais : « ${roleLance} » est une session de Fef, pas un sous-agent. Choisis un rôle de l'équipe, ou un agent ordinaire.`);
      if (ctx.type === 'libre' && ROLES_AGENTS.includes(roleLance)) v.ajouter('deny', `Harnais : ${roleLance} fait partie de l'équipe, seul Piloto le lance. Propose à Fef de lui confier ce travail par un ticket, ou lance un agent ordinaire.`);
      if (v.decision !== 'deny') placeDAgent(ctx, v, null, v.decision !== 'ask');
      break;
    // Un message relance un sous-agent arrêté : il reprend une place.
    case 'SendMessage':
      if (ctx.principal && t.to) placeDAgent(ctx, v, String(t.to));
      break;
    case 'Glob':
      verifierFichier(ctx, t.path || ctx.cwd, false, v);
      // G-12 : `..` dans le motif (alternatives comprises) ; sinon sa partie fixe, toujours située
      // (chemin réel : `.tmp/j/**` traverse une jonction), à partir du dossier cherché.
      if (t.pattern && globRemonte(t.pattern)) refuserRemontee(t.pattern, v);
      else if (t.pattern) {
        const base = t.path ? situer(String(t.path), 'Fichier', ctx.cwd).lexical : ctx.cwd;
        verifierFichier({ ...ctx, cwd: base }, prefixeGlob(t.pattern) || '.', false, v);
      }
      break;
    case 'Grep':
      verifierFichier(ctx, t.path || ctx.cwd, false, v);
      if (t.glob && globRemonte(t.glob)) refuserRemontee(t.glob, v);
      break;
    case 'Bash':
    case 'PowerShell':
    case 'Monitor':
      if (typeof t.command === 'string') {
        if (ctx.principal && ctx.type !== 'libre') oublierAccords(ctx.racine); // la session libre n'en demande aucun : ceux de Piloto restent
        verifierShell(ctx, t.command, outil, v);
        verifierGit(ctx, t.command, v, outil === 'PowerShell' ? 'PowerShell' : 'Bash');
        const refuse = !ctx.principal && ctx.type === 'concepto' ? refusDeConcepto(t.command, outil === 'PowerShell' ? 'PowerShell' : 'Bash', ctx.racine, ctx.cwd) : null;
        if (refuse !== null) {
          v.ajouter('deny', "Harnais : Concepto n'a le shell que pour lire (git, date, ls, wc, cat, head, tail, grep, sort, uniq, cut, fold, sed -n 3,54p, dans Bash, sans redirection ; en PowerShell, git et Get-Date) et rendre son verdict (node outils/revue.mjs …). Pour écrire : Write, Edit ; pour le reste, un message à Piloto.");
          v.ajouter('deny', `Morceau refusé : « ${refuse.replace(/\s+/g, ' ').trim().slice(0, 120)} ».`);
        }
        // G-05 : un shell de la commande change de branche, un autre écrit sur la branche courante.
        verifierBasculesCroisees(ctx, v);
        // Harnais : l'outil de revue reçoit l'identité de l'agent qui le lance.
        if (v.decision !== 'deny' && lireHarnais(ctx.racine)) {
          const h = examinerAppelRevue(ctx, t.command, outil);
          if (h && h.decision !== 'aucune') v.ajouter(h.decision, h.raison);
        }
        if (t.run_in_background && v.decision === 'ask' && v.raisons.some((r) => r.includes('Harnais : '))) {
          v.ajouter('deny', "Harnais : une commande qui demande l'accord de Fef se lance au premier plan ; en tâche de fond, son effet ne pourrait pas être rattaché à son accord.");
        }
        parolesDeFef(ctx, entree, v);
        heuresDesJournaux(ctx, entree, v);
      }
      // Une commande en tâche de fond rend la main tout de suite : le contrôle
      // après coup passerait avant ses écritures.
      if (t.run_in_background && !ctx.principal) {
        const permis = ctx.zones.arriere_plan_autorise || ['executo', 'grapho', 'grapho-releve'];
        if (!permis.includes(ctx.type)) {
          v.ajouter('deny', `Tâche de fond refusée pour ${ctx.type} : le garde-fou ne pourrait pas contrôler ce qu'elle écrit. Lance-la au premier plan par « node outils/lancer.mjs --agent ${ctx.type} --duree 9 -- <commande> » (durée bornée, sortie complète dans .tmp/${ctx.type}/sorties/) ; au-delà de 9 minutes, découpe-la (par exemple un fichier de tests à la fois).`);
        }
      }
      break;
    case 'AskUserQuestion': {
      const minutes = ctx.principal && ctx.type !== 'libre' ? absence(ctx.racine, entree.transcript_path) : null;
      if (minutes !== null) v.ajouter('deny', questionsEnFile(ctx.racine, minutes, t));
      break;
    }
    default:
      if (outil.startsWith('mcp__')) {
        const autorises = (ctx.zones.mcp_autorises || []).map((x) => new RegExp(`^(${x})$`));
        if (!autorises.some((r) => r.test(outil))) {
          v.ajouter('deny', `Outil ${outil} refusé : les outils MCP échappent au contrôle des chemins. Fef peut l'autoriser dans .claude/hooks/zones.json (mcp_autorises).`);
        }
      }
      break;
  }
  return v;
}

const ROLES_AGENTS = ['concepto', 'testo', 'codo', 'codo-renfort', 'executo', 'securo', 'grapho', 'grapho-releve'];
/** Nombre de sous-agents en même temps (agents_paralleles de configuration/harnais.json, choix de Fef). */
function placeDAgent(ctx, v, destinataire = null, reserver = true) {
  if (destinataire) {
    // Seuls les sous-agents déjà lancés dans cette session sont suivis ; un autre destinataire ne prend pas de place.
    let connus = {};
    try {
      connus = JSON.parse(fs.readFileSync(path.join(dossierEtat(ctx.racine), 'journaux-agents.json'), 'utf8')).agents || {};
    } catch {
      /* aucun agent suivi */
    }
    const actifs = agentsActifs(ctx.racine);
    // Par identifiant, ou par le nom du rôle (« testo ») : déjà au travail, il ne prend pas de place de plus.
    const role = destinataire.toLowerCase();
    const parNom = ROLES_AGENTS.includes(role.replace(/-\d+$/, ''));
    if (destinataire in actifs || (parNom && Object.keys(actifs).some((id) => connus[id]?.startsWith(role)))) return;
    if (!(destinataire in connus) && !parNom) return;
  }
  const raison = barriereAgents(ctx.racine, { reserver, transcription: ctx.transcription });
  if (raison) v.ajouter('deny', raison);
}

/** Règles de la table (regles-garde-fou.json, à côté de ce fichier) dont un message figure dans `raison`. */
function reglesDe(raison) {
  try {
    const table = JSON.parse(fs.readFileSync(new URL('./regles-garde-fou.json', import.meta.url), 'utf8'));
    const ids = table.regles.filter((r) => r.messages.some((m) => raison.includes(m)) || (r.id === 'harnais' && raison.includes('Harnais : '))).map((r) => r.id);
    return ids.length ? ids.join(',') : 'hors-table';
  } catch {
    return 'table-illisible';
  }
}

/**
 * Chaque refus ou demande d'accord est noté, daté, avec sa règle, dans
 * journaux/garde-fou.md : etat-run en fait le bilan et signale un refus répété,
 * que Piloto remonte au kit (journaux/pour-le-kit.md).
 */
function noterRefus(ctx, decision, raison) {
  try {
    const d = new Date();
    const z = (n) => String(n).padStart(2, '0');
    const quand = `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())} ${z(d.getHours())}:${z(d.getMinutes())}`;
    const texte = raison.replace(/\s+/g, ' ').slice(0, 200);
    noterJournalGarde(ctx.racine, `- ${quand} · ✋ ${ctx.type} · ${reglesDe(raison)} : ${decision === 'ask' ? '(accord de Fef demandé) ' : ''}${texte}\n`);
  } catch {
    /* le refus part quand même */
  }
}

function repondre(decision, raison) {
  process.stdout.write(
    JSON.stringify({
      hookSpecificOutput: {
        hookEventName: 'PreToolUse',
        permissionDecision: decision,
        permissionDecisionReason: `[garde-fou] ${raison}`,
      },
    }),
  );
}

const APRES = new Set(['PostToolUse', 'PostToolUseFailure']);
/** Claude Code peut lancer le garde-fou avec un autre Node que celui du shell : sa version est notée pour etat-run.mjs. */
function noterNode(racine) {
  const f = path.join(dossierEtat(racine), 'node-garde');
  try {
    if (fs.existsSync(f) && fs.readFileSync(f, 'utf8') === process.version) return;
    fs.mkdirSync(path.dirname(f), { recursive: true });
    fs.writeFileSync(f, process.version);
  } catch {
    /* simple information */
  }
}
let entree = {};
try {
  entree = lireEntree();
  const ctx = contexte(entree);
  noterNode(ctx.racine);
  ctx.appel = entree.tool_use_id;
  ctx.transcription = entree.transcript_path;
  try {
    reporterAttente(ctx.racine);
  } catch {
    /* repris au prochain appel */
  }
  if (APRES.has(entree.hook_event_name)) {
    if (noterReponse(ctx.racine, entree.tool_use_id)) noterPresence(ctx.racine);
    if (ctx.principal && entree.hook_event_name === 'PostToolUse') noterAccordModele(ctx.racine, entree.tool_use_id);
    if (['Agent', 'Task'].includes(entree.tool_name)) process.exit(0); // rien d'écrit à contrôler : l'agent lancé l'est à son tour
    // Écriture faite par un outil de fichiers : son auteur est noté, pour que
    // le contrôle après coup d'un autre agent ne la lui impute pas.
    const cible = entree.tool_input?.file_path || entree.tool_input?.notebook_path;
    if (entree.hook_event_name === 'PostToolUse' && ['Write', 'Edit', 'NotebookEdit'].includes(entree.tool_name) && cible) {
      const p = resoudre(String(cible), ctx.cwd, 'Fichier');
      if (dedans(p, ctx.racine)) noterEcriture(ctx, entree, relatif(p, ctx.racine));
    }
    let sortie = controlerApres(ctx, entree);
    // Harnais : ce que la commande a réellement mis sur la branche de développement.
    if (ctx.principal && ['Bash', 'PowerShell'].includes(entree.tool_name)) {
      const raison = apresCommande(ctx.racine, entree.tool_use_id);
      noterSignal(ctx.racine, raison);
      if (raison) sortie = { ...sortie, decision: 'block', reason: [sortie?.reason, `[garde-fou] ${raison}`].filter(Boolean).join('\n') };
    }
    if (sortie) process.stdout.write(JSON.stringify(sortie));
  } else {
    const v = examiner(entree, ctx);
    // Run lancé, Fef a dit qu'il s'absentait : une demande n'attend pas, elle devient un refus mis en file. Jamais l'inverse.
    // Une session classique est ouverte par Fef pour travailler avec lui : ses demandes l'attendent.
    if (ctx.principal && ctx.type !== 'libre' && v.decision === 'ask') {
      const minutes = absence(ctx.racine, entree.transcript_path);
      if (minutes !== null) {
        v.decision = 'deny';
        v.raisons = [demandeEnFile(ctx.racine, minutes, v.raisons.join(' '), entree.tool_input?.command || entree.tool_input?.file_path)];
        oublierAccords(ctx.racine);
      }
    }
    // Fef présent : toute demande lui est expliquée dans le chat avant de s'afficher (sa consigne du 2026-12-24).
    if (ctx.principal && (v.decision === 'ask' || (v.decision === 'aucune' && entree.tool_name === 'AskUserQuestion'))) {
      if (demandeExpliquee(ctx.racine, entree.transcript_path, entree.tool_use_id, { accord: entree.tool_name !== 'AskUserQuestion', session: ctx.type, action: actionDemandee(entree.tool_input) }) === false) {
        const demandes = v.raisons.join(' ') || (entree.tool_input?.questions || []).map((q) => q.question).join(' ');
        v.decision = 'deny';
        v.raisons = [`${SANS_EXPLICATION} ${demandes}`];
        noterDemandeRefusee(ctx.racine, ctx.type, entree.tool_input?.command || entree.tool_input?.file_path || entree.tool_name);
        if (ctx.type !== 'libre') oublierAccords(ctx.racine);
      } else noterDemande(ctx.racine, entree.tool_use_id, ctx.type);
    }
    if (v.decision !== 'aucune') {
      repondre(v.decision, v.raisons.join(' '));
      noterRefus(ctx, v.decision, v.raisons.join(' '));
      noterDecision(ctx.racine, { decision: v.decision, agent: ctx.type, regle: reglesDe(v.raisons.join(' ')), raison: v.raisons.join(' '), entree });
    }
    // Écriture permise sans question : annoncée tout de suite, avec le contenu
    // qu'elle va produire (voir noterEcriture).
    const cible = entree.tool_input?.file_path;
    if (v.decision === 'aucune' && ['Write', 'Edit'].includes(entree.tool_name) && cible) {
      const p = resoudre(String(cible), ctx.cwd, 'Fichier');
      const attendu = dedans(p, ctx.racine) ? contenuAttendu(entree, p) : null;
      if (attendu !== null) noterEcriture(ctx, entree, relatif(p, ctx.racine), true, attendu);
    }
    if (v.decision !== 'deny' && ['Bash', 'PowerShell'].includes(entree.tool_name)) {
      noterAvant(ctx, entree, v.decision);
      if (v.deplaceDev) noterCommande(ctx.racine, entree.tool_use_id, { question: v.decision === 'ask', fond: !!entree.tool_input?.run_in_background });
    }
  }
} catch (e) {
  // On échoue fermé : mieux vaut un refus expliqué qu'un accès non contrôlé.
  if (APRES.has(entree.hook_event_name)) {
    process.stdout.write(JSON.stringify({ systemMessage: `[garde-fou] Le contrôle après coup a échoué (${e.message}).` }));
  } else {
    repondre('deny', `Le garde-fou n'a pas pu examiner cet appel (${e.message}). Signale-le à Fef.`);
  }
}
process.exit(0);
