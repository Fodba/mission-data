// Garde-fou des projets agentiques : règles git.
//
// - Piloto (session principale) : tout est permis sauf ce qui est listé ici
//   (commit sur main, réécriture de main, commandes destructrices…) ; ce qui
//   fait avancer main, pose un tag ou envoie vers un dépôt distant demande
//   l'accord de Fef.
// - Sous-agents : liste blanche. Ils travaillent dans leur worktree, sur leur
//   branche feature/ ; la branche principale et celle de développement (dev,
//   ou branche_developpement de zones.json) sont réservées à Piloto.
// - Pour tous : alias et options -c qui pourraient cacher une commande.

import fs from 'node:fs';
import path from 'node:path';
import { affectationsLocales, appelLancer, argumentCd, brancheCourante, cibleCd, cle, commandeEffective, commandesDifferees, developper, gitLire, heredocs, LANCEURS, LECTURE, lireCommande, NOMMENT, nomVerbe, resoudre, suiviDossiers, textes, variableRestante, variablesReaffectees } from './garde-commun.mjs';
// T23 (revue de Securo du lot B, n-10, n-11, n-14).
import { cheminReel, dedans, JOURNAL_GARDE, relatif } from './garde-commun.mjs';
import { fichesCloses } from './harnais-version.mjs';
import { appelRevue, memeDossier, barriereBranche, barriereMerge, controleDev, lireFiche, lireFiches, horsRevueRefuses, lireHarnais, ticketDeBranche } from './harnais.mjs';
import { manquesRecette, texteManques } from './harnais-recette.mjs';
import { rappelLivraison, reglagesSecurite } from './harnais-securite.mjs';

/**
 * Lanceurs de tests, lus au début de la commande effective d'un segment
 * (verbe sans chemin ni .exe, lanceurs comme npx sautés). Pourquoi au début :
 * lue dans tout le texte, l'expression prenait le message « Tests vitest du
 * panier » ou le fichier tests/pytest.ini pour des tests (FB1-FB4, R-GARDE-24).
 */
const TESTS = new RegExp(
  `^(?:${[
    String.raw`(npm|pnpm|yarn|bun)\s+(run\s+|run-script\s+)?(t|tst|test)(\s|:|$)`,
    String.raw`(vitest|jest|mocha|pytest)(\s|$)`,
    String.raw`(python3?|py)(\s+-\S+)*?\s+-m\s+(unittest|pytest)(\s|$)`,
    String.raw`node(\s+--[\w-]+(=\S*)?)*\s+--test(\s|=|$)`,
    String.raw`playwright\s+test(\s|$)`,
    String.raw`(cargo|go|dotnet|deno|make|mvn|gradle|gradlew)\s+test(\s|$)`,
  ].join('|')})`,
  'i',
);

/** Commande donnée à un shell imbriqué (bash -c, pwsh -Command, cmd /c, eval), ou null. */
function commandeDeShell(m) {
  const verbe = nomVerbe(m[0]);
  const reste = (i) => (i === -1 || i + 1 >= m.length ? null : m.slice(i + 1).join(' '));
  if (['bash', 'sh', 'zsh', 'dash'].includes(verbe)) return reste(m.findIndex((x, i) => i > 0 && /^-[a-z]*c[a-z]*$/i.test(x)));
  if (['powershell', 'pwsh'].includes(verbe)) return reste(m.findIndex((x, i) => i > 0 && /^-c(o(m(m(a(n(d)?)?)?)?)?)?$/i.test(x)));
  if (verbe === 'cmd') return reste(m.findIndex((x, i) => i > 0 && /^\/\/?[ck]$/i.test(x)));
  if (verbe === 'eval') return reste(0);
  return null;
}

/**
 * Le segment (ses mots) lance-t-il des tests ? Son verbe effectif, ou celui
 * d'un segment de la commande qu'il donne à lancer.mjs ou à un shell imbriqué.
 */
function lanceDesTests(m, profondeur = 0) {
  const e = commandeEffective(m).mots;
  if (!e.length) return false;
  if (TESTS.test([nomVerbe(e[0]), ...e.slice(1)].join(' '))) return true;
  if (profondeur >= 3) return false;
  const interieur = appelLancer(m)?.commande ?? commandeDeShell(e);
  return !!interieur && lireCommande(interieur).some((s) => lanceDesTests(s.mots.map((w) => w.texte), profondeur + 1));
}

/**
 * Clés de configuration qui peuvent faire exécuter autre chose à git (liste
 * noire, pour Piloto ; R-GARDE-31 l'étend aux commandes de trailer, difftool,
 * mergetool, submodule.*.update, pager.*, interactive.diffFilter,
 * core.alternateRefsCommand, sendemail.*, hook.* et init.templateDir). Les
 * clés à sous-section sont lues jusqu'au « = » seulement.
 */
const CONFIG_DANGEREUSE = /^(alias\.|core\.(hookspath|fsmonitor|sshcommand|pager|editor|askpass|gitproxy|alternaterefscommand)|sequence\.editor|credential|include|filter\.|diff\.external|diff\..*\.(textconv|command)|merge\..*\.driver|gpg\.|protocol\.|uploadpack\.|receivepack\.|remote\..*\.(uploadpack|receivepack)|ssh\.|trailer\.[^=]*\.(cmd|command)(=|$)|difftool\.|mergetool\.|submodule\.[^=]*\.update(=|$)|pager\.|interactive\.difffilter|sendemail\.|hook\.|init\.templatedir|tar\.[^=]*\.command(=|$)|browser\.[^=]*\.(cmd|path)(=|$)|man\.[^=]*\.(cmd|path)(=|$))/i;

/**
 * Clés de `-c` et `--config-env` permises à un sous-agent (liste blanche,
 * R-GARDE-31) : identité, couleurs, conseils, encodage, fins de ligne.
 */
const CONFIG_SOUS_AGENTS = /^(user\.[^=]*|color\.[^=]*|advice\.[^=]*|i18n\.[^=]*|core\.(autocrlf|safecrlf|quotepath)|init\.defaultbranch)(=|$)/i;

/** Sous-commandes permises aux sous-agents. */
const PERMIS_SOUS_AGENTS = new Set([
  'status', 'diff', 'log', 'show', 'add', 'commit', 'rm', 'mv', 'restore', 'reset', 'branch', 'rev-parse',
  'ls-files', 'ls-tree', 'grep', 'blame', 'shortlog', 'describe', 'stash', 'merge', 'rebase', 'cherry-pick',
  'revert', 'worktree', 'config', 'diff-tree', 'cat-file', 'merge-base', 'rev-list', 'name-rev',
  'for-each-ref', 'check-ignore', 'check-attr', 'help', 'version', 'var', 'show-ref', 'whatchanged', 'range-diff', 'apply',
  // Lectures des dépôts distants (R-GARDE-25) : `git remote` est restreint plus bas à ses lectures.
  'remote', 'ls-remote',
  // `git reflog` et `git reflog show` (R-GARDE-30) ; expire et delete restent refusés plus bas.
  'reflog',
]);

/**
 * Sous-commandes qu'un sous-agent peut lancer hors de son worktree (R-GARDE-30) :
 * des lectures. branch, config, worktree, reflog, remote et stash y sont
 * restreints à leurs lectures (règles de la liste blanche, et stash list|show).
 */
const LECTURES_HORS_WORKTREE = new Set([
  'status', 'diff', 'log', 'show', 'rev-parse', 'ls-files', 'ls-tree', 'grep', 'blame', 'shortlog', 'describe',
  'diff-tree', 'cat-file', 'merge-base', 'rev-list', 'name-rev', 'for-each-ref', 'check-ignore', 'check-attr',
  'help', 'version', 'var', 'show-ref', 'whatchanged', 'range-diff', 'remote', 'ls-remote', 'branch', 'config',
  'worktree', 'reflog', 'stash',
]);

/**
 * Sous-commandes que `xargs git <sous>` ou `parallel git <sous>` peut lancer :
 * les arguments lus sur l'entrée standard n'y changent rien de dangereux
 * (lectures, add, rm). Ailleurs, l'entrée pourrait apporter `--hard`, `-D`,
 * `--force`… : la commande est traitée comme une sous-commande non littérale.
 */
const SUR_ENTREE = new Set(['add', 'rm', 'status', 'diff', 'log', 'show', 'blame', 'ls-files', 'ls-tree', 'cat-file', 'rev-parse', 'grep', 'show-ref', 'name-rev', 'diff-tree', 'rev-list', 'check-ignore', 'check-attr', 'hash-object', 'describe']);

/**
 * Options longues que les règles lisent, par sous-commande (R-GARDE-28) : une
 * option abrégée (`--har`, `--forc`, `--delet`, `--prun`, `--exe`, `--stdi`)
 * prend la forme complète de la première dont elle est le préfixe. git accepte
 * tout préfixe sans ambiguïté, une lettre comprise : l'abréviation est lue dès
 * la première lettre. Un préfixe ambigu, que git refuserait, est lu comme
 * l'option la plus dangereuse.
 */
const LONGUES_LUES = {
  push: ['--force', '--force-with-lease', '--force-if-includes', '--mirror', '--delete', '--receive-pack', '--exec', '--repo', '--push-option'],
  fetch: ['--force', '--upload-pack', '--refmap', '--stdin'],
  pull: ['--force', '--upload-pack', '--refmap'],
  'read-tree': ['--reset'],
  'checkout-index': ['--force', '--all'],
  reset: ['--hard', '--merge', '--keep'],
  clean: ['--force'],
  branch: ['--delete', '--force', '--move', '--copy'],
  checkout: ['--force', '--patch', '--pathspec-from-file', '--orphan'],
  switch: ['--force', '--discard-changes', '--force-create', '--create', '--orphan'],
  restore: ['--staged', '--worktree'],
  gc: ['--prune'],
  rebase: ['--exec', '--onto', '--root', '--strategy', '--strategy-option'],
  'update-ref': ['--stdin'],
  'symbolic-ref': ['--delete'],
  'fast-import': ['--force'],
  tag: ['--delete', '--force', '--annotate', '--sign', '--local-user', '--message', '--file', '--edit'],
  config: ['--global', '--system', '--file', '--unset', '--unset-all', '--add', '--replace-all', '--rename-section', '--remove-section', '--edit'],
  grep: ['--open-files-in-pager'],
  'ls-remote': ['--upload-pack'],
  clone: ['--upload-pack', '--template'],
  archive: ['--exec', '--remote'],
  worktree: ['--force'],
  merge: ['--message', '--file', '--strategy', '--strategy-option', '--cleanup', '--into-name'],
  commit: ['--message', '--file', '--reuse-message', '--reedit-message', '--template', '--author', '--fixup', '--squash', '--trailer'],
  'cherry-pick': ['--mainline', '--strategy', '--strategy-option'],
};

/** Options longues dont la valeur peut être le mot suivant (sans « = »), par sous-commande. */
const LONGUES_A_VALEUR = {
  push: ['--receive-pack', '--exec', '--repo', '--push-option'],
  fetch: ['--upload-pack', '--depth', '--deepen', '--shallow-since', '--shallow-exclude', '--refmap', '--negotiation-tip', '--server-option', '--filter', '--jobs'],
  pull: ['--upload-pack', '--depth', '--deepen', '--shallow-since', '--shallow-exclude', '--refmap', '--negotiation-tip', '--server-option', '--strategy', '--strategy-option', '--jobs'],
  rebase: ['--exec', '--onto', '--strategy', '--strategy-option'],
  merge: ['--message', '--file', '--strategy', '--strategy-option', '--cleanup', '--into-name'],
  commit: ['--message', '--file', '--reuse-message', '--reedit-message', '--template', '--author', '--date', '--fixup', '--squash', '--trailer'],
  'cherry-pick': ['--mainline', '--strategy', '--strategy-option'],
  revert: ['--mainline', '--strategy', '--strategy-option'],
  tag: ['--message', '--file', '--local-user', '--sort', '--format', '--contains', '--no-contains', '--merged', '--no-merged', '--points-at', '--cleanup', '--trailer'],
  checkout: ['--orphan'],
  switch: ['--orphan', '--create', '--force-create'],
  config: ['--file', '--blob', '--type', '--default', '--comment', '--value'],
  'update-ref': ['-m'],
};

/**
 * Options courtes qui prennent une valeur, par sous-commande : `requis` (la
 * valeur est le reste du groupe, sinon le mot suivant), `facultatif` (valeur
 * collée seulement : `-n5`, `-S<clé>`). Dans un groupe (`-am x`, `-qf`), ce
 * qui suit une option à valeur est sa valeur, pas d'autres options.
 */
const COURTES_A_VALEUR = {
  commit: { requis: 'mFcCt', facultatif: 'Su' },
  checkout: { requis: 'bB' },
  switch: { requis: 'cC' },
  worktree: { requis: 'bB' },
  branch: { requis: 'u' },
  tag: { requis: 'mFu', facultatif: 'n' },
  log: { requis: 'nSGLO', facultatif: 'UMCB' },
  show: { requis: 'nSGLO', facultatif: 'UMCB' },
  whatchanged: { requis: 'nSGLO', facultatif: 'UMCB' },
  diff: { requis: 'SGO', facultatif: 'UMCB' },
  grep: { requis: 'efABCm', facultatif: 'O' },
  rebase: { requis: 'xsXC', facultatif: 'S' },
  merge: { requis: 'msXF', facultatif: 'S' },
  pull: { requis: 'sXj', facultatif: 'S' },
  'cherry-pick': { requis: 'mX', facultatif: 'S' },
  revert: { requis: 'mX', facultatif: 'S' },
  stash: { requis: 'm' },
  clean: { requis: 'e' },
  push: { requis: 'o' },
  fetch: { requis: 'j' },
  config: { requis: 'f' },
  am: { requis: 'pC', facultatif: 'S' },
  apply: { requis: 'pC' },
  archive: { requis: 'o' },
  'format-patch': { requis: 'ov' },
  blame: { requis: 'LS', facultatif: 'CM' },
  'update-ref': { requis: 'm' },
  'symbolic-ref': { requis: 'm' },
  notes: { requis: 'mFcC' },
};

/** Vrai si l'option courte `-x` de `sous` prend pour valeur le mot suivant. */
function courteAValeur(sous, lettre) {
  return (COURTES_A_VALEUR[sous]?.requis || '').includes(lettre);
}

/**
 * Arguments d'une sous-commande lus comme git les lit (R-GARDE-28) : options
 * courtes groupées développées (`-df` → `-d -f` ; `-am x` → `-a -m x` ;
 * `-bnom` → `-b nom`), options longues abrégées complétées (`--har` →
 * `--hard`, `--prun=now` → `--prune=now`). Les valeurs d'options et ce qui
 * suit `--` restent tels quels. Rend une nouvelle liste.
 */
function normaliserArgs(sous, args) {
  const longues = LONGUES_LUES[sous] || [];
  const aValeur = LONGUES_A_VALEUR[sous] || [];
  const { requis = '', facultatif = '' } = COURTES_A_VALEUR[sous] || {};
  const res = [];
  for (let i = 0; i < args.length; i++) {
    const x = args[i];
    if (x === '--') {
      res.push(...args.slice(i));
      break;
    }
    if (/^--[A-Za-z]/.test(x)) {
      const eg = x.indexOf('=');
      const nom = eg === -1 ? x : x.slice(0, eg);
      const complet = longues.includes(nom) ? nom : longues.find((o) => o.startsWith(nom)) || nom;
      res.push(complet + (eg === -1 ? '' : x.slice(eg)));
      if (eg === -1 && aValeur.includes(complet) && i + 1 < args.length) res.push(args[++i]);
      continue;
    }
    if (/^-[A-Za-z]/.test(x)) {
      for (let k = 1; k < x.length; k++) {
        const lettre = x[k];
        const reste = x.slice(k + 1);
        if (requis.includes(lettre)) {
          res.push(`-${lettre}`);
          if (reste) res.push(reste);
          else if (i + 1 < args.length) res.push(args[++i]);
          break;
        }
        if (facultatif.includes(lettre) || !/[A-Za-z]/.test(lettre)) {
          // Valeur collée facultative (-n5, -S<clé>), ou chiffre (-U3) : gardée telle quelle.
          res.push(`-${x.slice(k)}`);
          break;
        }
        res.push(`-${lettre}`);
      }
      continue;
    }
    res.push(x);
  }
  return res;
}

/**
 * Arguments positionnels d'une sous-commande (args déjà normalisés) : sans les
 * options ni leurs valeurs ; ce qui suit `--` est à part (`chemins`).
 */
function positionnels(sous, args) {
  const aValeur = LONGUES_A_VALEUR[sous] || [];
  const mots = [];
  for (let i = 0; i < args.length; i++) {
    const x = args[i];
    if (x === '--') return { mots, chemins: args.slice(i + 1) };
    if (/^--/.test(x)) {
      if (!x.includes('=') && aValeur.includes(x)) i++;
    } else if (/^-[A-Za-z]$/.test(x)) {
      if (courteAValeur(sous, x[1])) i++;
    } else if (!/^-./.test(x)) mots.push(x);
  }
  return { mots, chemins: [] };
}

/**
 * Configuration protégée par R-GARDE-40 (chemins relatifs au dépôt) :
 * garde-fou, réglages et définitions des agents, outils autorisés d'office et les
 * modules qu'ils importent (branches.mjs, modeles.mjs : même liste que la veille),
 * .mcp.json et CLAUDE.md. Un merge, un commit, un cherry-pick ou un pull de
 * Piloto sur la branche de développement qui la change demande l'accord de
 * Fef (R-GARDE-29, décision D-10).
 */
export const CONFIGURATION_PROTEGEE = /^(\.claude\/(hooks\/|agents\/|settings[^/]*\.json$)|outils\/(lancer|worktree|veille-coordination|attendre-fef|etat-run|verifier-projet|grapho-codex|releve-grapho|barre|branches|modeles|journal-global|revue|reglages|reglage-projet)\.mjs$|outils\/variantes-grapho\.json$|configuration\/harnais\.json$|\.mcp\.json$|CLAUDE\.md$)/i;

/** Fichiers (relatifs au dépôt) changés par `git diff --name-only <args…>` dans `dossier`. */
function fichiersChanges(dossier, ...args) {
  const sortie = gitLire(dossier, '-c', 'core.quotepath=off', 'diff', '--name-only', ...args);
  return sortie ? sortie.split(/\r?\n/).filter(Boolean) : [];
}

/**
 * Fichiers que l'appel git `sous` apporterait sur la branche courante :
 * merge (depuis la base commune), pull (source locale « . », sinon la branche
 * de suivi déjà connue : état d'avant le fetch), cherry-pick (chaque commit ou
 * intervalle), commit (index, plus fichiers suivis modifiés avec -a, plus
 * chemins nommés). Rend [] quand rien ne peut être calculé.
 */
function fichiersApportes(sous, args, dossier) {
  const { mots, chemins } = positionnels(sous, args);
  const a = (...o) => args.some((x) => o.includes(x));
  const depuisBase = (c) => (estCommit(dossier, c) ? fichiersChanges(dossier, `HEAD...${c}`) : []);
  if (sous === 'merge') return mots.flatMap(depuisBase);
  if (sous === 'pull') {
    const [depot, ...refspecs] = mots;
    const sources = refspecs.map((r) => r.replace(/^\+/, '').split(':')[0]).filter(Boolean);
    if (depot === '.') return sources.flatMap(depuisBase);
    if (!depot) return depuisBase('@{upstream}');
    return sources.length ? sources.flatMap((s) => depuisBase(`${depot}/${s}`)) : [];
  }
  if (sous === 'cherry-pick') {
    return mots.flatMap((c) => {
      if (c.includes('..')) {
        const [de, vers] = c.split(/\.\.\.?/);
        return fichiersChanges(dossier, de || 'HEAD', vers || 'HEAD');
      }
      if (!estCommit(dossier, c)) return [];
      const sortie = gitLire(dossier, '-c', 'core.quotepath=off', 'diff-tree', '--no-commit-id', '--name-only', '-r', '--root', c);
      return sortie ? sortie.split(/\r?\n/).filter(Boolean) : [];
    });
  }
  if (sous === 'commit') {
    const res = fichiersChanges(dossier, '--cached');
    if (a('-a', '--all')) res.push(...fichiersChanges(dossier));
    const nommes = [...mots, ...chemins];
    if (nommes.length) res.push(...fichiersChanges(dossier, 'HEAD', '--', ...nommes));
    return res;
  }
  return [];
}

/**
 * Réfs qu'un appel git écrit (R-GARDE-29), avec `force` quand la forme est
 * forcée : destination d'un refspec de fetch, pull ou push (« + », --force),
 * branche de `rebase [--onto x] <amont> <branche>`, `worktree add -b|-B`,
 * `fast-import` (toutes : « * »). Une destination à joker est rendue telle
 * quelle (elle peut couvrir main). checkout, switch, branch, update-ref et
 * symbolic-ref gardent leurs règles plus bas.
 */
function refsEcrites(sous, args) {
  const { mots } = positionnels(sous, args);
  if (sous === 'fetch' || sous === 'pull' || sous === 'push') {
    const forceTout = args.some((x) => x === '--force' || x === '-f');
    const [depot, ...refspecs] = mots;
    const res = [];
    // G-09 : `--refmap=<src:dst>` applique sa destination aux branches nommées (`fetch --refmap=dev:main . dev`).
    for (let i = 0; i < args.length; i++) {
      const refmap = args[i] === '--refmap' ? args[++i] : args[i].startsWith('--refmap=') ? args[i].slice(9) : null;
      if (refmap) refspecs.push(refmap);
    }
    for (const r of refspecs) {
      const force = forceTout || r.startsWith('+');
      const [src, dst] = r.replace(/^\+/, '').split(':');
      // push vers le dépôt lui-même (« . ») : sans « : », la réf de même nom est écrite.
      const cible = dst !== undefined ? dst : sous === 'push' && depot === '.' ? src : '';
      if (cible) res.push({ ref: cible, force });
    }
    return res;
  }
  if (sous === 'rebase') {
    const branche = args.includes('--root') ? mots[0] : mots[1];
    return branche ? [{ ref: branche, force: false, bascule: true }] : [];
  }
  if (sous === 'worktree' && args[0] === 'add') {
    const i = args.findIndex((x) => x === '-b' || x === '-B');
    return i !== -1 && args[i + 1] ? [{ ref: args[i + 1], force: args[i] === '-B' }] : [];
  }
  if (sous === 'fast-import') return [{ ref: '*', force: true }];
  return [];
}

/** Vrai si `dossier` est dans un worktree du projet (.claude/worktrees/<x>/…), pas le dossier des worktrees lui-même. */
function dansUnWorktree(racine, dossier) {
  const r = path.relative(cle(path.join(racine, '.claude', 'worktrees')), cle(dossier));
  return r !== '' && !r.startsWith('..') && !path.isAbsolute(r);
}

/**
 * Dossier où git travaille réellement (n-14, reste de G-12) : chemin réel de `dossier`
 * (jonctions, liens, noms courts suivis, comme R-26 pour les fichiers), ramené sur la
 * racine telle qu'écrite quand il est dans le projet. `git -C .claude/worktrees/x/r`,
 * où r est une jonction vers la racine, travaille dans la copie principale.
 */
function dossierReel(ctx, dossier) {
  const r = cheminReel(dossier);
  const racineReelle = ctx.racineReelle || ctx.racine;
  return dedans(r, racineReelle) ? path.join(ctx.racine, path.relative(racineReelle, r)) : r;
}

/**
 * n-10, n-11 (revue de Securo du lot B) : ce qu'emporterait le déplacement, la
 * suppression ou le remplacement du dossier `rel` (relatif à la racine, '' pour la
 * racine) : { journal: 'journal' | 'boites' } s'il contient le journal du garde-fou
 * (journaux/) ou les boîtes de coordination/ ; { kit: true, worktree } s'il contient
 * des fichiers du kit (R-40 : .claude/, .claude/hooks, .claude/agents, outils/, la
 * racine d'un worktree) ; null sinon. Les fichiers eux-mêmes relèvent des règles de
 * fichier (fichierDuKit, journal du garde-fou).
 */
export function dossierProtege(rel) {
  const r = rel.replace(/\/+$/, '');
  if (r === '' || /^journaux$/i.test(r)) return { journal: 'journal' };
  if (/^coordination$/i.test(r)) return { journal: 'boites' };
  // configuration/ : harnais.json y tient les réglages du harnais (revue C).
  if (/^(\.claude(\/(hooks|agents))?|outils|configuration)$/i.test(r)) return { kit: true, worktree: false };
  if (/^\.claude\/worktrees$/i.test(r)) return { kit: true, worktree: true };
  const wt = /^\.claude\/worktrees\/[^/]+(?:\/(.*))?$/i.exec(r);
  if (wt && (!wt[1] || /^(\.claude(\/(hooks|agents))?|outils)$/i.test(wt[1]))) return { kit: true, worktree: true };
  return null;
}

/**
 * Règle de n-10 et n-11 pour un dossier `rel` déplacé, supprimé ou remplacé (`comment` :
 * la commande, pour le message). Journal du garde-fou et boîtes : refusé à tous (consigne
 * du lot C). Fichiers du kit : refusé à un sous-agent, même dans un worktree ; accord de
 * Fef pour Piloto à la racine (dans un worktree, c'est le merge qui demande l'accord,
 * comme pour les fichiers). Rend vrai si une décision a été ajoutée à `v`.
 */
export function regleDossierProtege(ctx, rel, v, comment) {
  const d = dossierProtege(rel);
  if (!d) return false;
  const nom = rel || 'la racine du projet';
  if (d.journal) {
    const contenu = d.journal === 'boites' ? 'les boîtes de coordination/ (messages entre agents et réponses de Fef)' : `le journal du garde-fou (${JOURNAL_GARDE}) et les journaux des agents`;
    v.ajouter('deny', `${comment} refusé : ${nom} contient ${contenu}, qui ne se déplacent ni ne se suppriment. Retire seulement le fichier visé, ou écris à Fef.`);
    return true;
  }
  if (!ctx.principal) {
    v.ajouter('deny', `${comment} refusé : ${nom} contient des fichiers du kit (garde-fou, réglages, agents, outils autorisés d'office), même dans un worktree. Écris à Piloto si ce dossier doit changer.`);
    return true;
  }
  if (d.worktree) return false;
  v.ajouter('ask', `${comment} : ${nom} contient des fichiers du kit (garde-fou, réglages, agents, outils autorisés d'office) ; accord de Fef requis.`);
  return true;
}

/**
 * Chemins visés par `git rm` et `git mv` (n-10, n-11), dans `dossier` : un dossier qui
 * contient des fichiers du kit, le journal du garde-fou ou les boîtes suit
 * regleDossierProtege ; un fichier du kit (R-40) ou le journal du garde-fou, les
 * règles de fichier (refus pour un sous-agent, accord de Fef pour Piloto à la racine).
 */
function verifierRetraitGit(ctx, sous, args, dossier, v) {
  const { mots, chemins } = positionnels(sous, args);
  for (const x of [...mots, ...chemins]) {
    if (NON_LITTERAL.test(x)) continue; // joker ou variable : les fichiers du kit restent vus par le merge (R-29)
    const p = resoudre(x, dossier);
    if (!dedans(p, ctx.racine)) continue;
    const rel = relatif(p, ctx.racine);
    if (regleDossierProtege(ctx, rel, v, `git ${sous} ${x}`)) continue;
    const wt = /^\.claude\/worktrees\/[^/]+\/(.+)$/i.exec(rel);
    if (rel === JOURNAL_GARDE) {
      if (ctx.principal) v.ajouter('ask', `git ${sous} ${x} : retrait du journal du garde-fou (${JOURNAL_GARDE}) ; accord de Fef requis.`);
      else v.ajouter('deny', `git ${sous} ${x} refusé : ${JOURNAL_GARDE} est tenu par le garde-fou seul.`);
    } else if (CONFIGURATION_PROTEGEE.test(wt ? wt[1] : rel)) {
      if (!ctx.principal) v.ajouter('deny', `git ${sous} ${x} refusé : ${rel} est un fichier du kit (garde-fou, réglages, agents, outils autorisés d'office, .mcp.json, CLAUDE.md), même dans un worktree. Écris à Piloto si ce fichier doit changer.`);
      else if (!wt) v.ajouter('ask', `git ${sous} ${x} : ${rel} est un fichier du kit ; accord de Fef requis.`);
    }
  }
}

/**
 * Vrai si la réf écrite `ref` peut désigner la branche `branche` (nom, refs/heads/…, joker,
 * ou réf non littérale : `dev:${X:-main}`, G-09, peut valoir main).
 */
function couvre(ref, branche) {
  return designe(ref, branche) || /[*$`%]/.test(ref);
}

/**
 * Clé de configuration qui fait détruire du travail à git (G-10), avec sa valeur :
 * `clean.requireForce` faux (clean supprime sans -f), `gc.pruneExpire`,
 * `gc.reflogExpire*`, `gc.worktreePruneExpire` autres que never (purge immédiate).
 * Une valeur absente compte comme dangereuse.
 */
function cleDestructrice(cle, valeur) {
  const c = cle.toLowerCase();
  const v = (valeur ?? '').toLowerCase();
  if (c === 'clean.requireforce') return !/^(true|yes|on|1)$/.test(v);
  if (/^gc\.(pruneexpire|reflogexpire[a-z]*|worktreepruneexpire)$/.test(c)) return !/^(never|false)$/.test(v);
  return false;
}

/** Clé qui pose un refspec en configuration (G-09) : un fetch ou un push suivant l'appliquerait sans qu'il soit écrit. */
const CLE_REFSPEC = /^remote\..+\.(fetch|push)$/i;

/** Sous-commandes intégrées de git (un alias du même nom serait ignoré par git). */
const INTEGREES = new Set([
  ...PERMIS_SOUS_AGENTS,
  'push', 'pull', 'fetch', 'clone', 'init', 'tag', 'checkout', 'switch', 'update-ref', 'symbolic-ref',
  'commit-tree', 'notes', 'remote', 'gc', 'prune', 'reflog', 'filter-branch', 'replace', 'fast-import',
  'clean', 'am', 'bisect', 'submodule', 'archive', 'bundle', 'fsck', 'hash-object', 'mktree', 'write-tree',
  'read-tree', 'checkout-index', 'update-index', 'sparse-checkout', 'maintenance', 'repack', 'format-patch', 'send-email',
  'request-pull', 'mergetool', 'difftool', 'citool', 'gui', 'gitk', 'instaweb', 'daemon', 'svn', 'p4',
]);

/** Sous-commandes qui créent ou remplacent des commits sur la branche courante. */
const ECRIT_BRANCHE = new Set(['commit', 'merge', 'pull', 'rebase', 'cherry-pick', 'revert', 'am', 'reset']);

/**
 * Branche courante que le garde-fou ne sait plus lire (G-05) : la commande a changé
 * de branche par une forme qu'il ne suit pas (`switch -`, `@{-1}`, option inconnue,
 * `bisect`, worktree créé sans `-b`). Ce n'est pas un nom de branche possible (espace).
 */
const BRANCHE_INCONNUE = '(branche inconnue)';

/**
 * Options de `checkout` et `switch` qui ne prennent pas de valeur (args normalisés) :
 * seule leur cible change alors de branche. Toute autre option (`--conflict diff3 main`)
 * rend la cible illisible : la branche devient inconnue (G-05).
 */
const BASCULE_SANS_VALEUR = new Set(['-q', '--quiet', '--progress', '--no-progress', '-m', '--merge', '--guess', '--no-guess', '-t', '--track', '--no-track', '--recurse-submodules', '--no-recurse-submodules', '--ignore-other-worktrees', '--overwrite-ignore', '--no-overwrite-ignore', '-d', '--detach']);

/**
 * Branche que laisse un `checkout` ou `switch` sans création (args normalisés) :
 * son nom, null si la branche ne change pas, BRANCHE_INCONNUE si la cible ne se lit
 * pas (`-`, `@{-N}`, option inconnue, mot non littéral, plusieurs cibles).
 */
function cibleDeBascule(args) {
  if (args.some((x) => x.startsWith('-') && x !== '-' && !BASCULE_SANS_VALEUR.has(x.replace(/=.*$/, '')))) return BRANCHE_INCONNUE;
  const cibles = args.filter((x) => x === '-' || !x.startsWith('-'));
  if (!cibles.length) return null;
  const c = cibles[0];
  if (cibles.length > 1 || c === '-' || c.includes('@{') || NON_LITTERAL.test(c) || /[\\[\]]/.test(c)) return BRANCHE_INCONNUE;
  return c === 'HEAD' || c === '@' ? null : c;
}

/**
 * Dépôt (copie de travail) d'un dossier et sa branche, lus une fois par dossier et
 * par appel du hook (G-05) : la branche se suit par dépôt, pas par dossier, car
 * `cd .tmp && git checkout main && cd .. && git merge dev` agit sur le même dépôt.
 * Un worktree créé plus tôt dans la commande (pas encore sur le disque) est son
 * propre dépôt. Hors d'un dépôt lisible, le dossier lui-même tient lieu de dépôt.
 */
function depotDe(ctx, etat, dossier) {
  const k = cle(dossier);
  const cree = etat.crees.filter((r) => k === r || k.startsWith(r + path.sep)).sort((a, b) => b.length - a.length)[0];
  if (cree) return { cle: cree, branche: null };
  const cache = ctx.lectures?.depots;
  if (cache?.has(k)) return cache.get(k);
  const lu = gitLire(dossier, 'rev-parse', '--show-toplevel', '--abbrev-ref', 'HEAD');
  const [haut, branche] = lu ? lu.split(/\r?\n/) : [];
  const d = haut && branche ? { cle: cle(path.resolve(haut)), branche: branche.trim() } : { cle: k, branche: brancheCourante(dossier) };
  cache?.set(k, d);
  return d;
}

/**
 * Contrôle croisé des shells d'une même commande (G-05) : chaque appel de
 * verifierGit (commande, `sh -c`, `bash -c`, `eval`, `cmd /c`, script lancé,
 * corps de heredoc donné à un shell) suit ses branches à part. Si l'un change de
 * branche et qu'un autre écrit sur la branche courante (merge, pull, commit…),
 * l'ordre réel des deux est inconnu : la branche visée l'est aussi. Accord de
 * Fef pour Piloto, refus pour un sous-agent. Appelé par garde.mjs une fois tous
 * les shells de la commande examinés.
 */
export function verifierBasculesCroisees(ctx, v) {
  const portees = ctx.lectures?.git?.portees || [];
  const ecrit = portees.find((p) => p.ecritures.length && portees.some((q) => q !== p && q.bascule));
  if (!ecrit) return;
  const sous = ecrit.ecritures[0];
  if (ctx.principal) v.ajouter('ask', `git ${sous} : un autre shell de la même commande (sh -c, bash -c, eval, script…) change de branche, le garde-fou ne sait pas sur quelle branche ${sous} s'applique. Accord de Fef requis, ou change de branche dans une commande séparée.`);
  else v.ajouter('deny', `git ${sous} refusé : un autre shell de la même commande (sh -c, bash -c, eval, script…) change de branche, le garde-fou ne sait pas sur quelle branche ${sous} s'applique. Change de branche dans une commande séparée.`);
}

/** Cmdlets PowerShell qui lancent un programme (lus par garde.mjs, lancementPowerShell). */
const LANCEURS_PS = new Set(['start-process', 'saps', 'start-job', 'sajb', 'start-threadjob', 'invoke-command', 'icm']);

/** Mot que le garde-fou ne peut pas lire tel quel : variable, joker, échappement de cmd. */
// `[` : joker de bash (`git p[u]sh`, N-03 de la revue du lot B).
const NON_LITTERAL = /[$%`{}*?^[]/;

/** Options globales de git qui prennent une valeur. */
const OPTIONS_A_VALEUR = new Set(['-C', '-c', '--git-dir', '--work-tree', '--namespace', '--exec-path', '--config-env', '--super-prefix']);

/**
 * Analyse un appel git dans une liste de mots :
 * { dossier, sous, args, configs: ['clé=valeur'], autres: ['--git-dir…'] } ou null.
 */
/**
 * Alias git du dépôt de `dossier` (configuration locale, globale, système et
 * incluse) : Map nom → définition. Une seule lecture par dossier et par appel du
 * hook (R-GARDE-43) : sans ce cache, chaque segment qui cite « git » relançait
 * git (≈ 100 ms sous Windows), et 400 segments « echo git zz » prenaient plus
 * de 40 s. Le cache vit dans `ctx.lectures.alias` (créé par contexte() de
 * garde.mjs, partagé par les copies { ...ctx }) : il meurt avec l'appel. Il ne
 * peut pas cacher un alias écrit par la commande examinée : la configuration
 * est lue avant que la commande tourne, et toute écriture d'alias
 * (git config alias.…, -c alias.…, --config-env, GIT_CONFIG…) est refusée à part.
 * Sans `ctx.lectures` (appelant qui ne vient pas de contexte()), pas de cache.
 * Lecture en -z : une définition peut contenir des fins de ligne.
 */
function aliasDuDepot(ctx, dossier) {
  const k = cle(dossier);
  const lus = ctx?.lectures?.alias;
  if (lus?.has(k)) return lus.get(k);
  const sortie = gitLire(dossier, 'config', '-z', '--get-regexp', '^alias\\.') || '';
  const alias = new Map();
  for (const entree of sortie.split('\0')) {
    const m = /^alias\.([^\n]+)(?:\n([\s\S]*))?$/.exec(entree.replace(/^\s+/, ''));
    // Plusieurs valeurs : git retient la dernière (comme git config --get).
    if (m) alias.set(m[1], (m[2] ?? '').trim());
  }
  lus?.set(k, alias);
  return alias;
}

/**
 * Définition de l'alias `nom` dans `dossier`, ou null. git ignore la casse du
 * dernier composant de la clé (`git EFFACE` lance alias.efface) ; une
 * sous-section (`alias.A.b`) garde la sienne.
 */
function definitionAlias(ctx, dossier, nom) {
  const d = aliasDuDepot(ctx, dossier).get(nom.replace(/[^.]*$/, (x) => x.toLowerCase()));
  return d === undefined ? null : d;
}

/** Sous-commandes de git qui ne font que lire l'historique ou l'état des fichiers. */
const LECTURES_GIT = new Set(['log', 'diff', 'show', 'status', 'blame', 'ls-files', 'ls-tree', 'rev-list', 'for-each-ref']);
/** Autres sous-commandes admises sur la même ligne : elles n'exécutent pas ce qu'une lecture a produit. */
const VOISINES_GIT = new Set([...LECTURES_GIT, 'branch', 'worktree', 'rev-parse']);
/** Programmes qui ne font qu'afficher ce qu'ils reçoivent d'un tube. */
const FILTRES_LECTURE = new Set(['head', 'tail', 'wc', 'cat', 'grep']);
/** Autres commandes admises sur la même ligne. */
const VOISINES = new Set(['echo', 'pwd', 'date', 'ls', 'cd', 'Get-Date', 'Write-Output']);
/**
 * Mot dont le texte écrit est exactement ce que le programme reçoit : ni variable, ni substitution,
 * ni accolades, ni joker, ni échappement. PowerShell : un mot nu, une chaîne, ou option="chaîne",
 * sans rien après le guillemet fermant (il en ferait deux arguments), en ASCII, sans \ ni guillemet
 * intérieur (mal transmis aux programmes), sans virgule (tableau).
 */
const MOT_EN_CLAIR = {
  Bash: /^(?:[\w./:=@^~%+,-]|"[^"$\\`]*"|'[^'"]*')+$/,
  PowerShell: /^(?!--%)[\w./:=~%^+-]*(?:"[ !#%&-[\]^_a-z{|}~]*"|'[ !#-&(-[\]-~]*')?$/,
};
/** Ce qui reste d'une ligne admise, une fois ôtés les chaînes, 2>&1 et && : ni groupe, ni fonction, ni &, ni <. */
const LIGNE_SIMPLE = /^[\w\s./:=@^~%+,;|>-]*$/;

/**
 * Lecteurs de fichiers admis dans le shell de Concepto (accord de Fef, 2026-12-23), avec les seules options admises : pas
 * de lecture sans fin (tail -f), pas de liste de fichiers ou de motifs lue ailleurs (grep -f, wc --files0-from), pas de
 * réglage de l'heure (date -s). Aucun de ces programmes n'écrit ni n'en lance un autre.
 */
const LECTEURS = {
  date: /^\+[\w%:. /-]*$/,
  echo: /^/,
  pwd: /^-[LP]$/,
  ls: /^-[1AaFhlRrSt]+$/,
  wc: /^-[clmw]+$/,
  cat: /^-[AbEnsTv]+$/,
  head: /^-(\d+|[nc]\d*|[qv])$/,
  tail: /^-(\d+|[nc]\+?\d*|[qv])$/,
  grep: /^(-([cEFHhiLlnoqrsvwx]+|[cEFHhiLlnoqrsvwx]*[ABCm]\d*|[cEFHhiLlnoqrsvwx]*e)|--(include|exclude|exclude-dir)=(["']?)[\p{L}\d_.*-]+\4|--only-matching)$/u,
  sort: /^-([bfnru]+|k[\d,.nr]+)$/, // ni -o (écrit un fichier), ni --compress-program (lance un programme)
  uniq: /^-[cdiu]+$/,
  cut: /^-([cf][\d,-]*|d[:,./]?)$/,
  fold: /^-(s|s?w\d*)$/,
  sed: /^-n$/, // et EXTRAIT_SED : rien d'autre
};
/** `sed -n` suivi de numéros de ligne à afficher (« 3,54p;128p »). Un autre script pourrait écrire (w), lancer (e) ou lire ailleurs (r). */
const EXTRAIT_SED = /^\d+(,(\d+|\$))?p(;\d+(,(\d+|\$))?p)*$/;
/**
 * Joker : seulement « * » dans un chemin relatif qui commence par une lettre, par .tmp/ ou par un worktree. Au début du mot, un fichier nommé
 * « -f » deviendrait une option ; après un point (« .* »), il désignerait aussi « .. », donc l'extérieur du projet.
 */
const CHEMIN_JOKER = /^(?:(?:\.tmp|\.claude\/worktrees\/[\p{L}\d_][\p{L}\d_.-]*)\/(?!\.)[\p{L}\p{M}\d_.*-]+|[\p{L}\p{M}\d_][\p{L}\p{M}\d_.*-]*)(?:\/(?!\.)[\p{L}\p{M}\d_.*-]+)*\/?$/u;
const OPTION_JOKER = /^--(include|exclude|exclude-dir)=(["']?)[\p{L}\d_.*-]+\2$/u;
/**
 * Tout ce que désigne ce joker est-il dans le projet ? Un chemin écrit en clair est jugé par les autres règles ; un joker
 * traverserait une jonction déjà présente vers l'extérieur (Securo, bêta 6, n1). Trop de fichiers : on ne sait pas, non.
 */
function jokerDansProjet(motif, base, racine) {
  if (motif.split('/').some((x) => x.split('*').length > 4)) return false; // au-delà de trois étoiles, la recherche s'emballe
  const reel = fs.realpathSync.native(racine);
  let ici = [base];
  for (const partie of motif.split('/').filter(Boolean)) {
    const nom = partie.includes('*') && new RegExp(`^${partie.split('*').map((x) => x.replace(/[.\\^$+?()[\]{}|-]/g, '\\$&')).join('.*')}$`, 'iu');
    const suite = [];
    for (const d of ici) {
      let noms = [partie];
      if (nom) {
        try {
          noms = fs.readdirSync(d).filter((x) => !x.startsWith('.') && nom.test(x));
        } catch {
          continue; // pas un dossier
        }
      }
      for (const x of noms) {
        const p = path.join(d, x);
        try {
          if (!dedans(fs.realpathSync.native(p), reel)) return false;
        } catch {
          continue; // absent : le shell ne le trouvera pas non plus
        }
        if (suite.push(p) > 2000) return false;
      }
    }
    ici = suite;
  }
  return true;
}
/**
 * Mot admis : lettres (accents compris), chiffres et ponctuation de chemin, ou une chaîne que le shell ne transforme pas.
 * Entre guillemets, « \ » n'est spécial que devant $ ` " \ ou une fin de ligne : devant le reste ("a\|b"), il est gardé tel quel ;
 * devant un guillemet, il en fait un caractère ordinaire du motif. Devant $, ` ou \ : refusé.
 */
const MOT_LECTURE = /^(?:[\p{L}\p{M}\d_./:@%+,=-]+|"(?:[^"$\\`!\n\r]|\\[\w|.()[\]{}+*?<>^/"-])*"|'[^'\n\r]*')$/u;
/** Mot d'une lecture par git : révisions (HEAD~2, HEAD^) et option="chaîne" en plus ; lecturesGit juge la sous-commande. */
const MOT_GIT = /^(?:[\p{L}\p{M}\d_./:@%+,=~^-]|"[^"$\\`!\n\r]*"|'[^'"\n\r]*')+$/u;

/**
 * Chemin absolu refusé à Concepto (revue de Securo du 2026-12-23) : dossiers du système de Git Bash (/proc/self/root ramène
 * à tout le disque, /dev/zero ne finit pas), et « .. » dans un chemin absolu. Restent /c/… et C:/…, que les autres règles jugent.
 */
const horsLecture = (m) => /^\/(?![A-Za-z](\/|$))/.test(m) || (/^(\/|[A-Za-z]:)/.test(m) && m.split('/').includes('..'));

const sansGuillemets = (m) => m.replace(/^(["'])([\s\S]*)\1$/, '$2');

/** Cible de `cd` avant une lecture par git (un worktree). Absente ou « - », le shell n'irait pas là où le garde-fou le juge. */
function dossierExistant(cible, racine) {
  if (cible.startsWith('-') || horsLecture(cible)) return false;
  const c = process.platform === 'win32' ? cible.replace(/^\/([A-Za-z])(?=\/|$)/, '$1:') : cible;
  return fs.statSync(path.resolve(racine, c), { throwIfNoEntry: false })?.isDirectory() === true;
}

/** Filtre ou lecteur de la liste fermée, avec ses seules options admises : il n'écrit rien et ne lance rien. */
export function lecteurAdmis(programme, options) {
  if (!Object.hasOwn(LECTEURS, programme)) return false;
  if (programme === 'uniq' && options.some((m) => !m.startsWith('-'))) return false; // son second fichier serait écrit
  if (programme === 'sed') return extraitSed(options) && options.slice(2).every((m) => !horsLecture(m));
  if (programme === 'date') return options.every((m) => LECTEURS.date.test(m));
  // Ancienne syntaxe de tail : « +1f » suit le fichier sans fin ; « + » n'est admis qu'après -n ou -c.
  if (programme === 'tail' && options.some((m, i) => m.startsWith('+') && !/^-[nc]$/.test(options[i - 1] || ''))) return false;
  return options.every((m) => !horsLecture(m) && (!/^-./.test(m) || LECTEURS[programme].test(m)));
}
/** `sed -n 3,54p f` : le script juste après -n, seule option ; tout mot suivant qui commence par « - » (-i écrirait) est refusé. */
export const extraitSed = (options) => options[0] === '-n' && EXTRAIT_SED.test(options[1] || '') && options.slice(2).every((m) => !m.startsWith('-'));

/** Dossier d'un worktree du projet, écrit depuis la racine. */
const WORKTREE = /^\.claude\/worktrees\/[\p{L}\d_][\p{L}\d_.-]*\/?$/u;

/**
 * Premier morceau de la ligne qui n'est pas une lecture simple, ou null : la ligne ENTIÈRE est alors faite de lectures,
 * séparées par ; && || un tube ou une fin de ligne, avec au plus un `cd` devant (la racine, un worktree, ou un dossier du
 * projet avant une lecture par git) ; un `cd <racine>` de plus, depuis la racine, ne change rien. `gits` : les appels à git
 * de la ligne, lus par lireCommande ; chacun doit être une lecture (gitQuiLit).
 * Tout ce qui n'est pas reconnu refuse : redirection (sauf 2>&1 et 2>/dev/null), &, groupe, fonction, variable, substitution,
 * affectation, échappement ; un joker seulement après un nom de dossier (CHEMIN_JOKER). Les chemins sont jugés par les autres règles, qui voient la même commande.
 */
function morceauRefuse(commande, racine, cwd, gits) {
  const avecGit = gits.length > 0;
  // Espace insécable et autres blancs : bash n'y coupe pas les mots, une expression régulière si (Securo, bêta 11, m6).
  if (/[^\S \t\n]/.test(commande.replace(/"(?:[^"\\]|\\[\s\S])*"|'[^']*'/g, 'Q'))) return commande;
  const cd = /^[ \t]*cd[ \t]+("[^"$\\`]+"|'[^']+'|[\p{L}\p{M}\d_./:-]+)[ \t]*(?:2>\/dev\/null[ \t]*)?(?:&&|;|\n)/u.exec(commande);
  const surPlace = cd?.[1] === '.' && memeDossier(cwd, racine);
  const cible = cd && sansGuillemets(cd[1]);
  if (cd && !surPlace && !((avecGit || WORKTREE.test(cible)) ? dossierExistant(cible, racine) : /^["']?(\/|[A-Za-z]:\/)/.test(cd[1]) && memeDossier(cd[1], racine))) return cd[0];
  const jetons = (cd ? commande.slice(cd[0].length) : commande).trim().match(/[ \t]*\n[ \t\n]*|2>(?:&1|\/dev\/null)(?=[ \t\n;|]|$)|&&|\|\||[;|]|(?:"(?:[^"\\]|\\[\s\S])*"|'[^']*'|[^\s;|&"'])+|[^ \t]/g) || [];
  const base = cd ? path.resolve(racine, cible.replace(/^\/([A-Za-z])(?=\/|$)/, process.platform === 'win32' ? '$1:' : '/$1')) : cwd;
  const segments = [[]];
  for (const j of jetons) {
    if (/^(&&|\|\||;|\|)$/.test(j) || /^\s+$/.test(j)) segments.push([]);
    else if (/^2>(&1|\/dev\/null)$/.test(j)) continue;
    else if (MOT_LECTURE.test(j) || (CHEMIN_JOKER.test(j) && j.includes('*') && jokerDansProjet(j, base, racine)) || (segments.at(-1)[0] === 'grep' && OPTION_JOKER.test(j)) || (avecGit && segments.at(-1)[0] === 'git' && MOT_GIT.test(j))) segments.at(-1).push(j);
    else return [...segments.at(-1), j].join(' ');
  }
  // Les deux lectures de la ligne (ces morceaux, et lireCommande) doivent voir les mêmes appels à git.
  if (segments.filter(([p]) => p === 'git').length !== gits.length) return commande;
  let n = 0;
  const refuse = segments.find(([programme, ...mots]) => {
    const options = mots.map(sansGuillemets); // une option entre guillemets reste une option
    if (programme === 'git') return !gitQuiLit(gits[n++], 'Bash') || options.some(horsLecture);
    // Depuis la racine, y revenir ne change rien : la suite est jugée au même endroit.
    if (programme === 'cd') return !(options.length === 1 && memeDossier(base, racine) && !options[0].startsWith('-') && (options[0] === '.' || (/^(\/|[A-Za-z]:\/)/.test(options[0]) && memeDossier(options[0], racine))));
    return !lecteurAdmis(programme, options);
  });
  if (refuse) return refuse.join(' ') || commande;
  // branch, worktree, rev-parse : seulement à côté d'une vraie lecture, comme avant ; leurs propres règles les jugent aussi.
  return avecGit && !gits.some((s) => gitQuiLit(s, 'Bash') === 'lecture') ? 'git' : null;
}

/**
 * Concepto n'a un shell que pour ses revues de contenu (revue C de Securo : relecteur obligatoire, il n'avait
 * aucun moyen de rendre son verdict) : lire l'historique par git, des fichiers et l'heure, lancer l'outil de revue.
 */
export function shellDeConcepto(commande, genre, racine, cwd = racine) {
  return refusDeConcepto(commande, genre, racine, cwd) === null;
}

/** Le morceau de la commande que Concepto ne peut pas lancer, ou null si elle est permise. */
export function refusDeConcepto(commande, genre, racine, cwd = racine) {
  if (appelRevue(commande, racine)) return null; // seul sur la ligne ; la suite est jugée par harnais.mjs
  // PowerShell a d'autres commandes sous les mêmes noms : seule l'heure y est admise.
  if (genre === 'PowerShell' && /^[ \t]*Get-Date([ \t]+-(Format|UFormat)[ \t]+["']?[\w%:+./ -]*["']?)?[ \t]*$/i.test(commande)) return null;
  // Ligne de journal, telle que CLAUDE.md la donne (règle 12) ; une seule des commandes permises ici peut la suivre.
  const journal = genre === 'Bash' && /^[ \t]*echo "[^"`$\\\n]*(\$\(date \+%H:%M\))?[^"`$\\\n]*" >> journaux\/concepto\.md[ \t]*(?:&&([^\n]*))?$/.exec(commande);
  if (journal) return journal[2] === undefined ? null : /^[ \t]*echo\b/.test(journal[2]) ? journal[2] : refusDeConcepto(journal[2], genre, racine, cwd);
  // Accents, et barres inverses de PowerShell : écriture ordinaire d'un chemin ; les autres règles jugent la vraie ligne.
  const simple = commande.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/œ/g, 'oe');
  const lue = genre === 'PowerShell' ? simple.replaceAll('\\', '/') : simple;
  const segs = lireCommande(lue, genre);
  if (genre !== 'PowerShell') return morceauRefuse(commande, racine, cwd, segs.filter((s) => s.mots[0]?.brut === 'git'));
  if (!lecturesGit(segs, lue, genre).size) return commande;
  return !lue.replace(/"[^"]*"|'[^']*'/g, 'Q').replace(/2>&1/g, '').includes('>') && segs.every((s) => /^(git(\.exe)?|Select-Object|Get-Date)$/i.test(s.mots[0]?.brut || '') && !s.mots.some((w) => horsLecture(w.texte))) ? null : commande;
}

/** Chaque mot du segment est-il, tel qu'écrit, ce que le programme reçoit (ni variable, ni substitution, ni joker, ni accolades) ? */
export const motsEnClair = (s, genre) => !!MOT_EN_CLAIR[genre] && !s.substitutions.length && s.mots.length > 0 && s.mots.every((w) => MOT_EN_CLAIR[genre].test(w.brut ?? ''));

/** Ce segment, qui lance git, est-il en clair ('lecture' : historique ou état des fichiers ; 'voisine' : branch, worktree, rev-parse) ? null sinon. */
function gitQuiLit(s, genre) {
  const m = s.mots.map((w) => w.texte);
  // Mot vide : PowerShell 5.1 le supprime, et git lirait une autre sous-commande.
  if (m.some((x) => !x) || !motsEnClair(s, genre)) return null;
  let i = 1;
  while (m[i] === '--no-pager' || m[i] === '-C') i += m[i] === '-C' ? 2 : 1;
  if (m.some((x) => /^--o(u(t(p(ut?)?)?)?)?(=|$)/.test(x))) return null;
  if (LECTURES_GIT.has(m[i]) || (m[i] === 'tag' && tagLit(m.slice(i + 1)))) return 'lecture';
  return VOISINES_GIT.has(m[i]) ? 'voisine' : null;
}

/**
 * Segments de la commande qui sont, en clair, une lecture par git (demande de Fef du
 * 2026-12-22 : Piloto consulte l'historique du garde-fou sans demander son accord).
 *
 * Liste fermée, sur la ligne ENTIÈRE : les deux revues de Securo du 2026-12-22 ont montré que
 * chercher les formes dangereuses (git apply au bout d'un tube, git redéfini…) en oublie toujours.
 * Un seul élément inconnu, et la règle ordinaire s'applique à toute la ligne :
 *   - la ligne est simple (LIGNE_SIMPLE) et chaque mot écrit en clair (MOT_EN_CLAIR) ;
 *   - chaque segment commence par git (sous-commandes ci-dessus), une commande voisine ou un
 *     filtre ; un tube ne mène qu'à un filtre ;
 *   - git : seulement --no-pager et -C <dossier> avant la sous-commande ; pas de --output.
 */
export function lecturesGit(segs, commande, genre) {
  const clair = MOT_EN_CLAIR[genre];
  const reste = commande.replace(/"[^"$\\`]*"|'[^']*'/g, 'Q').replace(/2>&1|&&/g, ' ; ');
  if (!clair || !LIGNE_SIMPLE.test(reste)) return new Set();
  // --% de PowerShell, même entre guillemets ("--%", --"%") : la suite part brute, les chaînes sont coupées.
  if (genre === 'PowerShell' && commande.replace(/["']/g, '').includes('--%')) return new Set();
  const lectures = new Set();
  for (const s of segs) {
    const bruts = s.mots.map((w) => w.brut ?? '');
    // Mot vide : PowerShell 5.1 le supprime, et git lirait une autre sous-commande.
    if (!bruts.length || s.mots.some((w) => !w.texte) || s.substitutions.length || !bruts.every((x) => clair.test(x))) return new Set();
    if (s.avant === '|') {
      if (FILTRES_LECTURE.has(bruts[0])) continue;
      if (genre === 'PowerShell' && /^Select-Object -(First|Last) \d+$/i.test(bruts.join(' '))) continue;
      return new Set();
    }
    if (VOISINES.has(bruts[0]) || FILTRES_LECTURE.has(bruts[0])) continue;
    if (!/^git(\.exe)?$/.test(bruts[0])) return new Set();
    const m = s.mots.map((w) => w.texte);
    let i = 1;
    while (m[i] === '--no-pager' || m[i] === '-C') i += m[i] === '-C' ? 2 : 1;
    if (!VOISINES_GIT.has(m[i]) || m.some((x) => /^--o(u(t(p(ut?)?)?)?)?(=|$)/.test(x))) return new Set();
    if (LECTURES_GIT.has(m[i])) lectures.add(s);
  }
  return lectures;
}

function appelGit(motsBruts, cwd, ctx) {
  // git en position de commande, une fois sautés les affectations VAR=…, les
  // lanceurs (env, timeout, xargs, find -exec…) et les marques de sous-shell
  // « ( » et « $( » : toujours un appel. Derrière un verbe de lecture (ls, cat…)
  // ou qui nomme un programme (which, Get-Command) : jamais. Ailleurs (argument
  // d'un programme : « node x.js git push »), seulement si le mot suivant est une
  // sous-commande de git, un alias du dépôt, une option ou un mot non littéral :
  // ainsi « ls …/dugite/git 2>&1 » n'est pas un appel (faux refus de GiN-zero-fix).
  const estGit = (t) => /(^|[\\/])git(\.exe)?$/i.test(t);
  const m = commandeEffective(motsBruts).mots;
  if (!m.length) return null;
  const verbe = nomVerbe(m[0]);
  // git lancé par xargs ou parallel : ses arguments (sous-commande comprise) viennent en partie
  // de l'entrée standard, que le garde-fou ne lit pas (R-GARDE-31).
  const iGit = motsBruts.findIndex((t) => estGit(t));
  const entree = iGit > 0 && motsBruts.slice(0, iGit).some((t) => ['xargs', 'parallel'].includes(nomVerbe(t)));
  let i = -1;
  if (estGit(m[0])) i = 0;
  else if (LECTURE.has(verbe) || NOMMENT.has(verbe)) return null;
  // Start-Process git -ArgumentList … : examiné par garde.mjs comme une commande imbriquée.
  else if (LANCEURS_PS.has(verbe)) return null;
  else if (LANCEURS.has(verbe)) i = m.findIndex((t, k) => k > 0 && estGit(t));
  else if (m.some((t, k) => k > 0 && estGit(t))) {
    const suiteDeGit = (x) => !!x && (INTEGREES.has(x) || definitionAlias(ctx, cwd, x) !== null || /^-./.test(x) || NON_LITTERAL.test(x));
    i = m.findIndex((t, k) => k > 0 && estGit(t) && suiteDeGit(m[k + 1]));
  }
  if (i === -1) return null;
  let dossier = cwd;
  const configs = [];
  const autres = [];
  let j = i + 1;
  while (j < m.length && m[j].startsWith('-')) {
    const opt = m[j];
    const [nom, attache] = opt.includes('=') && opt.startsWith('--') ? [opt.slice(0, opt.indexOf('=')), opt.slice(opt.indexOf('=') + 1)] : [opt, null];
    const valeur = attache ?? (OPTIONS_A_VALEUR.has(nom) ? m[j + 1] : null);
    if (nom === '-C') dossier = resoudre(valeur || '.', dossier);
    else if (nom === '-c') configs.push(valeur || '');
    // --config-env=<clé>=<variable> : la clé est contrôlée comme celle de -c.
    else if (nom === '--config-env') {
      configs.push(valeur || '');
      autres.push(nom);
    }
    else if (OPTIONS_A_VALEUR.has(nom) || nom === '--bare') autres.push(nom);
    j += attache === null && OPTIONS_A_VALEUR.has(nom) ? 2 : 1;
  }
  if (j >= m.length) return entree && i === 0 ? { dossier, sous: '', args: [], configs, autres, entree } : null;
  return { dossier, sous: m[j], args: m.slice(j + 1), configs, autres, entree: entree && i === 0 };
}

/**
 * Vrai si les noms de branche `a` et `b` désignent la même branche (N-06) : sous Windows et
 * macOS (systèmes de fichiers insensibles à la casse), sans la casse, car refs/heads/MAIN est
 * le fichier de main, et `git fetch . dev:MAIN` fait avancer main. Sous Linux, comparaison
 * exacte : MAIN est une autre branche (décision de Fef du 2026-12-21, T24).
 * `plateforme` (facultatif, pour les tests) : valeur de process.platform à appliquer.
 */
export function memeBranche(a, b, plateforme = process.platform) {
  if (typeof a !== 'string' || typeof b !== 'string') return false;
  return ['win32', 'darwin'].includes(plateforme) ? a.toLowerCase() === b.toLowerCase() : a === b;
}

/** Vrai si `nom` désigne la branche `branche` (main, refs/heads/main, heads/main), casse selon le système (N-06, T24). */
function designe(nom, branche) {
  if (typeof nom !== 'string') return false;
  return memeBranche(nom, branche) || memeBranche(nom, `refs/heads/${branche}`) || memeBranche(nom, `heads/${branche}`);
}

const nonOptions = (args) => args.filter((x) => !x.startsWith('-'));

/** Vrai si `x` est un commit connu dans `dossier` (branche, tag, sha…). */
function estCommit(dossier, x) {
  return gitLire(dossier, 'rev-parse', '--verify', '--quiet', `${x}^{commit}`) !== null;
}

const GARDE = '.claude/hooks/garde.mjs';

/**
 * `dossier` est-il dans la copie principale, là où le hook est lu ? Chemins réels comparés : un projet
 * ouvert par une jonction est le même projet. Faux si le kit n'y est pas commité.
 */
function gardeIci(ctx, dossier) {
  const sommet = gitLire(dossier, 'rev-parse', '--show-toplevel');
  return !!sommet && cle(cheminReel(sommet)) === cle(cheminReel(ctx.racine)) && gitLire(dossier, 'cat-file', '-e', `HEAD:${GARDE}`) !== null;
}

/**
 * Ouvrir `cible` dans la copie principale retirerait-il le garde-fou du disque ? Pourquoi (revues de
 * Securo) : main n'a que le commit initial avant la première livraison ; une fois ouverte, le hook était
 * introuvable, et le merge de la version passait sans l'accord de Fef. Une version antérieure des hooks fait
 * de même en deux temps : c'est elle qui jugerait la suite (revue D). Rend 'absent' (commit sans le
 * garde-fou en service ; la branche de développement, où il vit, n'a qu'à l'avoir), 'inconnu' (la cible n'existe pas encore, ou bouge plus tôt sur la même ligne), ou null.
 */
function sansGardeFou(ctx, dossier, cible, etat) {
  if (!cible || !gardeIci(ctx, dossier)) return null;
  const nom = cible.replace(/^(refs\/)?heads\//, '');
  if (/[$`%]/.test(cible) || etat.deplacees.some((x) => x.includes('*') || memeBranche(x, nom))) return 'inconnu';
  const distante = () => (gitLire(dossier, 'for-each-ref', '--format=%(refname)', `refs/remotes/*/${nom}`) || '').split(/\r?\n/)[0];
  const ref = estCommit(dossier, cible === '-' ? '@{-1}' : cible) ? (cible === '-' ? '@{-1}' : cible) : distante();
  if (!ref) return 'inconnu';
  if (gitLire(dossier, 'cat-file', '-e', `${ref}:${GARDE}`) === null) return 'absent';
  const hooks = (c) => gitLire(dossier, 'rev-parse', '--verify', '--quiet', `${c}:.claude/hooks`);
  return !memeBranche(nom, ctx.brancheDev) && hooks(ref) !== hooks('HEAD') ? 'absent' : null;
}

/** Ces commits (ou intervalles), une fois annulés, retireraient-ils le garde-fou ? */
const ajoutentLeGarde = (dossier, refs) => refs.some((r) => gitLire(dossier, 'diff', '--name-only', '--diff-filter=A', ...(r.includes('..') ? [r] : [`${r}^`, r]), '--', GARDE) !== '');

/** Options de git tag qui créent, signent ou suppriment un tag. */
const TAG_ECRIT = new Set(['-a', '--annotate', '-s', '--sign', '-u', '--local-user', '-f', '--force', '-d', '--delete', '-m', '--message', '-F', '--file', '-e', '--edit', '--trailer', '--cleanup', '--create-reflog']);
/** Options de git tag qui font lister (git les traite comme --list) ou vérifier. */
const TAG_LISTE = /^(-l|--list|-v|--verify|-n\d*|--(no-)?contains(=.*)?|--(no-)?merged(=.*)?|--points-at(=.*)?)$/;
/** Options de git tag dont la valeur est le mot suivant (pas un nom de tag). */
const TAG_VALEUR = new Set(['--contains', '--no-contains', '--merged', '--no-merged', '--points-at', '--sort', '--format', '-u', '--local-user', '-m', '--message', '-F', '--file', '--cleanup', '--trailer']);

/**
 * Vrai si `git tag` crée, déplace ou supprime un tag : une option d'écriture,
 * ou un nom de tag hors du mode liste. Lectures (R-GARDE-25) : sans argument,
 * `-n<N>`, `--sort`, `--format`, `--column`, `-l`, `--contains`…
 */
function tagEcrit(args) {
  const noms = [];
  let liste = false;
  for (let i = 0; i < args.length; i++) {
    const x = args[i];
    const nom = x.startsWith('--') && x.includes('=') ? x.slice(0, x.indexOf('=')) : x;
    if (TAG_ECRIT.has(nom) || (/^-[A-Za-z]{2,}$/.test(x) && /[asufdmFe]/.test(x.slice(1)))) return true;
    if (TAG_LISTE.test(x)) liste = true;
    if (TAG_VALEUR.has(x)) i++;
    else if (!x.startsWith('-')) noms.push(x);
  }
  return noms.length > 0 && !liste;
}

/** `git tag` qui ne fait que lister, d'après une liste fermée d'options, sans rien de calculé. Ni -v (lance gpg), ni option inconnue. */
function tagLit(args) {
  return !tagEcrit(args) && args.every((x) => !/[$`]/.test(x) && (!x.startsWith('-') || /^(-l|--list|-n\d*|--(sort|format|column|contains|no-contains|merged|no-merged|points-at)(=.*)?)$/.test(x)));
}

/** Vrai si un appel `git config` modifie la configuration. */
function configEcrit(args) {
  const lecture = ['--get', '--get-all', '--get-regexp', '--get-urlmatch', '--list', '-l', '--get-color', '--get-colorbool'];
  if (args.some((x) => lecture.includes(x))) return false;
  const sousCommande = args[0];
  if (['get', 'list'].includes(sousCommande)) return false;
  if (['set', 'unset', 'edit', 'rename-section', 'remove-section'].includes(sousCommande)) return true;
  if (args.some((x) => ['--unset', '--unset-all', '--add', '--replace-all', '--rename-section', '--remove-section', '-e', '--edit'].includes(x))) return true;
  // Valeurs d'options (--file x.cfg, --type bool) sautées : elles ne sont ni clé ni valeur.
  return positionnels('config', args).mots.length >= 2;
}

/** Clé visée par un `git config` en écriture. */
function cleConfig(args) {
  const n = positionnels('config', args).mots;
  return ['set', 'unset'].includes(n[0]) ? n[1] || '' : n[0] || '';
}

/**
 * Règles d'un appel git. `etat` garde la branche connue de chaque dossier
 * (après un switch dans la même commande) ; `profondeur` limite le
 * développement des alias.
 */
function examinerAppel(ctx, g, v, etat, profondeur = 0) {
  const { dossier, configs, autres } = g;
  let { sous } = g;
  // Options lues comme git les lit (R-GARDE-28) ; un alias garde ses mots tels quels
  // (ils sont lus après son développement, avec la sous-commande réelle).
  const args = INTEGREES.has(sous) ? normaliserArgs(sous, g.args) : g.args;
  const principale = ctx.branchePrincipale;
  const developpement = ctx.brancheDev;
  const piloto = ctx.principal;
  const a = (...opts) => args.some((x) => opts.includes(x));
  // Branche suivie par dépôt (G-05) : `ou` est un dossier du dépôt visé.
  const branche = () => {
    const d = depotDe(ctx, etat, dossier);
    if (!etat.branches.has(d.cle)) etat.branches.set(d.cle, d.branche);
    return etat.branches.get(d.cle);
  };
  const changerBranche = (nom, ou = dossier) => {
    etat.bascule = true;
    etat.branches.set(depotDe(ctx, etat, ou).cle, nom);
  };
  const refuser = (raison) => v.ajouter('deny', raison);
  const demander = (raison) => v.ajouter('ask', raison);

  // --- Options globales -----------------------------------------------------
  for (const c of configs) {
    const [cleC, ...valeurC] = c.split('=');
    if (CONFIG_DANGEREUSE.test(c)) refuser(`git -c ${c.split('=')[0]} refusé : cette option peut faire exécuter une autre commande à git.`);
    // G-10 et G-09 : clé qui fait détruire du travail ; refspec posé pour ce seul appel.
    else if (cleDestructrice(cleC, valeurC.length ? valeurC.join('=') : null)) refuser(`git -c ${cleC} refusé : cette clé fait détruire du travail à git (clean sans -f, purge immédiate des objets ou du reflog).`);
    else if (piloto && CLE_REFSPEC.test(cleC)) demander(`git -c ${cleC} : refspec posé en configuration ; le fetch ou le push qui l'applique peut écrire des branches que le garde-fou ne voit pas, ${principale} comprise. Accord de Fef requis.`);
    // Sous-agent : liste blanche des clés (R-GARDE-31).
    else if (!piloto && !CONFIG_SOUS_AGENTS.test(c)) refuser(`git -c ${c.split('=')[0]} refusé : un sous-agent ne change que l'identité, les couleurs, les conseils, l'encodage ou les fins de ligne de git.`);
  }
  if (!piloto && autres.length) refuser(`git ${autres.join(' ')} refusé : un sous-agent travaille dans son worktree, sans viser un autre dépôt.`);

  // --- git lancé par xargs ou parallel (R-GARDE-31) ---------------------------
  if (g.entree && !SUR_ENTREE.has(sous)) {
    if (piloto) demander(`git ${sous || ''} par xargs ou parallel : la sous-commande ou ses options viennent de l'entrée standard, le garde-fou ne peut pas les lire. Accord de Fef requis, ou écris la commande en clair.`);
    else refuser(`git ${sous || ''} par xargs ou parallel refusé : la sous-commande ou ses options viennent de l'entrée standard, le garde-fou ne peut pas les lire. Écris la commande en clair.`);
    return;
  }

  // --- Sous-commande non littérale (git $X) : illisible ici --------------------
  if (NON_LITTERAL.test(sous)) {
    if (piloto) demander(`git ${sous} : sous-commande non littérale (variable, joker), le garde-fou ne peut pas la lire. Accord de Fef requis, ou écris-la en clair.`);
    else refuser(`git ${sous} refusé : sous-commande non littérale (variable, joker), le garde-fou ne peut pas la lire. Écris-la en clair.`);
    return;
  }

  // --- Alias ------------------------------------------------------------------
  if (!INTEGREES.has(sous)) {
    const alias = definitionAlias(ctx, dossier, sous);
    if (alias !== null) {
      if (alias.startsWith('!')) {
        refuser(`git ${sous} refusé : cet alias lance une commande shell (${alias}).`);
        return;
      }
      if (profondeur >= 3) {
        refuser(`git ${sous} refusé : alias trop imbriqué.`);
        return;
      }
      const developpe = textes(alias);
      examinerAppel(ctx, { ...g, sous: developpe[0], args: [...developpe.slice(1), ...g.args] }, v, etat, profondeur + 1);
      return;
    }
  }

  // --- Sous-agents : liste blanche -------------------------------------------
  if (!piloto) {
    if (sous === 'checkout' || sous === 'switch') {
      refuser(`git ${sous} refusé : ton worktree est déjà sur la branche de ton ticket. Si tu as besoin d'une autre branche, écris à Piloto.`);
      return;
    }
    if (sous === 'tag' && g.enClair && tagLit(args)) return; // lister les versions
    if (!PERMIS_SOUS_AGENTS.has(sous)) {
      refuser(`git ${sous} refusé : cette commande est réservée à Piloto. Écris-lui dans coordination/piloto.md.`);
      return;
    }
    // Hors d'un worktree (copie principale, sur la branche de développement) : lectures
    // seulement (R-GARDE-30) ; stash n'y peut que lister ou montrer.
    // n-14 : situé par son chemin réel (une jonction du worktree vers la racine ne fait pas un worktree).
    if (!dansUnWorktree(ctx.racine, dossierReel(ctx, dossier)) && (!LECTURES_HORS_WORKTREE.has(sous) || (sous === 'stash' && !['list', 'show'].includes(args[0])))) {
      const quoi = sous === 'stash' && args[0] ? `${sous} ${args[0]}` : sous;
      refuser(`git ${quoi} refusé hors de ton worktree : seules les lectures (status, diff, log, show…) y sont permises. Travaille dans ton worktree (git -C .claude/worktrees/<sujet> …).`);
      return;
    }
    if (ECRIT_BRANCHE.has(sous) && !a('--abort', '--quit')) {
      const b = branche();
      if (memeBranche(b, principale) || memeBranche(b, developpement)) refuser(`git ${sous} refusé sur ${b} : seul Piloto modifie ${b}. Travaille dans ton worktree (git -C .claude/worktrees/<sujet> …).`);
    }
    if (sous === 'branch') {
      const lecture = ['-a', '--all', '-r', '--remotes', '-v', '-vv', '--verbose', '--list', '-l', '--show-current', '--contains', '--no-contains', '--merged', '--no-merged', '--points-at', '--column', '--no-column'];
      const ecrit = args.some((x) => x.startsWith('-') && !lecture.includes(x) && !x.startsWith('--sort') && !x.startsWith('--format') && !x.startsWith('--color'));
      if (ecrit || (nonOptions(args).length && !a('--list', '-l', '--contains', '--merged', '--no-merged', '--points-at', '--no-contains'))) {
        refuser('git branch en écriture refusé : créer, déplacer ou supprimer une branche revient à Piloto.');
      }
    }
    if (sous === 'worktree' && args[0] !== 'list') refuser(`git worktree ${args[0] || ''} refusé : les worktrees sont gérés par Piloto.`);
    if (sous === 'config' && configEcrit(args)) refuser('git config en écriture refusé : la configuration du dépôt revient à Piloto.');
    // git reflog [show] [-N] [<réf>] : lecture ; expire, delete et drop changent l'historique de secours.
    const actionReflog = sous === 'reflog' ? args.find((x) => !x.startsWith('-')) : undefined;
    if (['expire', 'delete', 'drop'].includes(actionReflog)) refuser(`git reflog ${actionReflog} refusé.`);
    // git remote : sans argument, -v, show, get-url (R-GARDE-25) ; le reste change les dépôts distants.
    if (sous === 'remote') {
      const action = args.find((x) => x !== '-v' && x !== '--verbose');
      if (action !== undefined && !['show', 'get-url'].includes(action)) refuser(`git remote ${action} refusé : les dépôts distants sont gérés par Piloto.`);
    }
  }

  // --- Règles communes -------------------------------------------------------
  // Options qui font exécuter une commande shell à git ; G-07 : `difftool -x|--extcmd`, `clone -u`
  // (--upload-pack), transport `ext::<commande>` (son contenu n'est pas lu).
  if (
    args.some((x) => /^--(upload-pack|receive-pack|exec)(=|$)/.test(x) || /^ext::/i.test(x)) ||
    (sous === 'rebase' && a('-x')) ||
    (sous === 'grep' && args.some((x) => /^(-O|--open-files-in-pager)/.test(x))) ||
    (sous === 'difftool' && args.some((x) => /^-x/.test(x) || /^--extc?m?d?(=|$)/.test(x))) ||
    (sous === 'clone' && args.some((x) => /^-u/.test(x)))
  ) {
    refuser(`git ${sous} avec une commande à exécuter (--exec, -x, -O, -u, ext::…) refusé : le garde-fou ne peut pas la contrôler.`);
  }
  // Réfs écrites (R-GARDE-29) : main et la branche de développement ne bougent que par
  // Piloto ; main seulement avec l'accord de Fef, et jamais sous une forme forcée.
  let basculeVers = null;
  // G-09 : refspecs lus sur l'entrée standard (un sous-agent est arrêté plus haut par sa liste blanche).
  if (sous === 'fetch' && a('--stdin')) demander(`git fetch --stdin : les refspecs viennent de l'entrée standard, le garde-fou ne peut pas lire les branches écrites (${principale} peut-être). Accord de Fef requis, ou écris les refspecs en clair.`);
  for (const { ref, force, bascule } of refsEcrites(sous, args)) {
    const vise = [principale, developpement].filter((b) => couvre(ref, b));
    if (vise.length) {
      if (!piloto) refuser(`git ${sous} refusé : il écrirait ${ref}, et seul Piloto modifie ${principale} et ${developpement}.`);
      else if (force) refuser(`git ${sous} refusé : forme forcée, il réécrirait ${ref === '*' ? 'toutes les branches' : ref}.`);
      else if (vise.includes(principale)) demander(`git ${sous} écrit ${ref} : il fait avancer la branche principale ; il faut la validation explicite de Fef.`);
    }
    if (bascule) basculeVers = ref;
  }
  // Envoi vers un dépôt distant par une autre sous-commande que push (G-07) : accord de Fef, comme push.
  // n-13 (revue du lot B) : courriel (send-email, imap-send), service du dépôt (daemon), archive lue
  // sur un distant (archive --remote, abrégée comprise), demande de tirage (request-pull, qui lit le distant).
  const ENVOIS = ['send-pack', 'http-push', 'send-email', 'imap-send', 'daemon', 'request-pull'];
  const archiveDistante = sous === 'archive' && args.some((x) => /^--remote(=|$)/.test(x));
  const envoi = ENVOIS.includes(sous) || archiveDistante || (sous === 'subtree' && args.includes('push')) || (sous === 'lfs' && args[0] === 'push') || (sous === 'svn' && ['dcommit', 'set-tree'].includes(args[0])) || (sous === 'p4' && args[0] === 'submit');
  const quoiEnvoi = ENVOIS.includes(sous) ? sous : archiveDistante ? 'archive --remote' : `${sous} ${args.find((x) => !x.startsWith('-'))}`;
  // Harnais en route : la copie principale reste sur la branche de développement (revue D). Une autre branche peut
  // porter un harnais arrêté ou un garde-fou plus ancien, et ses fiches ne sont pas celles du projet. Une seule
  // règle pour toutes les formes qui changent de branche (revue E, m1).
  const quitteDev = () => {
    if (!lireHarnais(ctx.racine)?.actif || !gardeIci(ctx, dossier)) return false;
    const locale = gitLire(dossier, 'rev-parse', '--verify', '--quiet', `refs/heads/${developpement}`);
    refuser(`Harnais : git ${sous} refusé : la copie principale reste sur ${developpement}${locale ? '' : `, absente de ce clone (l'ouvrir : git switch ${developpement})`}. Un ticket s'ouvre par node outils/worktree.mjs ouvrir <sujet> ; pour toute autre branche ou un ancien commit : git worktree add .claude/worktrees/<sujet> <branche>, ou git worktree add --detach .claude/worktrees/<sujet> <commit>.`);
    return true;
  };
  if (sous === 'rebase' && !a('--abort', '--quit', '--continue', '--skip')) {
    const ouverte = positionnels('rebase', args).mots[a('--root') ? 0 : 1];
    if (ouverte && !designe(ouverte, developpement)) quitteDev();
  }
  // Annuler une mise à jour du kit remettrait l'ancien garde-fou en service (revue E, m6).
  if (sous === 'revert' && !a('--abort', '--quit', '--continue', '--skip') && gardeIci(ctx, dossier)) {
    const vises = positionnels('revert', args).mots.flatMap((r) => (gitLire(dossier, 'diff', '--name-only', ...(r.includes('..') ? [r] : [`${r}^`, r]), '--', '.claude/hooks', '.claude/settings.json') || '').split(/\r?\n/).filter(Boolean));
    if (vises.length) demander(`Harnais : git revert remettrait une version antérieure du garde-fou (.claude/hooks/, .claude/settings.json : ${vises.length} fichier${vises.length > 1 ? 's' : ''}). Accord de Fef requis.`);
  }
  // Autres commandes qui réécrivent les fichiers de la copie principale (revue de Securo du 2026-12-23, m5).
  if (['rebase', 'read-tree', 'sparse-checkout', 'revert'].includes(sous) && !a('--abort', '--quit', '--continue', '--skip') && gardeIci(ctx, dossier)) {
    const { mots } = positionnels(sous, args);
    const iOnto = args.indexOf('--onto');
    const base = iOnto !== -1 ? args[iOnto + 1] : args.find((x) => x.startsWith('--onto='))?.slice(7) ?? mots[0];
    if (
      (sous === 'rebase' && sansGardeFou(ctx, dossier, base, etat)) ||
      (sous === 'read-tree' && args.some((x) => /^-[a-z]*u/.test(x)) && mots.some((x) => sansGardeFou(ctx, dossier, x, etat))) ||
      (sous === 'sparse-checkout' && !['list', 'disable'].includes(args[0])) ||
      (sous === 'revert' && ajoutentLeGarde(dossier, mots))
    ) refuser(`Harnais : git ${sous} refusé dans la copie principale : il retirerait le garde-fou (.claude/hooks/garde.mjs) du disque, ou n'aurait pas le garde-fou en service. Fais-le dans un worktree.`);
  }
  if (envoi) demander(`git ${quoiEnvoi} : envoi vers un dépôt distant ou échange réseau ; aucun envoi sans l'accord de Fef.`);
  // n-10, n-11 : git rm et git mv d'un dossier qui contient des fichiers du kit, le journal du garde-fou ou les boîtes.
  if (sous === 'rm' || sous === 'mv') verifierRetraitGit(ctx, sous, args, dossierReel(ctx, dossier), v);
  switch (sous) {
    case 'push':
      if (a('--force', '-f', '--force-with-lease', '--force-if-includes', '--mirror', '--delete', '-d') || args.some((x) => x.startsWith('+') || x.startsWith('--force') || x.startsWith(':'))) {
        refuser('git push forcé ou suppression distante refusé.');
      } else {
        demander("git push : aucun envoi vers un dépôt distant sans l'accord de Fef.");
      }
      break;
    case 'reset':
      if (a('--hard', '--merge', '--keep')) refuser(`git reset ${args.find((x) => ['--hard', '--merge', '--keep'].includes(x))} refusé : il peut détruire du travail.`);
      // reset puis stash remplacerait les fichiers par ceux du commit visé.
      else if (sansGardeFou(ctx, dossier, nonOptions(args)[0], etat) === 'absent') refuser('Harnais : git reset refusé : le commit visé n\'a pas le garde-fou en service (.claude/hooks/garde.mjs absent ou d\'une autre version). Pour travailler à partir de ce commit, ouvre-le dans un worktree.');
      else if (memeBranche(branche(), principale)) refuser(`git reset refusé sur ${principale} : l'historique de la branche principale ne se réécrit pas.`);
      break;
    case 'clean':
      if (args.some((x) => x === '--force' || /^-[a-zA-Z]*f/.test(x))) refuser('git clean -f refusé : il supprime des fichiers non suivis.');
      break;
    case 'branch': {
      if (a('-D') || (a('--delete', '-d') && a('--force', '-f'))) {
        refuser('Suppression forcée de branche refusée : utilise git branch -d après le merge.');
        break;
      }
      const noms = nonOptions(args);
      // G-09 : suppression de main ou de la branche de développement, même mergée.
      const protegee = noms.find((n) => designe(n, principale) || designe(n, developpement));
      if (a('-d', '--delete') && protegee) {
        demander(`git branch -d ${protegee} : supprimer la branche principale ou la branche de développement demande la validation explicite de Fef.`);
        break;
      }
      if (a('-m', '-M', '--move', '-c', '-C', '--copy')) {
        const vise = a('-m', '-M', '--move') && noms.length < 2 ? [branche(), ...noms] : noms;
        if (vise.some((n) => designe(n, principale) || designe(n, developpement))) refuser(`Renommer ou écraser ${principale} ou ${developpement} est refusé.`);
        else if (a('-M', '-C')) demander('Déplacement forcé de branche : il faut la validation de Fef.');
      } else if (a('-f', '--force')) {
        if (noms.some((n) => designe(n, principale))) demander(`git branch -f ${principale} fait avancer la branche principale : il faut la validation explicite de Fef.`);
        else demander('Déplacement forcé de branche : il faut la validation de Fef.');
      }
      break;
    }
    case 'checkout':
    case 'switch': {
      if (a('-f', '--force', '--discard-changes')) {
        refuser(`git ${sous} --force refusé : il écrase les modifications en cours.`);
        break;
      }
      const iCree = args.findIndex((x) => ['-b', '-B', '-c', '-C', '--create', '--force-create', '--orphan'].includes(x));
      // La cible se lit avant ou après l'option de création : git accepte `switch main -c x` (revue B).
      const visee = args.filter((x, i) => (iCree === -1 || (i !== iCree && i !== iCree + 1)) && (x === '-' || !x.startsWith('-')))
        .map((x) => (x === '-' && gitLire(dossier, 'rev-parse', '--abbrev-ref', '@{-1}')) || x)[0];
      const manque = args[iCree] === '--orphan' && gardeIci(ctx, dossier) ? 'absent' : sansGardeFou(ctx, dossier, visee, etat);
      if (manque === 'absent') {
        const adoption = '.claude/worktrees/adoption';
        // Clone neuf ouvert sur un kit plus ancien : `git switch <dev>` crée la branche depuis le dépôt distant.
        const absente = designe(args[iCree + 1], developpement) && iCree !== -1 && !gitLire(dossier, 'rev-parse', '--verify', '--quiet', `refs/heads/${developpement}`);
        const suite = absente
          ? `${developpement} est absente de ce clone, l'ouvrir : git switch ${developpement}`
          : designe(visee, developpement)
          ? `Le kit n'est pas encore sur ${developpement} : git worktree add ${adoption} ${developpement}, puis git -C ${adoption} merge --no-ff <branche du kit>, puis node outils/worktree.mjs fermer adoption, puis git switch ${developpement}`
          : designe(visee, principale)
            ? `Pour livrer : git worktree add .claude/worktrees/livraison ${principale}. Pour corriger une version livrée : node outils/worktree.mjs ouvrir <sujet> --correction`
            : `Ouvre-le dans un worktree : git worktree add .claude/worktrees/<sujet> ${visee || '<branche>'}`;
        refuser(`Harnais : git ${sous} refusé : le commit visé n'a pas le garde-fou en service (.claude/hooks/garde.mjs absent ou d'une autre version), l'ouvrir ici le retirerait du disque et ses règles ne s'appliqueraient plus. ${suite}`);
        break;
      }
      // checkout d'un nom inconnu : peut-être un fichier, la règle des fichiers répond plus bas.
      if (manque && (sous === 'switch' || iCree !== -1 || estCommit(dossier, visee) || etat.deplacees.length || /[$`%]/.test(visee))) {
        refuser(`Harnais : git ${sous} refusé : « ${visee} » n'existe pas encore, ou change plus tôt sur la même ligne ; le garde-fou ne peut pas vérifier que ce commit le contient. Crée la branche, puis ouvre-la dans une commande séparée. Pour partir de ${principale}, passe par un worktree : node outils/worktree.mjs ouvrir <sujet> --correction`);
        break;
      }
      const ailleurs = iCree !== -1 || a('--detach') || (sous === 'switch' && a('-d')) || (visee && !designe(visee, developpement) && (sous === 'switch' || estCommit(dossier, visee)));
      // `checkout -- <fichiers>` : pas un changement de branche, la règle des fichiers répond plus bas.
      const surFichiers = sous === 'checkout' && a('--') && args.at(-1) !== '--';
      if (ailleurs && !surFichiers && quitteDev()) break;
      if (iCree !== -1) {
        const nom = args[iCree + 1];
        if (['-B', '-C', '--force-create'].includes(args[iCree]) && (designe(nom, principale) || designe(nom, developpement))) {
          refuser(`git ${sous} ${args[iCree]} ${nom} refusé : il réécrirait ${nom}.`);
          break;
        }
        changerBranche(nom || BRANCHE_INCONNUE);
        break;
      }
      if (sous === 'checkout') {
        const n = nonOptions(args);
        // -p (interactif) et --pathspec-from-file jettent aussi des modifications de fichiers.
        if (surFichiers || a('-p', '--patch') || args.some((x) => x.startsWith('--pathspec-from-file')) || n[0] === '.' || (n.length && !estCommit(dossier, n[0])) || n.length > 1) {
          refuser('git checkout de fichiers refusé : il jette les modifications en cours. Pour retirer un fichier de l\'index : git restore --staged.');
          break;
        }
      }
      // G-05 : `-`, `@{-1}`, une option inconnue ou une cible non littérale rendent la branche inconnue.
      const cible = cibleDeBascule(args);
      if (cible) changerBranche(cible);
      break;
    }
    case 'bisect':
      if (args[0] && !['log', 'visualize', 'view', 'terms', 'help'].includes(args[0]) && !(args[0] === 'reset' && args.length === 1) && gardeIci(ctx, dossier)) {
        refuser('Harnais : git bisect refusé dans la copie principale : une étape ouvrirait un commit sans garde-fou. Fais la recherche dans un worktree : git worktree add --detach .claude/worktrees/bissection, puis git -C .claude/worktrees/bissection bisect start');
      }
      // Chaque étape extrait un commit, `bisect reset <x>` extrait x : la branche courante n'est plus lue (G-05).
      if (args[0] && !['log', 'visualize', 'view', 'terms', 'help'].includes(args[0])) changerBranche(BRANCHE_INCONNUE);
      break;
    case 'restore':
      if (!a('--staged', '-S') || a('--worktree', '-W')) refuser('git restore refusé : il jette les modifications en cours. Seul git restore --staged (retirer de l\'index) est permis.');
      break;
    case 'stash':
      if (['drop', 'clear'].includes(args[0])) refuser(`git stash ${args[0]} refusé : il supprime du travail mis de côté.`);
      // `stash branch` ouvre le commit d'où la remise est partie : avant le kit, il n'a pas de garde-fou (revue C).
      if (args[0] === 'branch' && !quitteDev()) {
        const remise = nonOptions(args)[2] || '0';
        const depart = `${/^\d+$/.test(remise) ? `stash@{${remise}}` : remise}^1`;
        if (sansGardeFou(ctx, dossier, depart, etat) === 'absent' || /[$`%]/.test(remise)) refuser('Harnais : git stash branch refusé : la remise part d\'un commit sans garde-fou (.claude/hooks/garde.mjs), l\'ouvrir ici le retirerait du disque. Ouvre ce commit dans un worktree (git worktree add --detach .claude/worktrees/<sujet> <remise>^1), puis appliques-y la remise par git -C … stash apply.');
      }
      break;
    case 'worktree':
      // Fermeture par l'outil : il retire les jonctions une à une avant le worktree
      // (une suppression récursive viderait leur cible), puis la branche mergée.
      if (args[0] === 'remove') {
        refuser(
          'git worktree remove refusé : ferme un worktree par « node outils/worktree.mjs fermer <sujet> » (jonctions retirées une à une, puis worktree et branche mergée).' +
            (a('--force', '-f') ? ' --force supprimerait en plus des modifications non commitées : commite-les ou demande à Fef.' : ''),
        );
      }
      // G-05 : le worktree créé est un dépôt à part, sur la branche de -b/-B ; sinon sur une
      // branche que le garde-fou ne suit pas (celle nommée, ou une branche au nom du dossier).
      if (args[0] === 'add') {
        let nouvelle = null;
        let detache = false;
        const places = [];
        for (let i = 1; i < args.length; i++) {
          const x = args[i];
          if (x === '-b' || x === '-B') nouvelle = args[++i] ?? null;
          else if (x === '--reason') i++;
          else if (x === '--detach' || x === '-d') detache = true;
          else if (!x.startsWith('-')) places.push(x);
        }
        if (places[0]) {
          const chemin = cle(resoudre(places[0], dossier));
          etat.crees.push(chemin);
          changerBranche(nouvelle || (detache ? '(détachée)' : BRANCHE_INCONNUE), chemin);
        }
      }
      break;
    case 'reflog':
      if (['expire', 'delete'].includes(args[0])) refuser(`git reflog ${args[0]} refusé : il supprime l'historique de secours.`);
      break;
    case 'gc':
      if (args.some((x) => x.startsWith('--prune'))) refuser('git gc --prune refusé : il supprime définitivement des commits récupérables.');
      break;
    case 'prune':
    case 'filter-branch':
    case 'filter-repo':
      refuser(`git ${sous} refusé : il réécrit ou supprime de l'historique.`);
      break;
    case 'replace':
      if (args.length && !a('-l', '--list')) refuser('git replace refusé : il falsifie l\'historique.');
      break;
    case 'update-ref':
      if (a('-d', '--stdin')) refuser('git update-ref -d / --stdin refusé.');
      else demander("git update-ref déplace une référence (branche ou tag) sans contrôle : il faut la validation de Fef.");
      break;
    case 'symbolic-ref':
      if (nonOptions(args).length >= 2 || a('-d', '--delete')) demander('git symbolic-ref en écriture : il faut la validation de Fef.');
      break;
    case 'config': {
      if (configEcrit(args) && CONFIG_DANGEREUSE.test(cleConfig(args))) refuser(`git config ${cleConfig(args)} refusé : cette clé peut faire exécuter une autre commande à git.`);
      // G-10 : clé qui fait détruire du travail (valeur : mot qui suit la clé) ; G-09 : refspec en configuration.
      if (configEcrit(args)) {
        const n = positionnels('config', args).mots;
        const k = ['set', 'unset'].includes(n[0]) ? 1 : 0;
        const cleE = cleConfig(args);
        const enlevee = n[0] === 'unset' || a('--unset', '--unset-all');
        if (!enlevee && cleDestructrice(cleE, n[k + 1] ?? null)) refuser(`git config ${cleE} refusé : cette clé fait détruire du travail à git (clean sans -f, purge immédiate des objets ou du reflog).`);
        if (piloto && CLE_REFSPEC.test(cleE) && !enlevee) demander(`git config ${cleE} : refspec posé en configuration ; le fetch ou le push qui l'applique peut écrire des branches que le garde-fou ne voit pas, ${principale} comprise. Accord de Fef requis.`);
      }
      // Configuration de l'utilisateur ou du système : hors du projet, et lue par toutes les sessions (R-GARDE-31).
      if (configEcrit(args) && a('--global', '--system')) refuser('git config --global ou --system en écriture refusé : il change la configuration de git hors du projet, pour toutes les sessions.');
      break;
    }
    // G-10 : écrasent les modifications en cours comme checkout -f.
    case 'read-tree':
      if (a('--reset') && args.some((x) => x === '-u')) refuser('git read-tree --reset -u refusé : il écrase les modifications en cours.');
      break;
    case 'checkout-index':
      if (a('-f', '--force')) refuser('git checkout-index --force refusé : il écrase les modifications en cours.');
      break;
    // G-15 : persistance hors du projet (un sous-agent est arrêté plus haut par sa liste blanche).
    case 'maintenance':
      if (['start', 'register', 'unregister', 'stop'].includes(args[0])) demander(`git maintenance ${args[0]} : il pose ou retire une tâche planifiée sur la machine et écrit la configuration globale de git (~/.gitconfig). Accord de Fef requis.`);
      break;
    case 'lfs':
      if (['install', 'uninstall', 'update'].includes(args[0])) demander(`git lfs ${args[0]} : il écrit la configuration globale de git (~/.gitconfig) ou les crochets du dépôt (.git/hooks). Accord de Fef requis.`);
      break;
    case 'fast-import':
      // Réfs écrites : toutes (R-GARDE-29). Le refus vient de la boucle des réfs pour Piloto ;
      // un sous-agent est déjà arrêté par sa liste blanche.
      break;
    case 'tag':
      if (tagEcrit(args)) {
        const refus = raisonPasBeta(ctx, args, dossier, branche());
        const manques = refus === null ? manquesRecette(ctx.racine, 'HEAD', args[1]) : null;
        const quoi = manques && texteManques({ ...manques, questions: [] });
        if (quoi) refuser(`Harnais : tag bêta refusé, preuves de recette manquantes : ${quoi}. État : node outils/revue.mjs etat. Sans elles : node outils/revue.mjs excepter --raison "…" (accord de Fef).`);
        else if (manques?.questions.length) demander(`Harnais : bêta avec des points à connaître, accord de Fef requis : ${manques.questions.join(' · ')}.`);
        if (refus !== null) demander(`Création ou suppression d'un tag : il faut la validation de Fef.${refus}`);
      }
      break;
    default:
      break;
  }

  // --- Branche principale -----------------------------------------------------
  // `rebase <amont> <branche>` : la branche réécrite est nommée, la règle des réfs écrites s'applique (plus haut).
  const ecritLaBranche = ECRIT_BRANCHE.has(sous) && !basculeVers && !a('--abort', '--quit', '--continue', '--skip');
  if (ecritLaBranche) etat.ecritures.push(sous);
  // G-05 : branche courante inconnue (changée plus tôt dans la commande par une forme non suivie).
  if (ecritLaBranche && branche() === BRANCHE_INCONNUE) {
    if (piloto) demander(`git ${sous} sur une branche inconnue : la commande change de branche par une forme que le garde-fou ne suit pas (« - », @{-N}, option, bisect, worktree créé), ${sous} pourrait viser ${principale}. Accord de Fef requis, ou change de branche dans une commande séparée.`);
    else refuser(`git ${sous} refusé sur une branche inconnue : la commande change de branche par une forme que le garde-fou ne suit pas. Change de branche dans une commande séparée.`);
  }
  if (ECRIT_BRANCHE.has(sous) && sous !== 'reset' && !basculeVers && !a('--abort', '--quit', '--continue', '--skip') && memeBranche(branche(), principale)) {
    if (sous === 'merge' || sous === 'pull') demander(`${sous === 'pull' ? 'git pull (un merge)' : 'Merge'} sur ${principale} : il faut la validation explicite de Fef.${sous === 'merge' ? sansBeta(ctx, dossier, positionnels(sous, args).mots) : ''}`);
    else refuser(`git ${sous} refusé sur ${principale} : on ne commite jamais directement sur la branche principale. Travaille sur ${developpement} ou une branche feature/.`);
  }
  // La résolution d'un conflit de livraison est écrite à la main : Fef a accepté la version, pas ce texte.
  if (sous === 'merge' && a('--continue') && memeBranche(branche(), principale)) {
    demander(`Harnais : git merge --continue termine à la main un merge sur ${principale}, personne n'a relu sa résolution. Accord de Fef requis. Plutôt : merge --abort, puis un ticket qui merge ${principale} dans sa branche, relu, et une nouvelle bêta.`);
  }
  if (sous === 'subtree' && ['add', 'merge', 'pull'].includes(nonOptions(args)[0]) && [principale, developpement].some((b) => memeBranche(branche(), b))) {
    demander(`Harnais : git subtree apporte sur ${branche()} du contenu qu'aucune revue n'a accepté. Accord de Fef requis.`);
  }
  // --- Configuration protégée qui arrive sur la branche de développement (R-GARDE-29, D-10) ---
  if (piloto && ['merge', 'pull', 'cherry-pick', 'commit'].includes(sous) && !a('--abort', '--quit', '--continue', '--skip') && memeBranche(branche(), developpement)) {
    const touches = [...new Set(fichiersApportes(sous, args, dossier).filter((f) => CONFIGURATION_PROTEGEE.test(f)))];
    const liste = touches.slice(0, 3).join(', ') + (touches.length > 3 ? '…' : '');
    if (touches.length) demander(`git ${sous} sur ${developpement} change la configuration des agents ou du garde-fou (${liste}) : accord de Fef requis.`);
  }
  verifierHarnais(ctx, sous, args, dossier, branche(), v);
  // rebase <amont> <branche> laisse le dépôt sur <branche> : les segments suivants y sont.
  if (basculeVers) changerBranche(basculeVers);
  if (sous === 'commit') etat.commit = true;
  // Branches créées ou déplacées sur cette ligne : ce que le garde-fou en lit maintenant ne vaudra plus.
  const lecture = sous === 'branch' && args.some((x) => /^(-l|-a|-r|--(list|all|remotes|(no-)?contains|(no-)?merged|points-at|show-current))(=|$)/.test(x));
  const noms = nonOptions(args);
  const ecrites = lecture ? [] : sous === 'branch' ? (a('-m', '-M', '--move', '-c', '-C', '--copy') ? noms : noms.slice(0, 1)) : sous === 'update-ref' ? noms.slice(0, 1) : refsEcrites(sous, args).map(({ ref }) => ref);
  etat.deplacees.push(...ecrites.map((x) => x.replace(/^(refs\/)?heads\//, '')));
}

const NOM_BETA = /^v\d+\.\d+\.\d+-beta\.\d+$/;
/**
 * Tag bêta que Piloto pose seul (règle de Fef, 2026-12-23 : sans sa validation, la livraison reste sur la
 * version prête à être mergée, taguée bêta). Forme unique, seule à agir sur la ligne :
 * git tag -a vX.Y.Z-beta.N -m "…", nom nouveau, sur la tête de la branche de développement, dont tout le
 * contenu est prouvé. Rend null si c'est elle ; sinon la précision à ajouter à la question (ou '').
 */
function raisonPasBeta(ctx, args, dossier, branche) {
  if (!ctx.principal || args.length !== 4 || args[0] !== '-a' || !NOM_BETA.test(args[1]) || args[2] !== '-m') {
    if (args.some((x) => ['-d', '--delete'].includes(x)) || !args.some((x) => NOM_BETA.test(x)) || !lireHarnais(ctx.racine)?.actif) return '';
    const m = texteManques(manquesRecette(ctx.racine, 'HEAD'));
    return m ? ` Preuves de recette manquantes sur la branche ouverte : ${m}.` : '';
  }
  if (!ctx.tagSeul || !memeBranche(branche, ctx.brancheDev)) return ` Une bêta se pose seule sur la ligne, sur ${ctx.brancheDev}.`;
  if (gitLire(dossier, 'rev-parse', '--verify', '--quiet', `refs/tags/${args[1]}`)) return ` ${args[1]} existe déjà : prends le numéro suivant.`;
  if (!lireHarnais(ctx.racine)?.actif || !lireFiche(ctx.racine, 'dev')) return ` Rien ne prouve le contenu de ${ctx.brancheDev} : harnais arrêté, ou périmètre pas encore fixé.`;
  const suspecte = controleDev(ctx.racine);
  return suspecte ? ` ${suspecte}` : null;
}

/**
 * Commits que la correction `ref` (ticket `id`) apporterait sur la branche principale sans qu'ils soient les
 * siens, et tickets reconnus parmi eux. Pourquoi (revues B et C de Securo) : une correction qui avait repris
 * dev ou une fonctionnalité les livrait aussi, et la question disait seulement « relue et acceptée ».
 * Étrangers : tout ce qui est venu par un merge, ce qui est sur la première lignée de dev, et ce que porte
 * le commit accepté d'un autre ticket (seul indice après une avance rapide).
 */
function apportEtranger(ctx, dossier, ref, id) {
  const lire = (...a) => (gitLire(dossier, 'rev-list', ...a, '--') || '').split(/\r?\n/).filter(Boolean);
  const hors = `^${ctx.branchePrincipale}`;
  const apportes = new Set(lire(ref, hors));
  const siens = new Set(lire('--first-parent', ref, hors));
  const etrangers = new Set([...[...apportes].filter((c) => !siens.has(c)), ...lire('--first-parent', ctx.brancheDev, hors).filter((c) => apportes.has(c))]);
  const tickets = [];
  for (const f of [...lireFiches(ctx.racine), ...fichesCloses(ctx.racine)]) {
    const acceptes = (f.ticket && f.ticket !== id ? [f.commit, ...(f.acceptes || [])] : []).filter((c) => c && apportes.has(c));
    if (!acceptes.length) continue;
    tickets.push(f.ticket);
    for (const c of acceptes) for (const y of lire(c, hors)) etrangers.add(y);
  }
  return { nombre: etrangers.size, tickets: [...new Set(tickets)] };
}

/** Précision pour Fef quand la version à livrer n'a pas été taguée bêta : pour une correction (fix/), l'état de sa revue. */
function sansBeta(ctx, dossier, refs) {
  const retard = refs.length === 1 ? Number(gitLire(dossier, 'rev-list', '--count', '--no-merges', '--right-only', '--cherry-pick', `${refs[0]}...${ctx.branchePrincipale}`, '--')) || 0 : 0;
  return etatVersion(ctx, dossier, refs) + (retard ? ` Attention : ${ctx.branchePrincipale} contient ${retard} commit${retard > 1 ? 's' : ''} absent${retard > 1 ? 's' : ''} de cette version (correction livrée, pas reportée sur ${ctx.brancheDev} ?) : l'ensemble n'a jamais été testé.` : '');
}
function etatVersion(ctx, dossier, refs) {
  const beta = refs.length && refs.every((r) => (gitLire(dossier, 'tag', '--points-at', `${r}^{commit}`) || '').split(/\r?\n/).some((x) => NOM_BETA.test(x)));
  const t = !beta && refs.length === 1 && lireHarnais(ctx.racine)?.actif ? ticketDeBranche(ctx.racine, refs[0].replace(/^(refs\/)?heads\//, '')) : null;
  if (t) {
    const { nombre: n, tickets } = apportEtranger(ctx, dossier, refs[0], t.Id);
    if (n) return ` Attention : ${refs[0]} n'est pas une correction isolée, cette branche contient aussi ${n} commit${n > 1 ? 's' : ''} venu${n > 1 ? 's' : ''} d'ailleurs (${tickets.length ? `tickets ${tickets.join(', ')}` : ctx.brancheDev}) et jamais livré${n > 1 ? 's' : ''}, sans bêta. Tout partirait sur ${ctx.branchePrincipale}.`;
    const b = barriereMerge(ctx.racine, ctx.brancheDev, refs[0]);
    return b.decision === 'aucune' ? ` Correction ${t.Id} relue et acceptée, sans passer par une bêta.` : ` Attention, correction ${t.Id} : ${b.raison}`;
  }
  if (beta) {
    if (!lireHarnais(ctx.racine)?.actif) return '';
    // Bêta posée avec un accord, ou avant ces preuves : Fef le voit au moment de livrer.
    const m = manquesRecette(ctx.racine, gitLire(dossier, 'rev-parse', `${refs[0]}^{commit}`));
    const reste = texteManques(m);
    return `${m.exception ? ` Bêta taguée avec une exception de Fef : ${m.exception.raison}.` : ''}${reste ? ` Attention, recette de cette version : ${reste}.` : ''}${rappelLivraison(reglagesSecurite(ctx.racine))}`;
  }
  return ' Attention : aucune bêta (vX.Y.Z-beta.N) ne désigne ce commit.';
}

/**
 * Barrières du harnais (harnais.mjs, demande de Fef du 2026-12-23) : sur la branche de
 * développement, Piloto ne merge qu'un commit accepté par ses relecteurs et n'y met pas de code
 * directement ; un sous-agent ne commite pas dans une branche figée par une revue.
 */
function verifierHarnais(ctx, sous, args, dossier, branche, v) {
  if (['rm', 'mv'].includes(sous) && lireHarnais(ctx.racine) && args.some((x) => /^(\.\/)?journaux(\/harnais(\/.*)?)?\/?$/i.test(x.replace(/\\/g, '/')))) {
    v.ajouter('deny', `Harnais : git ${sous} refusé sur journaux/harnais/, tenu par outils/revue.mjs seul.`);
  }
  if (args.some((x) => ['--abort', '--quit', '--skip'].includes(x))) return;
  const c = lireHarnais(ctx.racine);
  if (!c?.actif) return;
  const dev = ctx.brancheDev;
  const ecrites = refsEcrites(sous, args).map(({ ref }) => ref.replace(/^(refs\/)?heads\//, ''));
  // Branche d'un ticket : figée pendant sa revue, et jamais rebasée une fois sa fiche ouverte.
  const cible = sous === 'rebase' && ecrites.length ? ecrites[0] : branche;
  if (ECRIT_BRANCHE.has(sous) && !memeBranche(cible, dev)) {
    const raison = barriereBranche(ctx.racine, cible, sous, ctx.type);
    if (raison) v.ajouter('deny', `Harnais : git ${sous} refusé, ${raison}.`);
  }
  if (!ctx.principal) return;
  // Retenu pour l'accord de Fef : il ne vaut que pour une commande qui déplace la branche (harnais.mjs, noterCommande).
  if ((ECRIT_BRANCHE.has(sous) && memeBranche(branche, dev)) || ecrites.some((x) => memeBranche(x, dev))) v.deplaceDev = true;
  if (sous === 'worktree' && args[0] === 'add' && args.some((x) => x === '-b' || x === '-B')) {
    v.ajouter('deny', 'Harnais : le worktree d\'un ticket s\'ouvre par « node outils/worktree.mjs ouvrir <sujet> » (périmètre de la version, jonctions), avec --correction pour partir de la version livrée.');
  }
  if (ecrites.some((x) => memeBranche(x, dev))) {
    v.ajouter('ask', `Harnais : git ${sous} écrit ${dev} sans passer par un merge contrôlé. Accord de Fef requis.`);
  }
  if (!memeBranche(branche, dev)) return;
  const { mots } = positionnels(sous, args);
  const tete = gitLire(dossier, 'rev-parse', 'HEAD');
  if ((sous === 'rebase' && !ecrites.length) || (sous === 'reset' && mots[0] && estCommit(dossier, mots[0]) && gitLire(dossier, 'rev-parse', `${mots[0]}^{commit}`) !== tete)) {
    v.ajouter('ask', `Harnais : git ${sous} déplace ${dev} vers un autre historique. Accord de Fef requis.`);
    return;
  }
  if (sous === 'merge' && args.includes('--continue')) {
    v.ajouter('ask', `Harnais : git merge --continue termine à la main un merge sur ${dev}, sa résolution n'a pas été relue. Accord de Fef requis.`);
    return;
  }
  if (sous === 'merge' && mots.length > 1) {
    v.ajouter('deny', `Harnais : merge de plusieurs branches refusé sur ${dev} : une branche à la fois, chaque commit de merge prouve ce qui a été relu.`);
    return;
  }
  if (sous === 'merge' || (sous === 'pull' && mots[0] === '.')) {
    for (const ref of sous === 'merge' ? mots : mots.slice(1)) {
      const b = barriereMerge(ctx.racine, dev, ref);
      if (b.decision !== 'aucune') v.ajouter(b.decision, b.raison);
      else if (sous === 'merge' && !args.includes('--no-ff')) v.ajouter('deny', "Harnais : le merge d'un ticket s'écrit avec --no-ff : son commit de merge prouve ce qui a été relu.");
    }
  } else if (['pull', 'cherry-pick', 'am', 'apply', 'revert'].includes(sous)) {
    v.ajouter('ask', `Harnais : git ${sous} apporte sur ${dev} du code qu'aucune revue n'a accepté. Accord de Fef requis.`);
  } else if (['commit', 'add', 'stage'].includes(sous)) {
    const fichiers = sous === 'commit' ? fichiersApportes('commit', args, dossier) : aAjouter(args, dossier);
    const refuses = [...new Set(horsRevueRefuses(c, fichiers))];
    const enMerge = sous === 'commit' && gitLire(dossier, 'rev-parse', '--verify', '--quiet', 'MERGE_HEAD');
    if (enMerge) v.ajouter('ask', `Harnais : ce commit termine à la main un merge sur ${dev}, sa résolution n'a pas été relue. Merge plutôt ${dev} dans la branche du ticket, puis fais-la relire. Accord de Fef requis.`);
    else if (refuses.length) v.ajouter('ask', `Harnais : git ${sous} met directement sur ${dev} des fichiers qui passent par un ticket et une revue (${refuses.slice(0, 3).join(', ')}${refuses.length > 3 ? '…' : ''}). Accord de Fef requis.`);
  }
}

/** Fichiers changés que « git add » préparerait (tout, sans chemin). */
function aAjouter(args, dossier) {
  const { mots, chemins } = positionnels('add', args);
  const vises = [...mots, ...chemins];
  const sortie = gitLire(dossier, '-c', 'core.quotepath=off', 'status', '--porcelain', '--untracked-files=all', ...(vises.length ? ['--', ...vises] : []));
  return sortie ? sortie.split(/\r?\n/).filter(Boolean).map((l) => l.replace(/^.{1,2} +/, '').replace(/^.* -> /, '').replace(/^"|"$/g, '')) : [];
}

/**
 * Commande que git lance lui-même (G-07 de la revue du lot A), à examiner comme une
 * commande shell : `git bisect run <commande> <args>` (lancée telle quelle),
 * `git submodule [options] foreach [options] <commande>` (donnée à sh) ; null sinon.
 * `m` : mots de la commande effective. Pourquoi : `git submodule foreach git push`
 * envoyait sans accord, `git bisect run <commande>` la lançait sans qu'elle soit lue.
 */
export function commandeLanceeParGit(m) {
  if (!/(^|[\\/])git(\.exe)?$/i.test(m[0] || '')) return null;
  let j = 1;
  while (j < m.length && m[j].startsWith('-')) j += OPTIONS_A_VALEUR.has(m[j]) ? 2 : 1;
  const sous = m[j];
  const args = m.slice(j + 1);
  let reste = null;
  if (sous === 'bisect' && args[0] === 'run') reste = args.slice(1).map((x) => (/^[A-Za-z0-9_@%+=:,./-]+$/.test(x) ? x : `'${x.replace(/'/g, "'\\''")}'`));
  if (sous === 'submodule') {
    const k = args.indexOf('foreach');
    if (k !== -1) reste = args.slice(k + 1).filter((x, i, l) => !(/^(-q|--quiet|--recursive)$/.test(x) && l.slice(0, i).every((y) => y.startsWith('-'))));
  }
  return reste && reste.length ? reste.join(' ') : null;
}

/** Programmes d'agents lancés par le shell (R-GARDE-32) : nom du verbe, sans paquet ni version. */
const AGENTS = new Set(['claude', 'claude-code', 'codex', 'gemini', 'gemini-cli', 'aider', 'aider-chat', 'cursor-agent', 'opencode', 'opencode-ai']);

/**
 * Script d'un agent connu lancé par node, bun ou deno (G-14) : dossier du paquet
 * dans node_modules (`node node_modules/@anthropic-ai/claude-code/cli.js`).
 */
const SCRIPT_D_AGENT = new RegExp(`(^|[\\\\/])node_modules[\\\\/](@[^\\\\/]+[\\\\/])?(${[...AGENTS].join('|')})([\\\\/]|$)`, 'i');

/** Options à valeur des lanceurs de paquets Python (uvx, uv tool run, uv run, pipx run). */
const OPTIONS_A_VALEUR_PY = new Set(['--from', '--with', '--with-editable', '--with-requirements', '-w', '-p', '--python', '--index', '--index-url', '--extra-index-url', '--default-index', '--directory', '--project', '--config-file', '--cache-dir', '--spec', '--pip-args', '--package', '--extra', '--group', '--env-file']);

/**
 * Commandes qu'un segment lance par un lanceur de paquets que commandeEffective ne
 * déplie pas (G-14) : `python -m <module>`, `uvx`, `uv tool run`, `uv run`,
 * `pipx run` (et le paquet de `--from`/`--spec`), `yarn|pnpm|bun [run|exec|x] <programme>`,
 * `yarn workspace <nom> <commande>`, script d'un agent lancé par `node`. Rend la
 * liste des commandes (mots) à examiner, le segment compris.
 */
function commandesLancees(m, profondeur = 0) {
  const res = [m];
  if (profondeur > 3 || !m.length) return res;
  const verbe = nomVerbe(m[0]).replace(/\.(cmd|bat|ps1)$/, '');
  const suite = (mots) => res.push(...commandesLancees(mots, profondeur + 1));
  // Premier positionnel à partir de `j`, options à valeur sautées ; rend aussi les valeurs de --from/--spec.
  const programme = (j, aValeur) => {
    const paquets = [];
    while (j < m.length && m[j].startsWith('-')) {
      if (m[j] === '--') return { i: j + 1, paquets };
      if (aValeur.has(m[j])) {
        if (['--from', '--spec'].includes(m[j]) && m[j + 1]) paquets.push(m[j + 1]);
        j += 2;
      } else j++;
    }
    return { i: j, paquets };
  };
  if (/^(python[0-9.]*|pythonw|py)$/.test(verbe)) {
    for (let j = 1; j < m.length && m[j].startsWith('-'); j++) {
      if (m[j] === '-c') break;
      if (m[j] === '-m' || /^-m./.test(m[j])) {
        const module = m[j] === '-m' ? m[j + 1] : m[j].slice(2);
        if (module) suite([module, ...m.slice(m[j] === '-m' ? j + 2 : j + 1)]);
        break;
      }
      if (['-W', '-X'].includes(m[j])) j++;
    }
  } else if (verbe === 'uvx' || (verbe === 'uv' && (m[1] === 'run' || (m[1] === 'tool' && m[2] === 'run'))) || (verbe === 'pipx' && m[1] === 'run')) {
    const depart = verbe === 'uvx' ? 1 : verbe === 'uv' && m[1] === 'tool' ? 3 : 2;
    const { i, paquets } = programme(depart, OPTIONS_A_VALEUR_PY);
    for (const p of paquets) suite([p]);
    if (i < m.length) suite(m.slice(i));
  } else if (['yarn', 'pnpm', 'bun'].includes(verbe)) {
    const { i } = programme(1, new Set(['--cwd', '-C', '--dir', '--filter', '-F']));
    if (m[i] === 'workspace' && verbe === 'yarn') suite(['yarn', ...m.slice(i + 2)]);
    else if (['run', 'exec', 'x', 'dlx'].includes(m[i])) suite(m.slice(i + 1));
    else if (i < m.length) suite(m.slice(i));
  } else if (['node', 'deno'].includes(verbe)) {
    const { i } = programme(1, new Set(['-r', '--require', '--import', '--loader', '--experimental-loader']));
    if (i < m.length) suite(m.slice(i));
  }
  // Script d'un agent lancé directement ou par node, bun, deno : vu comme l'agent lui-même.
  const agent = SCRIPT_D_AGENT.exec(m[0]);
  if (agent) res.push([agent[3], ...m.slice(1)]);
  return res;
}

/** Sous-commandes de gh qui écrivent sur le service distant, par groupe (R-GARDE-32). */
const GH_ECRIT = {
  pr: ['create', 'merge', 'edit', 'comment', 'close', 'reopen', 'review', 'ready', 'lock', 'unlock', 'update-branch'],
  issue: ['create', 'edit', 'comment', 'close', 'reopen', 'delete', 'transfer', 'lock', 'unlock', 'pin', 'unpin', 'develop'],
  repo: ['create', 'edit', 'delete', 'fork', 'rename', 'archive', 'unarchive', 'sync'],
  workflow: ['run', 'enable', 'disable'],
  run: ['rerun', 'cancel', 'delete'],
  gist: ['create', 'edit', 'delete'],
  label: ['create', 'edit', 'delete', 'clone'],
  cache: ['delete'],
};

/**
 * Sous-commandes de gh qui donnent ou changent l'accès au compte, ou lancent du
 * code d'une extension (G-14) : jeton, connexion, extension, alias, clés, codespace.
 * `null` : tout le groupe sauf ses lectures (LECTURES_GH_COMPTE).
 */
const GH_COMPTE = {
  auth: ['login', 'logout', 'token', 'setup-git', 'refresh', 'switch'],
  extension: ['install', 'upgrade', 'remove', 'exec', 'create'],
  alias: ['set', 'delete', 'import'],
  'ssh-key': ['add', 'delete'],
  'gpg-key': ['add', 'delete'],
  codespace: null,
};
const LECTURES_GH_COMPTE = ['list', 'ls', 'view', 'logs', 'help'];
const GROUPES_GH = { ext: 'extension', extensions: 'extension', cs: 'codespace' };

/** Commandes de npm, yarn, pnpm et bun, pour trouver la sous-commande derrière des options à valeur (G-14). */
const COMMANDES_PAQUET = new Set([
  'access', 'add', 'adduser', 'audit', 'bin', 'bugs', 'build', 'cache', 'ci', 'config', 'create', 'dedupe', 'deprecate', 'diff', 'dist-tag', 'dlx', 'docs', 'doctor',
  'edit', 'exec', 'explain', 'explore', 'fund', 'help', 'i', 'info', 'init', 'install', 'it', 'link', 'list', 'ln', 'login', 'logout', 'ls', 'npm', 'outdated',
  'owner', 'pack', 'patch', 'ping', 'pkg', 'prefix', 'profile', 'prune', 'publish', 'r', 'rebuild', 'remove', 'repo', 'restart', 'rm', 'root', 'run',
  'run-script', 'search', 'set', 'start', 'stop', 't', 'team', 'test', 'token', 'uninstall', 'unlink', 'unpublish', 'up', 'update', 'upgrade', 'v', 'version',
  'view', 'whoami', 'why', 'workspace', 'workspaces', 'x',
]);

/** Options globales courantes de npm, yarn, pnpm et bun dont la valeur est le mot suivant. */
const OPTIONS_A_VALEUR_PAQUET = new Set(['-w', '--workspace', '--registry', '--prefix', '-C', '--dir', '--cwd', '--cache', '--userconfig', '--otp', '--tag', '--access', '--loglevel', '--filter', '-F']);

/**
 * Sous-commande d'un gestionnaire de paquets (npm, yarn, pnpm, bun) et ce qui la suit :
 * valeurs des options connues sautées (`npm -w pkg publish` : pkg est un nom d'espace de
 * travail, pas `npm pkg`), puis la première commande connue parmi les positionnels
 * (`npm --autre-option <v> publish`), sinon le premier.
 */
function sousCommandePaquet(m) {
  const n = [];
  for (let i = 1; i < m.length; i++) {
    if (OPTIONS_A_VALEUR_PAQUET.has(m[i])) i++;
    else if (!m[i].startsWith('-')) n.push(m[i]);
  }
  const i = n.findIndex((x) => COMMANDES_PAQUET.has(x));
  return i === -1 ? { sous: n[0], reste: n.slice(1) } : { sous: n[i], reste: n.slice(i + 1) };
}

/**
 * `npm|yarn version` qui crée un commit et un tag (G-14) : avec un argument pour npm,
 * toujours pour yarn (il demande la version), sauf `--no-git-tag-version`.
 */
function versionAvecTag(m) {
  const verbe = nomVerbe(m[0]).replace(/\.(cmd|bat|ps1)$/, '');
  if (!['npm', 'yarn'].includes(verbe)) return null;
  const { sous, reste } = sousCommandePaquet(m);
  if (sous !== 'version' || m.some((x) => /^--(no-git-tag-version|git-tag-version=false)$/.test(x))) return null;
  return verbe === 'yarn' || reste.length || m.some((x) => /^--(major|minor|patch|premajor|preminor|prepatch|prerelease|new-version)/.test(x)) ? verbe : null;
}

/** Sous-commande de gh qui touche à l'accès au compte (G-14) : « auth token », « codespace create »… ; null sinon. */
function ghCompte(m) {
  if (nomVerbe(m[0]).replace(/\.(cmd|bat|ps1)$/, '') !== 'gh') return null;
  const n = [];
  for (let i = 1; i < m.length; i++) {
    if (['-R', '--repo', '--hostname'].includes(m[i])) i++;
    else if (!m[i].startsWith('-')) n.push(m[i]);
  }
  const groupe = GROUPES_GH[n[0]] || n[0];
  if (!(groupe in GH_COMPTE)) return null;
  const actions = GH_COMPTE[groupe];
  const action = n[1];
  const touche = actions === null ? !!action && !LECTURES_GH_COMPTE.includes(action) : actions.includes(action);
  return touche ? `${groupe} ${action}` : null;
}

/**
 * Le segment (mots de la commande effective) envoie-t-il quelque chose à un
 * service distant hors de git (R-GARDE-32, décision D-7) ? gh en écriture
 * (`api` avec une méthode autre que GET ou des champs), publication d'un
 * paquet (npm, pnpm, yarn, bun, cargo, twine).
 */
function envoiDistant(m) {
  // G-14 : `npm.cmd`, `npm.ps1` (Windows) valent npm.
  const verbe = nomVerbe(m[0]).replace(/\.(cmd|bat|ps1)$/, '');
  const args = m.slice(1);
  const n = [];
  for (let i = 0; i < args.length; i++) {
    if (['-R', '--repo', '--hostname'].includes(args[i])) i++;
    else if (!args[i].startsWith('-')) n.push(args[i]);
  }
  if (verbe === 'gh') {
    const [groupe, action] = n;
    if (groupe === 'api') {
      const iMethode = args.findIndex((x) => /^(-X|--method)$/.test(x));
      const methode = iMethode !== -1 ? args[iMethode + 1] : args.map((x) => /^(?:-X|--method=)(.+)$/.exec(x)?.[1]).find(Boolean);
      const champs = args.some((x) => /^(-f|-F|--field|--raw-field|--input)(=|$)/.test(x) || /^-[fF]./.test(x));
      return methode ? methode.toUpperCase() !== 'GET' : champs;
    }
    if (groupe === 'release') return !!action && !['list', 'view', 'download'].includes(action);
    if (groupe === 'secret' || groupe === 'variable') return !!action && action !== 'list';
    return !!GH_ECRIT[groupe]?.includes(action);
  }
  if (['npm', 'pnpm', 'yarn', 'bun'].includes(verbe)) {
    // G-14 : sous-commande cherchée après les options à valeur ; `yarn npm publish`,
    // `yarn workspace <nom> npm publish` ; sous-commande non littérale (`npm $(echo publish)`).
    let { sous, reste } = sousCommandePaquet(m);
    if (verbe === 'yarn' && sous === 'workspace') ({ sous, reste } = sousCommandePaquet(['yarn', ...reste.slice(1)]));
    if (verbe === 'yarn' && sous === 'npm') [sous, ...reste] = reste;
    if (sous !== undefined && !COMMANDES_PAQUET.has(sous) && /[$`%]|^\(/.test(sous)) return true;
    if (['publish', 'unpublish', 'deprecate'].includes(sous)) return true;
    return sous === 'dist-tag' && !['ls', 'list'].includes(reste[0]);
  }
  // `cargo +nightly publish` : la chaîne d'outils (+…) n'est pas la sous-commande.
  const sansChaine = n.filter((x) => !x.startsWith('+'));
  if (verbe === 'cargo') return ['publish', 'yank', 'owner'].includes(sansChaine[0]);
  if (verbe === 'twine') return n[0] === 'upload';
  // Trous du journal (T10c) : images et paquets envoyés à un registre.
  if (['docker', 'podman'].includes(verbe)) return n[0] === 'push' || (['image', 'manifest'].includes(n[0]) && n[1] === 'push') || (args.includes('--push') && n.includes('build'));
  if (verbe === 'gem') return ['push', 'yank', 'owner'].includes(n[0]);
  if (verbe === 'dotnet') return n[0] === 'nuget' && ['push', 'delete'].includes(n[1]);
  if (verbe === 'nuget') return ['push', 'delete'].includes(n[0]);
  if (['uv', 'poetry', 'hatch', 'flit', 'pdm', 'vsce', 'ovsx'].includes(verbe)) return n[0] === 'publish';
  return false;
}

/**
 * Le segment lance-t-il un autre agent (claude, codex, gemini, aider…), qui
 * aurait ses propres droits et échapperait au garde-fou (R-GARDE-32, D-4) ?
 * `claude --version` ou `--help` seuls ne lancent rien. Grapho-Codex passe par
 * `node outils/grapho-codex.mjs` : ce n'est pas un verbe d'agent.
 */
function lanceUnAgent(m) {
  const nom = nomVerbe(m[0]).replace(/\.(cmd|bat|ps1)$/, '').replace(/(.)@[^/]*$/, '$1');
  if (!AGENTS.has(nom)) return false;
  const args = m.slice(1);
  return !(args.length && args.every((x) => /^(--version|-v|-V|--help|-h)$/.test(x)));
}

/**
 * Shell lancé par xargs ou parallel sans commande écrite (`xargs sh -c`,
 * `xargs bash`) : sa commande ou son script vient de l'entrée standard
 * (R-GARDE-31). Avec une chaîne (`xargs sh -c 'echo "$@"' _`), elle est
 * examinée par garde.mjs comme tout shell imbriqué.
 */
function shellSurEntree(motsBruts) {
  const ix = motsBruts.findIndex((t) => ['xargs', 'parallel'].includes(nomVerbe(t)));
  if (ix === -1) return false;
  const e = commandeEffective(motsBruts.slice(ix)).mots;
  const verbe = nomVerbe(e[0]);
  if (['bash', 'sh', 'zsh', 'dash', 'ksh', 'mksh', 'ash'].includes(verbe)) {
    const iC = e.findIndex((x, i) => i > 0 && /^-[a-z]*c[a-z]*$/i.test(x));
    return iC !== -1 ? iC + 1 >= e.length : !e.slice(1).some((x) => !x.startsWith('-'));
  }
  if (['powershell', 'pwsh'].includes(verbe)) {
    const iC = e.findIndex((x, i) => i > 0 && /^-(c(o(m(m(a(n(d)?)?)?)?)?)?|f(i(l(e)?)?)?)$/i.test(x));
    return iC === -1 || iC + 1 >= e.length;
  }
  if (verbe === 'cmd') {
    const iC = e.findIndex((x, i) => i > 0 && /^\/\/?[ck]$/i.test(x));
    return iC === -1 || iC + 1 >= e.length;
  }
  return false;
}

/**
 * Règles d'un segment qui ne sont pas des appels git : envoi distant, autre
 * agent (R-GARDE-32), shell sur l'entrée de xargs (R-GARDE-31).
 */
function examinerHorsGit(ctx, motsBruts, v) {
  const m = commandeEffective(motsBruts).mots;
  if (!m.length) return;
  if (shellSurEntree(motsBruts)) {
    v.ajouter('deny', "Commande refusée : xargs ou parallel donne à un shell une commande lue sur l'entrée standard, le garde-fou ne peut pas savoir ce qu'il exécute. Écris le script dans .tmp/, puis lance-le.");
  }
  // G-14 : commandes lancées par python -m, uvx, pipx run, yarn <programme>, node <script d'agent>.
  const lancees = commandesLancees(m);
  const compte = lancees.map(ghCompte).find(Boolean);
  if (compte) {
    if (ctx.principal) v.ajouter('ask', `gh ${compte} : jeton, connexion, extension, alias, clé ou codespace du compte GitHub, hors du contrôle du garde-fou. Accord de Fef requis.`);
    else v.ajouter('deny', `gh ${compte} refusé : jeton, connexion, extension, alias, clé ou codespace du compte GitHub reviennent à Piloto, avec l'accord de Fef. Écris-lui dans coordination/piloto.md.`);
  }
  const version = lancees.map(versionAvecTag).find(Boolean);
  if (version) {
    if (ctx.principal) v.ajouter('ask', `${version} version crée un commit et un tag : il faut la validation de Fef (ou --no-git-tag-version, qui ne change que package.json).`);
    else v.ajouter('deny', `${version} version refusé : il crée un commit et un tag, qui reviennent à Piloto. Change la version avec --no-git-tag-version, ou écris à Piloto.`);
  }
  if (lancees.some(envoiDistant)) {
    if (ctx.principal) v.ajouter('ask', "Envoi vers un service distant (gh en écriture, publication d'un paquet) : aucun envoi sans l'accord de Fef.");
    else v.ajouter('deny', "Envoi vers un service distant refusé (gh en écriture, publication d'un paquet) : il revient à Piloto, avec l'accord de Fef. Écris-lui dans coordination/piloto.md.");
  }
  if (lancees.some(lanceUnAgent)) {
    if (ctx.principal) v.ajouter('ask', "Lancement d'un autre agent (claude, codex, gemini, aider…) : il aurait ses propres droits, hors du garde-fou de ce projet. Accord de Fef requis ; Grapho-Codex passe par node outils/grapho-codex.mjs.");
    else v.ajouter('deny', "Lancement d'un autre agent refusé (claude, codex, gemini, aider…) : il aurait d'autres droits que les tiens, hors du garde-fou. Écris à Piloto si tu as besoin d'aide.");
  }
}

/**
 * Règles git sur chaque segment d'une commande (lue par lireCommande), au
 * dossier courant de ce segment (sous-shells et pushd suivis, R-GARDE-22).
 * Le contenu des substitutions (`OUT=$(git push)`, `"$(git reset --hard)"`)
 * et les commandes différées (trap, PROMPT_COMMAND) sont examinés avec le
 * même état de branche (R-GARDE-21 : `git switch main; R=$(git commit -am x)`
 * est un commit sur main). Rend le dossier courant en fin de commande.
 * `heritees` : variables affectées dans la commande englobante (voir
 * localesVisibles), pour le contenu d'une substitution ou d'une commande
 * différée.
 */
function examinerCommandeGit(ctx, commande, v, outil, etat, depart, heritees = []) {
  const genre = outil === 'PowerShell' || outil === 'Cmd' ? outil : 'Bash';
  const suivi = suiviDossiers(depart, genre);
  // Variables affectées plus tôt dans la commande (R-GARDE-23), développées dans les mots :
  // `W=.claude/worktrees/x && git -C $W add …` vise le worktree (faux refus de R-30, rejeu de T8).
  const affectees = [...heritees];
  const segs = lireCommande(commande, genre);
  for (let n = 0; n < segs.length; n++) {
    const s = segs[n];
    let cwd = suivi.de(s);
    const locales = localesVisibles(affectees, s.groupe, genre);
    const transmises = [...locales].map(([nom, valeur]) => ({ nom, valeur, groupe: [] }));
    for (const sub of s.substitutions) {
      const fin = examinerCommandeGit(ctx, sub.texte, v, genre === 'PowerShell' ? 'PowerShell' : 'Bash', etat, cwd, transmises);
      // PowerShell évalue $( … ) dans la même session : un Set-Location y vaut ensuite.
      if (genre === 'PowerShell' && fin !== cwd) {
        suivi.changer(s, fin);
        cwd = fin;
      }
    }
    const textesBruts = s.mots.map((w) => w.texte);
    // Affectation de ce segment : retenue pour les segments suivants, sauf dans un tube
    // (chaque côté d'un tube est un sous-shell). Une valeur calculée reste inconnue.
    // Toutes celles d'un segment fait d'affectations (`T=a F=b`, T24).
    const affectations = affectationsLocales(textesBruts, genre, s.mots.map((w) => w.brut ?? w.texte));
    const dansUnTube = s.avant === '|' || segs[n + 1]?.avant === '|';
    const m = textesBruts.map((t) => developper(t, cwd, locales));
    if (lanceDesTests(m)) etat.tests = true;
    for (const c of commandesDifferees(m)) examinerCommandeGit(ctx, c, v, 'Bash', etat, cwd, transmises);
    for (const affectation of dansUnTube ? [] : affectations) {
      const valeur = affectation.valeur === null || s.substitutions.length ? null : developper(affectation.valeur, cwd, locales);
      affectees.push({ nom: affectation.nom, valeur: valeur === null || variableRestante(valeur) ? null : valeur, groupe: s.groupe || [] });
    }
    // Réaffectée par read, for X, printf -v, -OutVariable… (G-06) : valeur inconnue, même dans un tube.
    for (const nom of variablesReaffectees(textesBruts, genre, s.texte)) affectees.push({ nom, valeur: null, groupe: s.groupe || [] });
    const dep = argumentCd(m, genre);
    if (dep) {
      const cible = cibleCd(m, cwd, genre);
      if (dep.retour) suivi.revenir(s);
      else if (cible && dep.empile) suivi.empiler(s, cible);
      else if (cible) suivi.changer(s, cible);
      continue;
    }
    const g = appelGit(m, cwd, ctx);
    if (g) examinerAppel(ctx, { ...g, enClair: motsEnClair(s, genre) && /^git(\.exe)?$/.test(s.mots[0].texte) }, v, etat);
    examinerHorsGit(ctx, m, v);
  }
  return suivi.final();
}

/**
 * Variables visibles d'un segment (Map nom → valeur, null si inconnue) : celles
 * affectées avant lui dans un sous-shell qui le contient, ou hors de tout
 * sous-shell. Pourquoi : `(W=x); git -C $W …` ne voit pas W, comme bash.
 * PowerShell ignore la casse des noms (`locales.insensible`, voir developper).
 */
function localesVisibles(affectees, groupe = [], genre) {
  const locales = new Map();
  locales.insensible = genre === 'PowerShell';
  for (const a of affectees) {
    if (a.groupe.every((g, i) => groupe[i] === g)) locales.set(a.nom, a.valeur);
  }
  return locales;
}

/** Applique les règles git à une commande shell complète. */
export function verifierGit(ctx, commandeBrute, v, outil = 'Bash') {
  // Corps de heredoc : données (ceux donnés à un shell sont examinés par garde.mjs).
  const { commande } = outil === 'PowerShell' || outil === 'Cmd' ? { commande: commandeBrute } : heredocs(commandeBrute);
  // branches : branche suivie par dépôt (G-05) ; crees : worktrees créés par la commande ;
  // bascule : la commande change de branche ; ecritures : sous-commandes qui écrivent la branche courante.
  const etat = { branches: new Map(), crees: [], deplacees: [], bascule: false, ecritures: [], commit: false, tests: false };
  ctx.tagSeul = /^\s*git tag -a [\w.-]+ -m ("[^"$`\\]*"|'[^']*'|[\w.-]+)\s*$/.test(commandeBrute);
  examinerCommandeGit(ctx, commande, v, outil, etat, ctx.cwd);
  // Pour le contrôle croisé des shells de la même commande (verifierBasculesCroisees).
  if (ctx.lectures) {
    ctx.lectures.git ??= { portees: [] };
    ctx.lectures.git.portees.push({ bascule: etat.bascule, ecritures: etat.ecritures });
  }
  // Tests lancés par un segment (verbe effectif, R-GARDE-24), pas cités dans un message.
  if (etat.commit && etat.tests) {
    v.ajouter('deny', 'Tests et commit dans la même commande : lance les tests, lis le résultat, puis commite dans une commande séparée si tout est vert.');
  }
}
