// Carte des compétences, reliées aux notebooks de cours.
import { api, esc, toast } from "./outils.js";
import { majBarre } from "./app.js";

export async function pageCompetences(app, pid) {
  const c = await api(`/api/parties/${pid}`);
  majBarre({ partie: c.partie, onglet: "competences", xp: c.partie.xp });
  const titres = Object.fromEntries(c.chapitres.flatMap((ch) => ch.missions).map((m) => [m.id, m.titre]));
  const cartes = c.competences.map((d) => {
    const lignes = d.competences.map((k) => {
      const couverte = k.niveau !== null;
      const missions = k.missions.map((mid) => `<a href="#/p/${esc(pid)}/m/${esc(mid)}">${esc(titres[mid] || mid)}</a>`).join(", ");
      return `<div class="competence ${couverte ? "" : "non-couverte"}">
        <div class="lib">${esc(k.libelle)}</div>
        <div class="jauge"><i style="width:${couverte ? 100 * k.niveau : 0}%"></i></div>
        <div class="pc">${couverte ? Math.round(100 * k.niveau) + " %" : "—"}</div>
        <div class="src">Cours ${esc(k.notebook)} · ${esc(k.section)} · <button data-cours="${esc(k.id)}">ouvrir</button>
          ${missions ? `<br>Missions : ${missions}` : "<br>Pas de mission jouable sur ce fichier"}</div>
      </div>`;
    }).join("");
    return `<div class="carte domaine-carte"><h3>${esc(d.nom)}</h3><div class="desc">${esc(d.description)} · ${Math.round(100 * d.niveau)} %</div>${lignes}</div>`;
  }).join("");
  app.innerHTML = `<div class="page"><div class="section-titre"><div><div class="sur-titre">Progression</div><h2>Compétences du brief et des cours</h2></div></div>
    <p class="muet" style="margin-top:-6px">La maîtrise d'une compétence est la moyenne des points obtenus dans les missions qui la travaillent. « Ouvrir » lance le notebook de cours correspondant.</p>
    <div class="domaines">${cartes}</div></div>`;
  app.querySelectorAll("[data-cours]").forEach((b) => b.addEventListener("click", async () => {
    try { await api(`/api/cours/${b.dataset.cours}`, { corps: {} }); toast("Notebook ouvert dans votre application par défaut."); }
    catch (e) { toast(e.message, 4000); }
  }));
}
