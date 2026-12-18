// Accueil : déposer un CSV, choisir un exemple, reprendre une partie.
import { api, esc, el, anneau, toast } from "./outils.js";
import { majBarre } from "./app.js";

export async function pageAccueil(app) {
  majBarre();
  const d = await api("/api/accueil");
  const parties = d.parties.map((p) => {
    const frac = p.jouables ? p.faites / p.jouables : 0;
    const date = new Date(p.modifie || p.cree).toLocaleDateString("fr-FR", { day: "numeric", month: "long" });
    return `<div class="carte partie" data-id="${esc(p.id)}">
      ${anneau(frac)}
      <div style="min-width:0"><h3>${esc(p.nom)}</h3>
        <div class="meta">cible <code>${esc(p.cible)}</code> · ${p.faites}${p.jouables ? ` / ${p.jouables}` : ""} missions · ${p.xp} XP</div>
        <div class="meta">${esc(date)}</div></div>
      <button class="btn petit discret suppr" data-suppr="${esc(p.id)}" title="Supprimer cette partie">Supprimer</button>
    </div>`;
  }).join("");
  const exemples = d.exemples.map((x) => `<button class="exemple" data-chemin="${esc(x.chemin)}">
      <b>${esc(x.nom)}.csv</b><span>${x.lignes} lignes · ${x.colonnes} colonnes</span></button>`).join("");

  app.innerHTML = `<div class="page">
    <section class="hero">
      <div>
        <div class="sur-titre">Entraînement au machine learning</div>
        <h1>Un fichier client.<br>Trois semaines de mission.<br><em>Toutes les compétences du brief.</em></h1>
        <p class="chapo">Ouvrez n'importe quel CSV : le jeu en tire une mission complète, de l'exploration à la recommandation finale.
          Vous écrivez du vrai Python ; chaque réponse est recalculée sur vos données et expliquée.</p>
        <div class="etapes-hero"><div><b>1</b>Explorer</div><div><b>2</b>Préparer et modéliser</div><div><b>3</b>Optimiser et convaincre</div></div>
      </div>
      <div>
        <div class="depot" id="depot">
          <div class="icone"><svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 16V4M7 9l5-5 5 5"/><path d="M4 16v3a1 1 0 001 1h14a1 1 0 001-1v-3"/></svg></div>
          <h3>Déposez un fichier CSV</h3>
          <p>ou cliquez pour le choisir. Séparateur, décimales et encodage sont détectés.</p>
          <div class="ou">ou partez d'un exemple</div>
          <div class="exemples">${exemples || '<span class="muet">aucun exemple</span>'}</div>
        </div>
        <input type="file" id="fichier" accept=".csv,.txt,.tsv" hidden>
      </div>
    </section>
    <div class="section-titre"><h2>Vos missions</h2><span class="muet">${d.parties.length || ""}</span></div>
    ${parties ? `<div class="liste-parties">${parties}</div>` : `<div class="vide">Aucune mission en cours : choisissez un fichier pour commencer.</div>`}
  </div>`;

  const depot = app.querySelector("#depot");
  const entree = app.querySelector("#fichier");
  const envoyer = async (f) => {
    if (!f) return;
    const fd = new FormData();
    fd.append("fichier", f);
    depot.querySelector("h3").textContent = "Analyse du fichier…";
    try {
      const r = await api("/api/importer", { corps: fd });
      sessionStorage.setItem("analyse", JSON.stringify(r));
      location.hash = `#/cadrage?chemin=${encodeURIComponent(r.chemin)}`;
    } catch (e) {
      depot.querySelector("h3").textContent = "Déposez un fichier CSV";
      toast(e.message, 5000);
    }
  };
  depot.addEventListener("click", (e) => { if (!e.target.closest(".exemple")) entree.click(); });
  entree.addEventListener("change", () => envoyer(entree.files[0]));
  depot.addEventListener("dragover", (e) => { e.preventDefault(); depot.classList.add("survol"); });
  depot.addEventListener("dragleave", () => depot.classList.remove("survol"));
  depot.addEventListener("drop", (e) => { e.preventDefault(); depot.classList.remove("survol"); envoyer(e.dataTransfer.files[0]); });
  app.querySelectorAll(".exemple").forEach((b) => b.addEventListener("click", () => {
    sessionStorage.removeItem("analyse");
    location.hash = `#/cadrage?chemin=${encodeURIComponent(b.dataset.chemin)}`;
  }));
  app.querySelectorAll(".partie").forEach((c) => c.addEventListener("click", (e) => {
    if (e.target.closest("[data-suppr]")) return;
    location.hash = `#/p/${c.dataset.id}`;
  }));
  app.querySelectorAll("[data-suppr]").forEach((b) => b.addEventListener("click", async () => {
    if (!confirm("Supprimer cette partie et tout le travail qu'elle contient ?")) return;
    await api(`/api/parties/${b.dataset.suppr}`, { method: "DELETE" });
    pageAccueil(app);
  }));
}
