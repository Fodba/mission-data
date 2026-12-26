// Preuves de recette (demande de Fef, 2026-12-23) : sans sa validation, la livraison s'arrête à une bêta, et
// c'est sur elle qu'il juge. Elle ne se tague donc qu'avec quatre preuves, portées par le code tagué :
//   suite     : la suite complète, lancée par outils/revue.mjs, verte ; tout changement de code l'annule ;
//   captures  : les écrans jugés par Grapho ; un changement de l'interface (motifs `interface`) l'annule ;
//   audit     : l'audit de Securo, selon la sévérité du projet (harnais-securite.mjs) ; un changement d'un fichier
//               sensible l'annule, ou de tout code à la sévérité « stricte » ;
//   guides    : les documents de l'utilisateur, relus en entier par Testo ; un changement de l'un d'eux ou de
//               l'interface l'annule (harnais-documents.mjs). Demandés une fois un ticket ouvert avec la règle.
// Un défaut bloquant refuse la bêta ; un majeur connu demande l'accord de Fef (dans les guides : à corriger aussi). Fiche : journaux/harnais/recette.json.

import fs from 'node:fs';
import path from 'node:path';
import { masquer } from './garde-commun.mjs';
import { CAUSES, GRAVITES, avecVerrou, correspond, ecrireFiche, fichiersEntre, fichiersSous, git, horsRevueRefuses, lireFiche, lireFiches, lireHarnais } from './harnais.mjs';
import { defautDuReglage, reglageDocuments } from './harnais-documents.mjs';
import { oubliesSuite, texteOublies } from './harnais-suite.mjs';
import { CLASSES, SEVERITES, graviteDe, motifsAttention, questionsSecurite, reglagesSecurite } from './harnais-securite.mjs';

export const FICHE = 'recette';
const TITRES = { suite: 'suite complète', captures: "captures de l'interface", audit: 'audit de Securo', guides: 'guides' };
const COMMANDES = {
  suite: 'node outils/revue.mjs suite --agent executo',
  captures: 'captures par Exécuto, puis jugement de Grapho',
  audit: 'audit de Securo sur la branche de développement',
  guides: 'Testo les relit en entier face au produit : revue.mjs guides',
};
const lignes = (t) => (t ? t.split(/\r?\n/).filter(Boolean) : []);
const extrait = (l) => `${l.slice(0, 3).join(', ')}${l.length > 3 ? '…' : ''}`;

/** Commandes de la suite complète, dans l'ordre : une chaîne, ou une liste jouée partie par partie. */
export const commandesSuite = (c) => [c.commande_suite].flat().filter((x) => typeof x === 'string' && x.trim());

/** Fichiers changés entre deux commits ; null si le premier n'existe plus (rien n'est alors prouvé). */
function changes(racine, de, vers) {
  if (!de || git(racine, 'cat-file', '-e', `${de}^{commit}`) === null) return null;
  return fichiersEntre(racine, de, vers, '--no-renames');
}
/**
 * Outils du kit : une mise à jour du kit ne change pas le produit, dont la suite reste valable (ClaudeUI, 2026-12-24).
 * Liste fermée : un outil du projet rangé dans outils/ compte toujours comme son code.
 */
const OUTILS_KIT = /^outils\/((attendre-fef|barre|branches|etat-run|grapho-codex|journal-global|lancer|memoire|modele-agent|modeles|questions|reglage-projet|reglages|releve-grapho|revue|veille-coordination|verifier-projet|worktree)\.mjs|variantes-grapho\.json)$/;
export const estOutilDuKit = (f) => OUTILS_KIT.test(f);

/** Code changé entre deux commits : ni documents, ni journaux, ni configuration (`hors_revue`), ni outils du kit. */
export function codeChange(racine, c, de, vers) {
  const l = changes(racine, de, vers);
  return l && horsRevueRefuses(c, l).filter((x) => !estOutilDuKit(x));
}

/**
 * Ce qui manque au commit `sha` pour être tagué bêta : { refus, questions, exception }. Chaque manque a une
 * clé, pour qu'une exception accordée par Fef ne couvre que ce qu'il a vu. `version` : tag demandé, pour les
 * risques acceptés jusqu'à une version.
 */
export function manquesRecette(racine, sha, version) {
  const c = lireHarnais(racine) || {};
  const securite = reglagesSecurite(racine);
  const f = lireFiche(racine, FICHE) || {};
  const refus = [];
  const questions = [];
  const manque = (type, quoi, texte) => refus.push({ cle: `${type}:${quoi}`, texte: `${TITRES[type]} ${texte}` });
  const absents = ['commande_suite', 'interface'].filter((k) => c[k] === null || c[k] === undefined);
  if (absents.length) refus.push({ cle: 'reglages', texte: `réglages absents de configuration/harnais.json (${absents.join(', ')}) : Piloto les remplit, avec l'accord de Fef` });

  const s = f.suite;
  if (!absents.includes('commande_suite')) {
    const code = s && codeChange(racine, c, s.commit, sha);
    if (!s) manque('suite', 'absente', `jamais lancée (${COMMANDES.suite})`);
    else if (JSON.stringify(s.commandes) !== JSON.stringify(commandesSuite(c))) manque('suite', 'absente', `à relancer, sa commande a changé (${COMMANDES.suite})`);
    else if (!code || code.length) manque('suite', 'absente', `à relancer, le code a changé depuis${code ? ` : ${extrait(code)}` : ''} (${COMMANDES.suite})`);
    else if (!s.ok) manque('suite', 'rouge', `${s.echecs ? 'rouge' : 'inachevée'}, ${s.faites.length} partie(s) verte(s) sur ${s.commandes.length} (${COMMANDES.suite})`);
    const oublies = oubliesSuite(racine, c, sha);
    if (oublies.length) manque('suite', `oublis:${oublies.join(',')}`, `incomplète : ${texteOublies(oublies)}`);
  }
  const jugement = (type, concerne) => {
    const j = f[type];
    const touches = j && changes(racine, j.commit, sha)?.filter(concerne);
    if (!j) return manque(type, 'absente', `: jamais jugé (${COMMANDES[type]})`);
    if (!touches || touches.length) return manque(type, 'absente', `: à refaire, changé depuis${touches ? ` : ${extrait(touches)}` : ''} (${COMMANDES[type]})`);
    // Audit fait avant les sévérités : au moins aussi exigeant qu'« équilibrée ».
    if (type === 'audit' && !securite.ancien && SEVERITES.indexOf(j.severite || 'équilibrée') < SEVERITES.indexOf(securite.severite)) return manque(type, `severite:${securite.severite}`, `: à refaire, sévérité relevée depuis (${j.severite || 'niveau d\'avant'} → ${securite.severite})`);
    const de = (g) => j.defauts.filter((d) => d.gravite === g);
    const citer = (l) => l.slice(0, 3).map((d) => `${d.fichier} : ${d.constat}`).join(' ; ').slice(0, 300);
    const [b, m] = [de('bloquant'), de('majeur')];
    if (b.length) manque(type, `bloquant:${j.quand}`, `: ${b.length} défaut${b.length > 1 ? 's' : ''} bloquant${b.length > 1 ? 's' : ''} (${citer(b)})`);
    else if (m.length) {
      const texte = `: ${m.length} défaut${m.length > 1 ? 's' : ''} majeur${m.length > 1 ? 's' : ''} (${citer(m)})`;
      if (type === 'audit' && securite.majeur_beta === 'refus') manque(type, `majeur:${j.quand}`, texte);
      else questions.push(`${TITRES[type]} ${texte}`);
    }
  };
  if (c.interface?.length) {
    // Motif mal écrit : aucun changement de l'interface ne serait vu.
    if (!lignes(git(racine, '-c', 'core.quotepath=off', 'ls-tree', '-r', '--name-only', sha)).some((x) => correspond(x, c.interface))) manque('captures', 'motif', ': le réglage « interface » de configuration/harnais.json ne désigne aucun fichier');
    else jugement('captures', (x) => correspond(x, c.interface));
  }
  if (defautDuReglage(c)) refus.push({ cle: 'documents', texte: `${defautDuReglage(c)} ; Piloto le corrige, avec l'accord de Fef` });
  const guides = reglageDocuments(c)?.guides || [];
  if (guides.length && lireFiches(racine).some((x) => x.documents_exiges)) {
    const nom = `(${extrait(guides)})`;
    // Une exception de Fef vaut pour les guides tels qu'ils étaient : leur contenu est dans la clé (Securo, m6).
    const texte = lignes(git(racine, '-c', 'core.quotepath=off', 'ls-tree', '-r', sha)).filter((x) => correspond(x.split('\t')[1], guides)).map((x) => x.split(/\s/)[2].slice(0, 12)).join('-');
    const j = f.guides;
    const touches = j && changes(racine, j.commit, sha)?.filter((x) => correspond(x, guides) || (c.interface?.length ? correspond(x, c.interface) : horsRevueRefuses(c, [x]).length > 0 && !estOutilDuKit(x)));
    if (!j) manque('guides', `absente:${texte}`, `${nom} : jamais relus (${COMMANDES.guides})`);
    else if (!touches || touches.length) manque('guides', `absente:${texte}`, `${nom} : à relire, changé depuis${touches ? ` : ${extrait(touches)}` : ''} (${COMMANDES.guides})`);
    else {
      const g = j.defauts.filter((d) => d.gravite !== 'mineur');
      if (g.length) manque('guides', `defauts:${j.quand}`, `${nom} : ${g.length} à corriger (${g.slice(0, 3).map((d) => `${d.fichier} : ${d.constat}`).join(' ; ').slice(0, 300)})`);
    }
  }
  // Aucun motif sensible déclaré : tout changement de code compte.
  const motifs = securite.audit_perime === 'code' ? [] : [...(c.sensibles || []), ...motifsAttention(securite)];
  if (securite.audit !== 'non') jugement('audit', (x) => (motifs.length ? correspond(x, motifs) : horsRevueRefuses(c, [x]).length > 0));
  questions.push(...questionsSecurite(racine, securite, version));
  if (f.integrite === 'sans-copie') questions.push('la fiche de recette n\'a plus de copie de contrôle (dossier temporaire vidé)');
  const exception = (f.exceptions || []).findLast((e) => codeChange(racine, c, e.commit, sha)?.length === 0) || null;
  return { refus: exception ? refus.filter((r) => !exception.cles.includes(r.cle)) : refus, questions, exception };
}
export const texteManques = (m) => [...m.refus.map((r) => r.texte), ...m.questions].join(' · ');

/** Lignes d'état pour revue.mjs et etat-run.mjs. */
export function lignesRecette(racine, sha) {
  const m = manquesRecette(racine, sha);
  const f = lireFiche(racine, FICHE);
  return [
    m.refus.length ? 'Recette, il manque pour taguer une bêta :' : `Recette : ${m.questions.length ? 'bêta possible avec l\'accord de Fef' : 'tout est prouvé, la bêta peut être taguée'}.`,
    ...m.refus.map((r) => `  - ${r.texte}`),
    ...m.questions.map((q) => `  - à dire à Fef : ${q}`),
    ...(m.exception ? [`  - exception accordée par Fef : ${m.exception.raison}`] : []),
    ...(f?.suite?.echecs ? [`  - suite : ${f.suite.echecs} passage(s) rouge(s) avant l'état actuel`] : []),
  ];
}

// ---------------------------------------------------------------------------
// Défauts : même forme pour les revues de tickets et pour la recette
// ---------------------------------------------------------------------------

/**
 * Défauts d'un verdict, vérifiés. `recette` : ni cause ni test exigés (écran jugé, audit). `souple` : réponse de
 * Codex, dont un appel de plus coûterait du quota ; ce qui manque est complété au plus sévère, un secret masqué.
 * `securite` : réglages de sécurité du projet ; Securo dit alors la classe du défaut (ce qui se passe, et qui peut
 * le provoquer), la gravité s'en déduit. `tours` : tours de sécurité déjà rendus sur ce ticket.
 */
export function validerDefauts(v, { recette = false, souple = false, securite = null, tours = 0 } = {}) {
  if (!Array.isArray(v?.defauts)) throw new Error('le verdict attend « defauts », une liste (vide = accepté)');
  return v.defauts.map((d, i) => {
    const manque = (m) => {
      throw new Error(`défaut ${i + 1} : ${m}`);
    };
    const dit = (k) => typeof d?.[k] === 'string' && d[k].trim();
    if (souple) d = { ...d, gravite: GRAVITES.includes(d?.gravite) ? d.gravite : 'bloquant', ...Object.fromEntries(['fichier', 'constat', 'correction'].filter((k) => !dit(k)).map((k) => [k, 'non précisé'])) };
    if (securite) {
      if (/^th[ée]orique$/i.test(d?.classe || '')) manque('un défaut théorique, sans voie réaliste dans ce projet, ne s\'enregistre pas : retire-le');
      if (!CLASSES.includes(d?.classe)) manque(`classe attendue : ${CLASSES.join(', ')} (la gravité s'en déduit, selon la sévérité du projet)`);
      d = { ...d, gravite: graviteDe(d.classe, securite, tours) };
    }
    if (!GRAVITES.includes(d?.gravite)) manque(`gravite attendue : ${GRAVITES.join(', ')}`);
    if (!recette && !CAUSES.includes(d.cause)) manque(`cause attendue : ${CAUSES.join(', ')}`);
    for (const k of ['fichier', 'constat', 'correction']) if (typeof d[k] !== 'string' || !d[k].trim()) manque(`« ${k} » est obligatoire`);
    if (!recette && d.gravite !== 'mineur' && !String(d.test || '').trim() && !String(d.non_automatisable || '').trim()) manque('« test » (ce que le test ou le contrôle vérifiera) ou « non_automatisable » (raison) est obligatoire');
    const r = { gravite: d.gravite, ...(securite ? { classe: d.classe } : {}), ...(d.cause ? { cause: d.cause } : {}), fichier: d.fichier, constat: d.constat, correction: d.correction };
    if (String(d.test || '').trim()) r.test = String(d.test);
    else if (String(d.non_automatisable || '').trim()) r.non_automatisable = String(d.non_automatisable);
    // Ces textes partent dans des fichiers versionnés, et sont la consigne de Codo : jamais de secret, et jamais
    // de texte changé en silence. Le relecteur voit ce qui serait caché et reformule.
    for (const [k, x] of Object.entries(r)) {
      if (masquer(x) === x) continue;
      if (souple) r[k] = masquer(x);
      else manque(`« ${k} » contient ce qui ressemble à un secret (caché ici : ${masquer(x).replace(/\s+/g, ' ').slice(0, 300)}). Cite l'emplacement, jamais la valeur, puis relance ; si ce n'en est pas un, écris-le autrement`);
    }
    return r;
  });
}

// ---------------------------------------------------------------------------
// Captures et enregistrement
// ---------------------------------------------------------------------------

const IMAGE = /\.(png|jpe?g|webp|gif)$/i;
/** Date (ms) du dernier commit de la branche qui change l'interface, à son arrivée sur elle ; 0 si aucun. */
function dernierChangement(racine, c) {
  const journal = git(racine, '-c', 'core.quotepath=off', 'log', '--first-parent', '--diff-merges=first-parent', '--no-renames', '--name-only', '--format=%x00%ct', 'HEAD');
  if (journal === null) throw new Error('historique de la branche illisible');
  for (const bloc of journal.split('\0').filter(Boolean)) {
    const [date, ...fichiers] = lignes(bloc);
    if (fichiers.some((f) => correspond(f, c.interface))) return Number(date) * 1000;
  }
  return 0;
}

/** Images d'un dossier de captures, si elles montrent l'interface actuelle ; sinon une erreur qui dit pourquoi. */
export function verifierCaptures(racine, dossier) {
  const c = lireHarnais(racine);
  if (!c?.interface?.length) throw new Error('le réglage « interface » de configuration/harnais.json est vide ou absent : aucune capture attendue');
  const base = path.join(racine, 'recette', 'captures');
  const d = path.resolve(racine, dossier || '');
  if (!dossier || !d.startsWith(base + path.sep) || !fs.existsSync(d)) throw new Error('--dossier attend un dossier existant de recette/captures/');
  const images = fichiersSous(d).filter((x) => IMAGE.test(x)).sort();
  if (!images.length) throw new Error(`aucune image dans ${dossier}`);
  const enCours = lignes(git(racine, '-c', 'core.quotepath=off', 'diff', '--name-only', 'HEAD')).filter((x) => correspond(x, c.interface));
  if (enCours.length) throw new Error(`interface modifiée et pas commitée : ${extrait(enCours)}`);
  const limite = dernierChangement(racine, c);
  const vieilles = images.filter((x) => fs.statSync(path.join(d, x)).mtimeMs < limite);
  if (vieilles.length) throw new Error(`captures prises avant le dernier changement de l'interface : ${extrait(vieilles)}. Exécuto les reprend`);
  return images.map((x) => path.join(d, x));
}

/** Modifie la fiche de recette, seul à la fois. */
export function modifierRecette(racine, f) {
  return avecVerrou(racine, 'fiche-recette', () => {
    const fiche = lireFiche(racine, FICHE) || {};
    const r = f(fiche);
    ecrireFiche(racine, FICHE, fiche);
    return r;
  });
}

/** Jugement des captures (Grapho) ou audit (Securo) : `commit` est celui qui a été lu. */
export function enregistrerJugement(racine, type, { defauts, commit, par, dossier, severite }) {
  const jugement = { commit, par, ...(dossier ? { dossier } : {}), ...(severite ? { severite } : {}), defauts, quand: new Date().toISOString() };
  modifierRecette(racine, (f) => {
    if (f[type]) f.historique = [...(f.historique || []), { type, ...f[type] }];
    f[type] = jugement;
  });
}
