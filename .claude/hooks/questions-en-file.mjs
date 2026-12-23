#!/usr/bin/env node
// UserPromptSubmit : au retour de Fef, rappelle à Piloto les questions en file (harnais-autonomie.mjs).
// Cet événement part aussi pour une tâche de fond ou un message d'agent : ceux-là sont reconnus à leur début. Une
// erreur ici ne montre au pire qu'un rappel de trop ; elle n'accorde rien.

import fs from 'node:fs';
import { enAttente } from './harnais-autonomie.mjs';

try {
  const e = JSON.parse(fs.readFileSync(0, 'utf8'));
  const racine = process.env.CLAUDE_PROJECT_DIR || e.cwd;
  const deFef = !e.agent_type && !/^\s*(<|Another Claude session|\[SYSTEM)/.test(e.prompt || '');
  const l = deFef ? enAttente(racine) : [];
  if (l.length) {
    process.stdout.write(`${l.length} question${l.length > 1 ? 's' : ''} en file pour Fef pendant son absence :\n${l.map((q) => `- ${q.id} (${q.type === 'accord' ? 'accord' : 'question'}) : ${q.texte.slice(0, 220)}${q.conseil ? ` Conseil : ${q.conseil}.` : ''}`).join('\n')}\nRéponds d'abord à son message, puis présente-les toutes ensemble, une seule fois, dans ses mots, avec un conseil pour chacune. Note ses réponses par « node outils/questions.mjs repondre --id Qxx --reponse "…" ». Pour un accord, relance la commande : le garde-fou lui posera la question.\n`);
  }
} catch {
  /* rappel seulement */
}
