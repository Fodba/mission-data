// Sécurité ajustée au projet (demandes de Fef, 2026-12-23 : « Il y a différents niveaux de sécurité acceptables
// selon le projet », « je ne suis pas expert en sécurité »). Fef décrit le projet en cinq réponses, le kit
// conseille une sévérité et dit ce qu'elle accepte ; Fef décide.
//
// Tout est dans la clé `securite` de configuration/harnais.json, protégée par le garde-fou, et ne change que par
// « outils/revue.mjs securite » (accord de Fef). Sans cette clé, le projet date d'avant : il garde son « Niveau
// de sécurité » (aucun, léger, complet) et exactement son comportement, jusqu'à la réponse de Fef.

import fs from 'node:fs';
import path from 'node:path';
import { masquer } from './garde-commun.mjs';
import { correspond, estFait, etatHarnais, git, lireFiches, lireHarnais, ticketsDuPlan, toursDe } from './harnais.mjs';
import { afficher, citees, exigencesSecurite, exigencesTestees } from './harnais-exigences.mjs';

/** Questions du lancement ; `prudente` : réponse prise quand Fef ne sait pas. */
export const QUESTIONS = {
  usage: { question: "Qui l'utilise ?", choix: { moi: 'moi seul', proches: 'des proches ou des collègues', clients: 'des clients', public: 'le public' }, prudente: 'clients' },
  internet: { question: "Peut-on l'atteindre depuis Internet ?", choix: { non: 'non', oui: 'oui' }, prudente: 'oui' },
  apports: { question: "Ouvre-t-il des fichiers, ou exécute-t-il du code, venus d'ailleurs ?", choix: { non: 'non', fichiers: 'des fichiers', code: 'du code' }, prudente: 'code' },
  garde: { question: 'Que garde-t-il ?', choix: { rien: 'rien de sensible', secrets: 'des mots de passe ou des clés', personnes: 'des données sur des personnes', argent: "de l'argent" }, prudente: 'personnes' },
  perte: { question: 'Au pire, que perd-on ?', choix: { temps: 'un peu de temps', travail: 'mon travail ou mes fichiers', client: "la confiance d'un client", autrui: "l'argent ou les données d'autrui" }, prudente: 'travail' },
};
export const SEVERITES = ['aucune', 'essentielle', 'équilibrée', 'stricte'];
/** Ce qui se passe, et qui peut le provoquer, dans ce projet. */
export const CLASSES = ['grave', 'courant', 'rare'];

/** Valeurs admises, de la moins à la plus exigeante. */
const ECHELLES = {
  revue: ['jamais', 'attention', 'sensibles', 'code'],
  corriger: CLASSES,
  audit: ['non', 'court', 'oui'],
  audit_perime: ['sensibles', 'code'],
  majeur_beta: ['question', 'refus'],
};
/** tours : tours de revue de sécurité avant de n'exiger que les graves (0 = sans limite). exigences_max : null = sans limite. */
const PREREGLAGES = {
  aucune: { revue: 'jamais', corriger: 'grave', tours: 0, audit: 'non', audit_perime: 'sensibles', majeur_beta: 'question', exigences_max: 0 },
  essentielle: { revue: 'attention', corriger: 'grave', tours: 1, audit: 'court', audit_perime: 'sensibles', majeur_beta: 'question', exigences_max: 8 },
  équilibrée: { revue: 'sensibles', corriger: 'courant', tours: 2, audit: 'oui', audit_perime: 'sensibles', majeur_beta: 'question', exigences_max: 15 },
  stricte: { revue: 'code', corriger: 'rare', tours: 0, audit: 'oui', audit_perime: 'code', majeur_beta: 'refus', exigences_max: null },
};
/** Ce que chaque sévérité accepte et coûte, pour quelqu'un qui ne connaît pas la sécurité. */
const EN_CLAIR = {
  aucune: { accepte: "tout : personne ne vérifie, même un défaut qui détruirait des fichiers", coute: 'rien' },
  essentielle: { accepte: "des pannes et des gênes, notées et pas corrigées tout de suite ; tout ce qui peut détruire ou voler des données, exposer un secret ou donner accès à la machine reste corrigé", coute: "une analyse d'une page, une relecture des points d'attention, un audit court avant chaque bêta" },
  équilibrée: { accepte: 'des attaques qui demandent un attaquant décidé, notées ; le reste est corrigé', coute: 'une analyse de trois pages, une relecture de chaque ticket sensible (deux tours au plus, sauf défaut grave), un audit' },
  stricte: { accepte: 'seulement ce que tu inscris toi-même comme risque accepté', coute: 'une relecture de tous les tickets qui ont du code, un audit refait à chaque changement de code' },
};
const RELIT = { jamais: 'aucun ticket', attention: "les points d'attention", sensibles: 'les tickets sensibles', code: 'tous les tickets qui ont du code' };

const sansAccent = (t) => String(t).trim().toLowerCase().normalize('NFD').replace(/\p{M}/gu, '');
/** Sévérité écrite avec ou sans accent, ou null. */
export const lireSeverite = (t) => SEVERITES.find((s) => sansAccent(s) === sansAccent(t)) || null;
/** Niveaux d'avant le 2026-12-23, que ClaudeUI envoie encore à la création et à la greffe. */
const NIVEAUX_AVANT = { complet: 'équilibrée', leger: 'essentielle', aucun: 'aucune' };
export const severiteDeNiveau = (t) => NIVEAUX_AVANT[sansAccent(t)] || null;

// ---------------------------------------------------------------------------
// Conseil
// ---------------------------------------------------------------------------

/** Réponses d'une question : « secrets+personnes » en porte deux (demande de Fef, 2026-12-24 : une seule perdait l'autre). */
const valeurs = (v) => String(v ?? '').split('+').filter(Boolean);
/** Réponses qui ne se combinent pas : elles disent « rien d'autre ». */
const SEULES = ['inconnu', 'non', 'rien'];
/** Vérifie les réponses à une question ; les rend dans l'ordre des choix, sans doublon. */
export function lireChoix(k, l) {
  const choix = Object.keys(QUESTIONS[k].choix);
  if (!l.length || l.some((v) => v !== 'inconnu' && !choix.includes(v))) throw new Error(`${k} attend : ${choix.join(', ')} ou inconnu`);
  const unes = [...new Set(l)];
  if (unes.length > 1 && (k === 'internet' || unes.some((v) => SEULES.includes(v)))) throw new Error(k === 'internet' ? 'internet : une seule réponse, oui ou non' : `${k} : « ${unes.find((v) => SEULES.includes(v))} » va seule, sans autre réponse`);
  return unes.sort((a, b) => choix.indexOf(a) - choix.indexOf(b)).join('+');
}

/** « usage=moi, garde=secrets+personnes » ou un objet → réponses vérifiées ; une réponse absente vaut « inconnu ». */
export function lireReponses(entree) {
  const paires = typeof entree === 'string' ? entree.split(',').filter((p) => p.trim()).map((p) => p.split('=').map((y) => y.trim())) : Object.entries(entree || {});
  const r = {};
  for (const [k, v] of paires) {
    if (!Object.hasOwn(QUESTIONS, k)) throw new Error(`réponse inconnue « ${k} » : ${Object.keys(QUESTIONS).join(', ')}`);
    r[k] = lireChoix(k, (Array.isArray(v) ? v : String(v ?? '').split('+')).map((x) => String(x).trim()));
  }
  return Object.fromEntries(Object.keys(QUESTIONS).map((k) => [k, r[k] || 'inconnu']));
}

/** Sévérité conseillée, et pourquoi : la réponse la plus exigeante l'emporte. */
export function conseiller(reponses) {
  const inconnues = Object.keys(QUESTIONS).filter((k) => reponses[k] === 'inconnu');
  if (inconnues.length === Object.keys(QUESTIONS).length) return { severite: 'équilibrée', raisons: ['Aucune réponse : sévérité moyenne, à revoir dès que le projet se précise'] };
  const r = Object.fromEntries(Object.entries(QUESTIONS).map(([k, q]) => [k, reponses[k] === 'inconnu' ? q.prudente : reponses[k]]));
  const dire = (k) => `${QUESTIONS[k].question} ${valeurs(r[k]).map((v) => QUESTIONS[k].choix[v]).join(', ')}`;
  const a = (k, v) => valeurs(r[k]).includes(v);
  const pasMoi = valeurs(r.usage).some((v) => v !== 'moi');
  const regles = [
    ['stricte', [a('usage', 'public') && 'usage', a('internet', 'oui') && 'internet', (a('garde', 'argent') || (a('garde', 'personnes') && pasMoi)) && 'garde', a('perte', 'autrui') && 'perte']],
    ['équilibrée', [pasMoi && 'usage', a('garde', 'personnes') && 'garde', a('perte', 'client') && 'perte']],
    ['essentielle', [!a('apports', 'non') && 'apports', a('garde', 'secrets') && 'garde', a('perte', 'travail') && 'perte']],
    ['aucune', ['usage']],
  ];
  const [severite, causes] = regles.map(([s, l]) => [s, l.filter(Boolean)]).find(([, l]) => l.length);
  return { severite, raisons: [...causes.map(dire), ...inconnues.map((k) => `${QUESTIONS[k].question} Pas de réponse : la plus prudente est prise, à revoir`)] };
}

/** Points d'attention tirés des réponses ; `fichiers: null` = à régler par Piloto quand le code existe. */
const attentionDe = (r) => [['apports', 'code', "exécution de code venu d'ailleurs"], ['apports', 'fichiers', "ouverture de fichiers venus d'ailleurs"], ['garde', 'secrets', 'mots de passe et clés'], ['garde', 'personnes', 'données sur des personnes']].map(([k, v, nom]) => valeurs(r?.[k]).includes(v) && nom).filter(Boolean).map((nom) => ({ nom, fichiers: null }));

export const texteQuestions = () => [...Object.entries(QUESTIONS).map(([k, q]) => `  ${q.question}\n      ${Object.entries(q.choix).map(([v, t]) => (v === t ? `${k}=${v}` : `${k}=${v} (${t})`)).join(' · ')}`), '  Plusieurs réponses à la fois, sauf pour Internet : garde=secrets+personnes. « non », « rien » et « inconnu » vont seules.'];
export function texteConseil(reponses) {
  const c = conseiller(reponses);
  const ligne = (s) => `  ${s} : ${EN_CLAIR[s].accepte}.`;
  return [`Sévérité conseillée : ${c.severite}`, ...c.raisons.map((x) => `  - ${x}`), `Ce que tu acceptes : ${EN_CLAIR[c.severite].accepte}.`, `Ce que ça coûte : ${EN_CLAIR[c.severite].coute}.`, 'Les autres choix, et ce que chacun accepte :', ...SEVERITES.filter((s) => s !== c.severite).map(ligne)];
}

/** Une sévérité en une ligne, pour un récapitulatif. */
export const resumeSeverite = (s) => `${s} (Securo relit ${RELIT[PREREGLAGES[s].revue]}, audit avant une bêta : ${PREREGLAGES[s].audit})`;

/** Valeur de `securite` pour un projet neuf ou greffé. */
export function creerSecurite({ severite, reponses = null, date }) {
  const r = reponses && lireReponses(reponses);
  return { severite: severite || (r ? conseiller(r).severite : 'équilibrée'), reponses: r, reglages: {}, attention: attentionDe(r), risques: [], historique: [{ quand: date, raison: 'lancement' }] };
}

// ---------------------------------------------------------------------------
// Réglages en vigueur
// ---------------------------------------------------------------------------

function verifierReglages(r) {
  for (const [k, v] of Object.entries(r)) {
    if (Object.hasOwn(ECHELLES, k)) {
      if (!ECHELLES[k].includes(v)) throw new Error(`réglage de sécurité « ${k} » : ${ECHELLES[k].join(', ')}`);
    } else if (k === 'tours' || k === 'exigences_max') {
      if (!(Number.isInteger(v) && v >= 0) && !(k === 'exigences_max' && v === null)) throw new Error(`réglage de sécurité « ${k} » : un nombre entier${k === 'tours' ? ', 0 = sans limite' : ', null = sans limite'}`);
    } else throw new Error(`réglage de sécurité inconnu « ${k} » : ${[...Object.keys(ECHELLES), 'tours', 'exigences_max'].join(', ')}`);
  }
  return r;
}
const effectifs = (s) => ({ ...PREREGLAGES[s.severite], ...s.reglages });

const LIGNE_NIVEAU = /^\|\s*Niveau de sécurité\s*\|([^|]*)\|/m;
export const LIGNE_SEVERITE = /^\|\s*Sévérité de sécurité\s*\|([^|]*)\|/m;
const lireProjet = (racine) => fs.readFileSync(path.join(racine, 'configuration', 'projet.md'), 'utf8');
/** Niveau écrit dans projet.md par un kit d'avant, ou null s'il est illisible. */
export function niveauEcrit(racine) {
  const n = (LIGNE_NIVEAU.exec(lireProjet(racine))?.[1] || '').replace(/[*`]/g, '').trim().toLowerCase();
  return ['aucun', 'léger', 'complet'].includes(n) ? n : null;
}
const fichierNiveau = (racine) => path.join(etatHarnais(racine), 'niveau-securite');

/**
 * Projet d'avant : retient son niveau, une fois, à la première commande vue par le garde-fou. Pourquoi : « seul Fef
 * le change » n'était qu'une consigne, Piloto pouvait écrire « aucun » dans projet.md et perdre l'audit de la bêta.
 */
export function retenirNiveau(racine) {
  try {
    const c = lireHarnais(racine);
    if (!c?.actif || c.securite || fs.existsSync(fichierNiveau(racine))) return;
    const n = niveauEcrit(racine);
    if (!n) return;
    fs.mkdirSync(etatHarnais(racine), { recursive: true });
    fs.writeFileSync(fichierNiveau(racine), n);
  } catch {
    /* réglage illisible : les barrières le diront ; ici, il doit rester réparable */
  }
}

/** Réglages de sécurité en vigueur. Un réglage illisible lève une erreur : on échoue fermé. */
export function reglagesSecurite(racine) {
  const s = lireHarnais(racine)?.securite;
  if (!s) {
    const niveau = fs.existsSync(fichierNiveau(racine)) ? fs.readFileSync(fichierNiveau(racine), 'utf8').trim() : niveauEcrit(racine);
    return { ancien: true, niveau, revue: niveau === 'complet' ? 'sensibles' : 'jamais', audit: niveau === 'aucun' ? 'non' : 'oui', audit_perime: 'sensibles', majeur_beta: 'question', attention: [], risques: [], historique: [], reponses: null };
  }
  if (!SEVERITES.includes(s.severite)) throw new Error(`configuration/harnais.json : sévérité de sécurité « ${s.severite} », attendue : ${SEVERITES.join(', ')}`);
  verifierReglages(s.reglages || {});
  const liste = (k) => (Array.isArray(s[k]) ? s[k] : []);
  return { ...effectifs({ ...s, reglages: s.reglages || {} }), ancien: false, severite: s.severite, ajustee: Object.keys(s.reglages || {}).length > 0, attention: liste('attention'), risques: liste('risques'), historique: liste('historique'), reponses: s.reponses || null };
}

export const motifsAttention = (s) => s.attention.flatMap((a) => a.fichiers || []);
/** Points d'attention dont les fichiers restent à régler (le code n'existait pas encore). */
export const attentionARegler = (s) => (['jamais', 'code'].includes(s.revue) ? [] : s.attention.filter((a) => !Array.isArray(a.fichiers)).map((a) => a.nom));

/** Colonne Sécurité du plan : « attention » désigne un ticket qui crée ou change un point d'attention. */
export const estAttention = (t) => /\battention\b/i.test(t['Sécurité'] || '');

/** Securo relit-il ce changement ? `marque` : marquages du plan pour les tickets de la branche. */
export function securoRelit(s, c, touches, code, marque) {
  if (s.revue === 'jamais') return false;
  if (s.revue === 'code') return code;
  const touche = (motifs) => touches.some((f) => correspond(f, motifs || []));
  if (touche(motifsAttention(s)) || marque.attention) return true;
  return s.revue === 'sensibles' && (touche(c.sensibles) || marque.sensible);
}

/**
 * Défaut de sécurité classé → gravité appliquée par le harnais. `tours` : tours de sécurité déjà rendus sur ce
 * ticket ; au-delà de la limite, seuls les graves arrêtent encore le travail. Un grave se corrige toujours.
 */
export function graviteDe(classe, s, tours = 0) {
  if (classe === 'grave') return 'bloquant';
  const jusqua = s.tours && tours >= s.tours ? 'grave' : s.corriger;
  return CLASSES.indexOf(classe) <= CLASSES.indexOf(jusqua) ? 'majeur' : 'mineur';
}

// ---------------------------------------------------------------------------
// Changer
// ---------------------------------------------------------------------------

const dit = (t) => typeof t === 'string' && t.trim();
const unaLigne = (t) => masquer(String(t)).replace(/\s+/g, ' ').replace(/\|/g, '/').trim().slice(0, 300);
const ECHEANCE = /^(v\d+\.\d+\.\d+|\d{4}-\d{2}-\d{2})$/;

/**
 * Applique une demande à la valeur actuelle de `securite` (ou à un projet d'avant : { ancien, niveau }) sans rien
 * écrire. Rend la nouvelle valeur, les lignes montrées à Fef, et `allege` : une exigence au moins a baissé.
 */
export function preparerChangement(actuel, demande, quand = new Date().toISOString()) {
  const inconnues = Object.keys(demande || {}).filter((k) => !['reponses', 'severite', 'reglages', 'attention', 'accepter', 'retirer', 'raison'].includes(k));
  if (inconnues.length) throw new Error(`demande : champ inconnu ${inconnues.join(', ')}`);
  if (!dit(demande?.raison)) throw new Error('demande : « raison » est obligatoire');
  const ancien = actuel.ancien ? actuel : null;
  const de = ancien ? null : actuel;
  const reponses = demande.reponses ? lireReponses(demande.reponses) : (de?.reponses ?? null);
  const severite = demande.severite === undefined ? (de?.severite ?? (demande.reponses ? conseiller(reponses).severite : null)) : lireSeverite(demande.severite);
  if (!severite) throw new Error(`demande : « severite » attend ${SEVERITES.join(', ')}`);
  const change = severite !== de?.severite;
  const reglages = change ? {} : { ...de?.reglages };
  for (const [k, v] of Object.entries(demande.reglages || {})) {
    if (v === null && k !== 'exigences_max') delete reglages[k];
    else reglages[k] = v;
  }
  verifierReglages(reglages);
  // Un accord porte sur une seule chose (Mission Data, 2026-12-24 : niveau et risque acceptés d'un seul clic).
  if (demande.accepter?.length && (change || Object.keys(demande.reglages || {}).length || demande.attention || demande.reponses)) throw new Error('demande : fais deux demandes, l\'une après l\'autre, chacune expliquée à Fef. D\'abord la sévérité, ses réglages, les réponses ou les points d\'attention (sans « accepter »), puis le risque à accepter, seul avec sa raison');
  const points = demande.attention ?? (de?.attention?.length ? de.attention : attentionDe(reponses));
  if (!Array.isArray(points) || points.some((a) => !dit(a?.nom) || !(a.fichiers === null || (Array.isArray(a.fichiers) && a.fichiers.length && a.fichiers.every(dit))))) throw new Error('demande : « attention » attend une liste de { "nom", "fichiers": ["motif"] }');
  const attention = points.map((a) => ({ nom: unaLigne(a.nom), fichiers: a.fichiers }));
  const retires = demande.retirer || [];
  const risques = (de?.risques || []).filter((r) => !retires.includes(r.id));
  const inconnu = retires.find((id) => !(de?.risques || []).some((r) => r.id === id));
  if (inconnu) throw new Error(`demande : risque ${inconnu} inconnu`);
  // Un numéro retiré ne resert pas : des rapports le citent.
  let numero = Math.max(0, de?.dernier_risque || 0, ...(de?.risques || []).map((r) => Number(r.id.slice(3))));
  const ajoutes = (demande.accepter || []).map((r) => {
    for (const k of ['quoi', 'pourquoi']) if (!dit(r?.[k])) throw new Error(`demande : un risque accepté attend « ${k} »`);
    if (r.classe === 'grave') throw new Error('demande : un défaut grave (données détruites ou volées, secret exposé, accès à la machine) ne s\'accepte pas, il se corrige');
    if (!['courant', 'rare'].includes(r.classe)) throw new Error('demande : « classe » d\'un risque accepté : courant ou rare');
    if (r.jusqua && !ECHEANCE.test(r.jusqua)) throw new Error('demande : « jusqua » attend une version (v1.2.0) ou une date (AAAA-MM-JJ)');
    const exigence = r.exigence ? citees(r.exigence)[0] : null;
    if (r.exigence && !/^R-SEC-/.test(exigence || '')) throw new Error('demande : « exigence » d\'un risque accepté attend un identifiant R-SEC-…');
    return { id: `RA-${String(++numero).padStart(2, '0')}`, quoi: unaLigne(r.quoi), pourquoi: unaLigne(r.pourquoi), classe: r.classe, ...(exigence ? { exigence } : {}), jusqua: r.jusqua || null, quand };
  });

  const avant = ancien ? { revue: ancien.revue, audit: ancien.audit, audit_perime: ancien.audit_perime, majeur_beta: ancien.majeur_beta, ...(ancien.audit === 'non' ? {} : { corriger: 'rare' }) } : effectifs(de);
  const apres = effectifs({ severite, reglages });
  const baisses = Object.keys(ECHELLES).filter((k) => k in avant && ECHELLES[k].indexOf(apres[k]) < ECHELLES[k].indexOf(avant[k]));
  // Un motif qui n'est plus dans aucun point : à « essentielle », Securo ne relit que ces fichiers. Un point renommé,
  // ou un fichier nommé en entier que prend un motif plus large, ne perd rien (revue de Securo, n1).
  const suivis = attention.flatMap((x) => x.fichiers || []);
  const quittes = (de?.attention || []).flatMap((a) => {
    if (!a.fichiers) return attention.some((x) => sansAccent(x.nom) === sansAccent(a.nom)) ? [] : [a.nom];
    const partis = a.fichiers.filter((f) => !suivis.includes(f) && (/[*?{]/.test(f) || !correspond(f, suivis)));
    return partis.length ? [`${a.nom} : ${partis.join(', ')}`] : [];
  });
  const infini = (n) => n || Infinity; // 0 = sans limite
  const moinsDeTours = 'tours' in avant && avant.revue !== 'jamais' && infini(apres.tours) < infini(avant.tours);
  const allege = baisses.length > 0 || moinsDeTours || (quittes.length > 0 && apres.revue !== 'code');
  const perdus = change && de ? Object.keys(de.reglages || {}).filter((k) => !(k in reglages)) : [];
  const lignes = [
    ...(change ? [`${ancien ? `niveau « ${ancien.niveau} »` : de.severite} → ${severite}. Tu acceptes : ${EN_CLAIR[severite].accepte}.`] : [`sévérité inchangée (${severite})`]),
    ...(demande.reponses ? [`réponses : ${Object.entries(reponses).map(([k, v]) => `${k}=${v}`).join(', ')}${conseiller(reponses).severite === severite ? '' : ` (le kit conseillait ${conseiller(reponses).severite})`}`] : []),
    ...(avant.revue === apres.revue ? [] : [ECHELLES.revue.indexOf(apres.revue) < ECHELLES.revue.indexOf(avant.revue) ? `Securo relisait ${RELIT[avant.revue]}, il ne relit plus que : ${RELIT[apres.revue]}` : `Securo relira ${RELIT[apres.revue]}`]),
    ...(avant.audit === apres.audit ? [] : [`audit avant une bêta : ${avant.audit} → ${apres.audit}`]),
    ...(Object.keys(reglages).length ? [`ajustements : ${Object.entries(reglages).map(([k, v]) => `${k} = ${v}`).join(', ')}`] : []),
    ...(perdus.length ? [`ajustements d'avant abandonnés : ${perdus.join(', ')}`] : []),
    ...(demande.attention || (change && attention.length) ? [`points d'attention : ${attention.map((a) => `${a.nom} (${a.fichiers ? a.fichiers.join(', ') : 'fichiers à régler'})`).join(' ; ') || 'aucun'}`] : []),
    ...(quittes.length ? [`n'est plus un point d'attention, Securo ne le relira plus à ce titre : ${quittes.join(' ; ')}`] : []),
    ...(moinsDeTours ? [`tours de sécurité avant de n'exiger que le grave : ${avant.tours || 'sans limite'} → ${apres.tours}`] : []),
    ...ajoutes.map((r) => `risque accepté ${r.id}, ${r.classe} : ${r.quoi} (${r.pourquoi}${r.exigence ? ` ; ${afficher(r.exigence)} ne sera pas construite` : ''}${r.jusqua ? ` ; jusqu'à ${r.jusqua}` : ''})`),
    ...retires.map((id) => `risque ${id} : plus accepté`),
    `raison : ${unaLigne(demande.raison)}`,
  ];
  const historique = [...(de?.historique || []), { quand, de: ancien ? `niveau ${ancien.niveau}` : de.severite, vers: severite, ...(allege ? { allege } : {}), raison: unaLigne(demande.raison) }];
  return { apres: { severite, reponses, reglages, attention, risques: [...risques, ...ajoutes], dernier_risque: numero, historique }, lignes, allege };
}

/** Demande de Piloto (fichier JSON de .tmp/) et changement qu'elle produirait. */
export function lireDemande(racine, fichier) {
  const p = path.resolve(racine, fichier || '');
  if (!fichier || !p.startsWith(path.join(racine, '.tmp') + path.sep)) throw new Error('--fichier attend un fichier JSON de .tmp/');
  let d;
  try {
    d = JSON.parse(fs.readFileSync(p, 'utf8'));
  } catch (e) {
    throw new Error(`demande illisible : ${e.message}`);
  }
  const s = lireHarnais(racine)?.securite;
  const c = preparerChangement(s || reglagesSecurite(racine), d);
  // On n'abandonne que ce qui n'est pas construit : une protection déjà prouvée reste (projets existants).
  const demandees = (Array.isArray(d.accepter) ? d.accepter : []).flatMap((r) => citees(r.exigence));
  if (demandees.length) {
    const [definies, testees] = [exigencesSecurite(racine), exigencesTestees(racine)];
    for (const id of demandees) {
      if (!definies.has(id)) throw new Error(`demande : ${afficher(id)} n'est pas définie dans docs/securite/menaces.md`);
      if (testees.has(id)) throw new Error(`demande : ${afficher(id)} est citée par un test, donc déjà construite : elle est gardée, il n'y a pas de risque à accepter`);
    }
  }
  return c;
}

/** Tickets pas faits qui citent chaque exigence. */
function ticketsCitant(racine) {
  const res = new Map();
  for (const t of ticketsDuPlan(racine).filter((y) => !estFait(y))) for (const id of citees(t.Exigences)) res.set(id, [...(res.get(id) || []), t.Id]);
  return res;
}

/**
 * Projet déjà commencé : ce qui est construit, ce qui reste, et quoi demander à Fef. N'écrit rien. Les tests font
 * foi : la colonne « état » de menaces.md n'était à jour dans aucun des trois projets examinés.
 */
export function etatDesLieux(racine, reponses) {
  const s = reglagesSecurite(racine);
  const [definies, testees, citant] = [exigencesSecurite(racine), exigencesTestees(racine), ticketsCitant(racine)];
  const acceptees = new Set(s.risques.map((r) => r.exigence));
  const restent = [...definies].filter(([id]) => !testees.has(id) && !acceptees.has(id));
  const exemple = { reponses: reponses || '…', attention: [{ nom: '…', fichiers: ['…'] }], raison: '…' };
  const risques = restent.slice(0, 1).map(([id]) => ({ quoi: '… (ce qui peut arriver, en langage courant)', pourquoi: '…', classe: 'rare', exigence: afficher(id) }));
  return [
    `En vigueur : ${s.ancien ? `niveau « ${s.niveau} »` : s.severite}. Rien ne change tant que Fef n'a pas répondu.`,
    `${definies.size} exigences de sécurité, ${[...definies.keys()].filter((id) => testees.has(id)).length} citées par un test : gardées telles quelles, avec leurs tests.`,
    ...(restent.length ? ['Sans test, à trier par Securo (à construire, ou risque à proposer à Fef) :', ...restent.map(([id, titre]) => `  ${afficher(id)} · ${titre.slice(0, 140)} · ${citant.get(id)?.join(', ') || 'aucun ticket ouvert'}`)] : ['Aucune exigence sans test : rien à trier.']),
    'Un test qui cite une exigence ne prouve pas qu\'elle est entièrement couverte : Securo regarde les cas douteux.',
    'Pour répondre aux cinq questions : README.md, docs/cdc.md, puis Fef pour ce que les documents ne disent pas.',
    `Première demande, la sévérité, à écrire dans .tmp/piloto/securite.json : ${JSON.stringify(exemple)}`,
    'Puis « revue.mjs securite --fichier … », ou « revue.mjs adopter … --fichier … » si le harnais n\'est pas encore en route.',
    ...(risques.length ? [`Ensuite, une demande à part pour les risques, par « revue.mjs securite --fichier … » : ${JSON.stringify({ accepter: risques, raison: '…' })}`] : []),
  ];
}

export const ligneAffichage = (severite) => `| Sévérité de sécurité | ${severite} (affichage ; en vigueur : \`configuration/harnais.json\`) |`;
/** Écrit la nouvelle valeur et l'affichage de projet.md. */
export function appliquerSecurite(racine, apres) {
  const f = path.join(racine, 'configuration', 'harnais.json');
  const md = path.join(racine, 'configuration', 'projet.md');
  const texte = lireProjet(racine);
  const motif = LIGNE_SEVERITE.test(texte) ? LIGNE_SEVERITE : LIGNE_NIVEAU;
  const ecrire = (cible, contenu) => {
    fs.writeFileSync(`${cible}.tmp`, contenu);
    fs.renameSync(`${cible}.tmp`, cible);
  };
  ecrire(f, `${JSON.stringify({ ...JSON.parse(fs.readFileSync(f, 'utf8')), securite: apres }, null, 2)}\n`);
  // La légende de l'ancien niveau n'a plus cours.
  ecrire(md, texte.replace(motif, () => ligneAffichage(apres.severite)).replace(/^Niveau de sécurité : .*$/m, () => LEGENDE));
}
export const LEGENDE = 'Sévérité de sécurité : ce que Securo exige sur ce projet (`configuration/phases.md`). Elle se change par `node outils/revue.mjs securite`, avec l\'accord de Fef ; modifier la ligne ci-dessus est sans effet.';

// ---------------------------------------------------------------------------
// Rappels
// ---------------------------------------------------------------------------

const nombres = (v) => (/^v(\d+)\.(\d+)\.(\d+)/.exec(v || '')?.slice(1) || []).map(Number);
const auMoins = (a, b) => {
  const [x, y] = [nombres(a), nombres(b)];
  const i = x.findIndex((n, k) => n !== y[k]);
  return x.length > 0 && y.length > 0 && (i === -1 || x[i] > y[i]);
};
/** Risques acceptés arrivés à échéance : date passée, ou version atteinte. */
export const risquesEchus = (s, version, jour = new Date().toISOString().slice(0, 10)) => s.risques.filter((r) => r.jusqua && (r.jusqua.startsWith('v') ? auMoins(version, r.jusqua) : r.jusqua < jour));

/** Ce que Fef doit savoir avant une bêta : sécurité allégée depuis la dernière, risques échus. */
export function questionsSecurite(racine, s, version) {
  if (s.ancien) return [];
  const derniere = Number((git(racine, 'for-each-ref', '--sort=-creatordate', '--count=1', '--format=%(creatordate:unix)', 'refs/tags/v*-beta.*') || '').trim() || 0) * 1000;
  const baisses = s.historique.filter((h) => h.allege && Date.parse(h.quand) > derniere);
  const h = baisses.at(-1);
  return [
    ...(h ? [`sécurité allégée depuis la dernière bêta (${h.de} → ${h.vers} : ${h.raison})`] : []),
    ...risquesEchus(s, version).map((r) => `risque accepté ${r.id} échu (${r.jusqua}) : ${r.quoi}`),
  ];
}

/** Rappel dans la question de livraison sur la branche principale. */
export function rappelLivraison(s) {
  if (s.ancien) return '';
  const usage = s.reponses?.usage && valeurs(s.reponses.usage).map((v) => QUESTIONS.usage.choix[v]).filter(Boolean).join(' et ');
  return `${usage ? ` Sécurité « ${s.severite} », réglée pour cet usage : ${usage}. S'il change (partage, mise en ligne), repasse les questions avant de livrer.` : ` Sécurité « ${s.severite} ».`}${s.risques.length ? ` Risques acceptés : ${s.risques.map((r) => `${r.id} ${r.quoi}`).join(' ; ').slice(0, 400)}.` : ''}`;
}

/** Lignes d'état. */
export function lignesSecurite(racine) {
  const s = reglagesSecurite(racine);
  if (s.ancien) {
    const ecrit = niveauEcrit(racine);
    return [
      `Sécurité : niveau « ${s.niveau || 'illisible'} », réglé avant la sévérité ajustable. Pour l'adapter au projet : node outils/revue.mjs conseil`,
      ...(ecrit !== s.niveau ? [`⚠ configuration/projet.md dit maintenant « ${ecrit || 'illisible'} » : sans effet, seul Fef change la sécurité (node outils/revue.mjs securite).`] : []),
    ];
  }
  const regler = attentionARegler(s);
  const allegees = s.risques.filter((r) => r.exigence);
  const citant = allegees.length ? ticketsCitant(racine) : new Map();
  return [
    `Sécurité : ${s.severite}${s.ajustee ? ', ajustée' : ''} · Securo relit ${RELIT[s.revue]} · audit avant une bêta : ${s.audit}`,
    ...(s.attention.length ? [`  Points d'attention : ${s.attention.map((a) => a.nom).join(' ; ')}`] : []),
    ...(regler.length ? [`  ⚠ fichiers à régler pour : ${regler.join(' ; ')} (securite.attention de configuration/harnais.json, accord de Fef)`] : []),
    ...s.risques.map((r) => `  Risque accepté ${r.id} : ${r.quoi}${r.jusqua ? ` (jusqu'à ${r.jusqua})` : ''}`),
    ...allegees.flatMap((r) => (citant.get(r.exigence) || []).map((id) => `  ⚠ ${id} cite encore ${afficher(r.exigence)}, acceptée comme risque ${r.id} : retire-la de ce ticket.`)),
  ];
}

/** Ce que la sécurité a coûté et trouvé, et un conseil quand les chiffres en donnent un. */
export function bilanSecurite(racine) {
  const tours = lireFiches(racine).flatMap(toursDe);
  const siens = tours.filter((t) => t.verdicts.securo);
  if (!siens.length) return [];
  const defauts = siens.flatMap((t) => t.verdicts.securo.defauts);
  const aCorriger = (l) => l.filter((d) => d.gravite !== 'mineur').length;
  const tous = aCorriger(tours.flatMap((t) => Object.values(t.verdicts).flatMap((v) => v.defauts)));
  const graves = defauts.filter((d) => (d.classe ? d.classe === 'grave' : d.gravite === 'bloquant'));
  const p = (n, un, des = `${un}s`) => `${n} ${n > 1 ? des : un}`;
  const res = [`Sécurité : ${p(siens.length, 'tour relu', 'tours relus')} par Securo, ${aCorriger(defauts)} de ses défauts sur ${tous} à corriger en tout, ${p(graves.length, 'défaut grave', 'défauts graves')}.`];
  const s = reglagesSecurite(racine);
  if (s.ancien) return res;
  const motifs = motifsAttention(s);
  const ailleurs = [...new Set(graves.map((d) => d.fichier.replace(/[:\s].*$/, '')).filter((f) => !correspond(f, motifs)))];
  if (ailleurs.length) res.push(`  Conseil : défaut grave trouvé hors des points d'attention (${ailleurs.slice(0, 3).join(', ')}) : en ajouter un, ou relever la sévérité.`);
  else if (siens.length >= 5 && !graves.length && SEVERITES.indexOf(s.severite) > 1) res.push('  Conseil : beaucoup de relectures, aucun défaut grave : une sévérité plus basse, ou des réglages allégés, suffiraient peut-être. À Fef de décider.');
  return res;
}
