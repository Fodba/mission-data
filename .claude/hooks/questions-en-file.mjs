#!/usr/bin/env node
// UserPromptSubmit : au message de Fef, donne à Piloto le motif exact des demandes qu'il vient de refuser
// (harnais-bilan.mjs), et lui rappelle les questions en file (harnais-autonomie.mjs).
// Cet événement part aussi pour une tâche de fond ou un message d'agent : ceux-là sont reconnus à leur début. Une
// erreur ici ne montre au pire qu'un rappel de trop ; elle n'accorde rien.

import fs from 'node:fs';
import { enAttente } from './harnais-autonomie.mjs';
import { demandesSansSuite } from './harnais-bilan.mjs';

try {
  const e = JSON.parse(fs.readFileSync(0, 'utf8'));
  const racine = process.env.CLAUDE_PROJECT_DIR || e.cwd;
  // Claude Code nomme la session principale : agent_type « piloto » (réglage du projet) ou « libre ». Un sous-agent a un agent_id.
  const session = e.agent_type || 'piloto';
  const deFef = !e.agent_id && ['piloto', 'libre'].includes(session) && !/^\s*(<|Another Claude session|\[SYSTEM)/.test(e.prompt || '');
  const toutes = deFef ? demandesSansSuite(racine, session) : [];
  const refusees = toutes.slice(-5);
  if (refusees.length) {
    process.stdout.write(`Demande(s) du garde-fou restée(s) sans accord de Fef (refusée, interrompue, ou commande encore en cours) :\n${refusees.map((d) => `- ${d.action}\n  Motif exact affiché à Fef : ${d.motif}`).join('\n')}\n${toutes.length > 5 ? `Et ${toutes.length - 5} plus anciennes, motifs dans journaux/garde-fou.md.\n` : ''}S'il demande pourquoi, réponds avec ce motif, dans ses mots. N'en suppose aucun autre.\n`);
  }
  const l = deFef && session === 'piloto' ? enAttente(racine) : [];
  if (l.length) {
    process.stdout.write(`${l.length} question${l.length > 1 ? 's' : ''} en file pour Fef pendant son absence :\n${l.map((q) => `- ${q.id} (${q.type === 'accord' ? 'accord' : 'question'}) : ${q.texte.slice(0, 220)}${q.conseil ? ` Conseil : ${q.conseil}.` : ''}`).join('\n')}\nRéponds d'abord à son message, puis présente-les toutes ensemble, une seule fois, dans ses mots, avec un conseil pour chacune. Note ses réponses par « node outils/questions.mjs repondre --id Qxx --reponse "…" ». Pour un accord, relance la commande : le garde-fou lui posera la question.\n`);
  }
} catch {
  /* rappel seulement */
}
