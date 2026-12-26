// Heures lues, jamais supposées (consigne de Fef, 2026-12-22) : ce que partagent
// garde.mjs (écritures dans les journaux et les messages) et heures-lues.mjs
// (réponse finale, heure donnée à Piloto).

import fs from 'node:fs';

export const TOLERANCE = 5; // minutes (décision de Fef, 2026-12-22) ; zones.json : tolerance_heures
const LECTURE_MAX = 40 * 1024 * 1024; // fin de la transcription relue, en octets

const deux = (n) => String(n).padStart(2, '0');
export const heureDe = (d) => `${deux(d.getHours())}:${deux(d.getMinutes())}`;
export const dateDe = (d) => `${d.getFullYear()}-${deux(d.getMonth() + 1)}-${deux(d.getDate())}`;

/** Écart en minutes entre « HH:MM » et maintenant, au plus court (23:58 et 00:01 : 3). */
function ecart(hm, maintenant) {
  const [h, m] = hm.split(':').map(Number);
  const e = Math.abs(h * 60 + m - (maintenant.getHours() * 60 + maintenant.getMinutes()));
  return Math.min(e, 1440 - e);
}

/** L'heure (et la date, si elle est donnée) est-elle celle de l'horloge, à la tolérance près ? */
export function actuelle({ date, heure }, tolerance = TOLERANCE, maintenant = new Date()) {
  if (date) return Math.abs(Date.parse(`${date}T${heure}`) - maintenant.getTime()) < (tolerance + 1) * 60000;
  return ecart(heure, maintenant) <= tolerance;
}

/**
 * Lignes datées d'un journal (« - HH:MM · », « - AAAA-MM-JJ HH:MM · ») et titres de
 * messages (« ### AAAA-MM-JJ HH:MM · »). Dans une commande, elles ne commencent pas
 * toujours une ligne : `echo "- 14:02 · …"`.
 */
export function lignesDatees(texte) {
  return [...String(texte ?? '').matchAll(/(?:-|###) (?:(\d{4}-\d{2}-\d{2}) )?(\d{2}:\d{2}) · /g)].map((m) => ({ marque: m[0], date: m[1] || null, heure: m[2], debut: m.index }));
}

/** Lignes datées de `apres` absentes de `avant` (les répétitions comptent). */
export function lignesAjoutees(avant, apres) {
  const reste = new Map();
  for (const { marque } of lignesDatees(avant)) reste.set(marque, (reste.get(marque) || 0) + 1);
  return lignesDatees(apres).filter(({ marque }) => {
    const n = reste.get(marque) || 0;
    if (n) reste.set(marque, n - 1);
    return !n;
  });
}

const DOSSIERS_DATES = String.raw`["']?[^\s"'|;&<>]*(?:journaux|coordination)[\\/][^\s"'|;&<>]+\.md`;
const ECRITURE = new RegExp(String.raw`(?:>>?\s*|\btee\s+(?:-a\s+)?|\b(?:Add-Content|Set-Content|Out-File)\s[^|;]*?)` + DOSSIERS_DATES, 'i');

/** La commande écrit-elle dans un journal ou une boîte (redirection, tee, Add-Content…) ? */
export const ecritUnJournal = (commande) => ECRITURE.test(commande);

/**
 * Heures « HH:MM » que l'agent a pu lire : tout ce que sa transcription contient,
 * sauf ce qu'il a écrit lui-même (textes et appels d'outils). Un horodatage UTC
 * (2026-12-22T19:45:03Z) compte aussi pour l'heure locale. null si illisible.
 */
export function heuresLues(transcription) {
  let texte;
  try {
    const taille = fs.statSync(transcription).size;
    const debut = Math.max(0, taille - LECTURE_MAX);
    const tampon = Buffer.alloc(taille - debut);
    const f = fs.openSync(transcription, 'r');
    try {
      fs.readSync(f, tampon, 0, tampon.length, debut);
    } finally {
      fs.closeSync(f);
    }
    texte = tampon.toString('utf8');
  } catch {
    return null;
  }
  const lues = new Set();
  for (const ligne of texte.split('\n')) {
    if (!/\d{2}:\d{2}/.test(ligne)) continue;
    let contenu;
    try {
      const x = JSON.parse(ligne);
      if (x.type === 'assistant') continue;
      // L'horodatage de l'enregistrement n'est pas montré à l'agent.
      contenu = JSON.stringify(x.message?.content ?? x.content ?? x.attachment ?? '');
    } catch {
      continue; // première ligne coupée
    }
    for (const m of contenu.matchAll(/\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})/g)) {
      const d = new Date(m[0]);
      if (!Number.isNaN(d.getTime())) lues.add(heureDe(d));
    }
    for (const m of contenu.matchAll(/(?<!\d)([01]\d|2[0-3]):([0-5]\d)/g)) lues.add(`${m[1]}:${m[2]}`);
  }
  return lues;
}

/** Une heure présentée comme une estimation n'est pas une heure lue, et ne prétend pas l'être. */
const ESTIMATION = /(?:\bvers|\benviron|\bestim\w*|\bprév\w*|\bau plus tard|~|≈)[^.\n]{0,20}$/i;

/** Heures annoncées dans un texte : « 14:02 », ou « à 14 h 02 » ; estimations, durées et positions (fichier:12:30) exclues. */
export function heuresAnnoncees(texte) {
  const res = new Set();
  const t = String(texte ?? '');
  for (const m of t.matchAll(/(?<![\w:./-])([01]\d|2[0-3]):([0-5]\d)(?![\d/])/g)) {
    if (!ESTIMATION.test(t.slice(0, m.index))) res.add(`${m[1]}:${m[2]}`);
  }
  for (const m of t.matchAll(/\bà ([01]\d|2[0-3]) ?h ?([0-5]\d)\b/g)) {
    if (!ESTIMATION.test(t.slice(0, m.index))) res.add(`${m[1]}:${m[2]}`);
  }
  return [...res];
}
