// Autonomie en run lancé (demandes de Fef, 2026-12-23). Constat mesuré sur trois projets : ses réponses attendues
// pesaient 13 % du temps, dont plus de la moitié pour trois demandes qui arrêtaient tout, l'une à 4 h 54.
//
// Quand le run est lancé et que Fef n'a rien écrit depuis `presence_minutes`, une demande d'accord du garde-fou ou une
// question à choix n'attend plus : refusée sur le moment, mise en file, le travail continue ailleurs. Une demande ne
// peut devenir qu'un refus, jamais un accord. Fef présent, ou présence illisible : rien ne change.
//
// File : dossier d'état du harnais, archivée dans journaux/harnais/questions.json (reprise si le dossier temporaire a
// été vidé : sans elle, les questions disparaissaient et leurs numéros resservaient), recopiée dans journaux/questions-pour-fef.md pour Fef. Elle n'accorde rien : y
// noter une « réponse » n'ouvre aucune barrière, la commande refusée se relance et repose sa question.

import fs from 'node:fs';
import path from 'node:path';
import { masquer } from './garde-commun.mjs';
import { avecVerrou, etatHarnais, git, graves, lireFiche, lireHarnais, surDeveloppement, toursDe } from './harnais.mjs';
import { brancheDeveloppement } from '../../outils/branches.mjs';

const MIROIR = 'journaux/questions-pour-fef.md';
const LECTURE = 4 * 1024 * 1024; // fin de transcription lue : plusieurs heures de travail

export const autonomie = (racine) => ({ presence_minutes: 10, corrections_max: 0, ...lireHarnais(racine)?.autonomie });

/** État du run « lancé » dans configuration/projet.md. */
export function runLance(racine) {
  try {
    return /^\|\s*État du run\s*\|\s*[*`]*lancé/im.test(fs.readFileSync(path.join(racine, 'configuration', 'projet.md'), 'utf8'));
  } catch {
    return false;
  }
}

/** Fin de la transcription : { texte, lignes, entier }, ou null si elle ne se lit pas. */
function finTranscription(transcription) {
  try {
    const taille = fs.statSync(transcription).size;
    const debut = Math.max(0, taille - LECTURE);
    const fd = fs.openSync(transcription, 'r');
    try {
      const b = Buffer.alloc(taille - debut);
      fs.readSync(fd, b, 0, b.length, debut);
      const texte = b.toString('utf8');
      const lignes = texte.split('\n');
      if (debut) lignes.shift(); // coupée
      return { texte, lignes, entier: debut === 0 };
    } finally {
      fs.closeSync(fd);
    }
  } catch {
    return null;
  }
}

/**
 * Minutes depuis le dernier message de Fef, d'après la transcription ; null si on ne peut pas le savoir. L'origine
 * « human » est posée par Claude Code : le texte d'un agent ou d'une tâche de fond ne peut pas l'imiter.
 */
export function minutesDepuisFef(transcription, maintenant = Date.now()) {
  const fin = finTranscription(transcription);
  if (!fin) return null;
  const { texte, lignes, entier } = fin;
  let plusAncien = null;
  for (let i = lignes.length - 1; i >= 0; i--) {
    if (!lignes[i].includes('"timestamp"')) continue;
    let e;
    try {
      e = JSON.parse(lignes[i]);
    } catch {
      continue;
    }
    const t = Date.parse(e.timestamp || '');
    if (!t) continue;
    plusAncien = t;
    // Message de Fef, ou sa réponse à une question à choix (résultat posé par Claude Code, pas par un agent).
    if ((e.origin?.kind || e.attachment?.origin?.kind) === 'human' || (e.type === 'user' && e.toolUseResult?.questions && e.toolUseResult?.answers)) return (maintenant - t) / 60000;
  }
  // Aucune origine marquée, de personne : cette version de Claude Code ne les écrit pas, on ne sait rien de Fef.
  if (!texte.includes('"origin"')) return null;
  // Rien de Fef dans plusieurs heures de travail : absent depuis au moins ce temps. Fichier entier sans marque : illisible.
  return entier || plusAncien === null ? null : (maintenant - plusAncien) / 60000;
}

/** Fef vient d'accepter une demande d'un clic : il est là, même s'il n'écrit rien. */
export function noterPresence(racine) {
  fs.mkdirSync(etatHarnais(racine), { recursive: true });
  fs.writeFileSync(path.join(etatHarnais(racine), 'presence'), '');
}
const depuisAccord = (racine) => {
  const s = fs.statSync(path.join(etatHarnais(racine), 'presence'), { throwIfNoEntry: false });
  return s ? (Date.now() - s.mtimeMs) / 60000 : Infinity;
};

/** Fef a-t-il parlé depuis que cette question est posée ? Il a pu répondre puis repartir. Présence illisible : oui, comme ailleurs. */
export function aReponduDepuis(racine, id, transcription) {
  const m = minutesDepuisFef(transcription);
  const posee = Date.parse(lireQuestions(racine).find((q) => q.id === id)?.quand || '');
  return m === null || !posee || Date.now() - m * 60000 >= posee;
}

const EXPLICATION = 120; // caractères, hors code : ce qui est demandé, pourquoi, l'effet d'un refus
export const SANS_EXPLICATION = "Harnais : cette demande n'a pas été expliquée à Fef. Écris-lui d'abord, dans le chat et dans ses mots : ce que tu vas faire, pourquoi maintenant, ce que cela change, ce qui se passe s'il refuse, ton conseil ; puis relance la même action dans le même message. La question lui sera alors posée. Ce qui lui sera demandé :";
const derniereDemande = (racine) => path.join(etatHarnais(racine), 'derniere-demande.json');

/** Une demande vient d'être posée à Fef : son explication ne resservira pas, sauf aux actions parties avec elle. */
export function noterDemande(racine, appel = null) {
  fs.mkdirSync(etatHarnais(racine), { recursive: true });
  fs.writeFileSync(derniereDemande(racine), JSON.stringify({ quand: Date.now(), appel }));
}

/**
 * La demande que va poser l'action `appel` a-t-elle été expliquée ? Compte le dernier texte de Piloto, ou celui qui
 * précède le dernier message de Fef (il vient d'y répondre), s'il est plus récent que la demande d'avant. L'outil voit
 * qu'un texte existe, pas qu'il est clair. null : transcription illisible, on ne sait pas.
 */
export function demandeExpliquee(racine, transcription, appel) {
  const entrees = (finTranscription(transcription)?.lignes || []).flatMap((l) => {
    try {
      const e = JSON.parse(l);
      return e.message || e.attachment ? [e] : [];
    } catch {
      return [];
    }
  });
  const blocs = (e) => (Array.isArray(e.message?.content) ? e.message.content : []);
  const porte = (id) => entrees.findLastIndex((e) => e.type === 'assistant' && blocs(e).some((b) => b.type === 'tool_use' && b.id === id));
  const i = porte(appel);
  if (i === -1) return null;
  let avant = { quand: 0, appel: null };
  try {
    avant = JSON.parse(fs.readFileSync(derniereDemande(racine), 'utf8'));
  } catch {
    /* première demande */
  }
  const ensemble = avant.appel && entrees[porte(avant.appel)]?.message.id === entrees[i].message.id;
  const deFef = (e) => (e.origin?.kind || e.attachment?.origin?.kind) === 'human';
  const texteAvant = (n) => entrees.slice(0, n).findLast((e) => e.type === 'assistant' && blocs(e).some((b) => b.type === 'text' && b.text.trim()));
  const fef = entrees.slice(0, i).findLastIndex(deFef);
  // Le texte d'avant son message compte seulement s'il vient de dire oui : « continue » après un bilan n'accepte rien.
  const c = entrees[fef]?.message?.content ?? entrees[fef]?.attachment?.prompt ?? '';
  const mot = (typeof c === 'string' ? c : c.filter?.((b) => b.type === 'text').map((b) => b.text).join(' ') || '').trim();
  const oui = mot.length < 200 && /(^|[^\p{L}])(oui|ok|d['’]accord|vas-y|allez|j['’]accepte|je valide|validé|go|fais-le|lance|lance-la|lance-le)(?!\p{L})/iu.test(mot) && !/(^|[^\p{L}])(non|pas|attends|stop)(?!\p{L})/iu.test(mot);
  const dernier = texteAvant(i);
  return [entrees.indexOf(dernier) > fef ? dernier : null, fef > 0 && oui ? texteAvant(fef) : null].some((e) => {
    if (!e || (!ensemble && Date.parse(e.timestamp || '') <= avant.quand)) return false;
    return blocs(e).filter((b) => b.type === 'text').map((b) => b.text).join('\n').replace(/```[\s\S]*?(```|$)/g, '').trim().length >= EXPLICATION;
  });
}

/** Fef est-il absent d'un run lancé ? Rend les minutes, ou null. */
export function absence(racine, transcription) {
  if (!runLance(racine)) return null;
  const parole = minutesDepuisFef(transcription);
  const m = parole === null ? null : Math.min(parole, depuisAccord(racine));
  return m !== null && m > autonomie(racine).presence_minutes ? Math.round(m) : null;
}

// ---------------------------------------------------------------------------
// File des questions
// ---------------------------------------------------------------------------

const fichier = (racine) => path.join(etatHarnais(racine), 'questions.json');
const ARCHIVE = 'journaux/harnais/questions.json'; // en clair : harnais.mjs, importé en cercle, n'est pas encore prêt ici
const lireTexte = (f) => {
  try {
    return fs.readFileSync(f, 'utf8');
  } catch (e) {
    if (e.code === 'ENOENT') return null;
    throw e;
  }
};
const lireListe = (texte) => {
  try {
    const l = JSON.parse(texte);
    return Array.isArray(l) ? l : null;
  } catch {
    return null;
  }
};
/** File en cours ; vide ou tronquée, elle est reprise de l'archive. Archive abîmée aussi : rien n'est écrasé. */
export function lireQuestions(racine) {
  const etat = lireTexte(fichier(racine));
  const lue = lireListe(etat);
  if (lue) return lue;
  const archive = surDeveloppement(racine) ? lireTexte(path.join(racine, ARCHIVE)) : git(racine, 'show', `refs/heads/${brancheDeveloppement(racine)}:${ARCHIVE}`);
  const reprise = lireListe(archive);
  if (reprise) return reprise;
  if (archive || etat) throw new Error(`file des questions illisible (${ARCHIVE}), rien n'a été écrasé. Seul Fef peut la remettre, dans son terminal : git checkout -- ${ARCHIVE}. Demande-le-lui`);
  return [];
}
const uneLigne = (t, n = 500) => masquer(String(t ?? '')).replace(/\s+/g, ' ').trim().slice(0, n);
export const enAttente = (racine) => lireQuestions(racine).filter((q) => q.etat === 'attente');

const ligneQuestion = (q) => `${q.id} · ${q.type === 'accord' ? 'accord demandé' : `question${q.cout === 'eleve' ? ', coûteuse à défaire' : ''}`} · ${q.texte}${q.options?.length ? ` · choix : ${q.options.join(' / ')}` : ''}${q.commande ? ` · commande : ${q.commande}` : ''}${q.conseil ? ` · conseil : ${q.conseil}` : ''}${q.tickets?.length ? ` · en dépendent : ${q.tickets.join(', ')}` : ''}`;
export function texteFile(racine) {
  const l = lireQuestions(racine);
  const de = (e) => l.filter((q) => q.etat === e);
  return [
    `En attente de Fef : ${de('attente').length}`,
    ...de('attente').map((q) => `  ${ligneQuestion(q)}`),
    ...(de('decidee').length ? ['Décidées par l\'équipe, réversibles :', ...de('decidee').map((q) => `  ${ligneQuestion(q)} · retenu : ${q.choix}`)] : []),
    ...(de('repondue').length ? ['Tranchées par Fef :', ...de('repondue').map((q) => `  ${q.id} · ${q.texte} · réponse : ${q.reponse}`)] : []),
  ];
}

function modifier(racine, f) {
  return avecVerrou(racine, 'questions', () => {
    const l = lireQuestions(racine);
    const r = f(l);
    const cible = fichier(racine);
    fs.mkdirSync(path.dirname(cible), { recursive: true });
    fs.writeFileSync(`${cible}.tmp`, `${JSON.stringify(l, null, 2)}\n`);
    fs.renameSync(`${cible}.tmp`, cible);
    if (surDeveloppement(racine)) {
      fs.mkdirSync(path.dirname(path.join(racine, ARCHIVE)), { recursive: true });
      fs.copyFileSync(cible, path.join(racine, ARCHIVE));
    }
    if (surDeveloppement(racine)) fs.writeFileSync(path.join(racine, MIROIR), `# Questions pour Fef\n\nTenu par le garde-fou et \`outils/questions.mjs\`. Réponds dans le chat, en citant les numéros.\n\n${texteFile(racine).map((x) => (x.startsWith('  ') ? `- ${x.trim()}` : `\n**${x}**\n`)).join('\n')}\n`);
    return r;
  });
}

/** Ajoute une question, ou rend celle qui attend déjà avec le même texte. */
export function mettreEnFile(racine, q) {
  return modifier(racine, (l) => {
    const texte = uneLigne(q.texte);
    const commande = q.commande ? uneLigne(q.commande, 300) : null;
    const meme = l.find((x) => x.etat === 'attente' && x.texte === texte && (x.commande || null) === commande);
    if (meme) return meme;
    const n = { id: `Q${String(l.length + 1).padStart(2, '0')}`, etat: 'attente', type: q.type, texte, ...(commande ? { commande } : {}), ...(q.options?.length ? { options: q.options.map((o) => uneLigne(o, 120)) } : {}), ...(q.conseil ? { conseil: uneLigne(q.conseil, 200) } : {}), ...(q.cout ? { cout: q.cout } : {}), tickets: q.tickets || [], quand: new Date().toISOString() };
    l.push(n);
    return n;
  });
}

/** L'équipe tranche : seulement ce qui se défait à peu de frais, jamais un accord ni une réponse de Fef. */
export function decider(racine, id, choix) {
  return modifier(racine, (l) => {
    const q = l.find((x) => x.id === id);
    if (!q) throw new Error(`${id} n'existe pas`);
    if (q.etat === 'repondue') throw new Error(`${id} a déjà une réponse de Fef (${q.reponse}) : elle ne change pas sans lui`);
    if (q.type === 'accord') throw new Error(`${id} est un accord demandé par le garde-fou : seul Fef peut le donner, quand la commande est relancée`);
    if (q.cout !== 'faible') throw new Error(`${id} est coûteux à défaire, ou son coût n'est pas dit : la décision attend Fef, seul ce qui en dépend est suspendu`);
    Object.assign(q, { etat: 'decidee', choix: uneLigne(choix), decide: new Date().toISOString() });
    return q;
  });
}

/** Réponse de Fef, recopiée par Piloto : une note, qui n'accorde rien. Rend aussi ce que l'équipe avait décidé avant. */
export function repondre(racine, id, reponse) {
  return modifier(racine, (l) => {
    const q = l.find((x) => x.id === id);
    if (!q) throw new Error(`${id} n'existe pas`);
    const avant = q.etat === 'decidee' ? q.choix : null;
    Object.assign(q, { etat: 'repondue', reponse: uneLigne(reponse), repondu: new Date().toISOString() });
    return { q, avant };
  });
}

const SUITE = 'Rien n\'est accordé. Suspends seulement ce qui en dépend (état « bloqué » et ce numéro dans le plan), prends un autre ticket et continue ; ne la repose pas avant le retour de Fef';

/** Demande d'accord du garde-fou, Fef absent : la raison du refus, avec son numéro dans la file. */
export function demandeEnFile(racine, minutes, raison, commande) {
  const q = mettreEnFile(racine, { type: 'accord', texte: raison, commande });
  return `${raison} Fef est absent (dernier message il y a ${minutes} min) : demande notée ${q.id}. ${SUITE}, puis relance la commande : la question lui sera posée.`;
}

/** Question à choix, Fef absent : chaque question est mise en file, avec ses options et le choix conseillé. */
export function questionsEnFile(racine, minutes, entree) {
  const ids = (Array.isArray(entree?.questions) ? entree.questions : []).map((q) => {
    const options = (q.options || []).map((o) => String(o.label || ''));
    const conseil = options.find((o) => /\((recommended|recommandé)\)/i.test(o));
    return mettreEnFile(racine, { type: 'question', texte: q.question, options: options.map((o) => o.replace(/\s*\((recommended|recommandé)\)\s*$/i, '')), conseil: conseil?.replace(/\s*\((recommended|recommandé)\)\s*$/i, '') }).id;
  });
  return `Fef est absent (dernier message il y a ${minutes} min) : ${ids.join(', ') || 'question'} en file, seul ce qui en dépend attend. ${SUITE}. Si le choix se défait à peu de frais, repose-le par « node outils/questions.mjs ajouter … --cout faible », puis « decider ».`;
}

// ---------------------------------------------------------------------------
// Mandat : corrections nées d'une revue
// ---------------------------------------------------------------------------

/** Défauts à corriger (pas les mineurs, qui se notent) trouvés par l'origine citée : un ticket relu, ou « captures » / « audit » de la recette. */
function defautsTrouves(racine, origine) {
  if (['captures', 'audit'].includes(origine)) {
    // Tous les jugements de la version : les tickets déjà ajoutés sont comptés sur la même durée.
    const r = lireFiche(racine, 'recette');
    return [r?.[origine], ...(r?.historique || []).filter((x) => x.type === origine)].flatMap((x) => graves(x?.defauts)).length;
  }
  if (!/^[A-Za-z][\w-]{0,30}$/.test(origine || '')) return 0;
  const f = lireFiche(racine, origine);
  return f?.verdicts ? toursDe(f).flatMap((t) => Object.values(t.verdicts || {}).flatMap((v) => graves(v.defauts))).length : 0;
}
export const ajoutsSousMandat = (p) => (p?.ajouts || []).filter((a) => a.mandat).map((a) => a.ticket);

/** Ces tickets peuvent-ils entrer dans la version sans question ? Limite fixée par Fef (`corrections_max`). */
export function sousMandat(racine, ids, origine) {
  const max = Number(autonomie(racine).corrections_max) || 0;
  const p = lireFiche(racine, 'perimetre');
  if (!p) return false; // pas de version en cours : en ouvrir une demande Fef
  // Un ticket par défaut trouvé, au plus : au-delà, ce n'est plus la correction de cette revue.
  const deja = (p?.ajouts || []).filter((a) => a.mandat && a.origine === origine).length;
  return !!origine && ids.length > 0 && ajoutsSousMandat(p).length + ids.length <= max && deja + ids.length <= defautsTrouves(racine, origine);
}

/** Lignes d'état. */
export function lignesAutonomie(racine) {
  const attente = enAttente(racine);
  const m = ajoutsSousMandat(lireFiche(racine, 'perimetre'));
  return [
    ...(attente.length ? [`Questions pour Fef : ${attente.length} en attente (${attente.map((q) => q.id).join(', ')}) : node outils/questions.mjs`] : []),
    ...(m.length ? [`Tickets ajoutés sous mandat : ${m.join(', ')} (${m.length} sur ${autonomie(racine).corrections_max})`] : []),
  ];
}
