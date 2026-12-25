// Barrière de phase (demande de Fef, 2026-12-23) : le périmètre de la version, sans lequel aucun ticket ne s'ouvre,
// n'est soumis à Fef qu'une fois trois pièces acceptées : spécifications (relues par Testo), maquettes (Concepto),
// sécurité (Securo). Chaque pièce a un contrôle automatique et un jugement, rendu par « revue.mjs accepter ».
//
// `conception_exigee` de configuration/harnais.json : true = en service (projets neufs) ; "auto" = projet déjà
// commencé (demande de Fef, 2026-12-23), qui la prépare sans être bloqué : elle entre en service d'elle-même quand
// tout est réuni pour les tickets pas encore commencés, et ne se retire plus seule ; absent ou false = pas de barrière.
// Limite : la qualité d'une pièce reste un jugement ; la barrière prouve qu'il a été porté, sur ce contenu.

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { afficher, citees, definitions, exigencesConnues, exigencesSecurite, exigencesTestees } from './harnais-exigences.mjs';
import { ecrireFiche, estFait, fichiersSous, git, graves, lireFiche, lireHarnais, ticketsDuPlan } from './harnais.mjs';
import { reglagesSecurite } from './harnais-securite.mjs';
import { ticketsAFiger } from './harnais-version.mjs';

export const PIECES = {
  specs: { titre: 'spécifications', role: 'testo', nom: 'Testo', pluriel: true },
  maquettes: { titre: 'maquettes', role: 'concepto', nom: 'Concepto', pluriel: true },
  securite: { titre: 'sécurité', role: 'securo', nom: 'Securo', pluriel: false },
};
export const FICHE = 'conception';
const accord = (p, mot) => `${mot}${PIECES[p].pluriel ? 's' : ''}`;
const empreinte = (t) => crypto.createHash('sha256').update(t).digest('hex').slice(0, 16);
const extrait = (l) => `${l.slice(0, 5).join(', ')}${l.length > 5 ? '…' : ''}`;

/** États des vrais plans qui ne donneront pas de code dans cette version ; repris un jour, le ticket est contrôlé à son ouverture. */
const HORS_VERSION = /^(annul|report|abandon)|version suivante|\bmerg[ée]/i;
/** Projet déjà commencé : un ticket qui a une fiche ou une branche garde ses règles d'avant. */
const commence = (racine, t) => !!lireFiche(racine, t.Id) || git(racine, 'rev-parse', '--verify', '--quiet', `refs/heads/${t.Branche.trim()}`) !== null;
/** Tickets qui donneront du code : une branche, pas faits, hors correction d'une version livrée. */
const aCoder = (racine) => ticketsDuPlan(racine).filter((t) => !estFait(t) && !HORS_VERSION.test((t['État'] || '').trim()) && /^[\w.-]+\/\S/.test((t.Branche || '').trim()) && !/^fix\//.test(t.Branche.trim()) && !(lireHarnais(racine).conception_exigee === 'auto' && commence(racine, t)));
/**
 * Exigences pas encore écrites : « à créer… », ou « sans exigence : exigences créées par T80, à citer après lui », que
 * Piloto écrivait pour passer (ClaudeUI, T75, 2026-12-25). Au début seulement : « cadrage, écrit les exigences à citer
 * par T81 » et « exigences à créer pour T81 » disent ce que le ticket fait, pas ce qu'il attend (Securo, n1).
 */
const A_CREER = /^\s*(?:sans exigence\s*:\s*)?(?:exigences?\s+)?(?:à\s+(?:créer|venir|citer)|créées?\s+par)(?!\p{L})(?!\s+pour(?!\p{L}))/iu;
const enAttente = (t) => !citees(t.Exigences).length && A_CREER.test(t.Exigences || '');
const sansExigence = (t) => /sans exigence\s*:\s*[\p{L}\d]/iu.test(t.Exigences || '') && !enAttente(t);

/**
 * « par T80 » : ce ticket les écrira. Il est de la version (ou y entre avec lui, `ids`), pas encore fait, et n'attend
 * pas lui-même les siennes (Securo, n2).
 */
function creeesParUnAutre(racine, t, ids) {
  const par = enAttente(t) && /(?<!\p{L})par\s+([\w-]+)/iu.exec(t.Exigences)?.[1];
  const a = par && par !== t.Id && ticketsDuPlan(racine).find((y) => y.Id === par);
  if (!a || estFait(a) || HORS_VERSION.test((a['État'] || '').trim()) || enAttente(a)) return false;
  return ids.includes(par) || !!lireFiche(racine, 'perimetre')?.tickets.includes(par);
}

/** Ce qui cloche dans les exigences de ces tickets : liste de défauts, vide si rien. */
export function defautsExigences(racine, tickets) {
  const connues = exigencesConnues(racine);
  const aVoir = tickets.filter((t) => !sansExigence(t));
  const muets = aVoir.filter((t) => !citees(t.Exigences).length).map((t) => t.Id);
  return [
    ...(muets.length ? [`${muets.join(', ')} ne cite${muets.length > 1 ? 'nt' : ''} aucune exigence (colonne Exigences : EF-01, R-…, ou « sans exigence : raison »)`] : []),
    ...aVoir.flatMap((t) => {
      const inconnues = citees(t.Exigences).filter((id) => !connues.has(id));
      return inconnues.length ? [`${t.Id} cite ${extrait(inconnues.map(afficher))}, absente${inconnues.length > 1 ? 's' : ''} des documents`] : [];
    }),
  ];
}
/**
 * Dans la question posée à Fef : ces tickets attendent encore leurs exigences. `version` : où chercher celui qui les
 * écrit ; un ticket de conception n'a pas de branche, il n'est donc pas parmi ceux à coder (Securo, N1).
 */
export const exigencesAttendues = (racine, tickets, version = tickets) => tickets.filter((t) => creeesParUnAutre(racine, t, version.map((y) => y.Id))).map((t) => t.Id);
/**
 * Tickets qui entrent dans la version, fixée ou complétée : liste de défauts. Un ticket dont un autre crée les exigences
 * entre, mais ne s'ouvrira pas avant de les citer (barriereExigences).
 */
function defautsEntree(racine, tickets, version = tickets) {
  const attendues = exigencesAttendues(racine, tickets, version);
  const defauts = defautsExigences(racine, tickets.filter((t) => !attendues.includes(t.Id)));
  return defauts.length ? [...defauts, 'exigences écrites par un autre ticket de la version, pas encore fait : « à créer par <ticket> »'] : [];
}
/** Tickets ajoutés : tous les défauts en un seul refus. Raison, ou null. */
export function refusAjout(racine, tickets) {
  const defauts = defautsEntree(racine, tickets);
  return defauts.length ? defauts.join(' ; ') : null;
}

/** Maquettes : graphisme/maquettes/ ; un projet déjà commencé les garde où il les a rangées, dans graphisme/. */
const dossierMaquettes = (racine) => path.join(racine, 'graphisme', ...(lireHarnais(racine).conception_exigee === 'auto' ? [] : ['maquettes']));
function maquettes(racine) {
  const d = dossierMaquettes(racine);
  if (!fs.existsSync(d)) return [];
  return fichiersSous(d).map((f) => f.split(path.sep).join('/')).filter((f) => /\.(html?|png|jpe?g|webp|svg)$/i.test(f)).sort();
}
const empreintes = (ids, textes) => Object.fromEntries([...ids].map((id) => [id, empreinte(textes.get(id) || '')]));

/** Contenu sur lequel porte l'accord d'une pièce. */
function contenu(racine, piece) {
  if (piece === 'maquettes') return Object.fromEntries(maquettes(racine).map((f) => [f, empreinte(fs.readFileSync(path.join(dossierMaquettes(racine), f)).toString('base64'))]));
  if (piece === 'securite') return empreintes(exigencesSecurite(racine).keys(), exigencesSecurite(racine));
  const d = definitions(racine);
  return empreintes([...d.keys()].filter((id) => !id.startsWith('R-SEC-')), d);
}

/** Pièces exigées pour ce projet. */
function exigees(racine) {
  const c = lireHarnais(racine);
  const s = reglagesSecurite(racine);
  return ['specs', ...(Array.isArray(c.interface) && !c.interface.length ? [] : ['maquettes']), ...(s.ancien ? s.niveau !== 'aucun' : s.severite !== 'aucune') ? ['securite'] : []];
}

/** Contrôle automatique d'une pièce : liste de défauts, vide si rien. */
function controler(racine, piece) {
  const tickets = aCoder(racine);
  if (piece === 'specs') {
    if (!fs.existsSync(path.join(racine, 'docs', 'cdc.md'))) return ['docs/cdc.md absent'];
    return defautsEntree(racine, tickets, ticketsAFiger(racine));
  }
  if (piece === 'maquettes') {
    if (!Array.isArray(lireHarnais(racine).interface)) return ['réglage « interface » de configuration/harnais.json pas encore rempli (liste vide si le projet n\'a pas d\'écran)'];
    return maquettes(racine).length ? [] : [`aucune dans ${path.relative(racine, dossierMaquettes(racine)).split(path.sep).join('/')}/`];
  }
  if (!fs.existsSync(path.join(racine, 'docs', 'securite', 'menaces.md'))) return ['docs/securite/menaces.md absent'];
  const s = reglagesSecurite(racine);
  const acceptees = new Set(s.risques.map((r) => r.exigence));
  const testees = exigencesTestees(racine);
  // Construite sans test : Securo l'a constaté, avec l'endroit, sur cette rédaction de la règle.
  const constatees = lireFiche(racine, FICHE)?.securite?.construites || {};
  const reste = [...exigencesSecurite(racine)].filter(([id, texte]) => !acceptees.has(id) && !testees.has(id) && constatees[id]?.regle !== empreinte(texte)).map(([id]) => id);
  const couvertes = new Set(ticketsDuPlan(racine).flatMap((t) => citees(t.Exigences)));
  const orphelines = reste.filter((id) => !couvertes.has(id));
  return [
    ...(orphelines.length ? [`${extrait(orphelines.map(afficher))} n'${orphelines.length > 1 ? 'ont' : 'est dans'} aucun ticket, et aucun test ne ${orphelines.length > 1 ? 'les' : 'la'} cite : un ticket, un risque accepté par Fef, ou Securo constate que c'est déjà construit (« construites » de sa pièce)`] : []),
    ...(!s.ancien && s.exigences_max !== null && reste.length > s.exigences_max ? [`${reste.length} exigences de sécurité à construire, ${s.exigences_max} au plus à cette sévérité : garder les plus graves, proposer les autres à Fef comme risques acceptés`] : []),
  ];
}

/** Ce qui a changé depuis l'accord ; `ids` : seulement ces exigences. */
function changees(racine, piece, vues, ids = null) {
  const c = contenu(racine, piece);
  return [...new Set([...Object.keys(c), ...Object.keys(vues)])].filter((k) => c[k] !== vues[k] && (!ids || ids.includes(k)));
}

/** État d'une pièce : { ok, texte }. */
function etatPiece(racine, piece, f) {
  const p = PIECES[piece];
  const auto = controler(racine, piece);
  if (auto.length) return { ok: false, texte: `${p.titre} : ${auto.join(' ; ')}` };
  const j = f?.[piece];
  if (!j) return { ok: false, texte: `${p.titre} : pas encore ${accord(piece, 'relue')} (${p.nom} : node outils/revue.mjs accepter --piece ${piece} --fichier …)` };
  const g = graves(j.defauts);
  if (g.length) return { ok: false, texte: `${p.titre} : ${accord(piece, 'refusée')} par ${p.nom}, ${g.length} défaut${g.length > 1 ? 's' : ''} à corriger (${g.slice(0, 3).map((d) => `${d.fichier} : ${d.constat}`).join(' ; ')})` };
  const ch = changees(racine, piece, j.vues);
  if (ch.length) return { ok: false, texte: piece === 'maquettes' ? `maquettes : modifiées depuis l'accord de ${p.nom} (${extrait(ch)}), à relire` : `${p.titre} : ${extrait(ch.map(afficher))} ${ch.length > 1 ? 'ont' : 'a'} changé depuis l'accord de ${p.nom}, à relire` };
  const mineurs = j.defauts.length;
  return { ok: true, texte: `${p.titre} ${piece === 'securite' ? `« ${reglagesSecurite(racine).severite || reglagesSecurite(racine).niveau} » ` : ''}${accord(piece, 'acceptée')} par ${p.nom}${mineurs ? ` (${mineurs} point${mineurs > 1 ? 's' : ''} mineur${mineurs > 1 ? 's' : ''})` : ''}` };
}
const signature = (racine, piece) => empreinte(JSON.stringify([contenu(racine, piece), aCoder(racine).map((t) => [t.Id, t.Exigences])]));

/** La barrière s'applique-t-elle ? */
export function conceptionExigee(racine) {
  const c = lireHarnais(racine)?.conception_exigee;
  return c === true || (c === 'auto' && !!lireFiche(racine, FICHE)?.en_service);
}
/** Projet déjà commencé qui la prépare : périmètre fixé, pas encore en service. */
const enPreparation = (racine) => {
  const c = lireHarnais(racine);
  return !!c?.actif && c.conception_exigee === 'auto' && !lireFiche(racine, FICHE)?.en_service && !!lireFiche(racine, 'perimetre');
};

/**
 * Met la barrière en service dès que tout est réuni ; rend la phrase à afficher, ou null. Contrôle léger d'abord :
 * tant qu'une pièce n'a pas été jugée, les documents et les tests ne sont pas relus.
 */
export function mettreEnService(racine, quand = new Date().toISOString()) {
  if (!enPreparation(racine)) return null;
  const f = lireFiche(racine, FICHE);
  if (!f || exigees(racine).some((p) => !f[p] && !(f.exceptions || []).some((x) => x.piece === p))) return null;
  if (manquesConception(racine).refus.length) return null;
  ecrireFiche(racine, FICHE, { ...f, en_service: quand });
  return 'Barrière de phase en service : les tickets pas encore ouverts et ceux ajoutés citent des exigences acceptées, et une exigence changée se relit avant. Les tickets commencés continuent comme avant. Dis-le à Fef.';
}

/** Pièces de conception : { refus: [{ piece, texte }], faits: [texte] }. */
export function manquesConception(racine) {
  const res = { refus: [], faits: [] };
  if (!lireHarnais(racine)?.conception_exigee) return res;
  const f = lireFiche(racine, FICHE);
  for (const piece of exigees(racine)) {
    const e = etatPiece(racine, piece, f);
    const x = !e.ok && (f?.exceptions || []).findLast((y) => y.piece === piece && y.signature === signature(racine, piece));
    if (e.ok) res.faits.push(e.texte);
    else if (x) res.faits.push(`${PIECES[piece].titre} : exception de Fef (${x.raison})`);
    else res.refus.push({ piece, texte: e.texte });
  }
  return res;
}

/** Ligne pour la question du périmètre : Fef voit l'état des pièces en même temps que les tickets. */
export function resumeConception(racine) {
  const m = manquesConception(racine);
  const valider = /^\|\s*Validation des maquettes par Fef\s*\|\s*oui\b/im.test(fs.readFileSync(path.join(racine, 'configuration', 'projet.md'), 'utf8'));
  const attendues = exigencesAttendues(racine, aCoder(racine), ticketsAFiger(racine));
  return `${ticketsAFiger(racine).length} tickets${attendues.length ? ` ; exigences encore à créer : ${attendues.join(', ')}` : ''}${m.faits.length ? ` ; ${m.faits.join(' ; ')}` : ''}${valider && conceptionExigee(racine) ? ` ; maquettes à valider par toi : graphisme/maquettes/ (${maquettes(racine).length})` : ''}`;
}

/** Ce ticket peut-il s'ouvrir ? Ses exigences doivent être celles qui ont été acceptées. Raison, ou null. */
export function barriereExigences(racine, t) {
  if (!conceptionExigee(racine) || /^fix\//.test((t.Branche || '').trim())) return null;
  // Ticket déjà commencé (sa fiche le prouve) : il continue comme avant, même si son worktree a été fermé puis se rouvre.
  if (lireFiche(racine, t.Id)) return null;
  const f = lireFiche(racine, FICHE);
  // Contrôlé ici aussi : le plan a pu changer depuis le périmètre (ticket repris, exigence retirée).
  if (enAttente(t)) return `${t.Id} : exigences encore à créer (« ${t.Exigences.trim().slice(0, 80)} »). Une fois écrites et relues, cite-les dans la colonne Exigences du plan (EF-01, R-…)`;
  const defaut = defautsExigences(racine, [t])[0];
  if (defaut) return defaut;
  const ids = citees(t.Exigences);
  for (const piece of ['specs', 'securite']) {
    if (!f?.[piece]) continue;
    const ch = changees(racine, piece, f[piece].vues, ids);
    if (ch.length) return `${t.Id} : ${extrait(ch.map(afficher))} ${ch.length > 1 ? 'ont' : 'a'} changé depuis l'accord de ${PIECES[piece].nom}, qui relit d'abord (node outils/revue.mjs accepter --piece ${piece} --fichier …)`;
  }
  return null;
}

/** Exigences que Securo a trouvées construites, sans test : { id: { preuve, regle } }. */
function lireConstruites(racine, liste) {
  const definies = exigencesSecurite(racine);
  return Object.fromEntries((liste || []).map((k) => {
    const id = citees(k?.exigence)[0];
    if (!definies.has(id)) throw new Error(`construites : ${k?.exigence || '(vide)'} n'est pas définie dans docs/securite/menaces.md`);
    if (typeof k.preuve !== 'string' || !k.preuve.trim()) throw new Error(`construites : ${afficher(id)} attend « preuve », l'endroit du code (fichier:ligne)`);
    return [id, { preuve: k.preuve.replace(/\s+/g, ' ').slice(0, 200), regle: empreinte(definies.get(id)) }];
  }));
}

/** Jugement d'une pièce par son relecteur ; `construites` : constat de Securo, pièce sécurité seulement. */
export function accepterPiece(racine, piece, defauts, quand, construites = null) {
  const constat = piece === 'securite' ? lireConstruites(racine, construites) : null;
  const auto = controler(racine, piece);
  // Les défauts de plan (ticket sans exigence) reviennent à Piloto, pas au relecteur : il peut juger avant.
  const absente = auto.find((x) => /absent$|^aucune dans/.test(x));
  if (absente) throw new Error(`${PIECES[piece].titre} : ${absente}, rien à juger`);
  const f = lireFiche(racine, FICHE) || {};
  if (f[piece]) f.historique = [...(f.historique || []), { piece, ...f[piece] }];
  f[piece] = { par: PIECES[piece].role, defauts, vues: contenu(racine, piece), ...(constat ? { construites: constat } : {}), quand };
  ecrireFiche(racine, FICHE, f);
  return graves(defauts).length;
}

/** Exception accordée par Fef pour une pièce, telle qu'elle est maintenant. */
export function excepterPiece(racine, piece, raison, quand) {
  const m = manquesConception(racine).refus.find((r) => r.piece === piece);
  if (!m) throw new Error(`rien à excepter : ${PIECES[piece].titre} ne manque pas`);
  const f = lireFiche(racine, FICHE) || {};
  f.exceptions = [...(f.exceptions || []), { piece, raison, manque: m.texte, signature: signature(racine, piece), quand }];
  ecrireFiche(racine, FICHE, f);
}

/** Lignes d'état : avant le périmètre d'un projet neuf, ou pendant la préparation d'un projet commencé. */
export function lignesConception(racine) {
  const f = lireFiche(racine, FICHE);
  if (lireHarnais(racine)?.conception_exigee === 'auto' && f?.en_service) return [`Barrière de phase en service depuis le ${f.en_service.slice(0, 10)}.`];
  if (enPreparation(racine)) {
    const m = manquesConception(racine);
    if (!m.refus.length) return ['Barrière de phase : tout est réuni, elle entre en service à la prochaine action (ticket ouvert, revue, verdict).'];
    return ['Barrière de phase en préparation, rien n\'est bloqué. Elle entrera en service d\'elle-même quand seront réunis :', ...m.refus.map((r) => `  - ${r.texte}`), ...m.faits.map((x) => `  - fait : ${x}`)];
  }
  if (!conceptionExigee(racine) || lireFiche(racine, 'perimetre')) return [];
  const m = manquesConception(racine);
  return [m.refus.length ? 'Conception, il manque pour fixer le périmètre :' : 'Conception : tout est accepté, le périmètre peut être soumis à Fef.', ...m.refus.map((r) => `  - ${r.texte}`), ...m.faits.map((x) => `  - fait : ${x}`)];
}
