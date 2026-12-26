// Réglage de la suite complète : ce que chaque partie de `commande_suite` lance vraiment (essais de Fef, 2026-12-24).
// Une suite qui cite ses fichiers un par un oublie ceux qu'on ajoute ensuite, et devient verte sans les avoir lancés.
//
// Lanceurs lus : pytest, unittest (discover ou modules), node --test. Un langage n'est jugé que si une commande lisible
// lance ses tests ; sinon l'outil dit qu'il ne sait pas, et ne refuse rien (npm test, script du projet, filtre -k…).
// Fichiers écartés exprès (données d'essai qui ressemblent à des tests) : motifs `hors_suite` de harnais.json.

import fs from 'node:fs';
import path from 'node:path';
import { dossierEtat } from './garde-commun.mjs';
import { correspond, git } from './harnais.mjs';

const LANGAGES = {
  // « x_test.py » seulement dans un dossier de tests : ailleurs, le nom ne dit rien (outils/fabriquer_jeux_test.py).
  Python: /(^|\/)test_[^/]*\.py$|(^|\/)tests?\/(.*\/)?[^/]*_test\.py$/,
  JavaScript: /\.(test|spec)\.[cm]?[jt]sx?$/,
};
const PART_LENTE = 0.75; // de la durée permise : au-delà, quelques tests de plus ou une machine chargée la feraient couper
const FICHIERS_PAR_PARTIE = 40; // au-delà, une partie risque de dépasser duree_suite_minutes (81 fichiers : 14 min chez ClaudeUI)

const mots = (ligne) => [...ligne.matchAll(/"([^"]*)"|'([^']*)'|(\S+)/g)].map((m) => m[1] ?? m[2] ?? m[3]);
const chemin = (x) => x.replace(/\\/g, '/').replace(/^\.\//, '').replace(/\/+$/, '');
const sous = (dossier, f) => ['', '.'].includes(dossier) || f === dossier || f.startsWith(`${dossier}/`);

/** Motif de nom à la manière de Python (fnmatch) : *, ?, [a-f], [!a-n]. */
function motifNom(m) {
  const r = m.replace(/\[(!?)([^\]]+)\]|\*|\?|[.+^${}()|\\[\]]/g, (x, non, classe) => (classe ? `[${non ? '^' : ''}${classe.replace(/[\\^]/g, '\\$&')}]` : x === '*' ? '.*' : x === '?' ? '.' : `\\${x}`));
  return new RegExp(`^${r}$`, 'i');
}

function lirePytest(args) {
  const cibles = [];
  const ignores = [];
  const motifs = [];
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (/^(-k|-m|--deselect|--lf|--last-failed|--sw|--stepwise)(=|$)/.test(a)) return null;
    if (/^--ignore(=|$)/.test(a)) ignores.push(chemin(a.includes('=') ? a.slice(9) : args[++i] || ''));
    else if (/^--ignore-glob(=|$)/.test(a)) motifs.push(motifNom(chemin(a.includes('=') ? a.slice(14) : args[++i] || '')));
    else if (/^(-c|-p|-n|-o|-W|--rootdir|--basetemp|--maxfail|--tb|--durations|--junitxml)$/.test(a)) i++;
    else if (!a.startsWith('-') && !a.includes('::')) cibles.push(chemin(a));
    else if (a.includes('::')) cibles.push(null); // un seul test : le fichier n'est pas couvert
  }
  return (f) => (!cibles.length || cibles.some((c) => c !== null && sous(c, f))) && !ignores.some((c) => sous(c, f)) && !motifs.some((m) => m.test(f));
}

function lireUnittest(args) {
  if (args[0] !== 'discover') {
    if (args.some((a) => /^-k/.test(a))) return null;
    const modules = args.filter((a) => !a.startsWith('-')).map((a) => (/\.py$/.test(a) ? chemin(a) : `${a.replaceAll('.', '/')}.py`));
    return modules.length ? (f) => modules.includes(f) : () => true;
  }
  const valeur = (court, long) => {
    const i = args.findIndex((a) => a === court || a === long);
    return i > 0 ? args[i + 1] : args.find((a) => a.startsWith(`${long}=`))?.slice(long.length + 1);
  };
  if (args.some((a) => /^-k/.test(a))) return null;
  const depart = chemin(valeur('-s', '--start-directory') || '.');
  const nom = motifNom(valeur('-p', '--pattern') || 'test*.py');
  return (f) => sous(depart, f) && nom.test(f.split('/').at(-1));
}

function lireNode(args) {
  if (args.some((a) => /^--test-(name-pattern|skip-pattern|only|shard)/.test(a))) return null;
  const cibles = args.filter((a) => !a.startsWith('-')).map(chemin);
  // Fichier nommé : lancé tel quel. Dossier, ou rien : Node ne prend que les noms qu'il reconnaît (ni « .spec », ni « .ts »).
  const reconnu = (f) => /(^|\/)test\/.*\.[cm]?js$|(^|\/)(test|test-[^/]*|[^/]*[._-]test)\.[cm]?js$/.test(f);
  return (f) => (!cibles.length && reconnu(f)) || cibles.some((c) => c === f || (/[*?]/.test(c) ? correspond(f, [c]) : sous(c, f) && reconnu(f)));
}

/** Ce que lance une commande : { langage, couvre } ; couvre null si on ne sait pas ; null si le lanceur est inconnu. */
function lireCommande(commande) {
  const m = mots(commande);
  const lanceur = m.findIndex((x, i) => /^(pytest|py\.test)(\.exe)?$/i.test(x.split(/[\\/]/).at(-1)) && (i === 0 || m[i - 1] === '-m' || /[&|;]/.test(m[i - 1])));
  const unittest = m.findIndex((x, i) => x === 'unittest' && m[i - 1] === '-m');
  const node = m.findIndex((x, i) => x === '--test' && m.slice(0, i).some((y) => /(^|[\\/])node(\.exe)?$/i.test(y)));
  const compose = /&&|[|;<>]/.test(commande.replace(/"[^"]*"/g, ''));
  if (lanceur >= 0) return { langage: 'Python', couvre: compose ? null : lirePytest(m.slice(lanceur + 1)) };
  if (unittest >= 0) return { langage: 'Python', couvre: compose ? null : lireUnittest(m.slice(unittest + 1)) };
  if (node >= 0) return { langage: 'JavaScript', couvre: compose ? null : lireNode(m.slice(node + 1)) };
  return null;
}

/** Fichiers de tests qu'aucune partie ne lance, et langages que l'outil ne sait pas contrôler. */
export function couvertureSuite(commandes, fichiers, horsSuite = []) {
  const lues = commandes.map(lireCommande).filter(Boolean);
  const oublies = [];
  const illisibles = [];
  for (const [langage, motif] of Object.entries(LANGAGES)) {
    const siens = fichiers.filter((f) => motif.test(f) && !correspond(f, horsSuite));
    if (!siens.length) continue;
    const parties = lues.filter((l) => l.langage === langage);
    if (!parties.length || parties.some((p) => !p.couvre)) illisibles.push(langage);
    else oublies.push(...siens.filter((f) => !parties.some((p) => p.couvre(f))));
  }
  return { oublies, illisibles };
}

/** Ce que l'outil n'a pas pu contrôler, en clair ; null si tout l'est. */
export const texteIllisibles = ({ illisibles }) => (illisibles.length ? `tests ${illisibles.join(' et ')} : l'outil ne sait pas lire dans commande_suite lesquels sont lancés, un oubli ne serait pas vu. Vérifie à la main qu'ils y sont tous` : null);

/** Fichiers suivis par git, dans la copie de travail ou dans un commit. */
export const fichiersSuivis = (racine, sha) => (git(racine, '-c', 'core.quotepath=off', ...(sha ? ['ls-tree', '-r', '--name-only', sha] : ['ls-files'])) || '').split(/\r?\n/).filter(Boolean);

export const commandesDe = (c) => [c.commande_suite].flat().filter((x) => typeof x === 'string' && x.trim());
export const oubliesSuite = (racine, c, sha) => couvertureSuite(commandesDe(c), fichiersSuivis(racine, sha), c.hors_suite || []).oublies;

export const texteOublies = (l) => `${l.length} fichier(s) de tests qu'aucune partie de commande_suite ne lance : ${l.slice(0, 8).join(', ')}${l.length > 8 ? '…' : ''}. Ajoute-les à commande_suite (configuration/harnais.json, accord de Fef), de préférence par un motif (ou par un dossier, pour node --test), qui prendra aussi les suivants ; un fichier qui n'est pas un test va dans hors_suite`;

/**
 * Remarques sur le réglage, sans rien refuser : à dire dès qu'il est écrit, pas au moment de la recette. `faites` : parties
 * déjà jouées, avec leur durée ; mesurée, elle compte seule (52 fichiers en 24 s chez ClaudeUI, 89 en 506 s chez GMS-D).
 */
export function conseilsSuite(c, fichiers, windows = process.platform === 'win32', faites = []) {
  const r = [];
  if (windows) {
    for (const k of ['commande_tests', 'commande_controles', 'commande_suite']) {
      if ([c[k]].flat().some((x) => typeof x === 'string' && /(^|\s)'/.test(x))) r.push(`${k} : apostrophes autour d'un mot ; Windows les prend pour une partie du nom (« chemin d'accès introuvable »). Retire-les, ou mets des guillemets si le chemin contient un espace`);
    }
  }
  const tests = fichiers.filter((f) => Object.values(LANGAGES).some((m) => m.test(f)) && !correspond(f, c.hors_suite || []));
  commandesDe(c).forEach((x, i) => {
    const n = tests.filter((f) => lireCommande(x)?.couvre?.(f) && LANGAGES[lireCommande(x).langage].test(f)).length;
    const limite = (c.duree_suite_minutes ?? 9) * 60;
    const s = Math.round((faites.findLast((p) => p.commande === x)?.ms ?? 0) / 1000);
    if (s > limite * PART_LENTE) r.push(`commande_suite, partie ${i + 1} : ${s} s à la dernière suite, pour ${limite} s permises. Découpe-la avant qu'elle soit coupée`);
    else if (!s && n > FICHIERS_PAR_PARTIE) r.push(`commande_suite, partie ${i + 1} : ${n} fichiers de tests d'un seul tenant, pour ${c.duree_suite_minutes ?? 9} min par partie (la limite ne vaut pas pour toute la suite). Découpe-la en plusieurs parties par des motifs, la dernière prenant tout le reste`);
  });
  return r;
}

/**
 * Nombre de tests qu'un lancement dit avoir joués (node --test, pytest, unittest, vitest, jest, mocha, playwright) ; null si sa sortie ne le
 * dit pas. Un code de retour seul trompe : Node 24 rend 0 sans avoir trouvé le fichier, un outil rend 2 pour un argument
 * qu'il refuse.
 */
export function compterTests(sortie) {
  // Une ligne démesurée (fichier compacté) n'est pas un bilan, et rendrait la lecture interminable.
  const t = String(sortie || '').split(/\r?\n/).filter((l) => l.trim() && l.length < 1000).join('\n').replace(/\u001b\[[0-9;]*m/g, '');
  const n = [];
  for (const m of t.matchAll(/^\s*(?:#|ℹ) tests (\d+)\s*$/gm)) n.push(+m[1]);
  for (const m of t.matchAll(/^Ran (\d+) tests? in /gm)) n.push(+m[1]);
  for (const m of t.matchAll(/^\s*Tests\s+.*\((\d+)\)\s*$/gm)) n.push(+m[1]);
  // Jest : un module absent arrête le fichier avant ses tests (« 0 total »), c'est un rouge, pas une absence de test.
  for (const m of t.matchAll(/^Tests:.*?(\d+) total/gm)) n.push(+m[1] || Number(/^Test Suites:.*?(\d+) failed/m.exec(t)?.[1] || 0));
  for (const m of t.matchAll(/^\s*(\d+) (?:passing|failing)\b/gm)) n.push(+m[1]);
  for (const m of t.matchAll(/^\s*(\d+) (?:passed|failed|flaky)(?: \([\d.]+m?s\))?\s*$/gm)) n.push(+m[1]);
  for (const m of t.matchAll(/^.*\b\d+ (?:passed|failed|errors?|skipped|xfailed|xpassed)\b.* in [\d.]+s.*$/gm)) n.push([...m[0].matchAll(/(\d+) (?:passed|failed|errors?|skipped|xfailed|xpassed)\b/g)].reduce((s, x) => s + +x[1], 0));
  if (/^=* ?no tests ran\b|^(?:Error: )?No tests? (?:files? )?found\b|^Could not find '/m.test(t)) n.push(0);
  return n.length ? n.reduce((a, b) => a + b, 0) : null;
}

const ARGUMENT_REFUSE = /(?:fichier|argument|option|chemin)s?\b[^\n]{0,60}(?:attendu|non reconnu|inconnu|refusé)|(?:argument|option)s? (?:non reconnu|inconnu|refusé)|absent de ce worktree|unrecognized|unknown (?:option|argument)|invalid (?:option|argument)|^usage\b/im;
const COMPILATION = /\bTS\d{3,}\b|Cannot find module|SyntaxError|\*\*\* \[/;
/**
 * Ce lancement n'a-t-il joué aucun test ? Sans compte lisible, le code 2 ne le dit que si la sortie parle d'un argument
 * refusé : tsc et make rendent 2 pour un rouge ordinaire (Securo, bêta 6, M2).
 */
export function rienJoue(code, sortie) {
  const n = compterTests(sortie);
  return n === 0 || (n === null && code === 2 && ARGUMENT_REFUSE.test(sortie || '') && !COMPILATION.test(sortie || ''));
}

/**
 * Nom de fichier tel que le lanceur le comprend : depuis Node 21, « node --test » lit ses arguments comme des motifs, et
 * « app/[id]/x.test.mjs » n'y désigne plus le fichier. Avant Node 21, l'échappement ferait l'inverse.
 */
export function nomPourLanceur(f, commande, version = Number(process.versions.node.split('.')[0])) {
  if (version < 21 || !/\bnode(\.exe)?"?\s(.*\s)?--test(\s|$)/i.test(commande)) return f;
  return f.replace(/[[\]{}*?]/g, (c) => `[${c}]`).replace(/([@+!])\(/g, '$1[(]');
}

const LIGNE_MAX = 7500; // caractères : cmd s'arrête à 8191
const NODE_SANS_VALEUR = /^--(test|test-only|test-force-exit|test-update-snapshots|watch|no-warnings|enable-source-maps|experimental-test-coverage|experimental-test-module-mocks|experimental-strip-types|experimental-vm-modules)$/;
const NODE_AVEC_VALEUR = /^(-r|--require|--import|--loader|--experimental-loader|-C|--conditions|--env-file|--test-reporter|--test-reporter-destination)$/;
/**
 * « node --test tests/ » marche avant Node 21 et échoue depuis ; « tests/*.test.js », c'est l'inverse par le shell de
 * Windows (ClaudeUI, 2026-12-24). Dossiers et motifs deviennent la liste de leurs fichiers suivis par git ; toute autre
 * commande est rendue telle quelle. Option inconnue suivie d'un mot : peut-être sa valeur, on ne touche à rien (Securo,
 * bêta 7, M4 : un test rouge avalé par --test-coverage-exclude ne tournait plus).
 */
export function commandePourNode(commande, racine, version = Number(process.versions.node.split('.')[0])) {
  if (/&&|[|;<>]/.test(commande.replace(/"[^"]*"/g, ''))) return commande;
  const bruts = commande.match(/"[^"]*"|'[^']*'|\S+/g) || [];
  const nus = bruts.map((x) => x.replace(/^(["'])(.*)\1$/, '$2'));
  const k = nus.findIndex((x, i) => x === '--test' && nus.slice(0, i).some((y) => /(^|[\\/])node(\.exe)?$/i.test(y)));
  if (k < 0) return commande;
  if (nus.slice(k + 1).some((x, i, l) => x.startsWith('-') && !x.includes('=') && !NODE_SANS_VALEUR.test(x) && !NODE_AVEC_VALEUR.test(x) && l[i + 1] !== undefined && !l[i + 1].startsWith('-'))) return commande;
  let suivis = null;
  let exotique = false; // nom que le shell lirait autrement
  let change = false;
  let dossiers = false;
  let motifs = false;
  const suite = bruts.slice(k + 1).flatMap((brut, i) => {
    const mot = nus[k + 1 + i];
    if (mot.startsWith('-') || NODE_AVEC_VALEUR.test(nus[k + i])) return [brut];
    const p = fs.statSync(path.resolve(racine, mot), { throwIfNoEntry: false });
    if (p ? !p.isDirectory() : !/[*?]/.test(mot)) return [brut];
    suivis ??= fichiersSuivis(racine);
    const l = suivis.filter(lireNode([mot]));
    if (!l.length) return [brut]; // Node dira lui-même ce qui manque
    change = true;
    if (p) dossiers = true;
    else motifs = true;
    if (l.some((f) => /[$`%"]|^-/.test(f))) exotique = true;
    return l.map((f) => nomPourLanceur(f, commande, version)).map((f) => (/^[\w@./-]+$/.test(f) ? f : `"${f}"`));
  });
  if (!change || exotique) return commande;
  const r = [...bruts.slice(0, k + 1), ...suite].join(' ');
  // Trop long : la forme d'origine, si cette version de Node la comprend.
  if (r.length > LIGNE_MAX && (version >= 21 ? !dossiers : !motifs)) return commande;
  if (r.length > LIGNE_MAX) throw new Error(`commande_suite, « ${commande} » désigne trop de fichiers pour une seule commande : découpe-la en plusieurs parties, un sous-dossier ou un motif chacune (accord de Fef)`);
  return r;
}

/**
 * Témoin de suite trop vieux pour la partie qu'il annonce : sa suite a été tuée, et Windows a pu redonner son numéro de
 * processus à un autre programme (Securo, bêta 7, M3 : trois heures d'attente pour rien).
 */
export const perime = (f, s) => Date.now() - fs.statSync(f).mtimeMs > ((Number(s.limite) || 9) + 6) * 60000;

/**
 * Une suite complète tourne-t-elle dans un autre projet de cette machine ? (Mission Data, 2026-12-24 : deux à la fois, et
 * des tests échouaient par lenteur.) Seul le témoin que tient chaque suite est lu : ni nom, ni fichier du projet.
 */
export function autreSuite(racine) {
  const mien = dossierEtat(racine);
  const commun = process.env.HARNAIS_SUITES || path.dirname(mien); // HARNAIS_SUITES : bancs du kit, à l'écart des vrais projets
  try {
    return fs.readdirSync(commun).some((n) => {
      if (n === path.basename(mien)) return false;
      try {
        const f = path.join(commun, n, 'harnais', 'suite-en-cours.json');
        const s = JSON.parse(fs.readFileSync(f, 'utf8'));
        if (perime(f, s)) return false;
        if (s.attente || !Number.isInteger(s.pid)) return false;
        process.kill(s.pid, 0);
        return true;
      } catch (e) {
        return e.code === 'EPERM';
      }
    });
  } catch {
    return false;
  }
}

/** Parties déjà vertes qui restent valables quand la liste change : même commande, au caractère près. */
export const partiesFaites = (faites, commandes) => (faites || []).filter((f) => commandes.includes(f.commande));
