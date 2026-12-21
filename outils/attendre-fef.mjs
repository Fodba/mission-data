#!/usr/bin/env node
// Attente bornée d'une réponse de Fef.
//
// L'attente part d'un instant de référence : --depuis, sinon l'heure de
// l'interruption forcée enregistrée dans configuration/codex.json, sinon le
// lancement. Elle s'arrête dès qu'un message de Fef daté de cet instant ou
// après se trouve dans coordination/*.md (code 10), ou quand le délai compté
// depuis cet instant est écoulé (code 0). Une réponse écrite par Fef avant le
// lancement de l'attente, mais après l'interruption, compte donc bien.
//
// Usage principal : la règle de relève de Grapho (consigne de Fef). Après une
// interruption forcée de Codex, Piloto prévient Fef et lance, en tâche de fond :
//   node outils/attendre-fef.mjs --minutes 15
// Si Fef répond dans le chat plutôt que dans un fichier, Piloto arrête
// l'attente (TaskStop) et suit sa réponse.
//
// Usage : node outils/attendre-fef.mjs --minutes <n> [--depuis <date ISO>]
//                                      [--racine <dossier>] [--intervalle <ms>]

import fs from 'node:fs';
import path from 'node:path';

const EN_TETE = /^### (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) · (.+?) → (.+?) · (.+?)\s*$/;
/**
 * Expéditeur Fef : « Fef » seul, entouré au plus d'espaces ordinaires (T21, N-08).
 * Pas de `trim` : il retirait l'espace insécable, l'espace cadratin et U+FEFF, et un
 * en-tête imité par un agent (« Fef<espace insécable> → Piloto ») passait pour la
 * réponse de Fef. Le garde-fou (R-42) refuse ces formes et toutes leurs imitations.
 */
const DE_FEF = /^[ \t]*fef[ \t]*$/i;

function options(argv) {
  const o = { racine: process.cwd(), minutes: null, intervalle: 2000, depuis: null };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--racine') o.racine = argv[++i];
    else if (argv[i] === '--minutes') o.minutes = Number(argv[++i]);
    else if (argv[i] === '--intervalle') o.intervalle = Number(argv[++i]);
    else if (argv[i] === '--depuis') o.depuis = argv[++i];
    else throw new Error(`option inconnue : ${argv[i]}`);
  }
  if (!(o.minutes > 0)) throw new Error('--minutes attend un nombre positif');
  if (o.depuis !== null && Number.isNaN(Date.parse(o.depuis))) throw new Error('--depuis attend une date ISO');
  o.racine = path.resolve(o.racine);
  return o;
}

/** Instant de référence : --depuis, sinon l'interruption enregistrée, sinon maintenant. */
function reference(o) {
  if (o.depuis) return Date.parse(o.depuis);
  try {
    const c = JSON.parse(fs.readFileSync(path.join(o.racine, 'configuration', 'codex.json'), 'utf8'));
    const t = Date.parse(c.interruption?.horodatage);
    if (!Number.isNaN(t)) return t;
  } catch {
    // pas de configuration Codex : on part de maintenant
  }
  return Date.now();
}

/** Date locale d'un en-tête « AAAA-MM-JJ HH:MM », en millisecondes. */
function dateEnTete(texte) {
  const [j, h] = texte.split(' ');
  const [a, m, d] = j.split('-').map(Number);
  const [hh, mm] = h.split(':').map(Number);
  return new Date(a, m - 1, d, hh, mm).getTime();
}

/** Messages de Fef présents dans la coordination : Map clé → { fichier, objet, date }. */
function messagesDeFef(dossier) {
  const res = new Map();
  let fichiers = [];
  try {
    fichiers = fs.readdirSync(dossier).filter((f) => f.endsWith('.md'));
  } catch {
    return res;
  }
  for (const f of fichiers) {
    let contenu;
    try {
      contenu = fs.readFileSync(path.join(dossier, f), 'utf8');
    } catch {
      continue;
    }
    let code = false;
    for (const ligne of contenu.split(/\r?\n/)) {
      if (/^\s*(```|~~~)/.test(ligne)) code = !code;
      if (code) continue;
      const m = EN_TETE.exec(ligne);
      if (m && DE_FEF.test(m[2])) res.set(`${f}|${ligne.trim()}`, { fichier: f, objet: m[4].trim(), date: dateEnTete(m[1]) });
    }
  }
  return res;
}

function main() {
  const o = options(process.argv.slice(2));
  const dossier = path.join(o.racine, 'coordination');
  const depuis = reference(o);
  // Les en-têtes sont à la minute près : un message de la minute de référence compte.
  const seuil = depuis - (depuis % 60000);
  const fin = depuis + o.minutes * 60000;

  const tour = () => {
    for (const m of messagesDeFef(dossier).values()) {
      if (m.date >= seuil) {
        process.stdout.write(`réponse de Fef : coordination/${m.fichier} · ${m.objet}\n`);
        process.exit(10);
      }
    }
    if (Date.now() >= fin) {
      process.stdout.write(`délai de ${o.minutes} min écoulé sans réponse de Fef\n`);
      process.exit(0);
    }
  };
  tour();
  setInterval(tour, Math.min(o.intervalle, Math.max(50, o.minutes * 60000)));
}

try {
  main();
} catch (e) {
  process.stderr.write(`attendre-fef : ${e.message}\n`);
  process.exit(2);
}
