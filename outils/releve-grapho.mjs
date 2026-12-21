#!/usr/bin/env node
// Relève de Grapho par Claude — règle fixée par Fef (2026-11-11).
//
// Grapho est incarné par Codex. Claude ne peut le remplacer QUE :
//   1. après une interruption forcée de Codex (quota épuisé, panne, erreur),
//      enregistrée par outils/grapho-codex.mjs dans configuration/codex.json ;
//   2. ET sans réponse de Fef dans les 15 minutes qui suivent.
// Ensuite, on n'attend plus de retour (sauf message explicite de Fef) : le
// workflow continue avec le sous-agent grapho-releve.
//
// Cet outil fait respecter ces conditions et trace la relève comme un
// changement de modèle (exigence de la mission) : historique de la fiche de
// Grapho, message à toute l'équipe, journal de Grapho.
//
// Usage :
//   node outils/releve-grapho.mjs --debut --raison "<raison>" [--forcer]
//   node outils/releve-grapho.mjs --fin --raison "<raison>"
//   --forcer : uniquement sur instruction explicite de Fef (lève les deux conditions).

import fs from 'node:fs';
import path from 'node:path';

const DELAI_MIN = 15;
const DEFAUT_CODEX = 'défaut du CLI Codex';

class Erreur extends Error {}

function options(argv) {
  const o = { racine: process.cwd(), action: null, raison: null, forcer: false };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--racine') o.racine = argv[++i];
    else if (a === '--debut' || a === '--fin') o.action = a.slice(2);
    else if (a === '--raison') o.raison = argv[++i];
    else if (a === '--forcer') o.forcer = true;
    else throw new Erreur(`option inconnue : ${a}`);
  }
  if (!o.action) throw new Erreur('--debut ou --fin est obligatoire');
  if (!o.raison) throw new Erreur('--raison est obligatoire');
  o.racine = path.resolve(o.racine);
  return o;
}

const deux = (n) => String(n).padStart(2, '0');
const jour = (d = new Date()) => `${d.getFullYear()}-${deux(d.getMonth() + 1)}-${deux(d.getDate())}`;
const heure = (d = new Date()) => `${deux(d.getHours())}:${deux(d.getMinutes())}`;

/**
 * Modèle et effort de la relève, lus dans sa définition d'agent ; à défaut,
 * dans la ligne Relève de la fiche de Grapho (les deux concordent, le
 * vérificateur y veille).
 */
function modeleReleve(racine) {
  const def = path.join(racine, '.claude', 'agents', 'grapho-releve.md');
  const texte = fs.existsSync(def) ? fs.readFileSync(def, 'utf8') : '';
  const fiche = path.join(racine, 'configuration', 'agents', 'grapho.md');
  const ligne = fs.existsSync(fiche) ? /`grapho-releve` \(`([^`]+)`, `([^`]+)`\)/.exec(fs.readFileSync(fiche, 'utf8')) : null;
  const champ = (k, defaut) => new RegExp(`^${k}:\\s*(.+?)\\s*$`, 'm').exec(texte)?.[1] ?? defaut;
  return { modele: champ('model', ligne?.[1] ?? '?'), effort: champ('effort', ligne?.[2] ?? '?') };
}

/** Ajoute une ligne à la fin du tableau « Historique des modèles » de la fiche. */
function ajouterHistorique(fichier, ligne) {
  const lignes = fs.readFileSync(fichier, 'utf8').split(/\r?\n/);
  const titre = lignes.findIndex((l) => /^##\s+Historique des modèles/.test(l));
  if (titre === -1) throw new Erreur(`section « Historique des modèles » introuvable dans ${fichier}`);
  let i = titre + 1;
  while (i < lignes.length && !lignes[i].startsWith('|')) i++;
  while (i < lignes.length && lignes[i].startsWith('|')) i++;
  lignes.splice(i, 0, ligne);
  fs.writeFileSync(fichier, lignes.join('\n'));
}

function main() {
  const o = options(process.argv.slice(2));
  const fichierConfig = path.join(o.racine, 'configuration', 'codex.json');
  const fiche = path.join(o.racine, 'configuration', 'agents', 'grapho.md');
  const config = JSON.parse(fs.readFileSync(fichierConfig, 'utf8'));
  const maintenant = new Date();
  const date = `${jour(maintenant)} ${heure(maintenant)}`;
  const releve = modeleReleve(o.racine);
  const message = (objet, corps) =>
    fs.appendFileSync(path.join(o.racine, 'coordination', 'commun.md'), `\n### ${date} · Piloto → Tous · ${objet}\nStatut : fait\n\n${corps}\n`);
  const journal = (texte) => {
    const f = path.join(o.racine, 'journaux', 'grapho.md');
    if (!fs.existsSync(f)) fs.writeFileSync(f, '# Journal de Grapho\n\n');
    fs.appendFileSync(f, `- ${heure(maintenant)} · ${texte}\n`);
  };

  if (o.action === 'debut') {
    if (config.releve) throw new Erreur(`une relève est déjà active depuis le ${config.releve.depuis}`);
    const i = config.interruption;
    if (!o.forcer) {
      if (!i) {
        throw new Erreur("aucune interruption forcée de Codex n'est enregistrée : la relève par Claude n'est pas permise (règle de Fef).");
      }
      const ecoule = (maintenant - Date.parse(i.horodatage)) / 60000;
      if (!(ecoule >= DELAI_MIN)) {
        throw new Erreur(
          `l'interruption date de ${Math.floor(ecoule)} min : il faut attendre ${DELAI_MIN} minutes sans réponse de Fef ` +
            '(node outils/attendre-fef.mjs --minutes 15).',
        );
      }
    }
    const condition = o.forcer ? 'sur instruction de Fef' : `sans réponse de Fef en ${DELAI_MIN} min`;
    config.releve = { depuis: date, raison: o.raison, interruption: i?.numero ?? null, modele: releve.modele, forcee: o.forcer };
    fs.writeFileSync(fichierConfig, JSON.stringify(config, null, 2) + '\n');
    ajouterHistorique(fiche, `| ${jour(maintenant)} | \`${releve.modele}\` | \`${releve.effort}\` | relève de Codex : ${o.raison} — ${condition} |`);
    message(
      'Grapho relevé par Claude',
      `Codex est interrompu${i ? ` (appel n° ${i.numero} : ${i.raison})` : ''}. ${o.forcer ? 'Sur instruction de Fef' : `Sans réponse de Fef en ${DELAI_MIN} minutes`}, ` +
        `le travail de Grapho passe au sous-agent grapho-releve (${releve.modele}). Le workflow continue sans attendre. Retour à Codex : sur instruction de Fef.`,
    );
    journal(`relève par Claude (grapho-releve, ${releve.modele}) : ${o.raison}`);
    process.stdout.write(
      `Relève active depuis ${date}. Confie les briefs de Grapho au sous-agent grapho-releve ; outils/grapho-codex.mjs refusera d'appeler Codex ` +
        "jusqu'au retour (node outils/releve-grapho.mjs --fin, sur instruction de Fef). Poursuis le workflow sans attendre de réponse.\n",
    );
    return;
  }

  // --fin
  if (!config.releve) throw new Erreur("aucune relève active : rien à terminer.");
  const depuis = config.releve.depuis;
  config.releve = null;
  config.interruption = null;
  fs.writeFileSync(fichierConfig, JSON.stringify(config, null, 2) + '\n');
  ajouterHistorique(fiche, `| ${jour(maintenant)} | \`${config.modele ?? DEFAUT_CODEX}\` | \`${config.effort ?? DEFAUT_CODEX}\` | retour à Codex : ${o.raison} |`);
  message('Grapho revient à Codex', `Fin de la relève par Claude (active depuis le ${depuis}) : ${o.raison}. Les briefs de Grapho repassent par outils/grapho-codex.mjs.`);
  journal(`FIN : relève terminée, retour à Codex (${o.raison})`);
  process.stdout.write(`Relève terminée : Grapho revient à Codex.\n`);
}

try {
  main();
} catch (e) {
  process.stderr.write(`releve-grapho : ${e.message}\n`);
  process.exitCode = e instanceof Erreur ? 2 : 1;
}
