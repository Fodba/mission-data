// Harnais du cycle de développement (demande de Fef, 2026-12-23 : « Je ne veux pas que cela
// dépende de la bonne volonté de l'agent »). Partagé par outils/revue.mjs, qui tient les
// fiches des tickets, et par le garde-fou, qui refuse ce qu'une fiche ne prouve pas.
//
// Fiches : écrites par l'outil seul. Celles du dossier d'état du garde-fou font foi ; journaux/harnais/
// en garde l'archive, versionnée. Pourquoi (contre-revue de Securo) : l'arbre de travail suit la branche
// ouverte ; un passage sur main, un stash ou un git rm changeait l'état du harnais ou bloquait le projet.
// Identité : le garde-fou connaît l'agent qui lance l'outil ; il dépose un jeton à usage unique
// (action, ticket, rôle) que l'outil consomme. Sans jeton, l'outil refuse : un script ne peut
// donc pas rendre un verdict à la place d'un relecteur.

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { dossierEtat } from './garde-commun.mjs';
import { manquesRecette, texteManques } from './harnais-recette.mjs';
import { lireDemande } from './harnais-securite.mjs';
import { finsAnnoncees, sousMandat } from './harnais-autonomie.mjs';
import { refusCloture, refusVersion, resumeCloture, ticketsAFiger, versionsCloses } from './harnais-version.mjs';
import { PIECES, barriereExigences, conceptionExigee, exigencesAttendues, manquesConception, refusAjout, resumeConception } from './harnais-conception.mjs';
import { brancheDeveloppement } from '../../outils/branches.mjs';

export const DOSSIER_FICHES = 'journaux/harnais';
export const RELECTEURS = ['testo', 'securo', 'concepto'];
export const GRAVITES = ['bloquant', 'majeur', 'mineur'];
export const CAUSES = ['spécification', 'test', 'code', 'contenu', 'documentation', 'environnement'];
const TICKET = /^[A-Za-z][A-Za-z0-9_-]{0,30}$/;
/** Fiches qui ne sont pas des tickets : périmètre de la version, commits de la branche de développement, preuves de recette, pièces de conception, questions pour Fef. */
export const RESERVEES = ['perimetre', 'dev', 'recette', 'conception', 'questions'];
const JETON_VALABLE = 10 * 60000;
const JETON_ACCORD = 60 * 60000; // une demande d'accord peut attendre la réponse de Fef

/** Actions de outils/revue.mjs : rôles admis ; `accord` : Fef confirme chaque appel. */
export const ACTIONS = {
  tests: { roles: ['testo'] },
  demander: { roles: ['codo', 'codo-renfort', 'testo'] }, // testo : ticket qui ne change que des tests
  verdict: { roles: RELECTEURS },
  mineurs: { roles: ['piloto'] },
  rouvrir: { roles: ['piloto'] },
  regulariser: { roles: ['piloto'], accord: 'accepte sur la branche de développement du code sans revue' },
  liberer: { roles: ['piloto'], accord: "libère la place d'un sous-agent qui ne répond plus" },
  perimetre: { roles: ['piloto'], accord: 'fixe ou élargit le périmètre de la version en cours' },
  cloturer: { roles: ['piloto'], accord: 'clôt la version en cours et range ses fiches, pour ouvrir la suivante' },
  deroger: { roles: ['piloto'], accord: 'accepte un ticket sans les preuves du harnais' },
  adopter: { roles: ['piloto'], accord: 'met le harnais en route sur ce projet : tickets ouverts repris tels quels, périmètre fixé (détail : revue.mjs preparer)' },
  signaler: { roles: ['piloto'] },
  suite: { roles: ['executo', 'piloto'] },
  captures: { roles: ['grapho', 'grapho-releve'] },
  audit: { roles: ['securo'] },
  guides: { roles: ['testo'] },
  accepter: { roles: ['testo', 'concepto', 'securo'] },
  excepter: { roles: ['piloto'], accord: 'permet d\'avancer sans une preuve demandée (bêta, ou pièce de conception)' },
  securite: { roles: ['piloto'], accord: 'change ce que Securo exige sur ce projet' },
  conseil: { libre: true },
  bilan: { libre: true },
  preparer: { libre: true },
  etat: { libre: true },
  estimer: { libre: true },
};

// ---------------------------------------------------------------------------
// Réglages, plan, git
// ---------------------------------------------------------------------------

/** Réglages du harnais, ou null si le projet ne l'a pas. Un fichier illisible lève une erreur : on échoue fermé. */
export function lireHarnais(racine) {
  const f = path.join(racine, 'configuration', 'harnais.json');
  if (!fs.existsSync(f)) return null;
  let c;
  try {
    c = JSON.parse(fs.readFileSync(f, 'utf8'));
  } catch (e) {
    throw new Error(`configuration/harnais.json illisible : ${e.message}`);
  }
  const n = Number(c.agents_paralleles);
  return { exemplaire_max: 2, duree_max_minutes: 4, duree_suite_minutes: 9, voisins_max: 12, hors_revue: [], ...c, agents_paralleles: Number.isInteger(n) && n >= 1 ? n : 1 };
}

/**
 * Lignes d'un tableau Markdown sous le titre `## <titre>`, en objets. `decalees` (facultatif) reçoit les lignes qui n'ont
 * pas autant de colonnes que l'en-tête : { ligne, premiere, colonnes, attendues }.
 */
export function tableau(contenu, titre, decalees = []) {
  const lignes = contenu.split(/\r?\n/);
  const debut = lignes.findIndex((l) => l.trim().toLowerCase() === `## ${titre}`.toLowerCase());
  if (debut === -1) return [];
  const cellules = (l) => l.trim().replace(/^\||\|$/g, '').split(/(?<!\\)\|/).map((c) => c.trim().replace(/^`|`$/g, ''));
  // Jusqu'au titre suivant : dans les vrais plans, des tickets sont ajoutés après une phrase, ou même
  // après la légende des états, qui est un autre tableau. Sans en-tête à eux, ils suivent le premier.
  const rangs = [];
  let premier = null;
  let entetes = null;
  let precedente = null;
  for (const l of lignes.slice(debut + 1)) {
    if (/^## /.test(l)) break;
    if (!/^\s*\|/.test(l)) {
      entetes = premier;
      precedente = null;
      continue;
    }
    if (/^[\s|:-]+$/.test(l) && l.includes('-')) {
      if (precedente) {
        // La ligne d'avant était l'en-tête d'un autre tableau, pas un rang.
        if (entetes && rangs.pop() && decalees.at(-1)?.ligne === precedente) decalees.pop();
        entetes = cellules(precedente);
        premier ??= entetes;
      }
    } else if (entetes) {
      const c = cellules(l);
      const duTableau = entetes[0] === premier[0];
      if (duTableau && c.length !== entetes.length) decalees.push({ ligne: l, premiere: c[0], colonnes: c.length, attendues: entetes.length });
      rangs.push(duTableau ? Object.fromEntries(c.map((v, i) => [entetes[i], v])) : null);
    }
    precedente = l;
  }
  return rangs.filter(Boolean);
}

/** Tickets du plan de la copie principale. */
export function ticketsDuPlan(racine) {
  try {
    return tableau(fs.readFileSync(path.join(racine, 'configuration', 'plan.md'), 'utf8'), 'Tickets').filter((t) => t.Id);
  } catch {
    return [];
  }
}

/** « fait », même annoté (« fait (mergé 81e86cb) »). */
export const estFait = (t) => /^fait(?![\p{L}])/iu.test((t['État'] || '').trim());
export const estSensible = (t) => /sensible/i.test(t['Sécurité'] || '') && !/^non\b/i.test(t['Sécurité'].trim());
export const ticketsDeBranche = (racine, branche) => ticketsDuPlan(racine).filter((t) => t.Branche === branche);

/**
 * Ticket qui porte la fiche d'une branche. Une branche partagée par plusieurs tickets n'a qu'une
 * fiche, puisqu'elle se relit et se merge d'un bloc : celle déjà ouverte, sinon celle du premier
 * ticket pas fait. Un ticket retiré du plan garde sa fiche.
 */
export function ticketDeBranche(racine, branche) {
  const tous = ticketsDeBranche(racine, branche);
  // Ticket fait, dont le commit accepté est bien sur la branche de développement : sa fiche est close, le suivant de
  // la même branche a la sienne (ClaudeUI, T59-e puis T59-g). « fait » sans merge ne remet rien à zéro.
  const close = (x) => tous.some((t) => t.Id === x.ticket && estFait(t)) && tous.some((t) => t.Id !== x.ticket && !estFait(t)) && x.etat === 'accepte' && git(racine, 'merge-base', '--is-ancestor', x.commit, `refs/heads/${brancheDeveloppement(racine)}`) !== null;
  const f = lireFiches(racine).find((x) => x.branche === branche && !close(x));
  if (f) return tous.find((t) => t.Id === f.ticket) || { Id: f.ticket, Branche: branche };
  return tous.find((t) => !estFait(t)) || tous[0] || null;
}

/** Ce worktree est-il dans .claude/worktrees/ ? Ailleurs, les agents ne peuvent ni y écrire ni y lancer de tests. */
export function dansProjet(racine, wt) {
  const r = path.relative(path.join(racine, '.claude', 'worktrees'), wt);
  return !!r && !r.startsWith('..') && !path.isAbsolute(r);
}

/** Dossier du worktree où `branche` est ouverte (hors copie principale), ou null. */
export function worktreeDe(racine, branche) {
  const trouves = [];
  for (const bloc of (git(racine, 'worktree', 'list', '--porcelain') || '').split(/\r?\n\r?\n/).slice(1)) {
    if (/^branch refs\/heads\/(.+)$/m.exec(bloc)?.[1] === branche) trouves.push(path.resolve(/^worktree (.+)$/m.exec(bloc)[1]));
  }
  // Ouverte deux fois (hors du projet avant la greffe, puis dedans) : celui du projet.
  return trouves.find((x) => dansProjet(racine, x)) || trouves[0] || null;
}

export function git(dossier, ...args) {
  try {
    return execFileSync('git', ['-C', dossier, ...args], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 5e7, env: { ...process.env, GIT_OPTIONAL_LOCKS: '0' } }).trim();
  } catch {
    return null;
  }
}
const lignes = (t) => (t ? t.split(/\r?\n/).filter(Boolean) : []);
/**
 * Fichiers changés entre deux commits. Un échec de git n'est pas « aucun fichier » : il ferait disparaître un relecteur.
 * `--merge-base` : depuis chaque ancêtre commun. Il y en a plusieurs quand une correction livrée a été reportée
 * sur la branche de développement ; `git diff --merge-base` échoue alors, et le ticket restait coincé.
 */
export function fichiersEntre(dossier, de, vers, ...o) {
  if (o.includes('--merge-base')) {
    const bases = lignes(git(dossier, 'merge-base', '--all', de, vers));
    if (!bases.length) throw new Error(`comparaison impossible entre ${de} et ${vers} : aucun ancêtre commun`);
    const reste = o.filter((x) => x !== '--merge-base');
    return [...new Set(bases.flatMap((b) => fichiersEntre(dossier, b, vers, ...reste)))];
  }
  const sortie = git(dossier, '-c', 'core.quotepath=off', 'diff', '--name-only', ...o, de, vers);
  if (sortie === null) throw new Error(`comparaison impossible entre ${de} et ${vers}`);
  return lignes(sortie);
}

/** Motif avec {a,b} → tous les motifs qu'il désigne. */
const developperMotif = (m) => {
  const x = /^(.*?)\{([^{}]*)\}(.*)$/.exec(m);
  return x ? x[2].split(',').flatMap((c) => developperMotif(x[1] + c + x[3])) : [m];
};
/**
 * Motif de chemin → expression régulière : * dans un dossier, ** à travers les dossiers. « src/auth »,
 * « src/auth/ », « ./src/auth/** » et « src\\auth\\** » désignent tous le contenu du dossier : un motif
 * mal écrit ne doit pas écarter un relecteur sans bruit.
 */
export function motif(m) {
  const n = m.trim().replace(/\\/g, '/').replace(/^(\.\/)+/, '').replace(/\/+$/, '');
  const re = n.replace(/[.+^${}()|[\]]/g, '\\$&').replace(/\*\*\/?|\*|\?/g, (x) => (x === '**/' ? '(?:.*/)?' : x === '**' ? '.*' : x === '*' ? '[^/]*' : '[^/]'));
  return new RegExp(`^${re}${/[*?]/.test(n.split('/').at(-1)) ? '' : '(?:/.*)?'}$`, 'i');
}
export const correspond = (f, motifs) => (motifs || []).flatMap(developperMotif).some((m) => motif(m).test(f));

// ---------------------------------------------------------------------------
// Fiches
// ---------------------------------------------------------------------------

const reconnus = new Set();
/**
 * Dossier d'état du harnais. Il ne dépend que du chemin du projet : l'état d'un projet supprimé puis
 * refait au même endroit est mis de côté, reconnu au premier commit du dépôt.
 */
export function etatHarnais(racine) {
  const d = path.join(dossierEtat(racine), 'harnais');
  if (reconnus.has(d)) return d;
  const connu = lireTexte(path.join(d, 'depot'));
  if (connu !== null) {
    const premiers = premiersCommits(racine);
    if (premiers.length && !premiers.includes(connu)) fs.renameSync(d, `${d}-ancien-${Date.now()}`);
  }
  reconnus.add(d);
  return d;
}
const premiersCommits = (racine) => lignes(git(racine, 'rev-list', '--max-parents=0', `refs/heads/${brancheDeveloppement(racine)}`));
const empreinte = (texte) => crypto.createHash('sha256').update(texte.replace(/\r\n/g, '\n')).digest('hex');

export function verifierNom(ticket) {
  if (!TICKET.test(ticket || '')) throw new Error(`identifiant de ticket invalide : ${ticket}`);
  return ticket;
}
const cheminFiche = (racine, nom) => path.join(racine, DOSSIER_FICHES, `${verifierNom(nom)}.json`);

const cheminEtat = (racine, nom) => path.join(etatHarnais(racine), 'fiches', `${verifierNom(nom)}.json`);
const lireTexte = (f) => {
  try {
    return fs.readFileSync(f, 'utf8');
  } catch (e) {
    if (e.code === 'ENOENT') return null;
    throw e;
  }
};
/** La copie principale est-elle sur la branche de développement (là où vit l'archive des fiches) ? */
export function surDeveloppement(racine) {
  const tete = lireTexte(path.join(racine, '.git', 'HEAD'));
  return tete?.trim() === `ref: refs/heads/${brancheDeveloppement(racine)}`;
}

/** Fiches rangées avec une version close (harnais-version.mjs) : leur ancienne archive, si elle revient, ne compte plus. */
export const CLOTURE = 'cloture.json';
export function lireCloture(racine) {
  const t = lireTexte(path.join(etatHarnais(racine), CLOTURE));
  return t === null ? [] : JSON.parse(t).noms;
}

/**
 * Fiche d'un ticket, ou null. `integrite` : `ok`, ou `sans-copie` (dossier temporaire vidé : l'archive
 * du projet est reprise, et le doute reste noté jusqu'à l'accord de Fef).
 */
export function lireFiche(racine, nom) {
  const etat = lireTexte(cheminEtat(racine, nom));
  if (etat !== null) {
    const fiche = JSON.parse(etat);
    return { ...fiche, integrite: fiche.non_verifiee ? 'sans-copie' : 'ok' };
  }
  if (lireCloture(racine).includes(nom)) return null;
  const archive = surDeveloppement(racine) ? lireTexte(cheminFiche(racine, nom)) : git(racine, 'show', `refs/heads/${brancheDeveloppement(racine)}:${DOSSIER_FICHES}/${verifierNom(nom)}.json`);
  return archive === null ? null : { ...JSON.parse(archive), integrite: 'sans-copie' };
}

const poser = (f, texte) => {
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(`${f}.tmp`, texte);
  fs.renameSync(`${f}.tmp`, f);
};
const normal = (t) => t?.replace(/\r\n/g, '\n');

export function ecrireFiche(racine, nom, fiche) {
  if (!surDeveloppement(racine)) throw new Error(`la copie principale n'est pas sur ${brancheDeveloppement(racine)}, où vivent les fiches du harnais : reviens-y d'abord (git switch ${brancheDeveloppement(racine)})`);
  const { integrite, ...reste } = fiche;
  // Reprise d'une fiche sans copie : le doute reste noté, le merge demandera l'accord de Fef.
  if (integrite === 'sans-copie') reste.non_verifiee = true;
  const depot = path.join(etatHarnais(racine), 'depot');
  if (!fs.existsSync(depot)) poser(depot, premiersCommits(racine)[0] || '');
  poser(cheminEtat(racine, nom), JSON.stringify(reste, null, 2) + '\n');
  // Toute archive effacée ou modifiée depuis est remise en état.
  const d = path.join(etatHarnais(racine), 'fiches');
  for (const f of fs.readdirSync(d).filter((x) => x.endsWith('.json'))) {
    const texte = lireTexte(path.join(d, f));
    const archive = path.join(racine, DOSSIER_FICHES, f);
    if (normal(lireTexte(archive)) !== texte) poser(archive, texte);
  }
}

/**
 * Fichiers d'un dossier et de ses sous-dossiers, en chemins relatifs. Pas l'option « recursive » de readdirSync : un Node
 * d'avant 18.17 l'ignore sans rien dire, et le garde-fou peut tourner avec un autre Node que l'outil.
 */
export function fichiersSous(dossier, rel = '') {
  return fs.readdirSync(path.join(dossier, rel), { withFileTypes: true }).flatMap((e) => {
    const f = path.join(rel, e.name);
    return e.isDirectory() ? fichiersSous(dossier, f) : [f];
  });
}

/** Toutes les fiches de tickets (périmètre et branche de développement à part). */
export function lireFiches(racine) {
  const noms = new Set();
  const lister = (d) => (fs.existsSync(d) ? fs.readdirSync(d) : []);
  const archives = surDeveloppement(racine) ? lister(path.join(racine, DOSSIER_FICHES)) : lignes(git(racine, 'ls-tree', '--name-only', `refs/heads/${brancheDeveloppement(racine)}:${DOSSIER_FICHES}`));
  for (const f of [...lister(path.join(etatHarnais(racine), 'fiches')), ...archives]) if (f.endsWith('.json')) noms.add(f.slice(0, -5));
  return [...noms].filter((n) => !RESERVEES.includes(n)).sort().map((n) => lireFiche(racine, n)).filter(Boolean);
}

/** Tours de revue d'une fiche, le courant compris. */
export const toursDe = (fiche) => [...(fiche.historique || []), ...(fiche.tour && !fiche.annule ? [{ tour: fiche.tour, commit: fiche.commit, verdicts: fiche.verdicts || {} }] : [])];
export const graves = (defauts) => (defauts || []).filter((d) => d.gravite !== 'mineur');

const lirePid = (v) => {
  try {
    return Number(fs.readFileSync(path.join(v, 'pid'), 'utf8')) || null;
  } catch {
    return null;
  }
};
export const vivant = (pid) => {
  try {
    process.kill(pid, 0);
    return true;
  } catch (e) {
    return e.code !== 'ESRCH';
  }
};
/** Retire un verrou abandonné. Écarté d'abord d'un seul geste : si un autre l'a repris entre-temps, il lui est rendu. */
function retirerVerrou(v, pid) {
  if (lirePid(v) !== pid) return; // repris par un autre depuis la lecture
  const ecarte = `${v}.${process.pid}`;
  fs.renameSync(v, ecarte);
  if (lirePid(ecarte) !== pid) return fs.renameSync(ecarte, v);
  fs.rmSync(ecarte, { recursive: true, force: true });
}

/** Au-delà, Windows a pu donner le numéro du verrou à un autre programme : deux heures pour des tests, cinq minutes pour une fiche. */
const reattribue = (nom) => (nom === 'tests' ? 2 * 3600000 : 300000);
/**
 * Test encore en vie dont le shell est mort avec lancer.mjs (Windows ne l'arrête pas) : cherché par le numéro de ce
 * shell, qu'il garde pour parent. Une seconde environ, seulement au moment de reprendre un verrou abandonné.
 */
function orphelin(v) {
  const shell = Number(lireTexte(path.join(v, 'enfant')));
  if (process.platform !== 'win32' || !shell) return null;
  try {
    const depuis = Math.round(fs.statSync(v).birthtimeMs / 1000) - 5;
    const ps = `Get-CimInstance Win32_Process -Filter "ParentProcessId=${shell}" | Where-Object { ([DateTimeOffset]$_.CreationDate).ToUnixTimeSeconds() -ge ${depuis} } | Select-Object -First 1 -ExpandProperty ProcessId`;
    return Number(execFileSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command', ps], { encoding: 'utf8', timeout: 20000, windowsHide: true, stdio: ['ignore', 'pipe', 'ignore'] }).trim()) || null;
  } catch {
    return null; // illisible : comme avant, le verrou est repris
  }
}
/** Processus vivant qui tient le verrou : revue.mjs, ou à défaut le test qu'il a lancé et qui lui survit ; null si aucun. */
function tenant(v) {
  const p = [lirePid(v), ...['lanceur', 'enfant'].map((n) => Number(lireTexte(path.join(v, n))) || null)];
  return p.find((x) => x && vivant(x)) || null;
}

/**
 * Exécute `f` seul : un verrou par nom et par projet, repris dès que ses processus ont disparu. Sans numéro (kit
 * d'avant), il est repris après `age` ms ; tenu par un processus vivant, jamais sur l'âge que calcule le demandeur.
 */
export function avecVerrou(racine, nom, f, { attente = 10000, age = 30000 } = {}) {
  const v = path.join(etatHarnais(racine), `${nom}.verrou`);
  fs.mkdirSync(path.dirname(v), { recursive: true });
  const fin = Date.now() + attente;
  let reste = null; // test orphelin qui tourne encore
  for (;;) {
    try {
      fs.mkdirSync(v);
      fs.writeFileSync(path.join(v, 'pid'), String(process.pid));
      break;
    } catch {
      try {
        const pid = lirePid(v);
        const vieux = Date.now() - fs.statSync(v).mtimeMs;
        reste = pid && !tenant(v) ? orphelin(v) : null;
        if (pid ? (!tenant(v) && !reste) || vieux > reattribue(nom) : vieux > age) {
          retirerVerrou(v, pid);
          continue;
        }
      } catch {
        /* libéré ou repris entre-temps : on réessaie, dans la limite du délai */
      }
      if (Date.now() > fin) throw new Error(nom === 'tests' ? `des tests du harnais tournent déjà dans ce projet (${reste ? `processus ${reste}, resté seul après un arrêt : demande à Piloto de l'arrêter` : tenant(v) ? `processus ${tenant(v)}` : 'processus inconnu'}) : un seul lancement à la fois. Recommence quand ils sont finis ; les autres projets n'y sont pour rien` : `fiche occupée (${nom}) : recommence`);
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 100);
    }
  }
  try {
    return f();
  } finally {
    if (lirePid(v) === process.pid) fs.rmSync(v, { recursive: true, force: true });
  }
}

// ---------------------------------------------------------------------------
// Jetons : l'identité vient du garde-fou
// ---------------------------------------------------------------------------

const fichierJeton = (racine, action, ticket, role) => path.join(etatHarnais(racine), `jeton-${action}-${ticket || 'projet'}-${role}`);

/**
 * Ce que l'action accepterait au moment de l'appel : branches et commits. Montré à Fef dans la question,
 * et lié au jeton : un commit ajouté avant sa réponse n'est pas couvert par son accord.
 */
export function etatVise(racine, action, args) {
  const valeur = (o) => (args.includes(o) ? args[args.indexOf(o) + 1] || '' : '');
  const dev = brancheDeveloppement(racine);
  const decrire = (branche) => {
    const sha = branche && git(racine, 'rev-parse', '--verify', '--quiet', `refs/heads/${branche}`);
    const n = sha && Number(git(racine, 'rev-list', '--count', `refs/heads/${dev}..${sha}`));
    return sha ? `${branche}, ${sha.slice(0, 7)}, ${n} commit${n > 1 ? 's' : ''}` : 'aucune branche';
  };
  if (action === 'regulariser') return `${dev}, ${(git(racine, 'rev-parse', `refs/heads/${dev}`) || '').slice(0, 7)}`;
  if (action === 'securite') return lireDemande(racine, valeur('--fichier')).lignes.join(' · ');
  if (action === 'cloturer') return resumeCloture(racine, valeur('--version'));
  if (action === 'perimetre' && args.includes('--figer')) return [conceptionExigee(racine) ? resumeConception(racine) : '', versionsCloses(racine).length ? `nouvelle version : ${ticketsAFiger(racine).map((t) => t.Id).join(', ')}` : ''].filter(Boolean).join(' ; ');
  if (action === 'perimetre' && valeur('--ajouter') && conceptionExigee(racine)) {
    const attendues = exigencesAttendues(racine, ajoutes(racine, valeur('--ajouter')));
    if (attendues.length) return `${valeur('--ajouter')} ; exigences encore à créer : ${attendues.join(', ')}`;
  }
  if (action === 'excepter' && valeur('--piece')) return manquesConception(racine).refus.find((r) => r.piece === valeur('--piece'))?.texte || `${valeur('--piece')} : rien ne manque`;
  if (action === 'excepter') {
    const sha = git(racine, 'rev-parse', `refs/heads/${dev}`) || '';
    return `${dev}, ${sha.slice(0, 7)} ; il manque : ${texteManques(manquesRecette(racine, sha)) || 'rien'}`;
  }
  const ids = action === 'deroger' ? [valeur('--ticket')] : action === 'adopter' ? valeur('--acceptes').split(',').map((x) => x.trim()).filter(Boolean) : [];
  const plan = ids.length ? ticketsDuPlan(racine) : [];
  const vises = ids.map((id) => `${id} (${decrire(plan.find((t) => t.Id === id)?.Branche)})`);
  if (action === 'adopter' && lireFiche(racine, 'dev')?.base) {
    // Remise en route : tout ce qui est arrivé pendant l'arrêt serait accepté.
    const sha = git(racine, 'rev-parse', `refs/heads/${dev}`) || '';
    const depuis = lireTexte(path.join(etatHarnais(racine), 'dev.vu')) || lireFiche(racine, 'dev').base;
    const n = Number(git(racine, 'rev-list', '--first-parent', '--count', `${depuis}..${sha}`));
    vises.push(`${dev}, ${sha.slice(0, 7)}, ${n} commit${n > 1 ? 's' : ''} arrivé${n > 1 ? 's' : ''} depuis le dernier contrôle`);
  }
  // Projet qui met le harnais en route et choisit sa sécurité : une seule question.
  const secu = action === 'adopter' && valeur('--fichier') ? `sécurité : ${lireDemande(racine, valeur('--fichier')).lignes.join(' · ')}` : '';
  return [vises.join(', '), secu].filter(Boolean).join(' ; ');
}

/** `args` : arguments exacts de l'appel ; un accord donné pour l'un ne sert pas à l'autre. */
const marque = (racine, action, args) => empreinte([...args, etatVise(racine, action, args)].join('\0'));
export function deposerJeton(racine, action, ticket, role, args) {
  fs.mkdirSync(etatHarnais(racine), { recursive: true });
  fs.writeFileSync(fichierJeton(racine, action, ticket, role), marque(racine, action, args));
}

export function consommerJeton(racine, action, ticket, role, args) {
  const f = fichierJeton(racine, action, ticket, role);
  try {
    const age = Date.now() - fs.statSync(f).mtimeMs;
    const bon = fs.readFileSync(f, 'utf8') === marque(racine, action, args);
    fs.unlinkSync(f);
    return bon && age < (ACTIONS[action].accord ? JETON_ACCORD : JETON_VALABLE);
  } catch {
    return false;
  }
}
/** Une nouvelle commande de Piloto annule tout accord demandé et pas encore servi : après un refus de Fef, rien ne reste. */
export function oublierAccords(racine) {
  const d = etatHarnais(racine);
  if (!fs.existsSync(d)) return;
  for (const f of fs.readdirSync(d)) if (ACTIONS[/^jeton-([a-z]+)-/.exec(f)?.[1]]?.accord) fs.rmSync(path.join(d, f), { force: true });
}
const SANS_TICKET = ['perimetre', 'cloturer', 'regulariser', 'liberer', 'adopter', 'signaler', 'suite', 'captures', 'audit', 'guides', 'accepter', 'excepter', 'securite'];
export const cibleJeton = (action, ticket) => (SANS_TICKET.includes(action) ? null : ticket);

/** Programmes qui lisent ou rangent le fichier de l'outil, sans le lancer. */
const SANS_LANCER = /^(cat|head|tail|less|more|grep|egrep|fgrep|rg|sed|awk|wc|ls|dir|stat|diff|cmp|file|find|test|\[|echo|printf|git|cp|mv|rm|touch|type|get-content|gc|select-string|sls|get-item|gi|get-childitem|gci|write-output|write-host|get-filehash|sha256sum)$/i;
/** Arguments d'un segment qui lance `outils/<nom>`, ou null s'il ne fait que le lire, le ranger ou le vérifier. */
export function lanceOutil(mots, nom) {
  const i = mots.findIndex((x) => x.split(/[\\/]+/).slice(-2).join('/').toLowerCase() === `outils/${nom}`);
  if (i === -1) return null;
  const programme = path.basename(mots[0].replace(/\\/g, '/')).replace(/\.exe$/i, '');
  return i > 0 && (SANS_LANCER.test(programme) || /^(--check|-c)$/.test(mots[1])) ? null : mots.slice(i + 1);
}
/**
 * Un segment de commande lance l'outil autrement que seul sur la ligne et en clair (`cd . && …`, tube,
 * bash -c, ./outils/revue.mjs, bun…) : raison du refus, ou null. Pourquoi (revue de Securo) : après un
 * refus de Fef, une variante de la même commande passait avec le jeton déposé pour la question.
 */
export function appelDetourne(mots, commande, profondeur, racine) {
  const i = mots.findIndex((x) => /(^|[\\/])outils[\\/]+revue\.mjs$/i.test(x));
  if (i === -1) return null;
  const programme = path.basename(mots[0].replace(/\\/g, '/')).replace(/\.exe$/i, '');
  if (i > 0 && (SANS_LANCER.test(programme) || /^(--check|-c)$/.test(mots[1]))) return null;
  const regle = Object.hasOwn(ACTIONS, mots[i + 1] || '') ? ACTIONS[mots[i + 1]] : null;
  // Sans action, l'outil n'affiche que son usage.
  if (regle?.libre || mots[i + 1] === undefined || DEMANDE_AIDE.test(mots[i + 1]) || (profondeur === 0 && appelRevue(commande, racine))) return null;
  return 'Harnais : outils/revue.mjs se lance dans un envoi à part. Envoie cette commande seule, sans rien avant ni après, écrite en clair (node outils/revue.mjs <action> …) ; écris ton fichier dans une commande précédente. Ni script, ni autre outil.';
}

/** « codo-1 », « codo-2 » : le nom dans l'équipe, pour le rôle « codo ». */
export const roleDe = (agent) => agent?.replace(/^codo-\d+$/, 'codo');

// Barres inverses (PowerShell) et accents : écriture ordinaire d'un chemin. En Bash, `\` changerait le mot reçu :
// l'outil refuserait, le jeton est lié aux mots lus ici.
export const APPEL = /^\s*node(?:\.exe)?[ \t]+(?:\.[\\/])?outils[\\/]revue\.mjs((?:[ \t]+(?:[\w./\\:=@,+À-ÿœŒ-]+|"[^"$`\\]*"|'[^'"]*'))*)\s*$/;

/** `cd <dossier> &&` devant, `2>&1`, `| tail -N` ou `| head -N` derrière : habitudes des agents, sans effet sur l'appel. */
const CD = /^\s*cd[ \t]+("[^"$`]+"|'[^']+'|[^\s;&|"'$`]+)[ \t]*(?:&&|;)[ \t]*/;
const COUPE = /(?:[ \t]+2>&1)?(?:[ \t]*\|[ \t]*(?:(?:tail|head)(?:[ \t]+(?:-n[ \t]*)?-?\d+)?|Select-Object[ \t]+-(?:First|Last)[ \t]+\d+))?[ \t]*$/i;
const DEMANDE_AIDE = /^(--?aide|aide|--help|-h|2>&1)$/;
export const memeDossier = (a, b) => {
  const f = (d) => path.resolve(d.replace(/^["']|["']$/g, '').replace(/^\/([A-Za-z])(?=\/|$)/, process.platform === 'win32' ? '$1:' : '/$1'));
  return process.platform === 'win32' ? f(a).toLowerCase() === f(b).toLowerCase() : f(a) === f(b);
};
/**
 * Appel de l'outil, seul sur la ligne ou dans une enveloppe sans effet (retours des essais du 2026-12-23 : plus de
 * dix refus pour un `cd` ou un `| tail`). Rend { nue, cd } ou null. Une action qui demande l'accord de Fef n'a pas
 * droit à l'enveloppe : il doit voir exactement ce qu'il accepte.
 */
export function appelRevue(commande, racine) {
  if (APPEL.test(commande)) return { nue: commande, cd: false };
  const m = CD.exec(commande);
  if (m && (!path.isAbsolute(m[1].replace(/^["']|["']$/g, '')) || !memeDossier(m[1], racine))) return null;
  const nue = (m ? commande.slice(m[0].length) : commande).replace(COUPE, '');
  const a = APPEL.exec(nue);
  if (!a || ACTIONS[a[1].trim().split(/[ \t]+/)[0]]?.accord) return null;
  return { nue, cd: !!m };
}

/**
 * Appel de l'outil examiné par le garde-fou : null si la commande n'en est pas un, écrit seul et en
 * clair (l'outil refusera, faute de jeton) ; sinon { decision, raison } après dépôt du jeton.
 */
export function examinerAppelRevue(ctx, commande, outil = 'Bash') {
  const appel = appelRevue(commande, ctx.racine);
  // Depuis un autre dossier, l'appel n'est pas celui-ci, sauf `cd` vers la racine devant.
  if (!appel || (!appel.cd && path.resolve(ctx.cwd) !== ctx.racine)) return null;
  const m = APPEL.exec(appel.nue);
  const mots = (m[1].match(/"[^"]*"|'[^']*'|[^\s"']+/g) || []).map((x) => x.replace(/^(["'])([\s\S]*)\1$/, '$2'));
  const action = mots[0];
  const regle = Object.hasOwn(ACTIONS, action || '') ? ACTIONS[action] : null;
  if (!regle || regle.libre) return { decision: 'aucune' };
  // Bash retire ces barres : l'outil recevrait un autre chemin, et son refus n'expliquerait rien (revue E, m2).
  if (outil !== 'PowerShell' && appel.nue.replace(/"[^"]*"|'[^']*'/g, '').includes('\\')) return { decision: 'deny', raison: 'Harnais : en Bash, écris les chemins avec « / » (.tmp/testo/T07.json) : les barres inverses y disparaissent.' };
  const valeur = (o) => (mots.includes(o) ? mots[mots.indexOf(o) + 1] : undefined);
  const agent = roleDe(valeur('--agent')) || (regle.roles.length === 1 ? regle.roles[0] : undefined);
  if (!regle.roles.includes(ctx.type)) return { decision: 'deny', raison: `Harnais : « revue.mjs ${action} » revient à ${regle.roles.join(', ')}, pas à ${ctx.type}. Écris à Piloto dans coordination/piloto.md.` };
  if (agent !== ctx.type) return { decision: 'deny', raison: `Harnais : « revue.mjs ${action} » se lance en ton nom (--agent ${ctx.type}), pas en celui de ${agent || 'personne'}.` };
  const ticket = valeur('--ticket');
  if (!SANS_TICKET.includes(action) && !TICKET.test(ticket || '')) return { decision: 'deny', raison: `Harnais : « revue.mjs ${action} » attend --ticket <identifiant du plan>.` };
  if (action === 'accepter' && PIECES[valeur('--piece')]?.role !== ctx.type) return { decision: 'deny', raison: `Harnais : --piece attend ${Object.entries(PIECES).map(([k, p]) => `${k} (${p.role})`).join(', ')} ; chaque pièce est jugée par un autre que son auteur.` };
  // Barrière de phase : la question n'est posée à Fef que si tout est prêt.
  const bloque = action === 'perimetre' ? refusPerimetre(ctx.racine, mots.includes('--figer') ? null : valeur('--ajouter')) : null;
  if (bloque) return { decision: 'deny', raison: `Harnais : ${bloque}` };
  const pasClose = action === 'cloturer' ? refusCloture(ctx.racine, valeur('--version')) : null;
  if (pasClose) return { decision: 'deny', raison: `Harnais : la version ne peut pas être close. ${pasClose}. Fef n'a pas été dérangé.` };
  if (action === 'securite' || (action === 'adopter' && valeur('--fichier'))) {
    // Une demande mal faite se corrige sans déranger Fef.
    try {
      lireDemande(ctx.racine, valeur('--fichier'));
    } catch (e) {
      return { decision: 'deny', raison: `Harnais : demande de sécurité à corriger, Fef n'a pas été dérangé. ${e.message}` };
    }
  }
  deposerJeton(ctx.racine, action, cibleJeton(action, ticket), ctx.type, mots);
  // Mandat donné par Fef : corrections nées d'une revue, dans la limite qu'il a fixée.
  if (action === 'perimetre' && valeur('--ajouter') && sousMandat(ctx.racine, valeur('--ajouter').split(',').map((x) => x.trim()).filter(Boolean), valeur('--origine'))) return { decision: 'aucune' };
  if (regle.accord) return { decision: 'ask', raison: `Harnais : « revue.mjs ${action} » ${regle.accord} (${etatVise(ctx.racine, action, mots) || ticket || valeur('--ajouter') || valeur('--id') || 'état actuel'}${valeur('--raison') ? ` : ${valeur('--raison')}` : ''}). Accord de Fef requis.` };
  return { decision: 'aucune' };
}

// ---------------------------------------------------------------------------
// Barrières du garde-fou
// ---------------------------------------------------------------------------

/** Les commits posés après le commit accepté ne sont-ils que des merges de la branche de développement, sans retouche ? */
function seulementDev(racine, de, vers, dev) {
  const suite = lignes(git(racine, 'rev-list', '--first-parent', '--reverse', `${de}..${vers}`));
  if (git(racine, 'merge-base', '--is-ancestor', de, vers) === null) return false;
  return suite.every((c) => {
    const p = (git(racine, 'rev-list', '--parents', '-n', '1', c) || '').split(' ').slice(1);
    if (p.length !== 2 || git(racine, 'merge-base', '--is-ancestor', p[1], dev) === null) return false;
    const auto = lignes(git(racine, 'merge-tree', '--write-tree', p[0], p[1]))[0];
    return !!auto && auto === git(racine, 'rev-parse', `${c}^{tree}`);
  });
}

/** Pourquoi le périmètre ne peut pas être fixé, ou ce ticket ajouté : pièces de conception, exigences citées. */
export function refusPerimetre(racine, ajoute) {
  if (ajoute && !lireFiche(racine, 'perimetre')) {
    if (correctifUrgent(racine, ajoute)) return null;
    return "aucune version en cours : fixe d'abord son périmètre (node outils/revue.mjs perimetre --figer), ce ticket compris. Seule une correction de la version livrée (branche fix/) s'ajoute sans lui";
  }
  const vide = ajoute ? null : refusVersion(racine);
  if (vide) return vide;
  if (!conceptionExigee(racine)) return null;
  if (!ajoute) {
    if (lireFiche(racine, 'perimetre')) return null;
    const m = manquesConception(racine);
    return m.refus.length ? `la conception n'est pas prête, aucun ticket ne peut s'ouvrir. ${m.refus.map((r) => r.texte).join(' · ')}. Fef n'a pas été dérangé. Pièce impossible à obtenir : node outils/revue.mjs excepter --piece <specs|maquettes|securite> --raison "…" (son accord).` : null;
  }
  return refusAjout(racine, ajoutes(racine, ajoute));
}
/** Tickets du plan visés par --ajouter, hors correction d'une version livrée. */
export function ajoutes(racine, liste) {
  const vises = liste.split(',').map((x) => x.trim());
  return ticketsDuPlan(racine).filter((x) => vises.includes(x.Id) && !/^fix\//.test((x.Branche || '').trim()));
}

/**
 * Correction d'une version livrée, entre deux versions : un périmètre à elle seule, sans les brouillons de la version
 * suivante ni son contrôle de conception (revue de Securo, m6). Tous les tickets cités ont une branche fix/.
 */
export function correctifUrgent(racine, ajoute) {
  const vises = ajoute.split(',').map((x) => x.trim()).filter(Boolean);
  const plan = ticketsDuPlan(racine);
  return versionsCloses(racine).length > 0 && vises.length > 0 && vises.every((id) => /^fix\//.test((plan.find((t) => t.Id === id)?.Branche || '').trim()));
}

/** Raison pour laquelle le ticket `id` est hors de la version, ou null. */
export function barrierePerimetre(racine, id) {
  const p = lireFiche(racine, 'perimetre');
  if (!p) return "le périmètre de la version n'est pas fixé : node outils/revue.mjs perimetre --figer (accord de Fef)";
  if (!p.tickets.includes(id)) return `${id} n'est pas dans le périmètre de la version : mets-le dans « Version suivante » du plan, ou demande à Fef par « node outils/revue.mjs perimetre --ajouter ${id} --raison "…" »`;
  return null;
}

// --- Branche de développement : le résultat, pas la commande ----------------

/**
 * Chaque commit de la branche de développement, depuis que le périmètre est fixé, est-il prouvé ?
 * Un merge du commit accepté d'un ticket, sans retouche ; un commit qui ne touche que `hors_revue` ;
 * ou un commit accepté par Fef. Sinon, raison (dite à Piloto, et qui bloque la suite) ; null si tout va bien.
 * Pourquoi (revue de Securo) : rebase, reset, fichier créé et commité sur la même ligne, merge
 * retouché… examiner les commandes en laisse toujours passer une.
 */
export function controleDev(racine, { budget = 10000 } = {}) {
  const c = lireHarnais(racine);
  if (!c?.actif) return null;
  const d = lireFiche(racine, 'dev');
  if (!d && !lireFiche(racine, 'perimetre')) return null; // harnais pas encore en route
  const suite = " Rien d'autre n'avance (merge, worktree, agent, revue) avant que Fef décide : node outils/revue.mjs regulariser --raison \"…\". Dis-lui ce qui s'est passé.";
  if (!d?.branche || !d.base) return `Harnais : le point de départ du contrôle de la branche de développement est perdu (journaux/harnais/dev.json).${suite}`;
  const tete = git(racine, 'rev-parse', '--verify', '--quiet', `refs/heads/${d.branche}`);
  if (!tete) return `Harnais : la branche ${d.branche} est introuvable.${suite}`;
  const vu = path.join(etatHarnais(racine), 'dev.vu');
  const connu = lireTexte(vu);
  if (tete === connu) return null;
  // Point de départ : le plus récent des commits déjà sûrs.
  const surs = new Set([d.base, connu, ...(d.acceptes || []).map((x) => x.sha)].filter(Boolean));
  const depart = lignes(git(racine, 'rev-list', '--first-parent', tete)).find((x) => surs.has(x));
  if (!depart) return `Harnais : l'historique de ${d.branche} a été réécrit.${suite}`;
  // Un seul appel pour toute la série : un lancement de git par commit dépassait le délai des hooks.
  const suiteCommits = git(racine, '-c', 'core.quotepath=off', 'log', '--first-parent', '--reverse', '--diff-merges=first-parent', '--no-renames', '--name-only', '--format=%x00%H %T %P', `${depart}..${tete}`);
  if (suiteCommits === null) return `Harnais : l'historique de ${d.branche} est illisible.${suite}`;
  const fin = Date.now() + budget;
  let fiches = null;
  let sur = depart;
  const retenir = () => {
    fs.mkdirSync(etatHarnais(racine), { recursive: true });
    fs.writeFileSync(vu, sur);
  };
  for (const bloc of suiteCommits.split('\0').filter(Boolean)) {
    const [entete, ...fichiers] = lignes(bloc);
    const [sha, arbre, p1, p2, p3] = entete.split(' ');
    let prouve = false;
    let quoi = 'merge non relu ou retouché';
    if (p2) {
      if (Date.now() > fin) {
        retenir();
        return `Harnais : contrôle de ${d.branche} en cours (beaucoup de merges à vérifier). Relance la même commande.`;
      }
      fiches ??= lireFiches(racine);
      const auto = !p3 && lignes(git(racine, 'merge-tree', '--write-tree', p1, p2))[0];
      prouve = !!auto && auto === arbre && fiches.some((f) => (f.acceptes || []).some((a) => a === p2 || seulementDev(racine, a, p2, p1)));
    } else {
      const refuses = horsRevueRefuses(c, fichiers);
      prouve = !refuses.length;
      quoi = refuses.slice(0, 3).join(', ') + (refuses.length > 3 ? '…' : '');
    }
    if (!prouve) {
      retenir();
      return `Harnais : le commit ${sha.slice(0, 7)} de ${d.branche} n'a pas été relu (${quoi}).${suite}`;
    }
    sur = sha;
  }
  retenir();
  return null;
}

/** Fef accepte la tête actuelle de la branche de développement ; la fiche est reconstruite si elle manque. */
export function accepterDev(racine, raison) {
  const d = lireFiche(racine, 'dev') || {};
  const branche = brancheDeveloppement(racine);
  const sha = git(racine, 'rev-parse', '--verify', '--quiet', `refs/heads/${branche}`);
  if (!sha) throw new Error(`branche ${branche} introuvable`);
  ecrireFiche(racine, 'dev', { ...d, integrite: 'ok', branche, base: d.base || sha, acceptes: [...(d.acceptes || []).filter((x) => x.sha && x.sha !== sha), { sha, raison, quand: new Date().toISOString() }] });
}

// Commandes de Piloto qui déplacent la branche de développement : un « oui » de Fef ne vaut que pour la
// commande montrée. Si une autre, non montrée, a tourné en même temps, rien n'est accepté d'office.
const dossierCommandes = (racine) => path.join(etatHarnais(racine), 'commandes');
const fichierCommande = (racine, id) => path.join(dossierCommandes(racine), `${String(id).replace(/[^\w-]/g, '_')}.json`);
export function noterCommande(racine, id, { question = false, fond = false } = {}) {
  if (!id) return;
  // Un défaut antérieur n'est pas blanchi par un accord donné pour autre chose.
  poser(fichierCommande(racine, id), JSON.stringify({ t0: Date.now(), question, fond, propre: question && !controleDev(racine) }));
}
/** Après une commande de Piloto : enregistre l'accord de Fef, puis contrôle la branche de développement. */
export function apresCommande(racine, id) {
  if (!lireHarnais(racine)?.actif) return null;
  const f = id && fichierCommande(racine, id);
  const texte = f && lireTexte(f);
  if (texte) {
    const x = JSON.parse(texte);
    poser(f, JSON.stringify({ ...x, t1: Date.now() }));
    const suspecte = x.question && x.propre && surDeveloppement(racine) ? controleDev(racine) : null;
    if (suspecte && autreCommande(racine, f, x.t0)) return `${suspecte} L'accord que Fef vient de donner n'a pas été compté : une autre commande de Piloto, qu'il n'a pas vue, a pu tourner en même temps (ou a été interrompue il y a moins de 10 min).`;
    if (suspecte) accepterDev(racine, 'accord de Fef donné à la question du garde-fou');
  }
  return controleDev(racine);
}
/** Une commande que Fef n'a pas vue a-t-elle pu déplacer la branche depuis `t0` ? (10 min au plus au premier plan, 1 h en tâche de fond.) */
function autreCommande(racine, f, t0) {
  return fs.readdirSync(dossierCommandes(racine)).filter((n) => n.endsWith('.json')).some((n) => {
    const p = path.join(dossierCommandes(racine), n);
    if (p === f) return false;
    const x = JSON.parse(lireTexte(p) || '{"t0":0}');
    if (Date.now() - x.t0 > 6 * 3600000) fs.rmSync(p, { force: true });
    if (x.question) return false;
    return x.fond ? Date.now() - x.t0 < 3600000 : x.t1 ? x.t1 >= t0 : Date.now() - x.t0 < 600000;
  });
}

/** Le merge de `ref` sur la branche de développement est-il prouvé ? { decision, raison }. */
export function barriereMerge(racine, dev, ref) {
  const suspecte = controleDev(racine);
  if (suspecte) return { decision: 'deny', raison: suspecte };
  const sha = git(racine, 'rev-parse', '--verify', '--quiet', `${ref}^{commit}`);
  if (!sha) return { decision: 'ask', raison: `Harnais : « ${ref} » introuvable, le garde-fou ne sait pas ce qui serait mergé. Accord de Fef requis.` };
  if (git(racine, 'merge-base', '--is-ancestor', sha, dev) !== null) return { decision: 'aucune' };
  const nom = ref.replace(/^refs\/heads\//, '').replace(/^heads\//, '');
  const branches = lignes(git(racine, 'for-each-ref', '--format=%(refname:short)', '--points-at', sha, 'refs/heads'));
  const t = [nom, ...branches].map((b) => ticketDeBranche(racine, b)).find(Boolean);
  if (!t) return { decision: 'ask', raison: `Harnais : ${ref} n'est la branche d'aucun ticket du plan, aucune revue n'est enregistrée. Accord de Fef requis.` };
  const f = lireFiche(racine, t.Id);
  const refus = (r) => ({ decision: 'deny', raison: `Harnais : merge de ${t.Id} refusé, ${r}. État : node outils/revue.mjs etat --ticket ${t.Id}` });
  const hors = [t, ...ticketsDeBranche(racine, t.Branche).filter((x) => !estFait(x))].map((x) => barrierePerimetre(racine, x.Id)).find(Boolean);
  if (hors) return refus(hors);
  if (!f) return refus("aucune revue n'est enregistrée");
  if (f.etat !== 'accepte') return refus(f.etat === 'revue' ? `verdict attendu de ${f.relecteurs.filter((r) => !f.verdicts[r]).join(', ')}` : 'le dernier tour de revue ne l\'a pas accepté');
  if (f.commit !== sha && !seulementDev(racine, f.commit, sha, dev)) return refus(`le commit ${sha.slice(0, 7)} n'a pas été relu (accepté : ${f.commit.slice(0, 7)}) ; Codo redemande la revue`);
  if (mineursAReporter(f).length) return refus(`ses points mineurs ne sont pas dans la liste : node outils/revue.mjs mineurs --ticket ${t.Id}`);
  if (f.integrite === 'sans-copie') return { decision: 'ask', raison: `Harnais : la fiche de ${t.Id} n'a plus de copie de contrôle (dossier temporaire vidé), le garde-fou ne peut pas garantir ses verdicts. Accord de Fef requis.` };
  return { decision: 'aucune' };
}

/** Fichiers que Piloto ne met pas directement sur la branche de développement. */
export const horsRevueRefuses = (c, fichiers) => fichiers.filter((f) => !correspond(f, c.hors_revue));

/** Points mineurs d'une fiche pas encore portés dans configuration/points-mineurs.md. */
export const mineursAReporter = (f) => toursDe(f).flatMap((x) => Object.entries(x.verdicts).flatMap(([r, v]) => v.defauts.filter((d) => d.gravite === 'mineur' && !d.reporte).map((d) => ({ d, r }))));

const FIGEE = (t, f) => `la branche de ${t.Id} est figée sur ${f.commit.slice(0, 7)} pendant la revue ; attends les verdicts (${f.relecteurs.filter((r) => !f.verdicts[r]).join(', ')})`;

/** `git <sous>` peut-il déplacer `branche` maintenant ? Raison du refus, ou null. Vaut pour Piloto aussi. */
export function barriereBranche(racine, branche, sous, type) {
  const t = ticketDeBranche(racine, branche);
  if (!t) return null;
  const f = lireFiche(racine, t.Id);
  if (sous === 'rebase' && f) return `un rebase remplace les commits que la fiche de ${t.Id} connaît ; pour suivre la branche de développement, fais un merge dans la branche du ticket (hors revue)`;
  if (f?.etat === 'revue') return FIGEE(t, f);
  if (!/^codo/.test(type) || !['commit', 'cherry-pick', 'am', 'revert'].includes(sous)) return null;
  if (!f?.tests) return `Testo n'a pas enregistré les tests de ${t.Id} (vus rouges par outils/revue.mjs tests) ; écris-lui`;
  if (testsManquants(f)) return `le tour ${f.tour} demande des tests avant la correction ; Testo les enregistre par outils/revue.mjs tests`;
  return null;
}

/** Codo écrit-il dans le worktree d'une branche figée ? Raison du refus, ou null. */
export function barriereEcriture(racine, rel, type) {
  const m = /^\.claude\/worktrees\/([^/]+)\//.exec(rel);
  if (!m || !/^codo/.test(type) || !lireHarnais(racine)?.actif) return null;
  const branche = git(path.join(racine, '.claude', 'worktrees', m[1]), 'rev-parse', '--abbrev-ref', 'HEAD');
  const t = branche && ticketDeBranche(racine, branche);
  const f = t && lireFiche(racine, t.Id);
  return f?.etat === 'revue' ? FIGEE(t, f) : null;
}

/** Tour refusé pour des défauts vérifiables par un script, sans test enregistré depuis ? */
export const testsManquants = (f) => f.etat === 'corrections' && Object.values(f.verdicts).some((v) => graves(v.defauts).some((d) => !d.non_automatisable)) && (f.tests?.tour ?? 0) < f.tour;

// --- Agents en parallèle ----------------------------------------------------

/** Sous-agents actifs d'après journal-agents.mjs. */
export function agentsActifs(racine) {
  try {
    return JSON.parse(fs.readFileSync(path.join(dossierEtat(racine), 'journaux-agents.json'), 'utf8')).actifs || {};
  } catch {
    return {};
  }
}

/** Rend la place de ces agents. */
export function rendrePlaces(racine, ids) {
  const f = path.join(dossierEtat(racine), 'journaux-agents.json');
  const e = JSON.parse(fs.readFileSync(f, 'utf8'));
  const t = Date.now();
  for (const id of ids) {
    delete e.actifs?.[id];
    e.arrets = { ...e.arrets, [id]: t };
    e.dernierArret = { ...e.dernierArret, [id]: { t, taches: [] } };
  }
  fs.writeFileSync(f, JSON.stringify(e));
}

/**
 * Place pour un sous-agent de plus ? Raison du refus, ou null (place réservée). Les lancements
 * permis il y a moins d'une minute et pas encore démarrés comptent : plusieurs appels partent
 * ensemble dans un même message. `reserver: false` : la place est contrôlée, pas prise (Fef doit encore répondre).
 * `transcription` : un agent dont Claude Code y annonce la fin rend sa place, même si le contrôle de fin du kit n'a pas
 * abouti (GMS-D, 2026-12-24 : tout s'arrêtait en attendant l'accord de Fef).
 */
export function barriereAgents(racine, { reserver = true, transcription = null } = {}) {
  const c = lireHarnais(racine);
  if (!c) return null;
  const suspecte = controleDev(racine);
  if (suspecte) return suspecte;
  const max = c.agents_paralleles;
  return avecVerrou(racine, 'places', () => {
    const f = path.join(etatHarnais(racine), 'places.json');
    let places = [];
    try {
      places = JSON.parse(fs.readFileSync(f, 'utf8'));
    } catch {
      /* aucune réservation */
    }
    let actifs = agentsActifs(racine);
    if (transcription && Object.keys(actifs).length + places.length >= max) {
      const fins = finsAnnoncees(transcription);
      const finis = Object.keys(actifs).filter((id) => fins.get(id) > actifs[id]);
      if (finis.length) {
        rendrePlaces(racine, finis);
        actifs = agentsActifs(racine);
      }
    }
    const debuts = Object.values(actifs).sort((a, b) => a - b);
    // Chaque démarrage consomme la plus ancienne réservation qui le précède.
    places = places.filter((t) => Date.now() - t < 60000).sort((a, b) => a - b).filter((t) => {
      const i = debuts.findIndex((d) => d >= t);
      if (i === -1) return true;
      debuts.splice(i, 1);
      return false;
    });
    const n = Object.keys(actifs).length + places.length;
    if (n >= max) {
      fs.writeFileSync(f, JSON.stringify(places));
      return `Harnais : ${n} sous-agent${n > 1 ? 's' : ''} au travail, ${max} autorisé${max > 1 ? 's' : ''} en même temps (agents_paralleles de configuration/harnais.json). Attends qu'il rende la main, puis lance le suivant ; « node outils/revue.mjs etat » dit lequel. Seul Fef change ce nombre.${Object.keys(actifs).length ? ` Un agent mort garde sa place : node outils/revue.mjs liberer --id ${Object.entries(actifs).sort((a, b) => a[1] - b[1])[0][0]} (accord de Fef).` : ''}`;
    }
    if (reserver) fs.writeFileSync(f, JSON.stringify([...places, Date.now()]));
    return null;
  });
}

/** Le ticket de `branche` peut-il s'ouvrir ? Raison du refus, ou null. */
export function barriereOuverture(racine, branche) {
  const c = lireHarnais(racine);
  if (!c?.actif) return null;
  const suspecte = controleDev(racine);
  if (suspecte) return suspecte;
  const t = ticketDeBranche(racine, branche);
  if (!t) return `${branche} n'est la branche d'aucun ticket de configuration/plan.md : écris d'abord le ticket`;
  return barrierePerimetre(racine, t.Id) || barriereExigences(racine, t);
}
