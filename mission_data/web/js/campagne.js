// Carte de campagne (R-SC-11 à 14, maquette graphisme/maquettes/carte-recit.html) : en-tête du dossier client,
// chapitres et missions avec leur phrase de récit, bulle d'Inès du chapitre en cours, retour du jury et épilogue
// relisibles, maîtrise des compétences.
import { api, esc, enLigne, nombre, collerSansCouper } from "./outils.js";
import { majBarre } from "./app.js";
import { bulleInes, bulleVue, montrerJury, modifierFiche, ouvrirModale } from "./recit.js";

const ICONES = {
  code: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M8 7l-5 5 5 5M16 7l5 5-5 5"/></svg>`,
  decision: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 3l9 9-9 9-9-9z"/></svg>`,
  constats: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M4 6h16M4 12h10M4 18h13"/></svg>`,
};
const NOMS_TYPE = { code: "Code", decision: "Décision", constats: "Constats" };
/** Cercle barré des missions indisponibles, le même que sur la page d'une mission injouable (`mission.js`). */
const ICONE_INDISPO = `<svg class="etat indispo" width="15" height="15" viewBox="0 0 48 48" aria-hidden="true"><circle cx="24" cy="24" r="20" fill="none" stroke="currentColor" stroke-width="4"/><path d="M10 38 38 10" stroke="currentColor" stroke-width="4" stroke-linecap="round"/></svg>`;

/** Pastille d'état d'une mission sur sa tuile (étoiles, en cours, solution vue) ; pour une mission indisponible,
 * le seul cercle barré : le mot « Indisponible » et la raison sont écrits sous le titre (C-03, charte). */
export function etatMission(m) {
  if (!m.disponible) return ICONE_INDISPO;
  if (m.statut === "reussie") return `<span class="etat etoiles" title="${m.score} points">${"★".repeat(m.score >= 90 ? 3 : m.score >= 60 ? 2 : 1)}</span>`;
  if (m.statut === "vue") return `<span class="etat muet">solution vue</span>`;
  if (m.statut === "en_cours") return `<span class="etat" style="color:var(--accent)">en cours</span>`;
  return "";
}

/** En-tête du dossier (R-SC-11) : client, question, ce que représente une ligne, semaine en cours, accès au brief. */
function enTete(c, pid) {
  const d = c.dossier;
  const t = c.tache;
  const f = c.fichier;
  const semaine = c.semaine ? c.ordre.semaines[c.semaine - 1] : null;
  const enCours = semaine
    ? `<strong>Semaine ${semaine.numero}</strong><span>${esc(semaine.objectif.split(" : ")[0])}</span>`
    : `<strong>Dossier livré</strong><span>Chapitres d'approfondissement ouverts</span>`;
  return `<header class="dossier-tete">
    <div><div class="sur-titre accent">Dossier client · ${esc(d.organisation)}</div>
      <h1>${esc(d.question)}</h1>
      <p>Chaque ligne représente ${esc(d.ligne)}. Cible choisie : <code>${esc(t.cible)}</code>
        (${t.type === "regression" ? "régression" : "classification"}) · ${nombre(f.lignes, 0)} lignes${f.lignes_source > f.lignes ? ` (extrait de ${nombre(f.lignes_source, 0)})` : ""} · ${f.colonnes} colonnes.
        Vous travaillez sur une copie volontairement abîmée : doublons, cases vides et saisies irrégulières à repérer.</p></div>
    <div class="en-cours"><div class="sur-titre accent">En cours</div>${enCours}
      <div class="actions-dossier"><a class="btn" href="#/p/${esc(pid)}/lettre">Relire le brief du client</a>
        <a class="btn" href="#/p/${esc(pid)}/ordre">Ordre de mission</a>
        ${c.fiche !== null ? `<button type="button" class="btn discret" data-fiche>Modifier la fiche</button>` : ""}</div></div>
  </header>`;
}

/** Carte de la partie `pid` : en-tête du dossier, encarts du récit, chapitres et missions. */
export async function pageCampagne(app, pid) {
  const c = await api(`/api/parties/${pid}`);
  const p = c.partie;
  majBarre({ partie: p, onglet: "carte", xp: p.xp });
  const libelles = Object.fromEntries(c.competences.flatMap((d) => d.competences).map((k) => [k.id, k.libelle]));
  let numero = 0;
  const chapitres = c.chapitres.map((ch) => {
    const dispo = ch.missions.filter((m) => m.disponible);
    const faites = dispo.filter((m) => ["reussie", "vue"].includes(m.statut)).length;
    const tuiles = ch.missions.map((m) => {
      numero += 1;
      const jury = m.demandeur === "jury";
      const cls = ["tuile", m.statut, m.disponible ? "" : "indispo", jury ? "jury" : ""].join(" ");
      // Mission indisponible (C-03, majeur 2 de Grapho, T29) : titre et raison restent à pleine lisibilité ; c'est
      // le cadre (fond papier, contour pointillé) et le mot « Indisponible » qui disent l'état, pas un voile.
      // La raison du serveur est écrite pour suivre « : » : elle s'affiche telle quelle après le mot.
      return `<button class="${cls}" data-id="${esc(m.id)}"${m.disponible ? "" : ` aria-disabled="true"`}>
        <div class="haut"><span class="n">${String(numero).padStart(2, "0")}</span>${jury ? "Soutenance" : `${ICONES[m.type] || ""}${NOMS_TYPE[m.type] || ""}`}${etatMission(m)}</div>
        <h3>${esc(m.titre)}</h3>
        ${m.disponible && !jury ? `<div class="travaille">${esc(m.competences.slice(0, 2).map((k) => libelles[k] || k).join(" · "))}</div>` : ""}
        ${!m.disponible ? `<p class="raison"><b>Indisponible :</b> ${esc(m.raison)}</p>` : ""}
      </button>`;
    }).join("");
    const relire = [
      ch.bulle_vue ? `<button type="button" class="btn-texte" data-bulle="${esc(ch.id)}">Relire la transition d'Inès</button>` : "",
      ch.jury ? `<button type="button" class="btn-texte" data-jury="${esc(ch.id)}">Relire le retour du jury</button>` : "",
    ].join("");
    return `<section class="chapitre" id="chapitre-${esc(ch.id)}">
      <div class="chapitre-tete"><div><div class="num">${esc(ch.nom)}</div><h2>${esc(ch.sous_titre)}</h2></div>
        <div class="jauge"><i style="width:${dispo.length ? (100 * faites) / dispo.length : 0}%"></i></div>
        <span class="compte">${faites} / ${dispo.length}</span></div>
      <p class="recit">${esc(ch.recit)}</p>
      ${relire ? `<div class="relire">${relire}</div>` : ""}
      <div class="tuiles">${tuiles}</div></section>`;
  }).join("");

  const domaines = c.competences.map((d) => `<div class="domaine"><div class="nom"><span>${esc(d.nom)}</span><span class="muet">${Math.round(100 * d.niveau)} %</span></div>
    <div class="jauge"><i style="width:${100 * d.niveau}%"></i></div></div>`).join("");
  const tous = c.chapitres.flatMap((ch) => ch.missions).filter((m) => m.disponible);
  const prochaine = tous.find((m) => m.statut === "en_cours") || tous.find((m) => m.statut === "a_faire");
  const actif = c.semaine ? c.chapitres.find((ch) => ch.id === `s${c.semaine}`) : null;
  const bulle = actif && !actif.bulle_vue ? bulleInes(actif, `Voir les missions : ${actif.nom.toLowerCase()} →`) : "";
  const livre = c.epilogue ? `<div class="carte livraison"><div><div class="sur-titre accent">Dossier livré</div>
      <strong>${esc(c.dossier.interlocuteur.nom)} vous a écrit après la soutenance finale.</strong></div>
      <a class="btn primaire" href="#/p/${esc(pid)}/epilogue">Lire la lettre du client →</a></div>` : "";

  const interlocuteur = /^Votre /.test(c.dossier.interlocuteur.nom) ? "votre client" : c.dossier.interlocuteur.nom;
  // Colonne latérale : « Comment jouer » suit l'appel à jouer (« Prochaine étape ») pour que les règles et le barème
  // se lisent avant d'ouvrir une mission (C-03, majeur 1 de Grapho, T29) ; sous 1050 px, la colonne passe au-dessus
  // des chapitres en grille de cartes (style.css), au lieu d'arriver après les dizaines de tuiles.
  app.innerHTML = `<div class="page">
    ${enTete(c, pid)}${livre}${bulle}
    <div class="campagne">
      <div>${chapitres}</div>
      <aside class="lateral">
        ${prochaine ? `<div class="carte prochaine"><div class="sur-titre">Prochaine étape</div><h3 style="margin:6px 0 12px">${esc(prochaine.titre)}</h3>
          <a class="btn primaire" style="width:100%" href="#/p/${esc(pid)}/m/${esc(prochaine.id)}">${prochaine.statut === "en_cours" ? "Reprendre" : "Commencer"}</a></div>`
          : `<div class="carte prochaine"><h3>Mission accomplie</h3><p class="muet">Toutes les missions jouables sont terminées.</p></div>`}
        <div class="carte comment-jouer"><h3>Comment jouer</h3>
          <p>Chaque mission est une demande d'Inès ou de ${esc(interlocuteur)}, calculée sur votre fichier.</p>
          <p>Écrivez votre code dans les cellules (<code>Maj+Entrée</code> pour exécuter), puis <b>Soumettre</b> : le jeu recalcule la bonne réponse et vous explique l'écart.</p>
          <p class="bareme">${enLigne(c.ordre.bareme)}</p></div>
        <div class="carte progression"><h3>Progression du dossier</h3>
          <div class="chiffres-lateral"><div><b>${p.faites}${p.jouables ? `<span> / ${p.jouables}</span>` : ""}</b><small>missions</small></div>
            <div><b class="ambre">${p.xp}</b><small>XP</small></div></div>
          <p class="petit">Parcours conseillé : semaines 1 à 3, puis les approfondissements. Le meilleur score de chaque mission est gardé.</p></div>
        <div class="carte competences"><h3>Compétences</h3><div class="jauges-domaines">${domaines}</div>
          <a class="btn discret petit" href="#/p/${esc(pid)}/competences" style="margin-top:4px">Voir le détail</a></div>
      </aside>
    </div></div>`;
  collerSansCouper(app.querySelector(".lateral"));
  app.querySelectorAll(".tuile").forEach((b) => b.addEventListener("click", () => {
    if (b.classList.contains("indispo")) return;
    location.hash = `#/p/${pid}/m/${b.dataset.id}`;
  }));
  const chapitre = (id) => c.chapitres.find((ch) => ch.id === id);
  app.querySelector(".page > .bulle-ines [data-vu]")?.addEventListener("click", async (e) => {
    const id = e.currentTarget.dataset.vu;
    e.currentTarget.closest(".bulle-ines").remove();
    await bulleVue(pid, id);
    document.getElementById(`chapitre-${id}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
  });
  app.querySelectorAll("[data-bulle]").forEach((b) => b.addEventListener("click", () => {
    ouvrirModale(bulleInes(chapitre(b.dataset.bulle), "Fermer", "modale-titre"));
  }));
  app.querySelectorAll("[data-jury]").forEach((b) => b.addEventListener("click", () => {
    const ch = chapitre(b.dataset.jury);
    montrerJury(ch.jury, ch.nom.toLowerCase());
  }));
  app.querySelector("[data-fiche]")?.addEventListener("click", () => modifierFiche(pid, c.fiche, () => pageCampagne(app, pid)));
}
