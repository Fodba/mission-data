// Cadrage : découvrir les colonnes et choisir la cible.
import { api, esc, enLigne, nombre, miniGraphique, GENRES, toast } from "./outils.js";
import { majBarre } from "./app.js";

export async function pageCadrage(app, chemin) {
  majBarre();
  let a = null;
  const enCache = sessionStorage.getItem("analyse");
  if (enCache) {
    const x = JSON.parse(enCache);
    if (x.chemin === chemin) a = x;
  }
  if (!a) a = await api("/api/analyser", { corps: { chemin } });
  let cible = a.cibles.length ? a.cibles[0].nom : null;
  const suggeree = cible;

  const f = a.format;
  const formatTxt = `${a.nom_separateur} · décimale « ${f.decimal} » · ${f.encodage}`;

  function rendre() {
    const t = cible ? a.taches[cible] : null;
    const ecartees = new Set((t?.pieges || []).map((p) => p.colonne));
    const cartes = a.profil.map((c) => {
      const possible = a.taches[c.nom];
      const classes = ["carte", "colonne", c.nom === cible ? "choisie" : "", ecartees.has(c.nom) ? "ecartee" : ""].join(" ");
      const manq = c.manquants ? ` · ${c.manquants} manquant${c.manquants > 1 ? "s" : ""}` : "";
      return `<div class="${classes}" data-col="${esc(c.nom)}" title="${possible ? "Cliquer pour en faire la cible" : "Ne peut pas servir de cible"}">
        ${c.nom === suggeree ? '<span class="suggere">suggérée</span>' : ""}
        <h4>${esc(c.nom)}</h4>
        <div class="genre"><span>${esc(GENRES[c.genre] || c.genre)}</span><span>${c.uniques} valeurs${manq}</span></div>
        ${miniGraphique(c, { couleur: c.nom === cible ? "#1d6b66" : "#9aa5ae" })}
        ${c.alerte ? `<div class="alerte">${esc(c.alerte)}</div>` : ""}
      </div>`;
    }).join("");
    let panneau = `<div class="carte panneau-cible"><h3>Choisissez la cible</h3><p class="muet">Cliquez sur la colonne à prédire.</p></div>`;
    if (t) {
      const type = t.type === "regression" ? "Régression" : "Classification";
      const pieges = t.pieges.length
        ? `<div class="note"><b>Le jeu a repéré ${t.pieges.length} colonne${t.pieges.length > 1 ? "s" : ""} piège :</b> ${t.pieges.map((p) => `<code>${esc(p.colonne)}</code>`).join(", ")}. Vous devrez décider quoi en faire.</div>`
        : "";
      panneau = `<div class="carte panneau-cible">
        <div class="sur-titre">Cible</div><h3><code>${esc(cible)}</code></h3>
        <dl><dt>Problème</dt><dd>${type}</dd><dt>Objectif</dt><dd>${enLigne(t.description)}</dd>
          ${t.classes.length ? `<dt>Classes</dt><dd>${t.classes.map((c) => `<code>${esc(c)}</code>`).join(" ")}</dd>` : ""}
          <dt>Variables</dt><dd>${t.variables.length} utilisables</dd>
          <dt>Annexe</dt><dd>${t.annexe ? enLigne(t.annexe) : '<span class="muet">aucune sur ce fichier</span>'}</dd></dl>
        ${pieges}
        <div class="note">Le jeu prépare un <b>export « abîmé »</b> de ce fichier (doublons, trous, textes incohérents) : le nettoyage fait partie de la mission.</div>
        <button class="btn primaire grand" id="lancer" style="width:100%" ${t.utilisable ? "" : "disabled"}>Ouvrir le dossier client</button>
      </div>`;
    }
    app.innerHTML = `<div class="page">
      <div class="cadrage">
        <div>
          <div class="cadrage-tete"><div class="sur-titre">Nouveau dossier client</div><h1>${esc(a.nom)}</h1>
            <div class="puces"><span class="puce">${nombre(a.lignes, 0)} lignes</span><span class="puce">${a.colonnes.length} colonnes</span>
              <span class="puce accent">${esc(formatTxt)}</span></div></div>
          <div class="grille-colonnes">${cartes}</div>
        </div>
        ${panneau}
      </div></div>`;
    app.querySelectorAll(".colonne").forEach((c) => c.addEventListener("click", () => {
      if (!a.taches[c.dataset.col]) { toast("Cette colonne ne peut pas servir de cible (identifiant, texte libre, date ou constante)."); return; }
      cible = c.dataset.col;
      rendre();
    }));
    app.querySelector("#lancer")?.addEventListener("click", async (e) => {
      e.target.disabled = true;
      e.target.textContent = "Préparation du dossier…";
      try {
        const r = await api("/api/parties", { corps: { chemin: a.chemin, cible, nom: a.nom } });
        location.hash = `#/p/${r.id}`;
      } catch (err) {
        toast(err.message, 6000);
        e.target.disabled = false;
        e.target.textContent = "Ouvrir le dossier client";
      }
    });
  }
  rendre();
}
