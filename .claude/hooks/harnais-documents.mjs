// Documents à jour dans le ticket même (demande de Fef, 2026-12-25) : « Il faut que tous les documents (code, docs ou
// specs) soient mis à jour en temps réel. » Les fiches le demandaient, rien ne le vérifiait.
//
// À la demande de revue, Codo dit quels documents ont changé avec le code, ou pourquoi aucun ne change. L'outil
// contrôle ce qu'un script peut voir : le document annoncé a vraiment changé ; ceux qui citent un fichier touché ont une
// réponse ; aucun n'envoie vers un fichier disparu ; une fonction publique nouvelle a son commentaire. Le sens du
// texte reste à la revue : Testo dit dans son verdict ce qu'il a vérifié.
//
// Réglage `documents` de configuration/harnais.json : { suivis, archives, guides }, des motifs. `archives` : ce qui
// raconte le passé (décisions, rapports) et ne se réécrit pas. `guides` : ce que lit l'utilisateur, relu en entier avant
// une bêta. false : règle coupée.

import fs from 'node:fs';
import path from 'node:path';
import { correspond, fichiersEntre, git } from './harnais.mjs';

const TEXTE = /\.(md|mdx|txt|rst|adoc|html?)$/i;
const TAILLE_MAX = 1024 * 1024;
/** Noms qui ne désignent rien seuls : leur dossier doit suivre. */
const GENERIQUE = /^(index|main|__init__|__main__|mod|utils?|types|config|style|app)\.\w+$/i;
const lignes = (t) => (t ? t.split(/\r?\n/).filter(Boolean) : []);

/** Ce qui rend le réglage illisible, ou null. Mal écrit, il ne coupe pas la règle en silence : la revue est refusée. */
export function defautDuReglage(c) {
  const d = c?.documents;
  if (d === undefined || d === null || d === false) return null;
  const forme = 'réglage « documents » de configuration/harnais.json : { "suivis": [motifs], "archives": [motifs], "guides": [motifs] }, ou false';
  if (typeof d !== 'object' || Array.isArray(d)) return forme;
  const mauvais = Object.keys(d).filter((k) => !k.startsWith('_') && (!['suivis', 'archives', 'guides'].includes(k) || !Array.isArray(d[k]) || d[k].some((x) => typeof x !== 'string' || !x.trim())));
  return mauvais.length ? `${forme} ; à corriger : ${mauvais.join(', ')}` : null;
}

/** Réglage en vigueur, ou null (absent, coupé par Fef, ou illisible : voir defautDuReglage). */
export function reglageDocuments(c) {
  if (!c?.documents || defautDuReglage(c)) return null;
  const { suivis = [], archives = [], guides = [] } = c.documents;
  return { suivis, archives, guides };
}

const estSuivi = (d, f) => TEXTE.test(f) && correspond(f, d.suivis) && !correspond(f, d.archives);

/**
 * Lignes du texte qui citent ce fichier : par son chemin, ou par son nom s'il dit quelque chose seul. `ambigu` : plusieurs
 * fichiers du projet portent ce nom (GMS-D, un savoir.json par exemple) ; son dossier doit alors suivre.
 */
export function lignesQuiCitent(texte, f, ambigu = false) {
  const base = path.posix.basename(f);
  const nom = ambigu || GENERIQUE.test(base) ? f.split('/').slice(-2).join('/') : base;
  const res = [];
  let l = 1;
  let compte = 0; // lignes comptées jusque-là, au fil du texte
  let i = -1;
  while ((i = texte.indexOf(nom, i + 1)) !== -1) {
    // Un mot entier : « calcul.mjs » n'est pas dans « recalcul.mjs » ni dans « calcul.mjs.bak ».
    if (/[\p{L}\d_-]/u.test(texte[i - 1] || '') || /^(?:[\p{L}\d_-]|\.\w)/u.test(texte.slice(i + nom.length, i + nom.length + 2))) continue;
    // Précédé d'un autre dossier (« autre/calcul.mjs ») : ce n'est pas lui.
    const avant = /[\w./@-]*$/.exec(texte.slice(Math.max(0, i - 200), i))[0].replace(/^(?:\.{1,2}\/)+/, '');
    if (avant && !f.endsWith(avant + nom)) continue;
    for (; compte < i; compte++) if (texte[compte] === '\n') l++;
    if (res.at(-1) !== l) res.push(l);
  }
  return res;
}

/**
 * Où en sont les documents du ticket : { changes, ailleurs, cites }. Concepto et Securo écrivent `docs/` dans la copie
 * principale, que Piloto commite plus tard : un document changé là depuis l'ouverture de la branche compte aussi, et c'est ce
 * texte qui est lu. Hors de `docs/`, seule la branche compte : le README changé là-bas l'a été par un autre ticket. Un
 * fichier que git ne suit pas encore peut être annoncé, il ne bloque personne.
 */
export function documentsDuTicket(racine, wt, dev, tete, d, code) {
  const base = git(wt, 'merge-base', dev, tete);
  const branche = fichiersEntre(wt, dev, tete, '--no-renames', '--merge-base');
  const [enCours, brouillons] = [['diff', '--name-only', '--no-renames', 'HEAD'], ['ls-files', '--others', '--exclude-standard']].map((a) => lignes(git(racine, '-c', 'core.quotepath=off', ...a)));
  const principale = [...(base ? fichiersEntre(racine, base, dev, '--no-renames') : []), ...enCours, ...brouillons].filter((f) => f.startsWith('docs/'));
  const tous = lignes(git(wt, '-c', 'core.quotepath=off', 'ls-files'));
  const suivis = [...new Set([...tous, ...principale])].filter((f) => TEXTE.test(f) && correspond(f, [...d.suivis, ...d.archives]));
  const lire = (f) => {
    const p = path.join(!branche.includes(f) && principale.includes(f) ? racine : wt, f);
    const s = fs.statSync(p, { throwIfNoEntry: false });
    return s?.isFile() && s.size <= TAILLE_MAX ? fs.readFileSync(p, 'utf8') : null;
  };
  const supprimes = new Set(fichiersEntre(wt, dev, tete, '--no-renames', '--merge-base', '--diff-filter=D'));
  const noms = new Map();
  for (const f of new Set([...tous, ...supprimes])) noms.set(path.posix.basename(f), (noms.get(path.posix.basename(f)) || 0) + 1);
  const cites = [];
  for (const f of suivis.filter((x) => estSuivi(d, x) && !brouillons.includes(x))) {
    const texte = lire(f);
    if (texte === null) continue;
    const c = code.map((x) => ({ x, l: lignesQuiCitent(texte, x, noms.get(path.posix.basename(x)) > 1) })).filter((y) => y.l.length);
    if (c.length) cites.push({ fichier: f, cite: c.map((y) => y.x), disparus: c.map((y) => y.x).filter((x) => supprimes.has(x)), lignes: [...new Set(c.flatMap((y) => y.l))].sort((a, b) => a - b) });
  }
  const changes = suivis.filter((f) => (branche.includes(f) || principale.includes(f)) && lire(f) !== null);
  return { suivis, changes, ailleurs: changes.filter((f) => !branche.includes(f)), cites };
}

// ---------------------------------------------------------------------------
// Commentaires du code
// ---------------------------------------------------------------------------

const JS = /\.(m|c)?(j|t)sx?$/i;
const EXPORT_JS = /^export\s+(?:default\s+)?(?:(?:async\s+)?function\s*\*?\s*|(?:abstract\s+)?class\s+)([\w$]+)|^export\s+(?:const|let)\s+([\w$]+)\s*(?::[^=]+)?=\s*(?:async\s*)?(?:function\b|\(|[\w$]+\s*=>)/;
const PUBLIC_PY = /^(?:async\s+)?def\s+([A-Za-z]\w*)|^class\s+([A-Za-z]\w*)/;
/** Consigne pour un outil, ou simple trait : ne dit rien de la fonction. */
const CONSIGNE = /^(?:\/\/|\/\*)\s*(?:eslint|@ts-|prettier|biome|istanbul|c8 )|^#\s*(?:noqa|type:|pylint|pragma)|^(?:\/\/|#)\s*[-=*─_]{3,}\s*$/;
const LIGNE_MAX = 2000; // caractères : au-delà, du code produit par un outil
const resserrer = (l) => l.join('\n').replace(/\s+/g, ' ').trim();

/** `export const x = (…` : une fonction si une flèche suit la parenthèse fermante, sinon un calcul. */
function estFleche(corps) {
  const t = corps.slice(corps.indexOf('=') + 1).replace(/^\s*async\b/, '').trimStart();
  if (t[0] !== '(') return true;
  let n = 0;
  for (let i = 0; i < t.length; i++) {
    if (t[i] === '(') n++;
    else if (t[i] === ')' && --n === 0) return /^\s*(?::[^=]+)?=>/.test(t.slice(i + 1));
  }
  return false;
}

/** Dernière ligne du commentaire qui précède la ligne `i`, décorateurs et consignes d'outils passés, une ligne vide admise ; -1 sinon. */
function finDuCommentaire(l, i, py) {
  let j = i - 1;
  for (;;) {
    if (/^@/.test(l[j] || '') || CONSIGNE.test(l[j] || '')) j--;
    else if (/^[\s)\]}]*[)\]}],?\s*$/.test(l[j] || '')) {
      // Fin d'un décorateur écrit sur plusieurs lignes : remonter à son « @ », s'il y en a un.
      let k = j;
      while (k > 0 && (/^[\s)\]}]/.test(l[k]) || !l[k])) k--;
      if (!/^@/.test(l[k])) return -1;
      j = k - 1;
    } else break;
  }
  if (l[j] !== undefined && !l[j].trim()) {
    j--;
    while (CONSIGNE.test(l[j] || '')) j--;
    // Commentaire tout en haut du fichier, suivi d'une ligne vide : il parle du fichier.
    let k = j;
    while (k >= 0 && l[k]?.trim()) k--;
    if (k < 0) return -1;
  }
  const est = py ? /^#/ : /^\/\/|\*\/\s*$/;
  return est.test(l[j] || '') ? j : -1;
}

/**
 * Fonctions et classes publiques d'un fichier : nom → { commentaire, corps }. JavaScript, TypeScript et Python, lus ligne à
 * ligne au premier niveau ; null pour un autre langage : l'outil ne dit rien plutôt que de se tromper.
 */
export function commentairesDe(texte, f) {
  const py = /\.pyi?$/i.test(f);
  if (!py && !JS.test(f)) return null;
  const l = texte.replace(/\r\n/g, '\n').split('\n');
  const res = new Map();
  for (let i = 0; i < l.length; i++) {
    const m = l[i].length < LIGNE_MAX && (py ? PUBLIC_PY : EXPORT_JS).exec(l[i]);
    if (!m || m[1] === 'extends') continue; // classe sans nom
    let fin = i + 1;
    while (fin < l.length && (!l[fin] || /^[\s)}\]]/.test(l[fin]))) fin++;
    let corps = l.slice(i, fin);
    if (m[2] && !estFleche(corps.join('\n'))) continue;
    const j = finDuCommentaire(l, i, py);
    let commentaire = '';
    if (j < 0) commentaire = '';
    else if (!py && /\*\/\s*$/.test(l[j])) {
      let k = j;
      while (k > 0 && !/\/\*/.test(l[k])) k--;
      commentaire = resserrer(l.slice(k, j + 1));
    } else {
      let k = j;
      while (k >= 0 && (py ? /^#/ : /^\/\//).test(l[k])) k--;
      commentaire = resserrer(l.slice(k + 1, j + 1));
    }
    if (py && !commentaire) {
      let k = corps.findIndex((x) => /:\s*(#.*)?$/.test(x)) + 1;
      while (k < corps.length && !corps[k].trim()) k++;
      const doc = /^\s*[rRuU]?("""|''')/.exec(corps[k] || '');
      if (doc) {
        let e = k;
        while (e < corps.length && !(e > k ? corps[e] : corps[e].slice(doc[0].length)).includes(doc[1])) e++;
        commentaire = resserrer(corps.slice(k, e + 1));
        corps = [...corps.slice(0, k), ...corps.slice(e + 1)];
      }
    }
    // Surcharges de TypeScript : le commentaire est sur la première signature.
    const nom = m[1] || m[2];
    const deja = res.get(nom);
    res.set(nom, { commentaire: deja?.commentaire || commentaire, corps: [deja?.corps, resserrer(corps)].filter(Boolean).join(' ') });
  }
  return res;
}

/** `sans` : fonction publique nouvelle sans commentaire, ou qui a perdu le sien ; `a_relire` : code changé, commentaire resté le même. */
export function ecartsDeCommentaires(avant, apres, f) {
  const neuf = commentairesDe(apres, f);
  if (!neuf) return { sans: [], a_relire: [] };
  const vieux = avant === null ? new Map() : commentairesDe(avant, f);
  const sans = [];
  const relire = [];
  for (const [nom, { commentaire, corps }] of neuf) {
    const a = vieux.get(nom);
    if (!commentaire && (!a || a.commentaire)) sans.push(nom);
    else if (commentaire && a && a.corps !== corps && a.commentaire === commentaire) relire.push(nom);
  }
  return { sans, a_relire: relire };
}

/** Les mêmes, pour tous les fichiers de code de la branche : ["src/a.mjs : ajouter, double"]. */
function commentairesDuTicket(wt, dev, tete, code) {
  const base = git(wt, 'merge-base', dev, tete);
  const r = { sans: [], a_relire: [] };
  // Fichier renommé : comparé à ce qu'il était, sous son ancien nom.
  const anciens = new Map(lignes(base && git(wt, '-c', 'core.quotepath=off', 'diff', '--name-status', '-M', '--diff-filter=R', base, tete)).map((x) => x.split('\t')).map(([, de, vers]) => [vers, de]));
  for (const f of code.filter((x) => JS.test(x) || /\.pyi?$/i.test(x))) {
    const p = path.join(wt, f);
    const s = fs.statSync(p, { throwIfNoEntry: false });
    if (!s?.isFile() || s.size > TAILLE_MAX) continue;
    const e = ecartsDeCommentaires(base && git(wt, 'show', `${base}:${anciens.get(f) || f}`), fs.readFileSync(p, 'utf8'), f);
    for (const k of ['sans', 'a_relire']) if (e[k].length) r[k].push(`${f} : ${e[k].join(', ')}`);
  }
  return r;
}

// ---------------------------------------------------------------------------
// Demande de revue
// ---------------------------------------------------------------------------

const RAISON_MIN = 15; // caractères : de quoi dire pourquoi, pas « ok »
const extrait = (l, n = 8) => `${l.slice(0, n).join(' ; ')}${l.length > n ? ` ; et ${l.length - n} autre(s)` : ''}`;
const dire = (c) => `${c.fichier} (cite ${c.cite.slice(0, 3).map((x) => `${x}${c.disparus.includes(x) ? ', supprimé' : ''}`).join(', ')} ; l. ${c.lignes.slice(0, 6).join(', ')}${c.lignes.length > 6 ? '…' : ''})`;

/**
 * Contrôle à la demande de revue. `docs` : documents annoncés (« a,b ») ; `inchanges` : pourquoi les autres ne changent pas.
 * Rend { refus, note } : `refus`, tout ce qui manque en une fois ; `note`, ce que garde la fiche pour les relecteurs.
 */
export function controlerDocuments({ racine, wt, dev, tete, d, code, docs, inchanges }) {
  const { suivis, changes, ailleurs, cites } = documentsDuTicket(racine, wt, dev, tete, d, code);
  const commentaires = commentairesDuTicket(wt, dev, tete, code);
  const annonces = [...new Set(String(docs || '').split(',').map((x) => x.trim().replace(/^\.\//, '')).filter(Boolean))];
  const raison = String(inchanges || '').trim();
  const refus = [];
  if (commentaires.sans.length) refus.push(`fonctions publiques sans commentaire : ${extrait(commentaires.sans)}. Dis ce qu'elles font et pourquoi`);
  const inconnus = annonces.filter((f) => !suivis.includes(f));
  if (inconnus.length) refus.push(`--docs cite ${inconnus.join(', ')}, qui n'est pas un document suivi du projet (réglage « documents » de configuration/harnais.json)`);
  const pareils = annonces.filter((f) => suivis.includes(f) && !changes.includes(f));
  if (pareils.length) refus.push(`${pareils.join(', ')} n'a pas changé dans ce ticket : mets-le à jour, ou retire-le de --docs`);
  // Un document qui cite un fichier disparu : corrigé, ou expliqué en le nommant (« remplace src/vieux.mjs » est exact).
  const nomme = (f) => raison.includes(f) || raison.includes(path.posix.basename(f));
  const disparus = cites.filter((c) => c.disparus.length);
  const perdus = disparus.filter((c) => !nomme(c.fichier) && !(annonces.includes(c.fichier) && changes.includes(c.fichier)));
  const reste = cites.filter((c) => !annonces.includes(c.fichier));
  if (raison && raison.length < RAISON_MIN) refus.push('la raison de --docs-inchanges est trop courte : dis pourquoi ces documents restent exacts');
  if (!annonces.length && !raison) refus.push(`dis ce que deviennent les documents : --docs "README.md,docs/…" pour ceux que tu as mis à jour, --docs-inchanges "raison" pour les autres.${reste.length ? ` Ceux qui citent un fichier que tu changes, à relire : ${extrait(reste.map(dire))}` : ' Aucun ne cite les fichiers que tu changes ; pense au README si l\'installation, une commande ou un usage change'}`);
  else {
    if (perdus.length) refus.push(`${extrait(perdus.map((c) => `${c.fichier} envoie vers ${c.disparus.join(', ')}`))}, qui n'existe plus : corrige-le (une spécification de docs/ : demande-la à Concepto par Piloto), ou nomme ce document dans --docs-inchanges avec la raison`);
    const muets = reste.filter((c) => !c.disparus.length);
    if (!raison && muets.length) refus.push(`${extrait(muets.map(dire))} : relis-les, puis ajoute --docs-inchanges "raison" s'ils restent exacts`);
  }
  return { refus, note: { a_jour: annonces, ailleurs: annonces.filter((f) => ailleurs.includes(f)), inchanges: raison || null, disparus: disparus.map((c) => `${c.disparus.join(', ')}, supprimé : ${c.fichier}`), cites: cites.map((c) => `${c.fichier}:${c.lignes.slice(0, 6).join(',')}`), a_relire: commentaires.a_relire } };
}

/** Ce que les relecteurs doivent savoir, en une ligne ou deux. */
export function lignesDocuments(n) {
  if (!n) return [];
  return [
    `Documents : ${n.a_jour.length ? `mis à jour, ${n.a_jour.join(', ')}` : 'aucun mis à jour'}${n.inchanges ? ` ; les autres inchangés, dit Codo : « ${n.inchanges} »` : ''}${n.cites.length ? ` ; citent le code changé : ${n.cites.slice(0, 8).join(', ')}` : ''}.`,
    ...(n.ailleurs?.length ? [`Changé dans la copie principale, pas dans la branche : ${n.ailleurs.join(', ')}. Vérifie que c'est bien pour ce ticket.`] : []),
    ...(n.disparus?.length ? [`Un document cite encore ${extrait(n.disparus)}. À juger : renvoi mort, ou phrase exacte sur le passé.`] : []),
    ...(n.a_relire.length ? [`Code changé, commentaire à relire car resté le même : ${extrait(n.a_relire)}.`] : []),
  ];
}
