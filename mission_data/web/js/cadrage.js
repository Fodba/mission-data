// Cadrage (EF-03, R-SC-09) : découvrir les colonnes et choisir avec Inès ce que le client veut prévoir.
// Pour un exemple, la cible de son dossier est suggérée (encadrée) et le sens de chaque colonne s'affiche en
// infobulle (R-SC-15) ; le choix reste libre. Valider ouvre l'ordre de mission (R-SC-10).
import { api, esc, enLigne, nombre, miniGraphique, GENRES, toast, avatar, infobulle, blocJeu, montrerErreur, collerSansCouper } from "./outils.js";
import { majBarre } from "./app.js";
import { ficheEnCours } from "./recit.js";

/** Cadrage d'un fichier (`chemin`) : colonnes, cible, tâche déduite ; crée la partie, puis montre l'ordre de mission. */
export async function pageCadrage(app, chemin) {
  let a = null;
  const enCache = sessionStorage.getItem("analyse");
  if (enCache) {
    const x = JSON.parse(enCache);
    if (x.chemin === chemin) a = x;
  }
  if (!a) a = await api("/api/analyser", { corps: { chemin } });
  const dossier = a.dossier;  // null pour un fichier importé : le jeu n'en connaît pas le sujet
  const fiche = dossier ? null : ficheEnCours(chemin);
  majBarre({ etapes: [dossier ? dossier.organisation : (fiche?.client || `${a.nom}.csv`), "Cadrage"] });
  const jouable = (nom) => a.taches[nom]?.utilisable;
  let cible = dossier && jouable(dossier.cible) ? dossier.cible : (a.cibles.length ? a.cibles[0].nom : null);
  const suggeree = cible;
  const sens = dossier ? dossier.colonnes : {};
  const conseil = dossier
    ? `Dans sa lettre, le client parle de <code>${esc(dossier.cible)}</code> : je l'ai encadrée, mais le choix vous revient.`
    : "Cliquez sur la colonne à prédire : le jeu en déduit la tâche et les pièges à éviter.";

  const f = a.format;
  const formatTxt = `${a.nom_separateur} · décimale « ${f.decimal} » · ${f.encodage}`;

  function rendre() {
    const t = cible ? a.taches[cible] : null;
    const ecartees = new Set((t?.pieges || []).map((p) => p.colonne));
    const cartes = a.profil.map((c) => {
      const possible = a.taches[c.nom];
      const classes = ["carte", "colonne", c.nom === cible ? "choisie" : "", c.nom === suggeree ? "suggeree" : "", ecartees.has(c.nom) ? "ecartee" : ""].join(" ");
      const manq = c.manquants ? ` · ${c.manquants} manquant${c.manquants > 1 ? "s" : ""}` : "";
      return `<div class="${classes}" data-col="${esc(c.nom)}" title="${possible ? "Cliquer pour en faire la cible" : "Ne peut pas servir de cible"}">
        ${c.nom === suggeree ? '<span class="suggere">suggérée</span>' : ""}
        <h4><span>${esc(c.nom)}</span>${Object.hasOwn(sens, c.nom) ? infobulle(c.nom, sens[c.nom]) : ""}</h4>
        <div class="genre"><span>${esc(GENRES[c.genre] || c.genre)}</span><span>${c.uniques} valeurs${manq}</span></div>
        ${miniGraphique(c, { couleur: c.nom === cible ? "#1d6b66" : "#9aa5ae" })}
        ${c.alerte ? `<div class="alerte">${esc(c.alerte)}</div>` : ""}
      </div>`;
    }).join("");
    let panneau = `<div class="carte panneau-cible"><h3>Choisissez la cible</h3><p class="muet">Cliquez sur la colonne à prédire.</p>
      <div class="zone-erreur" aria-live="assertive"></div></div>`;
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
        <div class="zone-erreur" aria-live="assertive"></div>
        <div class="note">Le jeu prépare un <b>export « abîmé »</b> de ce fichier (doublons, trous, textes incohérents) : le nettoyage fait partie de la mission.</div>
        <button class="btn primaire grand" id="lancer" style="width:100%" ${t.utilisable ? "" : "disabled"}>Établir l'ordre de mission</button>
      </div>`;
    }
    app.innerHTML = `<div class="page">
      <div class="cadrage">
        <div>
          <div class="cadrage-tete"><div class="sur-titre">Cadrage · ${esc(dossier ? dossier.organisation : `${a.nom}.csv`)}</div>
            <h1>Quelle colonne le client veut-il prévoir ?</h1>
            <div class="consigne-ines">${avatar({ nom: "Inès Garnier", demandeur: "cheffe" }, 36)}
              <p><strong>Inès Garnier</strong>${conseil}</p></div>
            <div class="puces"><span class="puce">${nombre(a.lignes, 0)} lignes</span><span class="puce">${a.colonnes.length} colonnes</span>
              <span class="puce accent">${esc(formatTxt)}</span></div></div>
          <div class="grille-colonnes">${cartes}</div>
        </div>
        ${panneau}
      </div></div>`;
    collerSansCouper(app.querySelector(".panneau-cible"));
    app.querySelectorAll(".colonne").forEach((c) => c.addEventListener("click", (e) => {
      if (e.target.closest(".infobulle")) return;  // lire le sens d'une colonne ne la choisit pas
      if (!a.taches[c.dataset.col]) {
        // M-ER-08 : le message est celui du serveur (`messages.py`), la raison se lit sur le profil de la colonne.
        const genre = a.profil.find((p) => p.nom === c.dataset.col)?.genre;
        const raison = { identifiant: "chaque valeur est presque unique, c'est un numéro ou un identifiant", texte: "c'est du texte libre",
          date: "c'est une date", constante: "elle n'a qu'une seule valeur" }[genre] || "elle ne varie pas assez pour être prédite";
        app.querySelector(".zone-erreur").innerHTML = blocJeu({ id: "M-ER-08", action: null, code: "E-CIBLE-02",
          quoi: `Cette colonne ne peut pas servir de cible : ${raison}.`,
          pourquoi: "Le jeu doit pouvoir prédire une valeur qui varie et qui a un sens.",
          que_faire: "Choisissez une autre colonne ; les colonnes pièges sont signalées." });
        return;
      }
      cible = c.dataset.col;
      rendre();
    }));
    app.querySelector("#lancer")?.addEventListener("click", async (e) => {
      e.target.disabled = true;
      e.target.textContent = "Préparation du dossier…";
      try {
        const r = await api("/api/parties", { corps: { chemin: a.chemin, cible, nom: a.nom, ...(fiche ? { fiche } : {}) } });
        location.hash = `#/p/${r.id}/ordre`;
      } catch (err) {
        montrerErreur(app.querySelector(".zone-erreur"), err);
        e.target.disabled = false;
        e.target.textContent = "Établir l'ordre de mission";
      }
    });
  }
  rendre();
}
