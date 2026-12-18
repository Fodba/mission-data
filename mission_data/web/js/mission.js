// Écran de mission : brief à gauche, carnet de code (ou formulaire) au centre, variables à droite.
import { api, esc, el, md, enLigne, nombre, toast, avatar, PERSONNES, JURY } from "./outils.js";
import { creerEditeur } from "./editeur.js";
import { majBarre } from "./app.js";

const CELLULE_VIDE = "";

// ---------------------------------------------------------------------------
// Carnet de cellules
// ---------------------------------------------------------------------------
class Carnet {
  constructor(conteneur, { pid, mid, cellules, apresExecution, etat }) {
    this.pid = pid;
    this.mid = mid;
    this.conteneur = conteneur;
    this.cellules = [];
    this.file = Promise.resolve();
    this.compteur = 0;
    this.apresExecution = apresExecution;
    this.etat = etat;
    this.minuterie = null;
    for (const t of cellules.length ? cellules : [CELLULE_VIDE]) this.ajouter(t, null, false);
  }

  textes() { return this.cellules.map((c) => c.editeur.texte); }

  sauverBientot() {
    clearTimeout(this.minuterie);
    this.minuterie = setTimeout(() => this.sauver(), 800);
  }

  sauver() {
    clearTimeout(this.minuterie);
    return api(`/api/parties/${this.pid}/missions/${this.mid}/cellules`, { corps: { cellules: this.textes() } }).catch(() => {});
  }

  ajouter(texte = "", apres = null, focus = true) {
    const noeud = el(`<div class="cellule"><div class="gouttiere">[ ]</div><div class="corps">
      <div class="editeur-boite"><div class="outils-cellule">
        <button class="btn petit discret" data-a="executer" title="Exécuter (Maj+Entrée)">▶</button>
        <button class="btn petit discret" data-a="haut" title="Monter">↑</button>
        <button class="btn petit discret" data-a="bas" title="Descendre">↓</button>
        <button class="btn petit discret" data-a="suppr" title="Supprimer la cellule">✕</button></div></div>
      <div class="sortie"></div></div></div>`);
    const cellule = { noeud, sortie: noeud.querySelector(".sortie"), gouttiere: noeud.querySelector(".gouttiere") };
    cellule.editeur = creerEditeur(noeud.querySelector(".editeur-boite"), texte, {
      executer: () => this.executer(cellule),
      executerEtSuivre: () => { this.executer(cellule); this.suivante(cellule); },
      executerEtInserer: () => { this.executer(cellule); this.ajouter("", cellule); },
      focus: () => this.activer(cellule),
      changement: () => this.sauverBientot(),
    });
    noeud.querySelector(".outils-cellule").addEventListener("click", (e) => {
      const a = e.target.closest("[data-a]")?.dataset.a;
      if (a === "executer") this.executer(cellule);
      if (a === "suppr") this.supprimer(cellule);
      if (a === "haut" || a === "bas") this.deplacer(cellule, a === "haut" ? -1 : 1);
    });
    const i = apres ? this.cellules.indexOf(apres) + 1 : this.cellules.length;
    this.cellules.splice(i, 0, cellule);
    const ref = this.cellules[i + 1]?.noeud || null;
    this.conteneur.insertBefore(noeud, ref);
    if (focus) { cellule.editeur.focus(); this.activer(cellule); this.sauverBientot(); }
    return cellule;
  }

  activer(cellule) {
    this.cellules.forEach((c) => c.noeud.classList.toggle("active", c === cellule));
    this.active = cellule;
  }

  suivante(cellule) {
    const i = this.cellules.indexOf(cellule);
    if (i === this.cellules.length - 1) this.ajouter("", cellule);
    else { this.cellules[i + 1].editeur.focus(); this.activer(this.cellules[i + 1]); }
  }

  supprimer(cellule) {
    if (this.cellules.length === 1) { cellule.editeur.texte = ""; cellule.sortie.innerHTML = ""; return; }
    const i = this.cellules.indexOf(cellule);
    this.cellules.splice(i, 1);
    cellule.noeud.remove();
    this.sauverBientot();
  }

  deplacer(cellule, sens) {
    const i = this.cellules.indexOf(cellule);
    const j = i + sens;
    if (j < 0 || j >= this.cellules.length) return;
    this.cellules.splice(i, 1);
    this.cellules.splice(j, 0, cellule);
    const ref = sens < 0 ? this.cellules[j + 1].noeud : this.cellules[j - 1].noeud.nextSibling;
    this.conteneur.insertBefore(cellule.noeud, ref);
    this.sauverBientot();
  }

  executer(cellule) {
    const code = cellule.editeur.texte;
    cellule.gouttiere.textContent = "[*]";
    cellule.gouttiere.classList.add("court");
    this.file = this.file.then(async () => {
      this.etat(true);
      try {
        const res = await api(`/api/parties/${this.pid}/executer`, { corps: { code, mission: this.mid, cellules: this.textes() } });
        this.compteur += 1;
        cellule.gouttiere.textContent = `[${this.compteur}]`;
        rendreSortie(cellule.sortie, res);
        if (res.redemarre) toast("Le noyau a été redémarré : réexécutez les cellules nécessaires.", 5000);
      } catch (e) {
        cellule.gouttiere.textContent = "[!]";
        cellule.sortie.innerHTML = `<div class="erreur"><b>Le serveur ne répond pas</b>${esc(e.message)}</div>`;
      } finally {
        cellule.gouttiere.classList.remove("court");
        this.etat(false);
        this.apresExecution?.();
      }
    });
    return this.file;
  }

  executerTout() { this.cellules.forEach((c) => this.executer(c)); return this.file; }
}

function rendreSortie(sortie, res) {
  const morceaux = [];
  if (res.stdout) morceaux.push(`<pre>${esc(res.stdout)}</pre>`);
  if (res.resultat) {
    if (res.resultat.type === "html") morceaux.push(`<div class="tableau-df-boite">${res.resultat.contenu}</div>`);
    else morceaux.push(`<pre class="resultat">${esc(res.resultat.contenu)}</pre>`);
  }
  for (const f of res.figures || []) morceaux.push(`<img alt="Figure" src="data:image/png;base64,${f}">`);
  if (res.erreur) {
    const e = res.erreur;
    morceaux.push(`<div class="erreur"><b>${esc(e.type)} : ${esc(e.message)}</b>${e.trace ? `<pre>${esc(e.trace)}</pre>` : ""}</div>`);
  }
  if (res.duree > 1) morceaux.push(`<div class="duree">${nombre(res.duree, 1)} s</div>`);
  sortie.innerHTML = morceaux.join("");
}

// ---------------------------------------------------------------------------
// Formulaires des missions de décision
// ---------------------------------------------------------------------------
function rendreFormulaire(conteneur, questions, reponses, changement) {
  conteneur.innerHTML = "";
  questions.forEach((q, k) => {
    if (q.type === "constats") return rendreConstats(conteneur, q, reponses, changement);
    const carte = el(`<div class="carte question"><h4>${enLigne(q.question)}</h4>${q.aide ? `<div class="aide">${enLigne(q.aide)}</div>` : ""}</div>`);
    if (q.type === "choix") {
      const opts = el(`<div class="options"></div>`);
      q.options.forEach((o) => {
        const id = `q${k}-${Math.random().toString(36).slice(2, 7)}`;
        const choisie = reponses[q.id] === o;
        const lab = el(`<label class="option ${choisie ? "choisie" : ""}" for="${id}"><input type="radio" id="${id}" name="${esc(q.id)}" ${choisie ? "checked" : ""}><span>${md(o).replace(/^<p>|<\/p>$/g, "")}</span></label>`);
        lab.querySelector("input").addEventListener("change", () => {
          reponses[q.id] = o;
          opts.querySelectorAll(".option").forEach((x) => x.classList.toggle("choisie", x === lab));
          changement();
        });
        opts.appendChild(lab);
      });
      carte.appendChild(opts);
    } else if (q.type === "nombre") {
      const champ = el(`<div class="champ-nombre"><input type="text" inputmode="decimal" placeholder="Votre réponse" value="${reponses[q.id] ?? ""}">${q.unite ? `<span class="muet">${esc(q.unite)}</span>` : ""}</div>`);
      champ.querySelector("input").addEventListener("input", (e) => {
        const v = e.target.value.replace(/\s/g, "").replace(",", ".");
        reponses[q.id] = v === "" ? null : Number(v);
        changement();
      });
      carte.appendChild(champ);
    } else if (q.type === "lignes") {
      reponses[q.id] = reponses[q.id] || {};
      const table = el(`<table class="table-roles"><tbody></tbody></table>`);
      q.lignes.forEach((ligne) => {
        const tr = el(`<tr><td>${esc(ligne)}</td><td style="text-align:right"><div class="segments"></div></td></tr>`);
        const seg = tr.querySelector(".segments");
        q.options.forEach((o) => {
          const b = el(`<button type="button" class="${reponses[q.id][ligne] === o ? "actif" : ""}">${esc(o)}</button>`);
          b.addEventListener("click", () => {
            reponses[q.id][ligne] = o;
            seg.querySelectorAll("button").forEach((x) => x.classList.toggle("actif", x === b));
            changement();
          });
          seg.appendChild(b);
        });
        table.querySelector("tbody").appendChild(tr);
      });
      carte.appendChild(table);
    }
    conteneur.appendChild(carte);
  });
}

function rendreConstats(conteneur, q, reponses, changement) {
  reponses.constats = reponses.constats || [];
  const legende = Object.entries(q.types).map(([k, v]) => `<div><b>${esc(v)}</b> : ${enLigne(q.definitions[k] || "")}</div>`).join("");
  const bloc = el(`<div>
    <div class="carte legende-constats"><div class="etiquette-petite">Ce que le chiffre doit mesurer</div>${legende}</div>
    <div class="carte table-constats">
      <div class="constat-ligne tete"><span>#</span><span>Type</span><span>Variable</span><span>Modalité</span><span>Chiffre</span><span>Conséquence pour la modélisation</span><span></span></div>
      <div class="liste-constats"></div>
      <div class="pied-constats"><button class="btn petit" type="button" data-a="ajout">+ Ajouter un constat</button>
        <span class="muet" data-compte></span></div>
    </div></div>`);
  const liste = bloc.querySelector(".liste-constats");
  const options = (vals, choisi, vide = "") => (vide ? `<option value="">${esc(vide)}</option>` : "") +
    vals.map((v) => `<option value="${esc(v)}" ${String(v) === String(choisi) ? "selected" : ""}>${esc(v)}</option>`).join("");
  function compter() {
    const remplis = reponses.constats.filter((c) => c.variable && c.valeur !== null && c.valeur !== "" && c.consequence).length;
    bloc.querySelector("[data-compte]").textContent = `${remplis} constat${remplis > 1 ? "s" : ""} complet${remplis > 1 ? "s" : ""} · 5 minimum`;
  }
  function dessiner() {
    liste.innerHTML = "";
    reponses.constats.forEach((c, i) => {
      const vars = c.type === "groupe" ? Object.keys(q.modalites) : q.variables;
      const ligne = el(`<div class="constat-ligne"><span class="muet">${i + 1}</span>
        <select data-k="type">${Object.entries(q.types).map(([k, v]) => `<option value="${k}" ${k === c.type ? "selected" : ""}>${esc(v)}</option>`).join("")}</select>
        <select data-k="variable">${options(vars, c.variable, "variable…")}</select>
        ${c.type === "groupe" ? `<select data-k="modalite">${options(q.modalites[c.variable] || [], c.modalite, "modalité…")}</select>` : `<span class="muet" style="text-align:center">—</span>`}
        <input data-k="valeur" type="text" inputmode="decimal" value="${c.valeur ?? ""}" placeholder="chiffre" title="${esc(q.definitions[c.type] || "")}">
        <select data-k="consequence">${options(q.consequences, c.consequence, "choisir…")}</select>
        <button class="btn petit discret" data-a="suppr" title="Retirer">✕</button></div>`);
      ligne.querySelectorAll("[data-k]").forEach((ch) => ch.addEventListener("change", () => {
        const k = ch.dataset.k;
        let v = ch.value;
        if (k === "valeur") v = v.trim() === "" ? null : Number(v.replace(/\s/g, "").replace(",", "."));
        c[k] = v;
        if (k === "type") { c.variable = ""; c.modalite = ""; dessiner(); }
        if (k === "variable") { c.modalite = ""; dessiner(); }
        compter();
        changement();
      }));
      ligne.querySelector("[data-a=suppr]").addEventListener("click", () => { reponses.constats.splice(i, 1); dessiner(); changement(); });
      liste.appendChild(ligne);
    });
    compter();
  }
  bloc.querySelector("[data-a=ajout]").addEventListener("click", () => {
    reponses.constats.push({ type: "groupe", variable: "", modalite: "", valeur: null, consequence: "" });
    dessiner();
  });
  if (!reponses.constats.length) for (let i = 0; i < 5; i++) reponses.constats.push({ type: "groupe", variable: "", modalite: "", valeur: null, consequence: "" });
  dessiner();
  conteneur.appendChild(bloc);
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------
export async function pageMission(app, pid, mid) {
  const [carte, d] = await Promise.all([api(`/api/parties/${pid}`), api(`/api/parties/${pid}/missions/${mid}`)]);
  const partie = carte.partie;
  majBarre({ partie, titre: d.titre, xp: partie.xp });
  const toutes = carte.chapitres.flatMap((ch) => ch.missions);
  const position = toutes.findIndex((m) => m.id === mid) + 1;
  const personne = PERSONNES[d.demandeur] || PERSONNES.cheffe;
  const reponses = JSON.parse(JSON.stringify(d.suivi.reponses || {}));
  let variablesOuvertes = localStorage.getItem("variables") === "1";

  app.innerHTML = `<div class="mission ${variablesOuvertes ? "avec-variables" : ""}">
    <aside class="brief"></aside>
    <section class="travail"></section>
    <aside class="variables" ${variablesOuvertes ? "" : "hidden"}></aside></div>`;
  const brief = app.querySelector(".brief");
  const travail = app.querySelector(".travail");
  const panneauVars = app.querySelector(".variables");

  // -- Brief -----------------------------------------------------------------
  const fournies = (d.fournies || []).map((f) => `<div class="fournie"><code>${esc(f.nom)}</code><span>${esc(f.description)}</span>
    <span class="forme">${f.forme ? (Array.isArray(f.forme) ? f.forme.join(" × ") : f.forme) : ""}</span></div>`).join("");
  const comps = (d.competences_detail || []).map((c) => `<div class="comp"><span>${esc(c.libelle)}</span>
    <button class="btn petit discret cours" data-cours="${esc(c.id)}" title="Ouvrir ${esc(c.fichier)}, section « ${esc(c.section)} »">${c.notebook === "brief" ? "Brief" : `Cours ${esc(c.notebook)}`} ↗</button></div>`).join("");
  brief.innerHTML = `
    <div class="demandeur">${avatar(personne)}<div><b>${esc(personne.nom)}</b><span>${esc(personne.role)}</span></div></div>
    <div class="sur-titre">Mission ${position} sur ${toutes.length}</div>
    <h1>${esc(d.titre)}</h1>
    ${d.disponible ? `<div class="md">${md(d.enonce)}</div>` : `<div class="indispo-msg">Mission indisponible sur ce fichier : ${esc(d.raison)}.</div>`}
    ${fournies ? `<div class="bloc"><div class="etiquette">Préparé pour vous dans le noyau</div>${fournies}</div>` : ""}
    ${d.consigne ? `<div class="bloc"><div class="etiquette">À rendre</div><div class="consigne md">${md(d.consigne)}</div></div>` : ""}
    <div class="bloc indices"></div>
    ${d.disponible ? `<div class="actions">
      <button class="btn primaire grand" data-a="soumettre">Soumettre</button>
      ${d.nb_indices ? `<button class="btn grand" data-a="indice" title="Coûte 20 points">Indice</button>` : ""}</div>
      <div class="actions" style="margin-top:6px"><button class="btn petit discret" data-a="solution">Voir la solution</button>
        <span class="muet" style="font-size:12px;margin-left:auto;align-self:center" data-suivi></span></div>` : ""}
    <div class="zone-verdict"></div>
    <div class="bloc"><div class="etiquette">Compétences travaillées</div><div class="comp-liste">${comps}</div></div>`;

  const zoneIndices = brief.querySelector(".indices");
  const zoneVerdict = brief.querySelector(".zone-verdict");
  const suiviTxt = brief.querySelector("[data-suivi]");
  function majSuivi(s) {
    if (!suiviTxt) return;
    const statut = { reussie: `réussie · ${s.score} pts`, vue: "solution vue", en_cours: "en cours", a_faire: "" }[s.statut] || "";
    suiviTxt.textContent = [statut, s.essais ? `${s.essais} essai${s.essais > 1 ? "s" : ""}` : ""].filter(Boolean).join(" · ");
  }
  function afficherIndices(liste, restants) {
    zoneIndices.innerHTML = liste.map((t, i) => `<div class="indice"><b>Indice ${i + 1}</b>${md(t).replace(/^<p>|<\/p>$/g, "")}</div>`).join("");
    const b = brief.querySelector("[data-a=indice]");
    if (b) {
      const reste = restants ?? (d.nb_indices - liste.length);
      b.disabled = reste <= 0;
      b.textContent = reste > 0 ? `Indice (${reste})` : "Plus d'indice";
    }
  }
  afficherIndices(d.indices_vus || [], d.nb_indices - (d.indices_vus || []).length);
  majSuivi(d.suivi);
  if (d.bilan) zoneVerdict.innerHTML = `<div class="retenir" style="margin-top:16px"><b>À retenir</b>${md(d.bilan)}</div>`;

  // -- Zone de travail ---------------------------------------------------------
  const etatNoyau = (occupe) => {
    const e = travail.querySelector(".etat-noyau");
    if (!e) return;
    e.classList.toggle("occupe", occupe);
    e.querySelector("span").textContent = occupe ? "exécution…" : "noyau prêt";
  };
  const barreOutils = `<div class="outils-nb">
      <button class="btn petit" data-a="tout">▶ Tout exécuter</button>
      <button class="btn petit" data-a="plus">+ Cellule</button>
      <button class="btn petit discret" data-a="redemarrer" title="Repartir d'un noyau vierge (les variables fournies sont replacées)">Redémarrer le noyau</button>
      <button class="btn petit discret" data-a="vars">Variables</button>
      <div class="etat-noyau"><i></i><span>noyau prêt</span></div></div>`;
  let carnet = null;
  const cellulesInit = d.suivi.cellules || (d.cellule_initiale ? [d.cellule_initiale] : []);
  if (d.type === "code") {
    travail.innerHTML = `${barreOutils}<div class="cellules"></div>`;
  } else {
    const jury = d.demandeur === "jury"
      ? `<div class="jury-bande">${JURY.map((j) => `<div class="membre">${avatar(j, 34)}<div>${esc(j.nom)}<span>${esc(j.role)}</span></div></div>`).join("")}</div>` : "";
    travail.innerHTML = `<div class="formulaire">${jury}<div class="questions"></div></div>
      <details class="brouillon" ${d.type === "constats" ? "open" : ""}><summary>Brouillon de calcul (Python)</summary>${barreOutils}<div class="cellules"></div></details>`;
    rendreFormulaire(travail.querySelector(".questions"), d.formulaire || [], reponses, () => {});
  }
  const rafraichirVariables = async () => {
    if (!variablesOuvertes) return;
    try {
      const v = await api(`/api/parties/${pid}/variables`);
      panneauVars.innerHTML = `<h3>Variables <button class="btn petit discret" data-a="fermer-vars">✕</button></h3>` +
        (v.length ? v.map((x) => `<div class="variable"><b>${esc(x.nom)}</b><span>${esc(x.type)}</span>
          ${x.forme ? `<em>${esc(x.forme.join(" × "))}</em>` : x.apercu ? `<em>${esc(x.apercu)}</em>` : ""}</div>`).join("") : `<p class="muet">Aucune variable.</p>`);
      panneauVars.querySelector("[data-a=fermer-vars]").addEventListener("click", basculerVariables);
    } catch { /* le noyau redémarre */ }
  };
  function basculerVariables() {
    variablesOuvertes = !variablesOuvertes;
    localStorage.setItem("variables", variablesOuvertes ? "1" : "0");
    app.querySelector(".mission").classList.toggle("avec-variables", variablesOuvertes);
    panneauVars.hidden = !variablesOuvertes;
    rafraichirVariables();
  }
  carnet = new Carnet(travail.querySelector(".cellules"), { pid, mid, cellules: cellulesInit, apresExecution: rafraichirVariables, etat: etatNoyau });
  travail.querySelector(".outils-nb").addEventListener("click", async (e) => {
    const a = e.target.closest("[data-a]")?.dataset.a;
    if (a === "tout") carnet.executerTout();
    if (a === "plus") carnet.ajouter("", carnet.active || carnet.cellules[carnet.cellules.length - 1]);
    if (a === "vars") basculerVariables();
    if (a === "redemarrer") {
      etatNoyau(true);
      await api(`/api/parties/${pid}/redemarrer`, { corps: {} });
      await api(`/api/parties/${pid}/missions/${mid}`);
      etatNoyau(false);
      carnet.compteur = 0;
      carnet.cellules.forEach((c) => { c.gouttiere.textContent = "[ ]"; c.sortie.innerHTML = ""; });
      toast("Noyau redémarré : les variables fournies par la mission sont de nouveau en place.");
      rafraichirVariables();
    }
  });
  rafraichirVariables();

  // -- Actions -----------------------------------------------------------------
  brief.addEventListener("click", async (e) => {
    const cours = e.target.closest("[data-cours]");
    if (cours) {
      try { await api(`/api/cours/${cours.dataset.cours}`, { corps: {} }); toast("Notebook de cours ouvert."); }
      catch (err) { toast(err.message, 4000); }
      return;
    }
    const bouton = e.target.closest("[data-a]");
    const a = bouton?.dataset.a;
    if (!a) return;
    if (a === "indice") {
      const r = await api(`/api/parties/${pid}/missions/${mid}/indice`, { corps: {} });
      afficherIndices(r.indices_vus, r.restants);
    }
    if (a === "soumettre") {
      bouton.disabled = true;
      bouton.textContent = "Vérification…";
      try {
        await carnet.file;
        await carnet.sauver();
        const r = await api(`/api/parties/${pid}/missions/${mid}/soumettre`, { corps: { reponses: d.type === "code" ? null : reponses } });
        afficherVerdict(r);
        majSuivi(r.suivi);
        if (r.gain) {
          partie.xp += r.gain;
          majBarre({ partie, titre: d.titre, xp: partie.xp });
        }
      } catch (err) { toast(err.message, 5000); }
      bouton.disabled = false;
      bouton.textContent = "Soumettre";
    }
    if (a === "solution") {
      const deja = d.suivi.statut === "reussie";
      if (!deja && !confirm("Voir la solution ? La mission ne rapportera plus de points (vous pourrez toujours la refaire).")) return;
      const r = await api(`/api/parties/${pid}/missions/${mid}/solution`, { corps: {} });
      majSuivi(r.suivi);
      afficherSolution(r);
    }
  });

  function afficherVerdict(r) {
    const details = (r.details || []).map((x) => `<li>${md(x).replace(/^<p>|<\/p>$/g, "")}</li>`).join("");
    const suite = r.ok ? `<div class="actions">${r.suivante ? `<a class="btn primaire" href="#/p/${pid}/m/${r.suivante}">Mission suivante →</a>` : ""}
      <a class="btn" href="#/p/${pid}">Carte des missions</a></div>` : "";
    zoneVerdict.innerHTML = `<div class="verdict ${r.ok ? "ok" : "ko"}">
      <div class="titre">${r.ok ? "✓ Mission réussie" : "✗ Pas encore"}${r.gain ? `<span class="gain">+${r.gain} XP</span>` : ""}</div>
      ${r.message ? `<div class="md">${md(r.message)}</div>` : ""}
      ${details ? `<ul>${details}</ul>` : ""}
      ${r.bilan ? `<div class="retenir"><b>À retenir</b>${md(r.bilan)}</div>` : ""}
      ${suite}</div>`;
    zoneVerdict.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function afficherSolution(r) {
    let corps = "";
    if (r.type === "code") {
      corps = `<div class="solution-code">${esc(r.solution)}</div>
        <div class="actions"><button class="btn primaire" data-a="inserer">Insérer dans une nouvelle cellule</button><button class="btn" data-a="fermer">Fermer</button></div>`;
    } else if (r.solution && r.solution.constats) {
      corps = `<div class="md"><ul>${r.solution.constats.map((c) => `<li>${esc(c.type)} · <code>${esc(c.variable)}</code>${c.modalite ? ` = ${esc(c.modalite)}` : ""} : <b>${esc(nombre(c.valeur, 3))}</b></li>`).join("")}</ul></div>
        <div class="actions"><button class="btn" data-a="fermer">Fermer</button></div>`;
    } else {
      corps = `<div class="md"><ul>${Object.entries(r.solution || {}).map(([k, v]) => `<li><b>${esc(k)}</b> : ${typeof v === "object" ? `<ul>${Object.entries(v).map(([a, b]) => `<li><code>${esc(a)}</code> : ${esc(b)}</li>`).join("")}</ul>` : esc(v)}</li>`).join("")}</ul></div>
        <div class="actions"><button class="btn" data-a="fermer">Fermer</button></div>`;
    }
    const m = el(`<div class="modale-fond"><div class="carte modale"><div class="sur-titre">Solution officielle</div><h2>${esc(d.titre)}</h2>
      ${corps}${r.bilan ? `<div class="retenir" style="background:var(--papier)"><b>À retenir</b>${md(r.bilan)}</div>` : ""}</div></div>`);
    m.addEventListener("click", (e) => {
      const a = e.target.closest("[data-a]")?.dataset.a;
      if (e.target === m || a === "fermer") m.remove();
      if (a === "inserer") { carnet.ajouter(r.solution, carnet.cellules[carnet.cellules.length - 1]); m.remove(); }
    });
    document.body.appendChild(m);
  }

  const raccourci = (e) => {
    if (e.key === "Escape") document.querySelector(".modale-fond")?.remove();
  };
  document.addEventListener("keydown", raccourci);
  return () => { document.removeEventListener("keydown", raccourci); carnet?.sauver(); };
}
