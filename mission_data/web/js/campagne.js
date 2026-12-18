// Carte de campagne : les chapitres, leurs missions, et la maîtrise des compétences.
import { api, esc, enLigne, nombre } from "./outils.js";
import { majBarre } from "./app.js";

const ICONES = {
  code: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M8 7l-5 5 5 5M16 7l5 5-5 5"/></svg>`,
  decision: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 3l9 9-9 9-9-9z"/></svg>`,
  constats: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M4 6h16M4 12h10M4 18h13"/></svg>`,
};
const NOMS_TYPE = { code: "Code", decision: "Décision", constats: "Constats" };

export function etatMission(m) {
  if (!m.disponible) return `<span class="etat muet">indisponible</span>`;
  if (m.statut === "reussie") return `<span class="etat etoiles" title="${m.score} points">${"★".repeat(m.score >= 90 ? 3 : m.score >= 60 ? 2 : 1)}</span>`;
  if (m.statut === "vue") return `<span class="etat muet">solution vue</span>`;
  if (m.statut === "en_cours") return `<span class="etat" style="color:var(--accent)">en cours</span>`;
  return "";
}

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
      return `<button class="${cls}" data-id="${esc(m.id)}" ${m.disponible ? "" : `title="${esc(m.raison)}"`}>
        <div class="haut"><span class="n">${String(numero).padStart(2, "0")}</span>${jury ? "Soutenance" : `${ICONES[m.type] || ""}${NOMS_TYPE[m.type] || ""}`}${etatMission(m)}</div>
        <h3>${esc(m.titre)}</h3>
        ${m.disponible && !jury ? `<div class="travaille">${esc(m.competences.slice(0, 2).map((k) => libelles[k] || k).join(" · "))}</div>` : ""}
        ${!m.disponible ? `<div class="muet" style="font-size:12px">${esc(m.raison)}</div>` : ""}
      </button>`;
    }).join("");
    return `<section class="chapitre">
      <div class="chapitre-tete"><div><div class="num">${esc(ch.nom)}</div><h2>${esc(ch.sous_titre)}</h2></div>
        <div class="jauge"><i style="width:${dispo.length ? (100 * faites) / dispo.length : 0}%"></i></div>
        <span class="compte">${faites} / ${dispo.length}</span></div>
      <div class="tuiles">${tuiles}</div></section>`;
  }).join("");

  const domaines = c.competences.map((d) => `<div class="domaine"><div class="nom"><span>${esc(d.nom)}</span><span class="muet">${Math.round(100 * d.niveau)} %</span></div>
    <div class="jauge"><i style="width:${100 * d.niveau}%"></i></div></div>`).join("");
  const tous = c.chapitres.flatMap((ch) => ch.missions).filter((m) => m.disponible);
  const prochaine = tous.find((m) => m.statut === "en_cours") || tous.find((m) => m.statut === "a_faire");
  const t = c.tache;
  const f = c.fichier;

  app.innerHTML = `<div class="page">
    <div class="carte bandeau">
      <div><div class="sur-titre">Dossier client</div><h1>${esc(p.nom)}</h1>
        <div class="puces"><span class="puce accent">${t.type === "regression" ? "Régression" : "Classification"}  : ${enLigne(t.description)}</span>
          ${t.annexe ? `<span class="puce">Annexe : ${enLigne(t.annexe)}</span>` : ""}
          <span class="puce">${nombre(f.lignes, 0)} lignes${f.lignes_source > f.lignes ? ` (extrait de ${nombre(f.lignes_source, 0)})` : ""} · ${f.colonnes} colonnes</span></div></div>
      <div class="chiffres"><div><b>${p.faites}<span class="muet" style="font-size:16px"> / ${p.jouables}</span></b><span>missions</span></div>
        <div><b style="color:var(--ambre)">${p.xp}</b><span>XP</span></div></div>
    </div>
    <div class="campagne">
      <div>${chapitres}</div>
      <aside class="lateral">
        ${prochaine ? `<div class="carte"><div class="sur-titre">Prochaine étape</div><h3 style="margin:6px 0 12px">${esc(prochaine.titre)}</h3>
          <a class="btn primaire" style="width:100%" href="#/p/${esc(pid)}/m/${esc(prochaine.id)}">${prochaine.statut === "en_cours" ? "Reprendre" : "Commencer"}</a></div>`
          : `<div class="carte"><h3>Mission accomplie</h3><p class="muet">Toutes les missions jouables sont terminées.</p></div>`}
        <div class="carte"><h3>Compétences</h3>${domaines}
          <a class="btn discret petit" href="#/p/${esc(pid)}/competences" style="margin-top:4px">Voir le détail</a></div>
        <div class="carte"><h3>Comment jouer</h3><div class="md" style="font-size:13.5px;color:var(--encre-2)">
          <p>Chaque mission est une demande du client ou de la cheffe de projet, calculée sur votre fichier.</p>
          <p>Écrivez votre code dans les cellules (<code>Maj+Entrée</code> pour exécuter), puis <b>Soumettre</b> : le jeu recalcule la bonne réponse et vous explique l'écart.</p>
          <p>Un indice coûte 20 points, un essai raté 10. La solution donne 0 point mais reste consultable.</p></div></div>
      </aside>
    </div></div>`;
  app.querySelectorAll(".tuile").forEach((b) => b.addEventListener("click", () => {
    if (b.classList.contains("indispo")) return;
    location.hash = `#/p/${pid}/m/${b.dataset.id}`;
  }));
}
