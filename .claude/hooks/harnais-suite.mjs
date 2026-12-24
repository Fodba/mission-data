// Réglage de la suite complète : ce que chaque partie de `commande_suite` lance vraiment (essais de Fef, 2026-12-24).
// Une suite qui cite ses fichiers un par un oublie ceux qu'on ajoute ensuite, et devient verte sans les avoir lancés.
//
// Lanceurs lus : pytest, unittest (discover ou modules), node --test. Un langage n'est jugé que si une commande lisible
// lance ses tests ; sinon l'outil dit qu'il ne sait pas, et ne refuse rien (npm test, script du projet, filtre -k…).
// Fichiers écartés exprès (données d'essai qui ressemblent à des tests) : motifs `hors_suite` de harnais.json.

import { correspond, git } from './harnais.mjs';

const LANGAGES = {
  // « x_test.py » seulement dans un dossier de tests : ailleurs, le nom ne dit rien (outils/fabriquer_jeux_test.py).
  Python: /(^|\/)test_[^/]*\.py$|(^|\/)tests?\/(.*\/)?[^/]*_test\.py$/,
  JavaScript: /\.(test|spec)\.[cm]?[jt]sx?$/,
};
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

/** Remarques sur le réglage, sans rien refuser : à dire dès qu'il est écrit, pas au moment de la recette. */
export function conseilsSuite(c, fichiers, windows = process.platform === 'win32') {
  const r = [];
  if (windows) {
    for (const k of ['commande_tests', 'commande_controles', 'commande_suite']) {
      if ([c[k]].flat().some((x) => typeof x === 'string' && /(^|\s)'/.test(x))) r.push(`${k} : apostrophes autour d'un mot ; Windows les prend pour une partie du nom (« chemin d'accès introuvable »). Retire-les, ou mets des guillemets si le chemin contient un espace`);
    }
  }
  const tests = fichiers.filter((f) => Object.values(LANGAGES).some((m) => m.test(f)) && !correspond(f, c.hors_suite || []));
  commandesDe(c).forEach((x, i) => {
    const n = tests.filter((f) => lireCommande(x)?.couvre?.(f) && LANGAGES[lireCommande(x).langage].test(f)).length;
    if (n > FICHIERS_PAR_PARTIE) r.push(`commande_suite, partie ${i + 1} : ${n} fichiers de tests d'un seul tenant, pour ${c.duree_suite_minutes ?? 9} min par partie (la limite ne vaut pas pour toute la suite). Découpe-la en plusieurs parties par des motifs, la dernière prenant tout le reste`);
  });
  return r;
}

/** Parties déjà vertes qui restent valables quand la liste change : même commande, au caractère près. */
export const partiesFaites = (faites, commandes) => (faites || []).filter((f) => commandes.includes(f.commande));
