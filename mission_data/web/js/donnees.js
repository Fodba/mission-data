// Vue des données : export brut ou données nettoyées, avec la distribution de chaque colonne et, pour un exemple,
// le sens de chaque colonne en infobulle sur son en-tête (R-SC-15).
import { api, esc, nombre, miniGraphique, GENRES, infobulle } from "./outils.js";
import { majBarre } from "./app.js";

/** Onglet Données de la partie `pid` : `vue` = `brut` (export reçu) ou `propre` (référence nettoyée). */
export async function pageDonnees(app, pid, vue) {
  vue = vue === "brut" ? "brut" : "propre";
  const [c, d] = await Promise.all([api(`/api/parties/${pid}`), api(`/api/parties/${pid}/donnees?vue=${vue}`)]);
  majBarre({ partie: c.partie, onglet: "donnees", xp: c.partie.xp });
  const tetes = d.profil.map((col) => `<th class="${col.nom === d.cible ? "cible" : ""}"><b>${esc(col.nom)}</b>${Object.hasOwn(d.sens, col.nom) ? infobulle(col.nom, d.sens[col.nom]) : ""}
    <span>${esc(GENRES[col.genre] || col.genre)}${col.manquants ? ` · <span style="color:var(--rouge)">${col.manquants} manquants</span>` : ""}</span>
    ${miniGraphique(col, { hauteur: 46, couleur: col.nom === d.cible ? "#1d6b66" : "#8f9aa4" })}</th>`).join("");
  const num = d.profil.map((col) => !!col.histogramme);
  const corps = d.apercu.map((r) => `<tr>${r.map((v, k) => v === null ? `<td class="na"><span>NaN</span></td>` :
    `<td class="${num[k] ? "n" : ""}">${esc(typeof v === "number" ? nombre(v, 3) : v)}</td>`).join("")}</tr>`).join("");
  app.innerHTML = `<div class="page large">
    <div class="donnees-tete"><div><div class="sur-titre">Données</div><h2>${vue === "brut" ? "Export reçu du client (abîmé)" : "Données nettoyées (référence du jeu)"}</h2></div>
      <div class="espace" style="flex:1"></div>
      <div class="segments"><button data-vue="brut" class="${vue === "brut" ? "actif" : ""}">Export brut</button><button data-vue="propre" class="${vue === "propre" ? "actif" : ""}">Nettoyées</button></div></div>
    <p class="muet" style="margin-top:-6px">${nombre(d.lignes, 0)} lignes · ${d.colonnes.length} colonnes · 200 premières lignes affichées. La cible est surlignée.</p>
    <div class="table-donnees-boite"><table class="donnees"><thead><tr>${tetes}</tr></thead><tbody>${corps}</tbody></table></div></div>`;
  app.querySelectorAll("[data-vue]").forEach((b) => b.addEventListener("click", () => { location.hash = `#/p/${pid}/donnees?vue=${b.dataset.vue}`; }));
}
