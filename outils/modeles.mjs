// Modèles des agents Claude : alias admis, efforts admis, rôles, et lecture ou
// écriture du modèle de chaque rôle dans sa définition d'agent
// (.claude/agents/<rôle>.md) et dans sa fiche (configuration/agents/).
//
// Partagé par le générateur du kit (outils/nouveau-projet.mjs), le
// vérificateur (verifier-projet.mjs) et l'outil de changement de modèle
// (modele-agent.mjs), pour qu'ils lisent et écrivent les mêmes motifs.

import fs from 'node:fs';
import path from 'node:path';

/** Erreur d'usage : message destiné à Fef ou à Piloto, sans pile. */
export class ErreurModele extends Error {}

/** Noms courts admis, et le modèle actuel qu'ils désignent. */
export const ALIAS = {
  fable: 'claude-fable-5-2',
  opus: 'claude-opus-5-6',
  sonnet: 'claude-sonnet-5-5',
  haiku: 'claude-haiku-5-5',
};

export const EFFORTS = ['low', 'medium', 'high', 'xhigh', 'max'];

/**
 * Rôles incarnés par Claude. `fiche` : la fiche qui porte leur modèle.
 * `prefixe` : pour un rôle décrit par une ligne d'une autre fiche (renfort de
 * Codo, relève de Grapho), le début de cette ligne, suivi de (`modèle`, `effort`).
 * `variante` : rôle présent seulement avec ce moteur de Grapho.
 */
export const ROLES = {
  piloto: { nom: 'Piloto', fiche: 'piloto' },
  concepto: { nom: 'Concepto', fiche: 'concepto' },
  testo: { nom: 'Testo', fiche: 'testo' },
  codo: { nom: 'Codo', fiche: 'codo' },
  'codo-renfort': { nom: 'Codo (renfort)', fiche: 'codo', prefixe: '**Renfort** : sous-agent `codo-renfort`' },
  executo: { nom: 'Exécuto', fiche: 'executo' },
  securo: { nom: 'Securo', fiche: 'securo' },
  grapho: { nom: 'Grapho', fiche: 'grapho', variante: 'claude' },
  'grapho-releve': { nom: 'Grapho (relève)', fiche: 'grapho', variante: 'codex', prefixe: '**Relève** : sous-agent Claude `grapho-releve`' },
};

/** Rôles Claude d'un projet selon le moteur de Grapho (« codex » ou « claude »). */
export const rolesDuProjet = (moteur) => Object.keys(ROLES).filter((r) => !ROLES[r].variante || ROLES[r].variante === moteur);

/** « opus » ou « claude-opus-5-6 » → identifiant complet ; refuse le reste. */
export function resoudreModele(texte) {
  const t = String(texte || '').trim().toLowerCase();
  if (ALIAS[t]) return ALIAS[t];
  if (/^claude-[a-z]+-\d+(-\d+)?$/.test(t)) return t;
  throw new ErreurModele(`modèle inconnu « ${texte} » : ${Object.keys(ALIAS).join(', ')}, ou un identifiant complet (claude-…)`);
}

export function verifierEffort(texte) {
  const e = String(texte || '').trim().toLowerCase();
  if (!EFFORTS.includes(e)) throw new ErreurModele(`effort inconnu « ${texte} » : ${EFFORTS.join(', ')}`);
  return e;
}

/**
 * Effort retenu quand le choix n'en donne pas : medium pour Fable (consigne de
 * Fef, 2026-11-11 : économie de jetons), sinon l'effort donné en repli.
 */
export const effortSansChoix = (modele, repli) => (/^claude-fable-/.test(modele) ? 'medium' : repli);

/** « opus:high » → { modele, effort } ; effort null s'il n'est pas donné. */
export function lireChoixModele(texte) {
  const morceaux = String(texte || '').split(':');
  if (morceaux.length > 2 || !morceaux[0]) throw new ErreurModele(`modèle attendu sous la forme modèle[:effort], pas « ${texte} »`);
  return { modele: resoudreModele(morceaux[0]), effort: morceaux[1] ? verifierEffort(morceaux[1]) : null };
}

/** « codo=opus:high » → { role, modele, effort }. */
export function lireChoixRole(texte) {
  const i = String(texte).indexOf('=');
  if (i < 1) throw new ErreurModele(`--modele attend rôle=modèle[:effort], pas « ${texte} »`);
  const role = texte.slice(0, i).trim().toLowerCase();
  verifierRole(role);
  return { role, ...lireChoixModele(texte.slice(i + 1)) };
}

export function verifierRole(role) {
  if (!ROLES[role]) throw new ErreurModele(`rôle inconnu « ${role} » : ${Object.keys(ROLES).join(', ')}`);
  return role;
}

/** Répartition par défaut : { rôle: { modele, effort, pourquoi } }. */
export function lireDefauts(fichier) {
  const d = JSON.parse(fs.readFileSync(fichier, 'utf8'));
  delete d._lisezmoi;
  return d;
}

// --- Définition d'agent ------------------------------------------------------

export const cheminDefinition = (racine, role) => path.join(racine, '.claude', 'agents', `${role}.md`);
export const cheminFiche = (racine, role) => path.join(racine, 'configuration', 'agents', `${ROLES[role].fiche}.md`);

/** Sépare l'en-tête YAML du corps d'une définition d'agent. */
export function decouperDefinition(texte) {
  const m = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?/.exec(texte);
  return m ? { entete: m[1], corps: texte.slice(m[0].length) } : { entete: '', corps: texte };
}

export function lireDefinition(racine, role) {
  const { entete } = decouperDefinition(fs.readFileSync(cheminDefinition(racine, role), 'utf8'));
  const champ = (k) => new RegExp(`^${k}:\\s*(.+?)\\s*$`, 'm').exec(entete)?.[1] ?? null;
  return { modele: champ('model'), effort: champ('effort') };
}

/**
 * Écrit d'un coup (temporaire puis renommage : un arrêt ne laisse pas un fichier tronqué), jamais à travers un lien :
 * il ferait écrire hors du projet (Securo de ClaudeUI, 2026-12-22).
 */
export function ecrireFichier(fichier, texte) {
  const s = fs.lstatSync(fichier);
  if (s.isSymbolicLink() || s.nlink > 1) throw new ErreurModele(`${path.basename(fichier)} est un lien vers un autre fichier : rien n'est écrit`);
  const temporaire = `${fichier}.tmp-${process.pid}`;
  fs.writeFileSync(temporaire, texte);
  fs.renameSync(temporaire, fichier);
}

/** Remplace model et effort dans l'en-tête, sans toucher au corps. */
export function ecrireDefinition(racine, role, modele, effort) {
  const fichier = cheminDefinition(racine, role);
  const texte = fs.readFileSync(fichier, 'utf8');
  const { entete } = decouperDefinition(texte);
  if (!/^model:/m.test(entete) || !/^effort:/m.test(entete)) throw new ErreurModele(`${path.basename(fichier)} : lignes model et effort attendues dans l'en-tête`);
  const nouvel = entete.replace(/^model:.*$/m, `model: ${modele}`).replace(/^effort:.*$/m, `effort: ${effort}`);
  // Fonction : « $& » ou « $' » écrits dans l'en-tête y seraient interprétés.
  ecrireFichier(fichier, texte.replace(entete, () => nouvel));
}

// --- Fiche ------------------------------------------------------------------

const echapper = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const motifLigne = (prefixe) => new RegExp(`(${echapper(prefixe)} \\(\`)([^\`]+)(\`, \`)([^\`]+)(\`\\))`);

export function lireFiche(racine, role) {
  const t = fs.readFileSync(cheminFiche(racine, role), 'utf8');
  const { prefixe } = ROLES[role];
  if (prefixe) {
    const m = motifLigne(prefixe).exec(t);
    return { modele: m?.[2] ?? null, effort: m?.[4] ?? null };
  }
  return {
    modele: /\*\*Modèle\*\* : `([^`]+)`/.exec(t)?.[1] ?? null,
    effort: /\*\*Effort\*\* : `([^`]+)`/.exec(t)?.[1] ?? null,
  };
}

/** Met à jour le modèle et l'effort de la fiche, puis ajoute une ligne d'historique. */
export function ecrireFiche(racine, role, modele, effort, date, raison) {
  const fichier = cheminFiche(racine, role);
  ecrireFichier(fichier, ficheModifiee(fs.readFileSync(fichier, 'utf8'), role, modele, effort, date, raison, path.basename(fichier)));
}

/** Même changement sur le texte d'une fiche, sans rien écrire. */
export function ficheModifiee(t, role, modele, effort, date, raison, fichier) {
  const { prefixe } = ROLES[role];
  if (prefixe) {
    if (!motifLigne(prefixe).test(t)) throw new ErreurModele(`ligne « ${prefixe} » introuvable dans ${fichier}`);
    t = t.replace(motifLigne(prefixe), `$1${modele}$3${effort}$5`);
  } else {
    if (!/\*\*Modèle\*\* : `[^`]+`/.test(t) || !/\*\*Effort\*\* : `[^`]+`/.test(t)) throw new ErreurModele(`lignes Modèle et Effort introuvables dans ${fichier}`);
    t = t.replace(/(\*\*Modèle\*\* : `)[^`]+`/, `$1${modele}\``).replace(/(\*\*Effort\*\* : `)[^`]+`/, `$1${effort}\``);
  }
  // Une ligne, sans colonne : la fiche est lue par l'agent comme une consigne.
  const propre = raison.replace(/[\s\p{Cc}]+/gu, ' ').replace(/\|/g, '/').trim();
  const texteRaison = prefixe ? `${role} : ${propre}` : propre;
  return ajouterHistorique(t, `| ${date} | \`${modele}\` | \`${effort}\` | ${texteRaison} |`, fichier);
}

/** Lignes du tableau « Historique des modèles », sans son en-tête. */
export function lignesHistorique(texte) {
  const l = texte.split(/\r?\n/);
  const titre = l.findIndex((x) => /^#{2,3}\s+Historique des modèles/.test(x));
  const suite = l.slice(titre + 1).filter((x) => x.startsWith('|'));
  return titre === -1 ? [] : suite.slice(2);
}

/** Ajoute une ligne à la fin du tableau « Historique des modèles ». */
function ajouterHistorique(texte, ligne, fichier) {
  const lignes = texte.split(/\r?\n/);
  const titre = lignes.findIndex((l) => /^#{2,3}\s+Historique des modèles/.test(l));
  if (titre === -1) throw new ErreurModele(`section « Historique des modèles » introuvable dans ${fichier}`);
  let i = titre + 1;
  while (i < lignes.length && !lignes[i].startsWith('|')) i++;
  while (i < lignes.length && lignes[i].startsWith('|')) i++;
  lignes.splice(i, 0, ligne);
  return lignes.join('\n');
}
