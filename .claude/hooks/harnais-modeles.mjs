// Modèles des agents : Fable et tout changement de modèle demandent l'accord de Fef (2026-12-23). Avant, ce n'était
// qu'une consigne : un lancement avec `model: "fable"` passait, et n'importe quel agent changeait un modèle par
// outils/modele-agent.mjs, « accord de Fef » écrit dans --raison.
//
// Vaut aussi harnais à l'arrêt : c'est une dépense que Fef décide, pas une étape du cycle de revue.
//
// Un rôle réglé sur Fable par Fef ne redemande pas à chaque lancement : l'accord est retenu dans le dossier d'état, et
// un choix fait à la création du projet se lit dans le premier commit de la définition. État perdu : redemandé une fois.

import fs from 'node:fs';
import path from 'node:path';
import { etatHarnais, git, lanceOutil } from './harnais.mjs';
import { options } from '../../outils/reglage-projet.mjs';
import { prevoir } from '../../outils/reglages.mjs';
import { ErreurModele, lireChoixModele, lireDefinition, verifierRole } from '../../outils/modeles.mjs';

const estFable = (m) => /fable/i.test(m || '');
const fichier = (racine) => path.join(etatHarnais(racine), 'modeles.json');

function lireEtat(racine) {
  try {
    return { acceptes: {}, attente: {}, ...JSON.parse(fs.readFileSync(fichier(racine), 'utf8')) };
  } catch {
    return { acceptes: {}, attente: {} }; // illisible : rien n'est accepté, la question se repose
  }
}
function ecrireEtat(racine, e) {
  // Questions restées sans suite (Fef a dit non) : oubliées après un jour.
  e.attente = Object.fromEntries(Object.entries(e.attente).filter(([, a]) => Date.now() - a.t < 24 * 3600000));
  fs.mkdirSync(path.dirname(fichier(racine)), { recursive: true });
  fs.writeFileSync(`${fichier(racine)}.tmp`, JSON.stringify(e));
  fs.renameSync(`${fichier(racine)}.tmp`, fichier(racine));
}
function attendre(racine, id, role) {
  if (!id) return;
  const e = lireEtat(racine);
  e.attente[id] = { role, t: Date.now() };
  ecrireEtat(racine, e);
}

/** Modèle écrit dans la définition d'un agent du projet, ou null. */
function modeleDe(racine, role) {
  if (!/^[\w-]+$/.test(role || '')) return null;
  try {
    return lireDefinition(racine, role).modele;
  } catch {
    return null;
  }
}

/** Fable était-il déjà dans la définition au premier commit, donc choisi par Fef à la création ou à la greffe ? */
function choisiALaCreation(racine, role) {
  const f = `.claude/agents/${role}.md`;
  const premier = (git(racine, 'log', '--reverse', '--diff-filter=A', '--format=%H', '--', f) || '').split(/\r?\n/)[0];
  return !!premier && estFable(/^model:\s*(.+)$/m.exec(git(racine, 'show', `${premier}:${f}`) || '')?.[1]);
}

/** Lancement d'un sous-agent : { decision, raison }, ou null s'il ne va pas sur Fable, ou si Fef l'a déjà accepté. */
export function lancementFable(racine, entree, id, principal) {
  const role = String(entree.subagent_type || '').trim();
  const definition = modeleDe(racine, role);
  if (!estFable(entree.model || definition)) return null;
  const qui = role || 'un sous-agent';
  if (!principal) return { decision: 'deny', raison: `Harnais : lancer ${qui} sur Fable revient à Piloto, avec l'accord de Fef. Écris-lui dans coordination/piloto.md.` };
  if (estFable(definition)) {
    if (lireEtat(racine).acceptes[role] === definition || choisiALaCreation(racine, role)) return null;
    attendre(racine, id, role);
    return { decision: 'ask', raison: `Harnais : ${qui} est réglé sur Fable (.claude/agents/${role}.md) sans accord connu. Accord de Fef requis ; il vaudra pour ce rôle, lancements suivants compris.` };
  }
  return { decision: 'ask', raison: `Harnais : lancer ${qui} sur Fable, plus coûteux que son modèle habituel${definition ? ` (${definition})` : ''}. Accord de Fef requis, pour ce seul lancement${entree.description ? ` : ${String(entree.description).replace(/\s+/g, ' ').slice(0, 120)}` : ''}.` };
}

/** Un segment de commande lance-t-il outils/modele-agent.mjs ? { decision, raison }, ou null. */
export function changementModele(racine, mots, id, principal) {
  const args = lanceOutil(mots, 'modele-agent.mjs');
  if (!args) return null;
  if (!principal) return { decision: 'deny', raison: "Harnais : changer le modèle d'un agent revient à Piloto, avec l'accord de Fef. Écris-lui dans coordination/piloto.md." };
  const valeur = (o) => (args.includes(o) ? args[args.indexOf(o) + 1] : undefined);
  const role = (valeur('--agent') || '').trim().toLowerCase();
  try {
    if (!valeur('--raison')?.trim()) throw new ErreurModele('--raison est obligatoire');
    verifierRole(role);
    lireChoixModele(valeur('--modele'));
  } catch (e) {
    if (!(e instanceof ErreurModele)) throw e;
    return { decision: 'deny', raison: `Harnais : changement de modèle à corriger, Fef n'a pas été dérangé. ${e.message}` };
  }
  attendre(racine, id, role);
  return { decision: 'ask', raison: `Harnais : passer ${role} de ${modeleDe(racine, role) || 'son modèle'} à ${valeur('--modele')} pour ses prochains lancements (${valeur('--raison').replace(/\s+/g, ' ').slice(0, 200)}). Accord de Fef requis.` };
}

/**
 * Un segment de commande change-t-il les réglages de l'équipe (outils/reglage-projet.mjs) ? { decision, raison }, ou
 * null. Le changement est calculé ici, sans rien écrire : Fef voit l'avant et l'après, et seulement s'il est possible.
 */
export function changementReglage(racine, cwd, mots, principal) {
  const args = lanceOutil(mots, 'reglage-projet.mjs');
  if (!args) return null;
  const refuser = (r) => ({ decision: 'deny', raison: `Harnais : réglage de l'équipe à corriger, Fef n'a pas été dérangé. ${r}` });
  try {
    const o = options(args);
    if (!o.demande || o.essai) return null;
    if (!principal) return { decision: 'deny', raison: "Harnais : changer les réglages de l'équipe revient à Piloto, avec l'accord de Fef. Écris-lui dans coordination/piloto.md." };
    if (o.racine && path.resolve(cwd, o.racine) !== path.resolve(racine)) return refuser('--racine vise un autre projet');
    if (!o.raison?.trim()) return refuser('--raison est obligatoire');
    const p = prevoir(racine, o);
    if (p.refus.length) return refuser(`${p.refus.join(' ; ')}.`);
    return { decision: 'ask', raison: `Harnais : réglages de l'équipe. ${p.reglages.map((r) => `${r.nom} : ${r.avant} → ${r.apres}`).join(' ; ')} (${o.raison.replace(/\s+/g, ' ').slice(0, 200)}). Accord de Fef requis.` };
  } catch (e) {
    if (e instanceof ErreurModele) return refuser(`${e.message}.`);
    throw e;
  }
}

/** La commande ou le lancement qui posait la question a eu lieu : Fef a dit oui. Le modèle en place est retenu. */
export function noterAccordModele(racine, id) {
  if (!id || !fs.existsSync(fichier(racine))) return;
  const e = lireEtat(racine);
  const a = Object.hasOwn(e.attente, id) ? e.attente[id] : null;
  if (!a) return;
  delete e.attente[id];
  const modele = modeleDe(racine, a.role);
  if (estFable(modele)) e.acceptes[a.role] = modele;
  else delete e.acceptes[a.role];
  ecrireEtat(racine, e);
}
