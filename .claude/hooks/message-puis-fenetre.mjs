#!/usr/bin/env node
// Stop : « Je veux un message séparé puis la fenêtre, sans double confirmation » (Fef, 2026-12-25).
//
// Ce que Piloto écrit juste avant une commande n'arrive pas en entier à Fef : seul le message qui termine son tour est un
// vrai message. Quand ce message explique une demande d'accord, ce contrôle lui rend la main aussitôt : il lance la
// commande, le garde-fou ouvre la fenêtre. Fef lit, puis clique une fois.
//
// N'accorde rien. Une seule fois par message : si Piloto ne lance rien, son tour se termine. Une erreur ne bloque pas.

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { demandeRefusee, explique } from './harnais-autonomie.mjs';
import { etatHarnais } from './harnais.mjs';

try {
  const e = JSON.parse(fs.readFileSync(0, 'utf8') || '{}');
  const racine = path.resolve(process.env.CLAUDE_PROJECT_DIR || e.cwd || process.cwd());
  const session = e.agent_type || 'piloto';
  const message = String(e.last_assistant_message || '');
  if (!e.agent_id && ['piloto', 'libre'].includes(session) && explique(message)) {
    const f = path.join(etatHarnais(racine), `message-rendu-${session}`);
    const empreinte = crypto.createHash('sha1').update(message).digest('hex');
    if (!fs.existsSync(f) || fs.readFileSync(f, 'utf8') !== empreinte) {
      fs.mkdirSync(path.dirname(f), { recursive: true });
      fs.writeFileSync(f, empreinte);
      const d = demandeRefusee(racine, session);
      process.stdout.write(JSON.stringify({
        decision: 'block',
        reason: `[garde-fou] Fef a ton message sous les yeux. N'attends pas sa réponse et n'écris rien de plus : lance maintenant ${d ? `la commande que tu viens de lui expliquer (${d})` : "l'action que tu viens d'annoncer"}. La fenêtre d'accord s'ouvrira, il y répondra. Si ce message n'annonçait aucune action à lancer tout de suite, termine simplement par « En attente. »`,
      }));
    }
  }
} catch (err) {
  process.stderr.write(`message-puis-fenetre : ${err.message}\n`);
}
process.exit(0);
