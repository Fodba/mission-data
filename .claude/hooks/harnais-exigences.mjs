// Exigences du projet (EF, ENF, CA, CC, R-<domaine>, R-SEC) : ce que les documents définissent, ce que les tickets
// et les tests citent. Sert à l'inventaire de sécurité des projets existants et à la barrière de phase.

import fs from 'node:fs';
import path from 'node:path';
import { correspond, git } from './harnais.mjs';

const TESTS = ['tests/**', 'test/**', '**/__tests__/**', '**/*.test.*', '**/*.spec.*', '**/test_*.py', '**/*_test.*'];
const ID = /(?<![\p{L}\d-])(R-\p{L}+|EF|ENF|CA|CC)-(\d{1,3})(?!\d)/gu;
/** Compléments d'un identifiant : « 24 a », « 16 a à d », « 17 a à d, g, h ». */
const LETTRES = /^\s?[a-z](?![\p{L}\d])(?:\s*(?:à|et|,)\s*[a-z](?![\p{L}\d]))*/u;
/** Suite sans préfixe : « , 17 », « et 18 », « à 21 ». */
const SUITE = /^\s*(,|et|\/|à)\s*(\d{1,3})(?![\d\p{L}])/u;

/**
 * Exigences citées dans un texte, dans l'ordre, sans doublon, sous une forme unique (« R-SEC-7 »). `tests` : admet
 * aussi les formes des noms de tests (r_sec_26, rsec22).
 */
export function citees(texte, { tests = false } = {}) {
  const res = new Set();
  const t = String(texte || '');
  for (const m of t.matchAll(ID)) {
    const prefixe = m[1].toUpperCase();
    let n = Number(m[2]);
    res.add(`${prefixe}-${n}`);
    let reste = t.slice(m.index + m[0].length);
    for (;;) {
      reste = reste.replace(LETTRES, '');
      const s = SUITE.exec(reste);
      if (!s) break;
      const fin = Number(s[2]);
      if (s[1] === 'à' && fin > n && fin - n < 60) for (let i = n + 1; i <= fin; i++) res.add(`${prefixe}-${i}`);
      else res.add(`${prefixe}-${fin}`);
      n = fin;
      reste = reste.slice(s[0].length);
    }
  }
  if (tests) {
    const trouves = [...t.matchAll(/(?<![a-z\d])(?:[a-z\d]*_)?r_?sec_?(\d{1,3})(?!\d)/gi)].map((m) => `R-SEC-${Number(m[1])}`);
    return [...new Set([...trouves, ...res])];
  }
  return [...res];
}

/** « R-SEC-7 » → « R-SEC-07 », comme dans les documents. */
export const afficher = (id) => id.replace(/-(\d)$/, '-0$1');

const suivis = (racine) => (git(racine, '-c', 'core.quotepath=off', 'ls-files') || '').split(/\r?\n/).filter(Boolean);
const lire = (racine, f) => {
  try {
    return fs.readFileSync(path.join(racine, f), 'utf8');
  } catch {
    return '';
  }
};

/** Exigences de sécurité définies dans docs/securite/menaces.md : première cellule d'une ligne de tableau. */
export function exigencesSecurite(racine) {
  const res = new Map();
  for (const l of lire(racine, 'docs/securite/menaces.md').split(/\r?\n/)) {
    const m = /^\s*\|\s*\**(R-SEC-\d{1,3})\**\s*\|([^|]*)/.exec(l);
    if (!m) continue;
    const id = citees(m[1])[0];
    if (!res.has(id)) res.set(id, m[2].replace(/[*`]/g, '').replace(/\s+/g, ' ').trim());
  }
  return res;
}

/** Exigences citées par au moins un test suivi par git. */
export function exigencesTestees(racine) {
  return new Set(suivis(racine).filter((f) => correspond(f, TESTS)).flatMap((f) => citees(lire(racine, f), { tests: true })));
}

/** Documents du projet, y compris ceux qui ne sont pas encore commités. */
const documents = (racine) => (git(racine, '-c', 'core.quotepath=off', 'ls-files', '--cached', '--others', '--exclude-standard', '--', 'docs') || '').split(/\r?\n/).filter((f) => f.endsWith('.md'));

/** Exigences qui existent dans les documents du projet. */
export function exigencesConnues(racine) {
  return new Set(documents(racine).flatMap((f) => citees(lire(racine, f))));
}

const DEBUT = /^[\s|>*#+\-\d.`]*(?=(?:R-\p{L}+|EF|ENF|CA|CC)-\d)/u;
/**
 * Texte de chaque exigence là où elle est définie (début de ligne, de cellule, de puce ou de titre), pour savoir si
 * elle a changé. Une définition va jusqu'à la suivante, à la ligne vide, ou au titre suivant si elle en est un.
 */
export function definitions(racine) {
  const res = new Map();
  for (const f of documents(racine).filter((x) => !x.startsWith('docs/securite/'))) {
    const lignes = lire(racine, f).split(/\r?\n/);
    for (let i = 0; i < lignes.length; i++) {
      const l = lignes[i];
      if (!DEBUT.test(l)) continue;
      const id = citees(l)[0];
      let j = i + 1;
      if (/^\s*#/.test(l)) while (j < lignes.length && !/^\s*#/.test(lignes[j])) j++;
      else if (!/^\s*\|/.test(l)) while (j < lignes.length && lignes[j].trim() && !DEBUT.test(lignes[j]) && !/^\s*[#|]/.test(lignes[j])) j++;
      res.set(id, `${res.get(id) || ''}${lignes.slice(i, j).join(' ').replace(/\s+/g, ' ').trim()}\n`);
    }
  }
  return res;
}
