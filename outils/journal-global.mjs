#!/usr/bin/env node
// Ajout d'une entrée à la fin du journal central des projets agentiques, sans le lire.
//
// Pourquoi (T18, consigne de Fef du 2026-12-21) : le journal central porte les
// entrées de tous les projets de la machine, et un projet ne consulte jamais un
// autre projet (même métier, même code ou même intention), sauf demande explicite
// de Fef. Le garde-fou refuse donc toute lecture et toute écriture directe de ce
// fichier ; Piloto y ajoute ses entrées par cet outil, qui n'affiche rien de ce
// que le journal contient déjà. Le garde-fou refuse cet outil aux sous-agents.
//
// Journal central : journal_global de .claude/hooks/zones.json (inscrit par le
// générateur, le kit pouvant s'exécuter n'importe où ; un chemin relatif part de
// la racine du projet) ; à défaut, journal_projets_agentiques.md dans le dossier
// parent du projet.
//
// Racine du projet (T19, N-01 de la revue de Securo du 2026-12-21) : le dossier
// parent de celui de l'outil (outils/..), jamais une option ni une variable
// d'environnement : l'outil est autorisé d'office, et un faux zones.json (écrit
// dans .tmp/) lui faisait écrire n'importe où. Le journal central est refusé
// s'il est dans le projet, dans un projet du kit (dossier qui porte
// .claude/hooks/garde.mjs ou zones.json) ou dans le kit (dossier qui porte
// modele/.claude/hooks/garde.mjs), par son chemin écrit comme par son chemin
// réel (jonctions, liens, noms courts) ; refusé aussi s'il n'est pas un fichier
// ou s'il vise un flux de données (« : » dans le nom).
//
// Usage (depuis la racine du projet ; le journal visé ne dépend pas du dossier courant) :
//   node outils/journal-global.mjs ajouter --evenement "fin de phase 3" --detail "voir journaux/run-<date>.md"
//       → | <date du jour> | <dossier> | <produit> | fin de phase 3 | voir journaux/run-<date>.md |
//   node outils/journal-global.mjs ajouter --texte "| … | … | … | … | … |"
//   node outils/journal-global.mjs ajouter <<'EOF'
//   | … | … | … | … | … |
//   EOF
// Options : --date AAAA-MM-JJ, --produit <nom> (par défaut celui de configuration/projet.md).

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

/** Fichier de l'outil, et racine du projet : le dossier parent de outils/. */
const FICHIER = fileURLToPath(import.meta.url);
const RACINE = path.resolve(path.dirname(FICHIER), '..');

/**
 * L'outil tourne-t-il depuis son fichier, outils/journal-global.mjs ? Son code
 * passé sur l'entrée standard (`node -`) ou en ligne (`node -e`) n'a pas de
 * fichier : la racine serait le dossier courant, et le journal visé un cran
 * plus haut (T19). Importé par un autre code (`node -e "import(…)" x ajouter`),
 * il n'est pas le programme lancé : refusé aussi.
 */
function verifierFichier() {
  const reelOuRien = (p) => {
    try {
      return cle(fs.realpathSync.native(p));
    } catch {
      return null;
    }
  };
  const lance = process.argv[1] ? reelOuRien(path.resolve(process.argv[1])) : null;
  if (path.basename(FICHIER) !== 'journal-global.mjs' || path.basename(path.dirname(FICHIER)) !== 'outils' || !lance || lance !== reelOuRien(FICHIER)) {
    throw new Error('lance l\'outil par son fichier : node outils/journal-global.mjs ajouter …');
  }
}

const EN_TETE =
  '# Journal des projets agentiques\n\n' +
  "Une ligne par événement marquant de chaque projet (création, fin de phase, livraison). Tenu par le Piloto de chaque projet ; le détail est dans le journal de run du projet.\n\n" +
  '| Date | Dossier | Produit | Événement | Détail |\n|---|---|---|---|---|\n';

function options(argv) {
  const [commande, ...reste] = argv;
  if (commande !== 'ajouter') throw new Error('usage : node outils/journal-global.mjs ajouter (--evenement "…" [--detail "…"] | --texte "…" | entrée standard)');
  const o = { racine: RACINE, texte: null, evenement: null, detail: '', date: null, produit: null };
  const cles = { '--texte': 'texte', '--evenement': 'evenement', '--detail': 'detail', '--date': 'date', '--produit': 'produit' };
  for (let i = 0; i < reste.length; i++) {
    const cle = cles[reste[i]];
    if (!cle || i + 1 >= reste.length) throw new Error(`option inconnue ou sans valeur : ${reste[i]}`);
    o[cle] = reste[++i];
  }
  if (o.texte !== null && o.evenement !== null) throw new Error('--texte et --evenement ne vont pas ensemble');
  if (o.date !== null && !/^\d{4}-\d{2}-\d{2}$/.test(o.date)) throw new Error('--date attend AAAA-MM-JJ');
  return o;
}

function zones(racine) {
  try {
    return JSON.parse(fs.readFileSync(path.join(racine, '.claude', 'hooks', 'zones.json'), 'utf8'));
  } catch {
    return {};
  }
}

/** Journal central du projet : même règle que le garde-fou (garde.mjs, contexte). */
function cheminJournalCentral(racine) {
  const z = zones(racine);
  return typeof z.journal_global === 'string' && z.journal_global
    ? path.resolve(racine, z.journal_global)
    : path.join(path.dirname(racine), 'journal_projets_agentiques.md');
}

const cle = (p) => (process.platform === 'win32' ? p.toLowerCase() : p);

/** `p` est-il `dossier` ou dedans ? (casse ignorée sous Windows) */
function dedans(p, dossier) {
  const r = path.relative(cle(dossier), cle(p));
  return r === '' || (r.split(path.sep)[0] !== '..' && !path.isAbsolute(r));
}

/** Chemin réel : celui du plus proche dossier existant (jonctions, liens, noms courts), puis le reste tel quel. */
function reel(p) {
  const reste = [];
  for (let d = p; ; d = path.dirname(d)) {
    try {
      return path.join(fs.realpathSync.native(d), ...reste);
    } catch {
      if (path.dirname(d) === d) return p;
      reste.unshift(path.basename(d));
    }
  }
}

const existe = (...parts) => fs.existsSync(path.join(...parts));
/** Dossier d'un projet du kit (garde-fou installé) ou du kit lui-même ; null sinon. */
function genre(dossier) {
  if (existe(dossier, '.claude', 'hooks', 'garde.mjs') || existe(dossier, '.claude', 'hooks', 'zones.json')) return 'un projet du kit';
  if (existe(dossier, 'modele', '.claude', 'hooks', 'garde.mjs')) return 'le kit';
  return null;
}

/**
 * Refuse un journal central qui n'en est pas un (T19, N-01) : dans le projet,
 * dans un projet du kit ou dans le kit (chemin écrit et chemin réel), flux de
 * données, ou autre chose qu'un fichier.
 */
function verifierJournal(fichier, racine) {
  if (path.basename(fichier).includes(':')) throw new Error(`journal_global (${fichier}) vise un flux de données (« : » dans le nom) : refusé.`);
  for (const c of new Set([fichier, reel(fichier)])) {
    if (dedans(c, racine) || dedans(c, reel(racine))) {
      throw new Error(`journal_global (${fichier}) est dans le projet (${racine}) : refusé. Le journal central est hors du projet ; corrige journal_global dans .claude/hooks/zones.json (accord de Fef).`);
    }
    for (let d = path.dirname(c); ; d = path.dirname(d)) {
      const g = genre(d);
      if (g) throw new Error(`journal_global (${fichier}) est dans ${g} (${d}) : refusé. Le journal central n'est ni dans un projet ni dans le kit.`);
      if (path.dirname(d) === d) break;
    }
  }
  if (fs.existsSync(fichier) && !fs.statSync(fichier).isFile()) throw new Error(`journal_global (${fichier}) n'est pas un fichier : refusé.`);
}

/** Produit du projet, lu dans configuration/projet.md (ligne « | Produit | … | »). */
function produit(racine) {
  try {
    const m = /^\|\s*Produit\s*\|\s*(.*?)\s*\|\s*$/m.exec(fs.readFileSync(path.join(racine, 'configuration', 'projet.md'), 'utf8'));
    return m ? m[1] : '';
  } catch {
    return '';
  }
}

const cellule = (t) => String(t).replace(/\s*\r?\n\s*/g, ' ').replace(/\|/g, '\\|').trim();

function aujourdhui() {
  const d = new Date();
  const z = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}`;
}

/** Texte de l'entrée : ligne composée (--evenement), --texte, ou entrée standard. */
function entree(o) {
  if (o.evenement !== null) {
    if (!o.evenement.trim()) throw new Error('--evenement est vide');
    const cases = [o.date || aujourdhui(), path.basename(o.racine), o.produit ?? produit(o.racine), o.evenement, o.detail];
    return `| ${cases.map(cellule).join(' | ')} |`;
  }
  const brut = o.texte !== null ? o.texte : process.stdin.isTTY ? '' : fs.readFileSync(0, 'utf8');
  return brut.replace(/\r\n/g, '\n').replace(/^\n+|\s+$/g, '');
}

/**
 * Ajoute `texte` à la fin du fichier, sur une ligne neuve. Seul le dernier octet
 * du journal est lu (fin de ligne présente ou non) ; rien n'en est affiché.
 */
function ajouter(fichier, texte) {
  if (!fs.existsSync(fichier)) {
    fs.mkdirSync(path.dirname(fichier), { recursive: true });
    fs.writeFileSync(fichier, EN_TETE);
  }
  const fd = fs.openSync(fichier, 'r+');
  try {
    const taille = fs.fstatSync(fd).size;
    let avant = '';
    if (taille > 0) {
      const dernier = Buffer.alloc(1);
      fs.readSync(fd, dernier, 0, 1, taille - 1);
      if (dernier[0] !== 0x0a) avant = '\n';
    }
    fs.writeSync(fd, `${avant}${texte}\n`, taille);
  } finally {
    fs.closeSync(fd);
  }
}

try {
  verifierFichier();
  const o = options(process.argv.slice(2));
  const texte = entree(o);
  if (!texte) throw new Error('entrée vide : donne --evenement, --texte ou un texte sur l\'entrée standard');
  const fichier = cheminJournalCentral(o.racine);
  verifierJournal(fichier, o.racine);
  ajouter(fichier, texte);
  const n = texte.split('\n').length;
  process.stdout.write(`Entrée ajoutée à la fin du journal central (${fichier}), ${n} ligne${n > 1 ? 's' : ''} :\n${texte}\n`);
} catch (e) {
  process.stderr.write(`journal-global : ${e.message}\n`);
  process.exit(1);
}
