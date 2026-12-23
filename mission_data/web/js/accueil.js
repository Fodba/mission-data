// Accueil (R-SC-06, maquette graphisme/maquettes/accueil-dossier.html) : les exemples présentés en dossiers
// clients, le dépôt « Apporter votre propre dossier », les parties en cours avec leur client et leur question.
// Au premier lancement, l'introduction s'ouvre à sa place (R-SC-05).
import { api, esc, nombre, anneau, toast, gardeDePage, montrerErreur, erreurFichierTropGros, PLAFOND_IMPORT } from "./outils.js";
import { majBarre } from "./app.js";
import { pageIntroduction } from "./recit.js";

/** Une partie en cours : client et question (textes du joueur échappés), semaine, avancement. */
function lignePartie(p) {
  const frac = p.jouables ? p.faites / p.jouables : 0;
  const etape = p.semaine ? `Semaine ${p.semaine}` : "Dossier livré";
  const avancement = `${p.faites}${p.jouables ? `/${p.jouables}` : ""} missions · ${p.xp} XP`;
  return `<div class="item">${anneau(frac, 40)}
    <a href="#/p/${esc(p.id)}"><b>${esc(p.client)}</b><span>${esc(p.question)}</span><small>${etape} · ${avancement}</small></a>
    <button type="button" class="btn petit discret suppr" data-suppr="${esc(p.id)}" aria-label="Supprimer la partie ${esc(p.client)}">Supprimer</button></div>`;
}

/** Un exemple présenté en dossier client ; sans dossier rédigé, il reste un fichier d'exemple. */
function carteDossier(x, k) {
  const d = x.dossier;
  const taille = `${nombre(x.lignes, 0)} lignes · ${nombre(x.colonnes, 0)} colonnes`;
  const tete = d ? `${esc(d.secteur)} · dossier ${String(k + 1).padStart(2, "0")}` : `Exemple · dossier ${String(k + 1).padStart(2, "0")}`;
  return `<article class="carte dossier-carte" data-chemin="${esc(x.chemin)}">
    <div class="bandeau-dossier">${tete}</div>
    <div class="corps">
      <span class="organisation">${esc(d ? d.organisation : `${x.nom}.csv`)}</span>
      <h3>${esc(d ? d.question : "Un fichier d'exemple, sans dossier rédigé")}</h3>
      ${d ? `<p>Une ligne représente ${esc(d.ligne)}.</p>` : ""}
      <div class="meta">${taille}</div>
      <button type="button" class="btn">Ouvrir ce dossier →</button>
    </div></article>`;
}

/** Page d'accueil ; au premier lancement, l'introduction s'affiche d'abord, puis l'accueil. */
export async function pageAccueil(app) {
  // L'accueil s'écrit après deux appels ; si le joueur est déjà ailleurs (lien « Cours » de la barre, cliqué
  // pendant l'introduction ou le chargement), il n'écrase ni la barre ni la page de sa nouvelle destination.
  const quitte = gardeDePage();
  const prefs = await api("/api/preferences");
  if (quitte()) return;
  if (!prefs.introduction_vue) return pageIntroduction(app, () => pageAccueil(app));
  majBarre({ accueil: true });
  const d = await api("/api/accueil");
  if (quitte()) return;
  const parties = d.parties.map(lignePartie).join("");
  const reprendre = d.parties.length
    ? `<div class="liste">${parties}</div><a class="btn" href="#/p/${esc(d.parties[0].id)}">Reprendre la dernière partie →</a>`
    : `<p class="vide-texte">Aucune partie en cours. Choisissez un dossier proposé, ou apportez votre propre fichier CSV.</p>`;

  app.innerHTML = `<div class="page accueil">
    <div class="sur-titre accent">Bienvenue chez Clairval Conseil</div>
    <h1 class="titre-page">${d.parties.length ? "Choisissez un dossier ou reprenez une mission" : "Choisissez votre premier dossier"}</h1>
    <p class="chapo">Mission Data est un jeu de conseil en données : partez d'une question de client, explorez un fichier
      et construisez une réponse en trois semaines. Vous pouvez aussi apporter votre CSV ; son original ne sera jamais modifié.</p>
    <div class="accueil-hero">
      <div class="carte depot" id="depot">
        <span class="signe" aria-hidden="true">＋</span>
        <h2>Apporter votre propre dossier</h2>
        <p>Déposez un fichier CSV ici pour travailler sur vos données. Le jeu en prépare une copie de travail.</p>
        <button type="button" class="btn primaire" data-choisir>Choisir un fichier CSV</button>
        <p class="petit" aria-live="polite" data-etat>Séparateur, décimales et encodage sont détectés.</p>
        <input type="file" id="fichier" accept=".csv,.txt,.tsv" hidden>
        <div id="erreur-import" class="zone-erreur" aria-live="assertive"></div>
      </div>
      <section class="carte reprendre" aria-labelledby="titre-reprendre">
        <div class="sur-titre accent">Reprendre</div><strong id="titre-reprendre">Vos parties en cours</strong>${reprendre}
      </section>
    </div>
    <h2 class="titre-section">Dossiers proposés</h2>
    <div class="dossiers">${d.exemples.map(carteDossier).join("")}</div>
  </div>`;

  const depot = app.querySelector("#depot");
  const entree = app.querySelector("#fichier");
  const etat = depot.querySelector("[data-etat]");
  const envoyer = async (f) => {
    if (!f) return;
    if (f.size > PLAFOND_IMPORT) {
      montrerErreur(app.querySelector("#erreur-import"), erreurFichierTropGros());
      return;
    }
    const fd = new FormData();
    fd.append("fichier", f);
    etat.textContent = `Analyse de ${f.name}…`;
    try {
      const r = await api("/api/importer", { corps: fd });
      sessionStorage.setItem("analyse", JSON.stringify(r));
      location.hash = `#/fiche?chemin=${encodeURIComponent(r.chemin)}`;
    } catch (e) {
      etat.textContent = "Séparateur, décimales et encodage sont détectés.";
      montrerErreur(app.querySelector("#erreur-import"), e);
    }
  };
  depot.addEventListener("click", () => entree.click());
  entree.addEventListener("click", (e) => e.stopPropagation());
  entree.addEventListener("change", () => envoyer(entree.files[0]));
  depot.addEventListener("dragover", (e) => { e.preventDefault(); depot.classList.add("survol"); });
  depot.addEventListener("dragleave", () => depot.classList.remove("survol"));
  depot.addEventListener("drop", (e) => { e.preventDefault(); depot.classList.remove("survol"); envoyer(e.dataTransfer.files[0]); });
  app.querySelectorAll(".dossier-carte").forEach((c) => c.addEventListener("click", () => {
    sessionStorage.removeItem("analyse");
    location.hash = `#/lettre?chemin=${encodeURIComponent(c.dataset.chemin)}`;
  }));
  app.querySelectorAll("[data-suppr]").forEach((b) => b.addEventListener("click", async () => {
    if (!confirm("Supprimer cette partie et tout le travail qu'elle contient ?")) return;
    await api(`/api/parties/${b.dataset.suppr}`, { method: "DELETE" });
    pageAccueil(app);
  }));
}
