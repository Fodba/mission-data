// Autonomie en run lancé (demandes de Fef, 2026-12-23). Constat mesuré sur trois projets : ses réponses attendues
// pesaient 13 % du temps, dont plus de la moitié pour trois demandes qui arrêtaient tout, l'une à 4 h 54.
//
// Quand le run est lancé et que Fef a dit qu'il s'absentait, une demande d'accord du garde-fou ou une question à choix
// n'attend plus : refusée sur le moment, mise en file, le travail continue ailleurs. Une demande ne peut devenir qu'un
// refus, jamais un accord. Sinon il est là, même silencieux depuis des heures (« le fait qu'il n'y ait pas de message ne
// signifie pas que je suis absent », Fef, 2026-12-25) : la fenêtre s'ouvre.
//
// File : dossier d'état du harnais, archivée dans journaux/harnais/questions.json (reprise si le dossier temporaire a
// été vidé : sans elle, les questions disparaissaient et leurs numéros resservaient), recopiée dans journaux/questions-pour-fef.md pour Fef. Elle n'accorde rien : y
// noter une « réponse » n'ouvre aucune barrière, la commande refusée se relance et repose sa question.

import fs from 'node:fs';
import path from 'node:path';
import { masquer } from './garde-commun.mjs';
import { ajoutes, avecVerrou, etatHarnais, git, graves, lireFiche, lireHarnais, surDeveloppement, toursDe } from './harnais.mjs';
import { exigencesAttendues } from './harnais-conception.mjs';
import { brancheDeveloppement } from '../../outils/branches.mjs';

const MIROIR = 'journaux/questions-pour-fef.md';
const LECTURE = 4 * 1024 * 1024; // fin de transcription lue : plusieurs heures de travail
const LECTURE_MAX = 256 * 1024 * 1024; // et tout le reste, si Fef n'a rien écrit dans cette fin

export const autonomie = (racine) => ({ corrections_max: 0, ...lireHarnais(racine)?.autonomie });

/** État du run « lancé » dans configuration/projet.md. */
export function runLance(racine) {
  try {
    return /^\|\s*État du run\s*\|\s*[*`]*lancé/im.test(fs.readFileSync(path.join(racine, 'configuration', 'projet.md'), 'utf8'));
  } catch {
    return false;
  }
}

/** Fin de la transcription : { texte, lignes, entier }, ou null si elle ne se lit pas. */
function finTranscription(transcription, lecture = LECTURE) {
  try {
    const taille = fs.statSync(transcription).size;
    const debut = Math.max(0, taille - lecture);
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

/**
 * Fins de sous-agents annoncées par Claude Code dans la transcription de Piloto : identifiant → heure. L'origine
 * « task-notification » est posée par lui : ni un agent, ni Piloto en citant une annonce ne peut l'imiter.
 */
export function finsAnnoncees(transcription) {
  const fins = new Map();
  for (const l of finTranscription(transcription)?.lignes || []) {
    if (!l.includes('<task-notification>')) continue;
    try {
      const e = JSON.parse(l);
      if ((e.origin?.kind || e.attachment?.origin?.kind) !== 'task-notification') continue;
      const c = e.attachment?.prompt ?? e.message?.content;
      const texte = typeof c === 'string' ? c : (c || []).map((b) => b.text || '').join('\n');
      const m = /^\s*<task-notification>\s*<task-id>([\w-]+)<\/task-id>[\s\S]*?<status>(\w+)<\/status>/.exec(texte);
      if (m && /^(completed|failed|killed|stopped)$/.test(m[2])) fins.set(m[1], Date.parse(e.timestamp || '') || 0);
    } catch {
      /* ligne coupée */
    }
  }
  return fins;
}

/** Dernier message de Fef : { quand, texte }, cherché jusqu'au début de la transcription ; null s'il n'y en a pas, ou si elle ne se lit pas. */
function dernierDeFef(transcription) {
  for (const lecture of [LECTURE, LECTURE_MAX]) {
    const fin = finTranscription(transcription, lecture);
    if (!fin) return null;
    for (let i = fin.lignes.length - 1; i >= 0; i--) {
      if (!/"human"|"answers"/.test(fin.lignes[i])) continue;
      try {
        const e = JSON.parse(fin.lignes[i]);
        const quand = Date.parse(e.timestamp || '');
        if (!quand) continue;
        if (e.type === 'user' && e.toolUseResult?.questions && e.toolUseResult?.answers) return { quand, texte: '' };
        if ((e.origin?.kind || e.attachment?.origin?.kind) !== 'human') continue;
        const c = e.message?.content ?? e.attachment?.prompt ?? '';
        return { quand, texte: typeof c === 'string' ? c : c.filter?.((b) => b.type === 'text').map((b) => b.text).join('\n') || '' };
      } catch {
        /* ligne coupée */
      }
    }
    if (fin.entier) return null;
  }
  return null;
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
export const SANS_EXPLICATION = "Harnais : cette demande n'a pas été expliquée à Fef dans un vrai message. Ce que tu écris juste avant une commande ne compte pas : Claude Code n'en garde qu'un résumé. Ne la relance pas maintenant. Fais d'abord ce qui n'en dépend pas, puis termine ton tour par un message à Fef, dans ses mots : ce que tu vas faire, pourquoi maintenant, ce que cela change, « Si tu refuses, … », « Mon conseil : … ». N'attends pas sa réponse : le garde-fou te rendra la main aussitôt, relance alors la commande et la fenêtre s'ouvrira. Ce qui lui sera demandé :";
const ATTENTE_ACTION = 2000; // ms
const PROCHE_ACCORD = 30; // après un accord de Fef qui nomme l'action : le temps de reprendre une session, ou de préparer une bêta (ClaudeUI : 25)
const PROCHE = 5; // actions au plus entre l'explication et la demande : au-delà, Fef l'a oubliée (Securo, bêta 6, M1)
// Au conditionnel : un bilan aussi parle de refus (« le test vérifie le refus d'un visiteur »).
const DIT_REFUS = /\bsi (tu|vous) (refuse|dis non|dites non|réponds non|répondez non|n['’]accepte)|en cas de refus|(?:^|[.:;!?]\s+|\n)à défaut,|sans (ton|votre) accord/i;
const PROPOSE = /\?|dis-moi|dites-moi|accept|propos|accord|conseil|recommand/i; // ce à quoi un « oui » peut répondre
const DIT_CONSEIL = /conseil|recommand|suggère|propose d|mon avis/i;
/** Mots par lesquels Fef nomme une action soumise à son accord ; null : action pas reconnue. */
const NOMS = [
  [/revue\.mjs["']?\s+regulariser/, /regularis/], [/revue\.mjs["']?\s+perimetre/, /perimetre|ajout/], [/revue\.mjs["']?\s+securite/, /securite|severite|risque/],
  [/revue\.mjs["']?\s+liberer/, /liber|place/], [/revue\.mjs["']?\s+(excepter|deroger)/, /except|derog/], [/revue\.mjs["']?\s+adopter/, /adopt|mise en route|harnais/],
  [/revue\.mjs["']?\s+cloturer/, /clotur|clore|clos/], [/reglage-projet\.mjs|modele-agent\.mjs/, /reglage|budget|modele|codo|grapho|appels|suggestions? de message|messages? gris/],
  [/\bgit\b[^|;&]*\bpush\b/, /push|envoi|envoy|pousse/], [/\bgit\b[^|;&]*\btag\b/, /\btag|beta|version/], [/\bgit\b[^|;&]*\bmerge\b/, /merge|fusion|livr/], [/\bgit\b[^|;&]*\b(add|commit)\b/, /commit|import|enregistr/],
];
/** Changer le seul nombre d'agents en parallèle, dans configuration/harnais.json ; suivi du nombre demandé. */
export const PARALLELES = 'reglage agents_paralleles';
/** Ce qu'une demande veut faire, en une ligne à rapprocher des mots de Fef : la commande, ou le réglage changé. */
export function actionDemandee(t) {
  if (typeof t?.command === 'string') return t.command;
  if (!/[\\/]configuration[\\/]harnais\.json$/i.test(t?.file_path || '') || typeof t.old_string !== 'string' || typeof t.new_string !== 'string') return undefined;
  const [a, b] = [t.old_string, t.new_string].map((x) => x.split(/\r?\n/));
  const changees = a.length === b.length ? a.flatMap((x, i) => (x === b[i] ? [] : [x, b[i]])) : [''];
  const nombres = changees.map((x) => /^\s*"agents_paralleles"\s*:\s*(\d+)\s*,?\s*$/.exec(x)?.[1]);
  return nombres.length === 2 && nombres.every(Boolean) ? `${PARALLELES} ${nombres[1]}` : undefined;
}

const simple = (t) => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/’/g, "'").toLowerCase();
/** « ajoute ce qui n'a pas été prouvé » : la négation décrit la chose à ajouter, elle ne refuse rien. Dans une seule phrase. */
const RELATIVE_NIEE = /\b(?:ce |ceux |celles? )(?:qui|que|qu') ?(?:ne |n')[^,;.!?\n]*?\b(?:pas|plus)(?: encore)?(?: ete)? \w+/g;
const NOMBRES = { un: 1, deux: 2, trois: 3, quatre: 4, cinq: 5 };
/**
 * Fef ordonne-t-il lui-même l'action, dans une phrase à lui ? « Ajoute T89 », « Enregistre le budget à 22 », « Je t'autorise
 * 2 appels », « Passe à 2 agents en parallèle ». Un ordre seulement, en début de proposition et accents compris : ni une
 * question, ni un récit (« ajouté »), ni un autre ticket, ni une condition (Securo, bêta 11, m3).
 */
function ordonne(message, action) {
  const phrases = String(message).normalize('NFC').replace(/’/g, "'").toLowerCase().match(/[^.;!?\n]+[?]?/g) || [];
  return phrases.some((brute) => {
    const p = brute.trim();
    const nue = simple(p).replace(RELATIVE_NIEE, ' ');
    if (CONTRORDRE.test(nue)) return false;
    const ordre = (verbes) => new RegExp(`(?:^|[,:]\\s*|\\b(?:et|puis|ok|oui|il faut)\\s+)(?:${verbes})(?!\\p{L})`, 'u').test(p);
    if (action.startsWith(PARALLELES)) {
      const n = /^(?:(?:ok|oui|d'accord|j'accepte|vas-y|va)\b[ ,]*)*(?:tu peux |vous pouvez )?(?:(?:passer?|passez|mettre|mets|travailler?|lancer?) )?(?:a |avec |pour )?(\d+|un|deux|trois|quatre|cinq) agents?(?: en)? paralleles?(?=\s*$|\s*[,:]| et\b| maintenant\b| stp\b)/.exec(nue)?.[1];
      return !!n && Number(NOMBRES[n] ?? n) === Number(action.slice(PARALLELES.length));
    }
    if (/revue\.mjs["']?\s+perimetre\s+--ajouter\b/.test(action) && ordre('ajoute[rz]?')) {
      const tickets = simple(/--ajouter[\s=]+["']?([\w,.-]+)/.exec(action)?.[1]).split(',').filter(Boolean);
      // Ce qui suit « ajoute » : un ticket de la demande, ou « -les », « ces tickets », « ce qui… » à la version. Pas « un test pour T89 ».
      const objet = /\bajoute[rz]?(?:-les?|-la)?\s+(?:(?:les?|ces?|aussi) )*(?:tickets? )?(.*)$/.exec(nue)?.[1] || '';
      if (/\b(?:au|aux|dans|a la|a cette)\s+(?!perimetre\b|(?:beta|version)(?=\s*$|\s*[,:]| et\b| \d))\w/.test(objet)) return false;
      const cite = /^\s*(t(?:\d|-\w)[\w.-]*(?:(?:\s*,\s*|\s+et\s+)t(?:\d|-\w)[\w.-]*)*)/.exec(objet)?.[1];
      return cite ? cite.split(/\s*,\s*|\s+et\s+/).some((x) => tickets.includes(x)) : /^\s*(?:au perimetre|a (?:la|cette) (?:beta|version))\b/.test(objet);
    }
    const nom = NOMS.find(([c]) => c.test(action))?.[1];
    if (!nom?.test(nue)) return false;
    // « Je t'autorise tout sauf… », « je t'autorise à lire, le push on verra » : l'action est nommée dans la même proposition.
    if (ordre("je (?:t'|vous )autorise|j'autorise")) return nue.split(',').some((c) => /\bautorise\b/.test(c) && nom.test(c) && !/\btout\b/.test(c));
    return /reglage-projet\.mjs|modele-agent\.mjs/.test(action) && ordre('enregistrez?') && /\benregistrez? (?:les? |la |ce |cette )?(?:reglage|budget|modele|nombre)/.test(nue);
  });
}
/** Une phrase de Fef accepte-t-elle cette action en la nommant ? « Je n'accepte pas », « refuse », « attends » : non. */
function accepteEnNommant(message, action) {
  if (action && ordonne(message, action)) return true;
  const nom = NOMS.find(([c]) => c.test(action || ''))?.[1];
  if (!nom) return false;
  return simple(message).split(/[.;!\n]+|\?/).some((p) => nom.test(p) && /accept|d'accord|\bok\b|\boui\b|vas-y|tu peux|je valide|valide|c'est bon|\blance|\bfais/.test(p) && !/\b(ne|n'|non|pas|refuse|attends|stop|jamais|sans)\b|\bn'/.test(p));
}
/**
 * « Lance la bêta », « Tu peux lancer la bêta 3 » : un ordre, qui comprend l'ajout de ses tickets à la version. Pas un
 * récit (« j'ai lancé la bêta » : l'accent compte), une question, un projet, ni un ordre repris ou restreint (« sans
 * T65 »), ni une autre version (« la version précédente »). Dans le doute, Piloto explique (Securo, M1 et N2).
 */
const ORDRE_BETA = /^(?:(?:ok|oui|d'accord|vas-y|parfait|c'est bon)[\s,:]+)*(?:lancez?|(?:tu peux|vous pouvez)\s+(?:maintenant\s+)?lancer)\s+(?:(?:la|cette|notre)\s+)?(?:(?:nouvelle|prochaine)\s+)?(?:b[êe]ta|version)(?:\s+(?:v?\d[\w.-]*|suivante))?\s*(?:$|[,:(]|(?:et|en autonomie|maintenant|stp|s'il te plaît)(?!\p{L}))/u;
const CONTRORDRE = /\?|\b(ne|non|pas|attends|stop|jamais|annule|demain|plus tard|avant|apres|quand|si|sans|sauf|seulement|uniquement|plutot|arrete[rz]?|annule[rz]|oublie[rz]?|laisse[rz]? tomber|refuse|semaine|(?:lun|mar|mercre|jeu|vendre|same)di|dimanche)\b|\bn'/;
function lanceLaBeta(message, action) {
  if (!/revue\.mjs["']?\s+perimetre\s+--ajouter\b/.test(action || '') || CONTRORDRE.test(simple(message))) return false;
  return String(message).normalize('NFC').replace(/’/g, "'").toLowerCase().split(/[.;!\n]+/).some((p) => ORDRE_BETA.test(p.trim()));
}
/** « Pardon, poursuis. » : Fef fait reprendre après une coupure, son accord d'avant tient toujours. Rien d'autre dans le message. */
const faitReprendre = (message) => /^(?:(?:pardon|desole|oups|ok|oui)[\s,.!]*)*(?:poursuis|continue|reprends)[\s.!]*$/.test(simple(message).trim());

// Une par session : Piloto et une session classique parlent chacun à Fef de leur côté.
const derniereDemande = (racine, session) => path.join(etatHarnais(racine), `derniere-demande${session === 'libre' ? '-libre' : ''}.json`);

/** Ce texte explique-t-il une demande : assez long, l'effet d'un refus, un conseil ? */
const horsCode = (t) => String(t || '').replace(/```[\s\S]*?(```|$)/g, '').trim();
export const explique = (t) => horsCode(t).length >= EXPLICATION && DIT_REFUS.test(t) && DIT_CONSEIL.test(t);

const refusee = (racine, session) => path.join(etatHarnais(racine), `demande-refusee-${session}.json`);
/** Demande refusée faute de message : message-puis-fenetre.mjs dira à Piloto laquelle relancer. */
export function noterDemandeRefusee(racine, session, action) {
  fs.mkdirSync(etatHarnais(racine), { recursive: true });
  fs.writeFileSync(refusee(racine, session), JSON.stringify({ quand: Date.now(), action: uneLigne(action, 300) }));
}
export function demandeRefusee(racine, session) {
  try {
    const d = JSON.parse(fs.readFileSync(refusee(racine, session), 'utf8'));
    return Date.now() - d.quand < 30 * 60000 ? d.action : null;
  } catch {
    return null;
  }
}

/** Une demande vient d'être posée à Fef : son explication ne resservira pas, sauf aux actions parties avec elle. */
export function noterDemande(racine, appel = null, session = 'piloto') {
  fs.mkdirSync(etatHarnais(racine), { recursive: true });
  fs.writeFileSync(derniereDemande(racine, session), JSON.stringify({ quand: Date.now(), appel }));
  fs.rmSync(refusee(racine, session), { force: true });
}

/**
 * Vaut explication : (1) un accord de Fef qui nomme lui-même l'action ; (2) un vrai message de Piloto auquel il vient de
 * répondre oui ; (3) un vrai texte écrit pendant le tour. Le texte qui précède une commande n'en est pas toujours un :
 * Claude Code n'en garde alors qu'un résumé, rangé avec les réflexions (bloc « thinking »), que Fef n'a pas lu tel quel.
 * Rien de tout cela n'accorde quoi que ce soit : la fenêtre s'ouvre, et lui seul y répond.
 *
 * La demande que va poser l'action `appel` a-t-elle été expliquée ? Compte le dernier vrai texte de Piloto (une phrase courte peut
 * le suivre), écrit depuis le message de Fef et proche de l'action, ou celui auquel Fef vient de répondre oui, s'il est
 * plus récent que la demande d'avant. L'outil voit
 * qu'un texte existe, pas qu'il est clair ; `accord` : il doit aussi dire ce que fait un refus, et donner un conseil.
 *
 * Claude Code peut appeler le garde-fou avant d'avoir écrit l'action dans la transcription (games-d, 2026-12-24 : trois
 * demandes posées sans un mot). Elle est attendue un court moment, puis jugée comme si elle suivait la dernière ligne.
 * null : transcription illisible, ou messages de Fef pas marqués, on ne sait pas.
 */
export function demandeExpliquee(racine, transcription, appel, { accord = true, session = 'piloto', action = '' } = {}) {
  let entier = true;
  const lire = () => {
    const fin = finTranscription(transcription);
    entier = fin?.entier ?? true;
    return (fin?.lignes || []).flatMap((l) => {
      try {
        const e = JSON.parse(l);
        return e.message || e.attachment ? [e] : [];
      } catch {
        return [];
      }
    });
  };
  const blocs = (e) => (Array.isArray(e.message?.content) ? e.message.content : []);
  let entrees = lire();
  const porte = (id) => entrees.findLastIndex((e) => e.type === 'assistant' && blocs(e).some((b) => b.type === 'tool_use' && b.id === id));
  let i = porte(appel);
  for (const fin = Date.now() + ATTENTE_ACTION; i === -1 && entrees.length && Date.now() < fin; i = porte(appel)) {
    Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 200);
    entrees = lire();
  }
  const deFef = (e) => (e.origin?.kind || e.attachment?.origin?.kind) === 'human';
  const absente = i === -1;
  if (absente) {
    // Début coupé : son dernier message peut être plus haut, on juge ce qui est lu.
    if (entier && !entrees.some(deFef)) return null;
    i = entrees.length;
  }
  let avant = { quand: 0, appel: null };
  try {
    avant = JSON.parse(fs.readFileSync(derniereDemande(racine, session), 'utf8'));
  } catch {
    /* première demande */
  }
  // Action absente : partie avec la précédente seulement si rien n'a suivi le message qui porte celle-ci.
  const derniere = absente ? entrees.findLast((e) => ['assistant', 'user'].includes(e.type)) : entrees[i];
  const ensemble = avant.appel && derniere?.type === 'assistant' && entrees[porte(avant.appel)]?.message.id === derniere.message.id;
  const texte = (e) => horsCode(blocs(e).filter((b) => b.type === 'text').map((b) => b.text).join('\n'));
  const vraiTexte = (de, a) => entrees.slice(de, a).findLast((e) => e.type === 'assistant' && texte(e).length >= EXPLICATION);
  const nouvelle = (e) => ensemble || Date.parse(e.timestamp || '') > avant.quand;
  const fef = entrees.slice(0, i).findLastIndex(deFef);
  // Le texte d'avant son message compte seulement s'il vient de dire oui : « continue » après un bilan n'accepte rien.
  const motDe = (k) => {
    const c = entrees[k]?.message?.content ?? entrees[k]?.attachment?.prompt ?? '';
    return (typeof c === 'string' ? c : c.filter?.((b) => b.type === 'text').map((b) => b.text).join(' ') || '').trim();
  };
  const mot = motDe(fef);
  // Lignes « assistant » seulement : Claude Code recopie des actions déjà notées dans des lignes « api-request-blob ».
  const proche = (de, a = i, max = PROCHE) => entrees.slice(de, a).filter((e) => e.type === 'assistant').flatMap(blocs).filter((b) => b.type === 'tool_use').length <= max;
  let accordDe = fef;
  while (accordDe > 0 && faitReprendre(motDe(accordDe))) accordDe = entrees.slice(0, accordDe).findLastIndex(deFef);
  // « Lance la bêta » vaut pour une fenêtre : la suivante s'explique (Securo, n4).
  // De même pour un accord retrouvé derrière un « continue » : Fef a pu refuser la fenêtre entre les deux (Securo, N3).
  const accorde = accordDe !== -1 && proche(accordDe, i, PROCHE_ACCORD) ? motDe(accordDe) : null;
  const neuf = accorde !== null && nouvelle(entrees[accordDe]);
  if (accorde !== null && (((neuf || accordDe === fef) && accepteEnNommant(accorde, action)) || (neuf && lanceLaBeta(accorde, action)))) return true;
  const oui = mot.length < 200 && /(^|[^\p{L}])(oui|ok|d['’]accord|c['’]est bon|vas-y|allez|j['’]accepte|je valide|validé|go|fais-le|lance|lance-la|lance-le)(?!\p{L})/iu.test(mot) && !/(^|[^\p{L}])(non|pas|attends|stop)(?!\p{L})/iu.test(mot);
  const e = vraiTexte(fef + 1, i);
  if (e && nouvelle(e)) {
    if (proche(entrees.indexOf(e)) && (!accord || (DIT_REFUS.test(texte(e)) && DIT_CONSEIL.test(texte(e))))) return true;
  }
  // Il vient de dire oui à ce message : les mots exacts ne lui manquent plus, et un « oui à tout » vaut pour chaque demande.
  const accepte = fef > 0 && oui ? vraiTexte(0, fef) : null;
  const propose = (m) => !!m && PROPOSE.test(texte(m)) && proche(entrees.indexOf(m), fef) && proche(fef);
  if (propose(accepte)) return true;
  // Entre l'explication et son « j'accepte », Piloto a pu écrire un point d'étape (GMS-D, 2026-12-25, 14:08 et 16:04) :
  // l'explication compte encore, dans le même échange, si elle est complète et que sa fenêtre ne s'est pas déjà ouverte.
  const echange = accepte ? entrees.slice(0, fef).findLastIndex(deFef) + 1 : fef;
  const expliquee = entrees.slice(echange, Math.max(echange, fef)).findLast((m) => m.type === 'assistant' && explique(texte(m)));
  return propose(expliquee) && Date.parse(expliquee.timestamp || '') > avant.quand;
}

// « je sors », « je pars » : un départ seulement en fin de proposition, ou suivi d'une durée, d'un moment ou d'un repas.
const DUREE = '(?:une?|deux|trois|cinq|dix|quinze|vingt|trente|quelques|\\d+) ?(?:petite? |bonne |demi-)?(?:h(?: ?\\d+)?|heures?|min|minutes?|moments?|instants?|jours?|semaines?|journee|soiree|matinee)';
const FIN = `(?=\\s*$| (?:${DUREE}|maintenant|bientot|cet|cette|ce|jusqu\\w*|pendant|dormir|manger|dejeuner|diner|me coucher|au lit|en (?:reunion|cours|pause|rendez-vous)|pour (?:${DUREE}|la (?:nuit|journee|soiree))|a (?:plus|tout|tantot|ce soir))\\b)`;
const DEPARTS = [
  `je (?:vais |dois )?(?:m'absente[r]?|m'en (?:vais|aller)|sors|sortir|pars|partir|file|filer|dors|dormir|y aller|manger|dejeuner|diner|(?:me )?deconnecter?|te laisse(?: (?:travailler|bosser|avancer))?)${FIN}`,
  'je (?:vais |pars )(?:au lit|me coucher|en (?:reunion|cours|pause|rendez-vous))\\b', 'je me couche\\b', `je (?:suis|serai) absente?${FIN}`,
  `je (?:ne )?(?:suis|serai) (?:pas|plus) (?:la|present|disponible|devant l'ecran)${FIN}`,
  `je reviens (?:dans (?:${DUREE}|la (?:soiree|journee|matinee))|vers|demain|ce soir|plus tard|tout a l'heure|apres|a \\d+ ?h?)\\b(?! sur\\b)`,
  '(?:continue[rz]?|avance[rz]?|travaille[rz]?|poursui[st]) (?:[\\w-]+ ){0,3}sans moi\\b(?! mais\\b)',
  '^\\s*(?:et |allez |ok |bon |sur ce )*(?:bonne nuit|a demain|a ce soir|a plus tard|a plus|a tout a l\'heure)(?=\\s*$)',
  '^\\s*(?:et |allez |ok |bon |sur ce )*bonne nuit(?: a (?:tous|toi))?(?=\\s*$)',
].map((x) => new RegExp(x));
/** Avant ces mots, dans la même phrase : une condition ; dans la même proposition : une négation, ce qu'un autre croit. */
const SOUS_CONDITION = /\b(?:si|quand|lorsque|des que|au cas ou|avant que)\b/;
const PAS_UN_DEPART = /\b(?:pas|ne|jamais|pourquoi|est-ce que|(?:tu|il|kit|me|garde-fou) croi\w*)\b|\bn'/;
/**
 * Fef annonce-t-il qu'il s'absente ? Dans le doute, non : il est là, et une fenêtre l'attend. « Si je m'absente… », « je
 * ne pars pas », « je pars du principe que… », « je sors la version », un texte entre guillemets n'annoncent rien.
 */
export function ditSonAbsence(message) {
  const dit = simple(message).replace(/«[^»]*»|"[^"]*"|“[^”]*”|`[^`]*`/g, ' ');
  if (/\bje suis (?:la|present|revenu|de retour)\b/.test(dit)) return false;
  return (dit.match(/[^.;!?\n]+[?]?/g) || []).some((phrase) => {
    if (phrase.endsWith('?')) return false;
    let avant = '';
    return phrase.split(',').some((p) => {
      const part = DEPARTS.some((re) => {
        const m = re.exec(p);
        return !!m && !PAS_UN_DEPART.test(p.slice(0, m.index)) && !SOUS_CONDITION.test(avant + p.slice(0, m.index));
      });
      avant += `${p},`;
      return part;
    });
  });
}

/** Fef a-t-il dit, dans son dernier message, qu'il s'absentait d'un run lancé ? Rend les minutes depuis, ou null. Son silence ne dit rien. */
export function absence(racine, transcription) {
  if (!runLance(racine)) return null;
  const d = dernierDeFef(transcription);
  if (!d || !ditSonAbsence(d.texte)) return null;
  const m = (Date.now() - d.quand) / 60000;
  return depuisAccord(racine) < m ? null : Math.round(m); // il a cliqué depuis : il est revenu
}

/** Rien de Fef depuis dix minutes, dans un run lancé : une « réponse » que Piloto lui prêterait est à vérifier. Ne dit pas qu'il est absent. */
export function silencieux(racine, transcription) {
  if (!runLance(racine)) return false;
  const m = minutesDepuisFef(transcription);
  return m !== null && Math.min(m, depuisAccord(racine)) > 10;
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
  return `${raison} Fef est absent (il l'a dit il y a ${minutes} min) : demande notée ${q.id}. ${SUITE}, puis relance la commande : la question lui sera posée.`;
}

/** Question à choix, Fef absent : chaque question est mise en file, avec ses options et le choix conseillé. */
export function questionsEnFile(racine, minutes, entree) {
  const ids = (Array.isArray(entree?.questions) ? entree.questions : []).map((q) => {
    const options = (q.options || []).map((o) => String(o.label || ''));
    const conseil = options.find((o) => /\((recommended|recommandé)\)/i.test(o));
    return mettreEnFile(racine, { type: 'question', texte: q.question, options: options.map((o) => o.replace(/\s*\((recommended|recommandé)\)\s*$/i, '')), conseil: conseil?.replace(/\s*\((recommended|recommandé)\)\s*$/i, '') }).id;
  });
  return `Fef est absent (il l'a dit il y a ${minutes} min) : ${ids.join(', ') || 'question'} en file, seul ce qui en dépend attend. ${SUITE}. Si le choix se défait à peu de frais, repose-le par « node outils/questions.mjs ajouter … --cout faible », puis « decider ».`;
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
  if (exigencesAttendues(racine, ajoutes(racine, ids.join(','))).length) return false; // Fef voit qu'il attend ses exigences (Securo, n3)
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
