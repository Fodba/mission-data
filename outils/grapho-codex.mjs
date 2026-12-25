#!/usr/bin/env node
// Appel économe de Grapho incarné par Codex.
//
// Le quota de Codex est bien plus faible que celui de Claude : chaque appel
// passe par cet outil, qui
//   - refuse d'appeler Codex quand le budget d'appels du projet est atteint
//     (sauf --forcer, à n'utiliser qu'avec l'accord de Fef) ;
//   - reprend la session Codex en cours (pas de contexte à renvoyer) ou en
//     ouvre une nouvelle (--nouvelle-session, à chaque changement de phase) ;
//   - confine Codex au dossier du projet (bac à sable workspace-write, sans
//     dossier inscriptible supplémentaire) ;
//   - range la réponse dans journaux/codex/, la dépose dans
//     coordination/piloto.md, et note l'appel et ses jetons dans
//     journaux/codex.md ;
//   - écrit l'avancement de Codex (commandes, fichiers, battement pendant les
//     silences) dans journaux/grapho.md, que la veille remonte dans la console.
//
// Piloto le lance en tâche de fond (Bash run_in_background) : pas sous
// Monitor, dont l'expiration à 30 minutes interromprait Codex.
//
// Les consignes permanentes de Grapho sont dans AGENTS.md, que Codex lit de
// lui-même : le brief ne contient que la tâche.
//
// Usage :
//   node outils/grapho-codex.mjs --objet "<objet>" --brief <fichier>
//        [--image <fichier>]... [--captures <dossier>] [--nouvelle-session] [--forcer] [--racine <dossier>]
//
// --captures recette/captures/<date> : jugement du rendu avant une bêta. Les images du dossier sont jointes et
// contrôlées avant l'appel (aucun quota dépensé sur des captures périmées) ; le jugement est lu dans la réponse
// et enregistré ici, pas par Piloto (harnais-recette.mjs).
//
// Codes de sortie : celui de Codex ; 2 = erreur d'usage ; 3 = budget atteint ;
// 4 = Grapho relevé par Claude (outils/releve-grapho.mjs).

import fs from 'node:fs';
import path from 'node:path';
import { execFileSync, spawn } from 'node:child_process';
import { pathToFileURL } from 'node:url';

function options(argv) {
  const o = { racine: process.cwd(), objet: null, brief: null, images: [], captures: null, nouvelle: false, forcer: false };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--racine') o.racine = argv[++i];
    else if (a === '--objet') o.objet = argv[++i];
    else if (a === '--brief') o.brief = argv[++i];
    else if (a === '--image') o.images.push(argv[++i]);
    else if (a === '--captures') o.captures = argv[++i];
    else if (a === '--nouvelle-session') o.nouvelle = true;
    else if (a === '--forcer') o.forcer = true;
    else throw new Erreur(`option inconnue : ${a}`);
  }
  if (!o.objet || !o.brief) throw new Erreur('--objet et --brief sont obligatoires');
  o.racine = path.resolve(o.racine);
  return o;
}

const FORME = `

---
Termine ta réponse par ce bloc, et rien après : tous tes défauts, ou une liste vide si tu acceptes le rendu.
\`\`\`json
{"defauts":[{"gravite":"bloquant|majeur|mineur","fichier":"<capture ou écran>","constat":"…","correction":"…"}]}
\`\`\`
`;

/** Dernier bloc JSON de la réponse qui porte « defauts », ou null. */
function jugementDe(reponse) {
  for (const m of [...reponse.matchAll(/```(?:json)?\s*([\s\S]*?)```/g)].reverse()) {
    try {
      const v = JSON.parse(m[1]);
      if (Array.isArray(v?.defauts)) return v;
    } catch {
      /* bloc suivant */
    }
  }
  return null;
}

class Erreur extends Error {
  constructor(message, code = 2) {
    super(message);
    this.code = code;
  }
}

const deux = (n) => String(n).padStart(2, '0');
function maintenant() {
  const d = new Date();
  return `${d.getFullYear()}-${deux(d.getMonth() + 1)}-${deux(d.getDate())} ${deux(d.getHours())}:${deux(d.getMinutes())}`;
}

/** Arguments de `codex exec`, dans l'ordre que le CLI attend. */
function argumentsCodex(o, config, fichierReponse) {
  const reprise = !o.nouvelle && config.session;
  const args = ['exec'];
  if (reprise) args.push('resume');
  // -i accepte plusieurs valeurs : on le place avant une option qui clôt la liste.
  for (const img of o.images) args.push('-i', path.resolve(o.racine, img));
  args.push('--json', '-o', fichierReponse);
  args.push('-c', 'sandbox_mode="workspace-write"');
  args.push('-c', 'sandbox_workspace_write.writable_roots=[]');
  if (config.modele) args.push('-m', config.modele);
  if (config.effort) args.push('-c', `model_reasoning_effort="${config.effort}"`);
  if (reprise) {
    args.push(config.session);
  } else {
    args.push('-C', o.racine);
  }
  args.push('-'); // le brief arrive sur l'entrée standard
  return args;
}

const court = (texte, n = 120) => {
  const t = String(texte).replace(/\s+/g, ' ').trim();
  return t.length > n ? t.slice(0, n - 1) + '…' : t;
};

/** Ligne d'avancement lisible pour un élément terminé par Codex (ou null). */
function avancement(item) {
  switch (item?.type) {
    case 'command_execution':
      return `commande : ${court(item.command)}${item.exit_code ? ` (code ${item.exit_code})` : ''}`;
    case 'file_change':
      return (item.changes || []).map((c) => `fichier : ${c.path} (${c.kind})`).join(' ; ') || null;
    case 'web_search':
      return `recherche web : ${court(item.query || '')}`;
    case 'agent_message':
      return `message : ${court(item.text || '')}`;
    default:
      return null; // raisonnement interne, listes de tâches… : rien à afficher
  }
}

/** Journal des signes de vie de Grapho, remonté dans la console par la veille. */
function journalGrapho(racine) {
  const fichier = path.join(racine, 'journaux', 'grapho.md');
  if (!fs.existsSync(fichier)) {
    fs.writeFileSync(fichier, '# Journal de Grapho (Codex)\n\nTenu par outils/grapho-codex.mjs : une ligne par étape d\'un appel à Codex.\n\n');
  }
  let derniere = Date.now();
  const noter = (texte) => {
    const d = new Date();
    fs.appendFileSync(fichier, `- ${deux(d.getHours())}:${deux(d.getMinutes())} · ${texte}\n`);
    derniere = Date.now();
  };
  noter.silence = () => Date.now() - derniere;
  return noter;
}

/**
 * Lance Codex et collecte les événements JSONL utiles.
 * `surSession` est appelé dès que Codex annonce l'identifiant de sa session,
 * pour qu'il soit sauvé même si l'appel est coupé net ensuite.
 */
function lancer(args, entree, cwd, noter, surSession) {
  const bin = process.env.CODEX_BIN || 'codex';
  const [cmd, pre] = /\.(m?js)$/i.test(bin) ? [process.execPath, [bin]] : [bin, []];
  const battement = Number(process.env.GRAPHO_BATTEMENT_MS || 120000);
  const debut = Date.now();
  return new Promise((resolve, reject) => {
    const p = spawn(cmd, [...pre, ...args], { cwd, stdio: ['pipe', 'pipe', 'pipe'] });
    const res = { session: null, usage: { entree: 0, cache: 0, sortie: 0 }, erreurs: [], stderr: '' };
    // Pendant un long silence de Codex, un battement prouve que l'appel vit.
    const minuterie = setInterval(() => {
      if (noter.silence() >= battement) {
        noter(`Codex toujours en cours (${Math.round((Date.now() - debut) / 60000)} min)`);
      }
    }, Math.min(battement, 30000));
    let tampon = '';
    const traiter = (ligne) => {
      let ev;
      try {
        ev = JSON.parse(ligne);
      } catch {
        return;
      }
      if (ev.type === 'item.completed') {
        const texte = avancement(ev.item);
        if (texte) noter(texte);
      }
      const id = ev.thread_id || ev.session_id;
      if (id && !res.session) {
        res.session = id;
        surSession(id);
      }
      const u = ev.usage || ev.info?.total_token_usage;
      if (ev.type === 'turn.completed' && u) {
        res.usage.entree += u.input_tokens || 0;
        res.usage.cache += u.cached_input_tokens || 0;
        res.usage.sortie += u.output_tokens || 0;
      }
      if (ev.type === 'turn.failed' || ev.type === 'error') {
        res.erreurs.push(ev.error?.message || ev.message || JSON.stringify(ev));
      }
    };
    p.stdout.on('data', (d) => {
      tampon += d;
      const lignes = tampon.split(/\r?\n/);
      tampon = lignes.pop();
      lignes.forEach(traiter);
    });
    p.stderr.on('data', (d) => (res.stderr += d));
    p.on('error', (e) => {
      clearInterval(minuterie);
      reject(e);
    });
    p.on('close', (code) => {
      clearInterval(minuterie);
      if (tampon) traiter(tampon);
      resolve({ ...res, code: code ?? 1 });
    });
    p.stdin.end(entree);
  });
}

function noterJournal(fichier, ligne) {
  if (!fs.existsSync(fichier)) {
    fs.writeFileSync(
      fichier,
      '# Appels à Codex (Grapho)\n\n' +
        'Tenu par outils/grapho-codex.mjs. Jetons tels que rapportés par Codex.\n\n' +
        '| n° | Date | Objet | Session | Jetons entrée | dont cache | Jetons sortie | Durée | Statut |\n' +
        '|---|---|---|---|---|---|---|---|---|\n',
    );
  }
  fs.appendFileSync(fichier, ligne + '\n');
}

async function main() {
  const o = options(process.argv.slice(2));
  const fichierConfig = path.join(o.racine, 'configuration', 'codex.json');
  const config = JSON.parse(fs.readFileSync(fichierConfig, 'utf8'));

  const brief = path.resolve(o.racine, o.brief);
  if (!fs.existsSync(brief)) throw new Erreur(`brief introuvable : ${brief}`);
  // Codex la prend à la lettre et refuse de travailler : un appel perdu chez ClaudeUI (2026-12-23).
  const condition = fs.readFileSync(brief, 'utf8').split(/\r?\n/).slice(0, 20).find((l) => /\bnon lanc[ée]|[àa] lancer (seulement|uniquement|apr[èe]s)|ne pas lancer/i.test(l));
  if (condition) throw new Erreur(`le brief porte une condition de lancement (« ${condition.trim().slice(0, 120)} ») : retire-la, elle va dans ton message à Piloto. Codex n'a pas été appelé.`);
  // Donnés tels quels à la ligne de commande : un guillemet y ouvrirait un autre réglage.
  if (config.modele && !/^[\w.:/-]{1,60}$/.test(config.modele)) throw new Erreur('configuration/codex.json : « modele » invalide (lettres, chiffres, . : / _ - seulement)');
  if (config.effort && !/^[a-z]{2,12}$/.test(config.effort)) throw new Erreur('configuration/codex.json : « effort » invalide (un mot en minuscules : low, medium, high…)');

  if (config.releve) {
    throw new Erreur(
      `Grapho est relevé par Claude depuis le ${config.releve.depuis} (${config.releve.raison}) : ` +
        'confie ce brief au sous-agent grapho-releve. Retour à Codex sur instruction de Fef : node outils/releve-grapho.mjs --fin',
      4,
    );
  }

  if (config.appels >= config.budget_appels && !o.forcer) {
    throw new Erreur(
      `Budget Codex atteint (${config.appels}/${config.budget_appels}). ` +
        "Demande à Fef s'il accepte un appel de plus (puis --forcer), ou mets les tâches de Grapho en attente.",
      3,
    );
  }

  const recette = o.captures ? await import(pathToFileURL(path.join(o.racine, '.claude', 'hooks', 'harnais-recette.mjs'))) : null;
  let commit = null;
  if (recette) {
    try {
      o.images.push(...recette.verifierCaptures(o.racine, o.captures));
    } catch (e) {
      throw new Erreur(`${e.message}. Codex n'a pas été appelé.`);
    }
    commit = execFileSync('git', ['-C', o.racine, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
  }

  const n = config.appels + 1;
  const num = String(n).padStart(3, '0');
  const dossierReponses = path.join(o.racine, 'journaux', 'codex');
  fs.mkdirSync(dossierReponses, { recursive: true });
  const fichierReponse = path.join(dossierReponses, `${num}-reponse.md`);
  const sauver = () => fs.writeFileSync(fichierConfig, JSON.stringify(config, null, 2) + '\n');
  const noter = journalGrapho(o.racine);

  // Un appel resté « en cours » vient d'une session coupée net : il a
  // consommé du quota (déjà compté) ; on le signale avant d'aller plus loin.
  if (config.appel_en_cours) {
    const a = config.appel_en_cours;
    const texte = `appel n° ${a.numero} « ${a.objet} » interrompu (lancé le ${a.debut}) : compté dans le budget, sa réponse est perdue`;
    noter(texte);
    process.stdout.write(`Attention : ${texte}.\n`);
  }

  // Compté et marqué « en cours » AVANT de lancer Codex : une coupure de
  // session pendant l'appel laisse ainsi une trace exacte pour la reprise.
  const reprise = !o.nouvelle && config.session;
  const args = argumentsCodex(o, config, fichierReponse);
  config.appels = n;
  config.appel_en_cours = { numero: n, objet: o.objet, debut: maintenant(), depuis: Date.now(), pid: process.pid, brief: o.brief };
  sauver();

  noter(`appel Codex ${n}/${config.budget_appels} lancé : ${o.objet} (${reprise ? `reprise de la session ${config.session}` : 'nouvelle session'})`);
  const debut = Date.now();
  const surSession = (id) => {
    config.session = id;
    sauver();
  };
  const r = await lancer(args, fs.readFileSync(brief, 'utf8') + (recette ? FORME : ''), o.racine, noter, surSession);
  const duree = Math.round((Date.now() - debut) / 1000);
  if (r.stderr) fs.writeFileSync(path.join(dossierReponses, `${num}-stderr.log`), r.stderr);

  const ok = r.code === 0;
  config.appel_en_cours = null;
  config.dernier_appel = maintenant();
  // Un échec de Codex (quota épuisé, panne, erreur) est une interruption
  // forcée : elle ouvre la règle de relève. Un appel réussi la referme.
  const raisonEchec = r.erreurs.join(' ; ') || `code de sortie ${r.code}`;
  config.interruption = ok ? null : { numero: n, raison: raisonEchec, date: maintenant(), horodatage: new Date().toISOString() };
  sauver();

  const reponse = fs.existsSync(fichierReponse) ? fs.readFileSync(fichierReponse, 'utf8').trim() : '';
  const corps = ok
    ? reponse || '(Codex n\'a pas rendu de message final.)'
    : `Codex a échoué (code ${r.code}) : ${r.erreurs.join(' ; ') || 'voir ' + path.relative(o.racine, dossierReponses) + `/${num}-stderr.log`}`;
  if (ok && recette) {
    const v = jugementDe(reponse);
    let suite;
    try {
      if (!v) throw new Error('pas de bloc JSON « defauts » lisible dans la réponse');
      const defauts = recette.validerDefauts(v, { recette: true, souple: true });
      recette.enregistrerJugement(o.racine, 'captures', { defauts, commit, par: 'grapho-codex', dossier: o.captures });
      suite = `Jugement des captures enregistré : ${defauts.length} défaut(s).`;
    } catch (e) {
      suite = `⚠ jugement non enregistré (${e.message}) : la bêta reste refusée. Reprends la session avec un brief court qui demande le seul bloc JSON, ou demande une exception à Fef.`;
    }
    process.stdout.write(`${suite}\n`);
  }
  const u = r.usage;
  fs.appendFileSync(
    path.join(o.racine, 'coordination', 'piloto.md'),
    `\n### ${maintenant()} · Grapho → Piloto · ${o.objet}\nStatut : ${ok ? 'fait' : 'bloqué'}\n\n${corps}\n\n` +
      `_Appel Codex n° ${n}/${config.budget_appels} — session ${r.session || 'inconnue'} — jetons : ${u.entree} en entrée (dont ${u.cache} en cache), ${u.sortie} en sortie._\n`,
  );
  noterJournal(
    path.join(o.racine, 'journaux', 'codex.md'),
    `| ${n} | ${maintenant()} | ${o.objet} | ${r.session || '?'} | ${u.entree} | ${u.cache} | ${u.sortie} | ${duree} s | ${ok ? 'fait' : 'bloqué'} |`,
  );

  noter(`FIN : appel Codex ${n}/${config.budget_appels} terminé (${ok ? 'fait' : 'bloqué'}) en ${duree} s, ${u.entree + u.sortie} jetons`);
  process.stdout.write(
    `Appel Codex ${n}/${config.budget_appels} ${ok ? 'terminé' : 'en échec'} en ${duree} s (session ${r.session || 'inconnue'}). ` +
      `Réponse : journaux/codex/${num}-reponse.md. Jetons : ${u.entree} en entrée (dont ${u.cache} en cache), ${u.sortie} en sortie.\n`,
  );
  if (!ok) {
    process.stdout.write(
      `INTERRUPTION CODEX : ${raisonEchec}\n` +
        'Règle de relève (consigne de Fef) : préviens Fef tout de suite, puis lance en tâche de fond ' +
        '`node outils/attendre-fef.mjs --minutes 15`. Sans réponse de sa part dans ce délai : ' +
        '`node outils/releve-grapho.mjs --debut --raison "…"`, confie le brief au sous-agent grapho-releve et poursuis le workflow sans attendre.\n',
    );
  }
  process.exitCode = r.code;
}

main().catch((e) => {
  process.stderr.write(`grapho-codex : ${e.message}\n`);
  process.exitCode = e.code || 1;
});
