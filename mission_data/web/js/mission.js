// Écran de mission : brief à gauche, carnet de code (ou formulaire) au centre, variables à droite.
import { api, esc, el, md, enLigne, nombre, toast, toastAction, avatar, ROLES_JURY, ADRESSE_AIDE_BAC, TITRE_AIDE_BAC, blocJeu, jeuDe, montrerErreur, SessionExpiree } from "./outils.js";
import { bulleInes, bulleVue, montrerJury } from "./recit.js";
import { creerEditeur } from "./editeur.js";
import { majBarre } from "./app.js";
import { ouvrirPanneauCours, brancherTermes } from "./cours.js";
import { rendreSorties, rendreErreur, brancherSorties, ajusterFigures, duree, nombreDonnee, themeDeSection } from "./sorties.js";

const CELLULE_VIDE = "";
const HAUTEUR_REPLI = 360;
const ICONES = {
  executer: `<svg viewBox="0 0 16 16" fill="currentColor"><path d="M4.5 3.2v9.6c0 .5.5.8.9.5l7.2-4.8a.6.6 0 0 0 0-1L5.4 2.7c-.4-.3-.9 0-.9.5z"/></svg>`,
  haut: `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M8 13V3M3.5 7.5 8 3l4.5 4.5"/></svg>`,
  bas: `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M8 3v10M3.5 8.5 8 13l4.5-4.5"/></svg>`,
  suppr: `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 4.5h11M6.5 4.5V3h3v1.5M4 4.5l.7 8.6c0 .5.5.9 1 .9h4.6c.5 0 1-.4 1-.9l.7-8.6"/></svg>`,
};
const OUTILS = [
  ["executer", "Exécuter", "Maj+Entrée"],
  ["haut", "Monter la cellule", ""],
  ["bas", "Descendre la cellule", ""],
  ["suppr", "Supprimer la cellule", ""],
];

// ---------------------------------------------------------------------------
// Carnet de cellules
// ---------------------------------------------------------------------------
class Carnet {
  constructor(conteneur, { pid, mid, cellules, apresExecution, etat, ouvrirCours }) {
    this.pid = pid;
    this.mid = mid;
    this.ouvrirCours = ouvrirCours;  // lien « Revoir le cours » d'une erreur : panneau latéral (voir pageMission)
    this.conteneur = conteneur;
    this.cellules = [];
    this.file = Promise.resolve();
    this.compteur = 0;
    this.apresExecution = apresExecution;
    this.etat = etat;
    this.minuterie = null;
    for (const t of cellules.length ? cellules : [CELLULE_VIDE]) this.ajouter(t, null, false);
    this.majInvites();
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
    const outils = OUTILS.map(([a, libelle, touche]) => `<button type="button" class="ic${a === "suppr" ? " suppr" : ""}" data-a="${a}"
      aria-label="${libelle}">${ICONES[a]}<span class="bulle">${libelle}${touche ? `<span class="kbd">${touche}</span>` : ""}</span></button>`).join("");
    const noeud = el(`<div class="cellule vierge"><div class="gouttiere"><i></i><span class="num">[ ]</span></div><div class="corps">
      <div class="carte-cellule"><div class="editeur-boite"></div><div class="outils-cellule">${outils}</div>
        <div class="sortie"></div><div class="pied-cellule"></div></div>
      <div class="invite" hidden><span class="kbd-t">Maj</span>+<span class="kbd-t">Entrée</span> pour exécuter ·
        <span class="kbd-t">Alt</span>+<span class="kbd-t">Entrée</span> pour exécuter et ajouter une cellule</div></div></div>`);
    const cellule = {
      noeud, sortie: noeud.querySelector(".sortie"), pied: noeud.querySelector(".pied-cellule"),
      num: noeud.querySelector(".gouttiere .num"),
      invite: noeud.querySelector(".invite"), statut: "vierge", texteExecute: null,
    };
    cellule.editeur = creerEditeur(noeud.querySelector(".editeur-boite"), texte, {
      executer: () => this.executer(cellule),
      executerEtSuivre: () => { this.executer(cellule); this.suivante(cellule); },
      executerEtInserer: () => { this.executer(cellule); this.ajouter("", cellule); },
      focus: () => this.activer(cellule),
      changement: () => { cellule.editeur.effacerSurlignage(); this.verifierPeremption(cellule); this.sauverBientot(); },
    });
    noeud.querySelector(".outils-cellule").addEventListener("click", (e) => {
      const a = e.target.closest("[data-a]")?.dataset.a;
      if (a === "executer") this.executer(cellule);
      if (a === "suppr") this.supprimer(cellule);
      if (a === "haut" || a === "bas") this.deplacer(cellule, a === "haut" ? -1 : 1);
    });
    cellule.pied.addEventListener("click", (e) => {
      const l = e.target.closest("[data-ligne]");
      if (l) cellule.editeur.allerLigne(Number(l.dataset.ligne));
    });
    cellule.sortie.addEventListener("click", (e) => { if (e.target.closest(".deplier button")) this.basculerRepli(cellule); });
    brancherSorties(cellule.sortie, { ouvrirCours: this.ouvrirCours });
    const i = apres ? this.cellules.indexOf(apres) + 1 : this.cellules.length;
    this.inserer(cellule, i);
    if (focus) { cellule.editeur.focus(); this.activer(cellule); this.sauverBientot(); }
    this.majInvites();
    return cellule;
  }

  inserer(cellule, i) {
    this.cellules.splice(i, 0, cellule);
    const ref = this.cellules[i + 1]?.noeud || null;
    this.conteneur.insertBefore(cellule.noeud, ref);
  }

  /** L'invite des raccourcis n'apparaît que tant que rien n'a été exécuté, sous la cellule active ou la première. */
  majInvites() {
    const cible = this.compteur === 0 ? (this.active || this.cellules[0]) : null;
    this.cellules.forEach((c) => { c.invite.hidden = c !== cible; });
  }

  activer(cellule) {
    this.cellules.forEach((c) => c.noeud.classList.toggle("active", c === cellule));
    this.active = cellule;
    this.majInvites();
  }

  suivante(cellule) {
    const i = this.cellules.indexOf(cellule);
    if (i === this.cellules.length - 1) this.ajouter("", cellule);
    else { this.cellules[i + 1].editeur.focus(); this.activer(this.cellules[i + 1]); }
  }

  supprimer(cellule) {
    if (this.cellules.length === 1) {
      const ancien = cellule.editeur.texte;
      cellule.editeur.texte = "";
      this.vider(cellule);
      toastAction("Cellule vidée", "Annuler", () => { cellule.editeur.texte = ancien; });
      return;
    }
    const i = this.cellules.indexOf(cellule);
    this.cellules.splice(i, 1);
    cellule.noeud.remove();
    this.sauverBientot();
    this.majInvites();
    toastAction("Cellule supprimée", "Annuler", () => {
      this.inserer(cellule, Math.min(i, this.cellules.length));
      this.sauverBientot();
    });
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

  etatCellule(cellule, statut) {
    cellule.statut = statut;
    for (const s of ["vierge", "en-file", "en-cours", "en-erreur", "perimee"]) cellule.noeud.classList.toggle(s, s === statut);
  }

  vider(cellule) {
    cellule.sortie.innerHTML = "";
    cellule.pied.innerHTML = "";
    cellule.num.textContent = "[ ]";
    cellule.texteExecute = null;
    this.etatCellule(cellule, "vierge");
  }

  verifierPeremption(cellule) {
    if (cellule.texteExecute === null || ["en-cours", "en-file"].includes(cellule.statut)) return;
    const perimee = cellule.editeur.texte !== cellule.texteExecute;
    if (perimee && cellule.statut !== "perimee") {
      cellule.statutAvant = cellule.statut;
      cellule.piedAvant = cellule.pied.innerHTML;
      this.etatCellule(cellule, "perimee");
      cellule.pied.innerHTML = `<span>● Code modifié depuis l'exécution ·
        <span class="kbd-t">Maj</span>+<span class="kbd-t">Entrée</span> pour mettre à jour</span>`;
    } else if (!perimee && cellule.statut === "perimee") {
      this.etatCellule(cellule, cellule.statutAvant || "ok");
      cellule.pied.innerHTML = cellule.piedAvant || "";
    }
  }

  basculerRepli(cellule) {
    const flux = cellule.sortie.querySelector(".flux");
    const b = cellule.sortie.querySelector(".deplier");
    if (!flux || !b) return;
    const repliee = flux.classList.toggle("repliee");
    b.classList.toggle("sur-fondu", repliee);
    b.querySelector("button").textContent = repliee ? cellule.libelleRepli : "Replier";
  }

  /** Seuls les affichages (prints) se replient : le résultat, les figures et l'erreur restent visibles. */
  appliquerRepli(cellule, libelle) {
    const flux = cellule.sortie.querySelector(".flux");
    const b = cellule.sortie.querySelector(".deplier");
    if (!flux || !b) return;
    const seulTableau = flux.children.length === 1 && flux.querySelector(".so-df-boite");
    if (!seulTableau && flux.scrollHeight > HAUTEUR_REPLI + 60) {
      cellule.libelleRepli = libelle;
      flux.classList.add("repliee");
      b.hidden = false;
      b.classList.add("sur-fondu");
      b.querySelector("button").textContent = libelle;
    }
  }

  executer(cellule) {
    const code = cellule.editeur.texte;
    cellule.texteExecute = code;
    this.etatCellule(cellule, "en-file");
    cellule.num.textContent = "[*]";
    cellule.pied.innerHTML = `<span class="encours">En attente…</span>`;
    this.file = this.file.then(async () => {
      this.etatCellule(cellule, "en-cours");
      this.etat(true, cellule);
      cellule.editeur.effacerSurlignage();
      cellule.sortie.innerHTML = "";
      const debut = performance.now();
      const chrono = () => { cellule.pied.innerHTML = `<span class="encours">Exécution… ${duree((performance.now() - debut) / 1000)}</span>`; };
      chrono();
      const minuterie = setInterval(chrono, 100);
      try {
        const res = await api(`/api/parties/${this.pid}/executer`, { corps: { code, mission: this.mid, cellules: this.textes() } });
        this.compteur += 1;
        cellule.num.textContent = `[${this.compteur}]`;
        const r = rendreSorties(res, { nomFigure: `mission-${this.mid}-figure` });
        cellule.sortie.innerHTML = r.html;
        ajusterFigures(cellule.sortie);
        const d = res.duree ?? (performance.now() - debut) / 1000;
        const dureeTxt = `<span class="duree${d > 10 ? " longue" : ""}">${duree(d)}</span>`;
        if (res.erreur) {
          const l = res.erreur.ligne;
          if (l) cellule.editeur.surlignerLigne(l);  // R-ER-02 : la ligne en cause est aussi marquée dans l'éditeur
          this.etatCellule(cellule, "en-erreur");
          cellule.pied.innerHTML = `${l ? `<button type="button" class="lien" data-ligne="${l}" title="Aller à la ligne ${l}">● Erreur ligne ${l}</button>`
            : `<span class="ko">● Erreur</span>`}${dureeTxt}`;
        } else {
          this.etatCellule(cellule, "ok");
          const decompte = [r.affichages ? `${r.affichages} affichage${r.affichages > 1 ? "s" : ""}` : "",
            r.avertissements ? `${r.avertissements} avertissement${r.avertissements > 1 ? "s" : ""}` : "",
            r.figures ? `${r.figures} figure${r.figures > 1 ? "s" : ""}` : ""].filter(Boolean).join(" · ");
          cellule.pied.innerHTML = `<span class="ok">✓ Exécutée</span>${decompte ? `<span>· ${decompte}</span>` : ""}${dureeTxt}`;
        }
        this.appliquerRepli(cellule, r.libelleRepli);
        if (res.redemarre) toast("Le noyau a été redémarré : réexécutez les cellules nécessaires.", 5000);
        if (cellule.editeur.texte !== code) this.verifierPeremption(cellule);
      } catch (e) {
        cellule.num.textContent = "[!]";
        this.etatCellule(cellule, "en-erreur");
        cellule.sortie.innerHTML = e instanceof SessionExpiree ? "" : blocJeu(jeuDe(e));  // R-ER-23, M-ER-03 à M-ER-09
        cellule.pied.innerHTML = `<span class="ko">● Erreur</span>`;
      } finally {
        clearInterval(minuterie);
        this.etat(false);
        this.majInvites();
        this.apresExecution?.();
      }
    });
    return this.file;
  }

  executerTout() { this.cellules.forEach((c) => this.executer(c)); return this.file; }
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

/**
 * Met une raison d'indisponibilité en phrase : majuscule initiale et point final (sans doubler un point existant).
 * Les raisons du serveur sont écrites pour suivre « : » (minuscule, sans point) ; la page les affiche seules.
 */
function enPhrase(raison) {
  const t = String(raison ?? "").trim();
  if (!t) return "";
  return t[0].toLocaleUpperCase("fr") + t.slice(1) + (/[.!?…]$/.test(t) ? "" : ".");
}

/**
 * Page d'une mission injouable sur le fichier de la partie (C-03) : la raison en clair et le chemin de retour,
 * jamais une zone de travail vide (ni carnet, ni formulaire, ni brouillon). Le brief garde le demandeur et le
 * titre pour situer la mission ; l'espace de travail est remplacé par un seul message.
 */
function pageIndisponible(app, pid, d, { personne, position, total }) {
  app.innerHTML = `<div class="mission">
    <aside class="brief">
      <div class="demandeur">${avatar(personne, 38, personne.demandeur)}<div><b>${esc(personne.nom)}</b><span>${esc(personne.role)}</span></div></div>
      <div class="sur-titre">Mission ${position} sur ${total}</div>
      <h1>${esc(d.titre)}</h1>
    </aside>
    <section class="travail"><div class="indispo-page">
      <svg viewBox="0 0 48 48" width="44" height="44" aria-hidden="true"><circle cx="24" cy="24" r="20" fill="none" stroke="currentColor" stroke-width="2.5"/><path d="M10 38 38 10" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/></svg>
      <h2>Cette mission n'est pas jouable sur ce fichier</h2>
      <p class="raison">${esc(enPhrase(d.raison))}</p>
      <p class="muet">D'autres missions du dossier le sont : elles vous attendent sur la carte.</p>
      <a class="btn primaire grand" href="#/p/${pid}">Retour à la carte des missions</a>
    </div></section></div>`;
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------
/** Intervalle, en millisecondes, entre deux lectures de l'état du noyau pendant le chargement d'une mission. */
const SONDE_NOYAU_MS = 400;

/** Infobulles de l'état du réseau sur l'indicateur du noyau : textes M-NO-11 et M-NO-14 de `docs/specs/noyau.md`. */
const M_NO_11 = "Réseau ouvert : la règle de pare-feu du noyau n'est pas en service, le code exécuté peut se connecter à Internet. Pour la poser, voir l'aide « Ce que le bac à sable protège ».";
const M_NO_14 = "Connexions directes bloquées : le code exécuté ne peut pas ouvrir de connexion vers Internet. Ce que le bac à sable ne bloque pas : voir l'aide « Ce que le bac à sable protège ».";
/** Bouclier du lien d'aide de l'indicateur ; coché quand la sonde a constaté le blocage des connexions. */
const BOUCLIER = (coche) => `<svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 1.6 2.9 3.5v4.1c0 3.2 2.1 5.6 5.1 6.8 3-1.2 5.1-3.6 5.1-6.8V3.5z"/>${coche ? `<path d="m5.7 8 1.7 1.7 3-3.3"/>` : ""}</svg>`;

/**
 * Lien de l'indicateur du noyau vers l'aide du bac à sable, selon l'état du réseau que la sonde du noyau a mesuré
 * (R-NO-15) : « ouvert », la mention « réseau ouvert » avec l'infobulle M-NO-11 ; « bloque », un bouclier coché
 * avec M-NO-14, sans aucune mention ; pas encore mesuré, un bouclier neutre. La page n'affiche jamais un état qu'elle
 * n'a pas reçu du serveur.
 */
function lienReseau(reseau) {
  if (reseau === "ouvert") return `<a class="reseau ouvert" href="${ADRESSE_AIDE_BAC}" title="${esc(M_NO_11)}">réseau ouvert</a>`;
  const titre = reseau === "bloque" ? M_NO_14 : `Aide : ${TITRE_AIDE_BAC.toLowerCase()}`;
  return `<a class="reseau${reseau === "bloque" ? " bloque" : ""}" href="${ADRESSE_AIDE_BAC}" title="${esc(titre)}" aria-label="${esc(titre)}">${BOUCLIER(reseau === "bloque")}</a>`;
}

/**
 * Attend `promesse` (le chargement d'une mission, qui démarre le noyau s'il ne tourne pas) en lisant l'état du
 * noyau : tant que le serveur le dit en préparation, l'écran de chargement devient « Préparation du bac à sable… »
 * avec son explication (R-NO-14, maquette `bac-a-sable.html#preparation`). Le premier démarrage pose les droits du
 * bac à sable et peut durer une dizaine de secondes : un simple « Chargement… » laisserait croire à un blocage.
 */
async function attendreAvecPreparation(app, pid, promesse) {
  let fini = false;
  const page = location.hash;  // si le joueur part ailleurs pendant le chargement, la sonde n'écrit plus rien
  const sonder = async () => {
    while (!fini && location.hash === page) {
      try {
        const { etat } = await api(`/api/parties/${pid}/noyau`);
        if (fini || location.hash !== page) return;
        if (etat === "preparation" && !app.querySelector(".chargement.preparation")) {
          app.innerHTML = `<div class="chargement preparation" role="status"><div class="rond" aria-hidden="true"></div>
            <b>Préparation du bac à sable…</b>
            <p>Le premier démarrage peut prendre plus de temps. Le jeu vérifie le noyau avant d'exécuter votre code.</p>
            <a href="${ADRESSE_AIDE_BAC}">${esc(TITRE_AIDE_BAC)} →</a></div>`;
        }
      } catch { return; }  // la sonde n'est qu'un affichage : la requête principale dira l'erreur s'il y en a une
      await new Promise((r) => setTimeout(r, SONDE_NOYAU_MS));
    }
  };
  sonder();
  try { return await promesse; } finally { fini = true; }
}

/**
 * Page d'une mission. La partie (client, XP : `GET /api/parties/{pid}`, qui ne prend pas le verrou) et la mission
 * (qui attend le noyau, parfois longtemps) sont demandées ensemble, mais la barre du haut paraît dès que la partie
 * répond, sans attendre la mission : au rechargement, le joueur voit tout de suite où il est (T24). Le titre de la
 * mission s'ajoute à son arrivée. Si le joueur est parti ailleurs entre-temps (le fragment d'adresse a changé),
 * les réponses tardives n'écrivent ni la barre ni la page de la nouvelle destination.
 */
export async function pageMission(app, pid, mid) {
  const page = location.hash;
  const quitte = () => location.hash !== page;
  const promesseCarte = api(`/api/parties/${pid}`);
  promesseCarte.then((c) => { if (!quitte()) majBarre({ partie: c.partie, xp: c.partie.xp }); }, () => {});
  const promesseMission = api(`/api/parties/${pid}/missions/${mid}`);
  let carte, d;
  try {
    [carte, d] = await attendreAvecPreparation(app, pid, Promise.all([promesseCarte, promesseMission]));
  } catch (e) {
    if (quitte()) return;  // l'erreur d'une page abandonnée ne doit pas recouvrir la page où se trouve le joueur
    throw e;
  }
  if (quitte()) return;
  const partie = carte.partie;
  majBarre({ partie, titre: d.titre, xp: partie.xp });
  const toutes = carte.chapitres.flatMap((ch) => ch.missions);
  const position = toutes.findIndex((m) => m.id === mid) + 1;
  const personne = d.personne;  // qui formule la demande, selon le dossier du client (R-SC-18)
  const chapitre = carte.chapitres.find((ch) => ch.missions.some((m) => m.id === mid));
  const reponses = JSON.parse(JSON.stringify(d.suivi.reponses || {}));
  let variablesOuvertes = localStorage.getItem("variables") === "1";
  let empreintesVars = null;

  if (!d.disponible) {
    pageIndisponible(app, pid, d, { personne, position, total: toutes.length });
    return;
  }

  app.innerHTML = `<div class="mission ${variablesOuvertes ? "avec-variables" : ""}">
    <aside class="brief"></aside>
    <section class="travail"></section>
    <aside class="variables" ${variablesOuvertes ? "" : "hidden"}></aside></div>`;
  const brief = app.querySelector(".brief");
  brancherTermes(brief);  // termes du lexique dans l'erreur d'une soumission (R-ER-04)
  const travail = app.querySelector(".travail");
  const panneauVars = app.querySelector(".variables");

  // -- Brief -----------------------------------------------------------------
  const fournies = (d.fournies || []).map((f) => `<div class="fournie"><code>${esc(f.nom)}</code><span>${esc(f.description)}</span>
    <span class="forme">${f.forme ? (Array.isArray(f.forme) ? f.forme.join(" × ") : f.forme) : ""}</span></div>`).join("");
  const comps = (d.competences_detail || []).map((c) => `<div class="comp"><span>${esc(c.libelle)}</span>
    <button class="btn petit discret cours" data-cours="${esc(c.id)}" data-theme="${esc(c.cours)}" title="Lire la section « ${esc(c.libelle)} » du cours">Cours ↗</button></div>`).join("");
  brief.innerHTML = `
    ${chapitre && !chapitre.bulle_vue ? bulleInes(chapitre, "Compris, au travail") : ""}
    <div class="demandeur">${avatar(personne, 38, personne.demandeur)}<div><b>${esc(personne.nom)}</b><span>${esc(personne.role)}</span></div></div>
    <div class="sur-titre">Mission ${position} sur ${toutes.length}</div>
    <h1>${esc(d.titre)}</h1>
    <div class="md">${md(d.enonce)}</div>
    ${fournies ? `<div class="bloc"><div class="etiquette">Préparé pour vous dans le noyau</div>${fournies}</div>` : ""}
    ${d.consigne ? `<div class="bloc"><div class="etiquette">À rendre</div><div class="consigne md">${md(d.consigne)}</div></div>` : ""}
    <div class="bloc indices"></div>
    <div class="actions">
      <button class="btn primaire grand" data-a="soumettre">Soumettre</button>
      ${d.nb_indices ? `<button class="btn grand" data-a="indice" title="Coûte 20 points">Indice</button>` : ""}</div>
      <div class="actions" style="margin-top:6px"><button class="btn petit discret" data-a="solution" title="La mission ne rapportera plus de points">Voir la solution</button>
        <span class="capsule-suivi" data-suivi hidden></span></div>
    <div class="zone-verdict"></div>
    <div class="bloc"><div class="etiquette">Compétences travaillées</div><div class="comp-liste">${comps}</div></div>`;

  // Bulle d'Inès à la première ouverture du chapitre (R-SC-12) : fermée, elle ne revient plus d'elle-même.
  brief.querySelector(".bulle-ines [data-vu]")?.addEventListener("click", (e) => {
    e.currentTarget.closest(".bulle-ines").remove();
    bulleVue(pid, chapitre.id);
  });
  const zoneIndices = brief.querySelector(".indices");
  const zoneVerdict = brief.querySelector(".zone-verdict");
  const suiviTxt = brief.querySelector("[data-suivi]");
  function majSuivi(s) {
    if (!suiviTxt) return;
    const statut = { reussie: `Réussie · ${s.score} pts`, vue: "Solution vue", en_cours: "En cours", a_faire: "" }[s.statut] || "";
    suiviTxt.textContent = [statut, s.essais ? `${s.essais} essai${s.essais > 1 ? "s" : ""}` : ""].filter(Boolean).join(" · ");
    suiviTxt.hidden = !suiviTxt.textContent;
    suiviTxt.dataset.statut = s.statut;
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
  let reseau = null;  // état du réseau du noyau : « ouvert », « bloque », ou null tant qu'aucune sonde n'est connue
  let dernierEtat = [false];  // derniers arguments d'`etatNoyau`, pour redessiner l'indicateur quand `reseau` change
  const etatNoyau = (occupe, cellule = null, texte = null) => {
    const e = travail.querySelector(".etat-noyau");
    if (!e) return;
    dernierEtat = [occupe, cellule, texte];
    e.classList.toggle("occupe", occupe);
    const position = cellule && carnet ? carnet.cellules.indexOf(cellule) + 1 : 0;
    e.title = reseau === "bloque" ? M_NO_14 : "État du noyau Python";
    e.innerHTML = `<i></i><b>${texte || (occupe ? "Occupé" : "Prêt")}</b>${occupe && position ? `<span>· cellule ${position}</span>` : ""}${lienReseau(reseau)}`;
    e.style.cursor = occupe && cellule ? "pointer" : "";
    e.onclick = occupe && cellule ? (clic) => { if (!clic.target.closest("a")) cellule.noeud.scrollIntoView({ behavior: "smooth", block: "center" }); } : null;
  };
  /**
   * Relit l'état du réseau mesuré par la sonde du noyau, puis redessine l'indicateur (R-NO-15). À faire dès que le
   * noyau a pu (re)démarrer : mission affichée, « Redémarrer », fin d'une exécution (délai ou mémoire dépassés
   * relancent le noyau). La lecture ne démarre rien et n'attend pas le verrou de la partie.
   */
  const majReseau = async () => {
    try {
      const lu = (await api(`/api/parties/${pid}/noyau`)).reseau;
      reseau = lu === "ouvert" || lu === "bloque" ? lu : null;
    } catch { return; }  // simple affichage : l'indicateur garde son dernier état connu
    etatNoyau(...dernierEtat);
  };
  const barreOutils = `<div class="outils-nb">
      <button class="btn primaire" data-a="tout" title="Exécuter toutes les cellules, dans l'ordre">▶ Tout exécuter</button>
      <button class="btn" data-a="plus" title="Ajouter une cellule sous la cellule active (Alt+Entrée)">+ Cellule</button>
      <span class="sep"></span>
      <button class="btn" data-a="redemarrer" title="Repartir d'un noyau vierge : vos variables sont effacées, celles de la mission replacées">↻ Redémarrer</button>
      <span class="zone-reussite"></span>
      <div class="etat-noyau" title="État du noyau Python"><i></i><b>Prêt</b>${lienReseau(null)}</div>
      <button class="btn${variablesOuvertes ? " basculee" : ""}" data-a="vars" title="Afficher les variables du noyau">Variables ▸</button></div>`;
  let carnet = null;
  // Le cours s'ouvre dans un panneau : la mission, son carnet et le noyau restent tels quels (R-CO-21). Sert au brief
  // comme aux liens « Revoir le cours » des erreurs (R-ER-02).
  const ouvrirCours = (cid, ancre) => ouvrirPanneauCours({ cid, ancre, pid,
    ajouter: (texte) => { carnet.ajouter(texte, carnet.cellules.at(-1), false); carnet.sauverBientot(); } });
  const cellulesInit = d.suivi.cellules || (d.cellule_initiale ? [d.cellule_initiale] : []);
  if (d.type === "code") {
    travail.innerHTML = `${barreOutils}<div class="cellules"><div class="liste-cellules"></div>
      <button type="button" class="ajout" data-a="ajout">+ Cellule de code</button></div>`;
  } else {
    const jury = d.demandeur === "jury"
      ? `<div class="jury-bande">${personne.membres.map((j, k) => `<div class="membre">${avatar(j, 34, ROLES_JURY[k])}<div>${esc(j.nom)}<span>${esc(j.role)}</span></div></div>`).join("")}</div>` : "";
    travail.innerHTML = `<div class="formulaire">${jury}<div class="questions"></div></div>
      <details class="brouillon" ${d.type === "constats" ? "open" : ""}><summary>Brouillon de calcul (Python)</summary>${barreOutils}<div class="cellules"><div class="liste-cellules"></div>
      <button type="button" class="ajout" data-a="ajout">+ Cellule de code</button></div></details>`;
    rendreFormulaire(travail.querySelector(".questions"), d.formulaire || [], reponses, () => {});
  }
  const rafraichirVariables = async () => {
    if (!variablesOuvertes) return;
    try {
      const v = await api(`/api/parties/${pid}/variables`);
      const empreinte = (x) => `${x.type}|${(x.forme || []).join("x")}|${x.apercu}`;
      const resume = (x) => {
        if (x.forme?.length) return x.forme.map((n) => nombreDonnee(n)).join(" × ");
        if (x.type === "str") {
          const parts = x.apercu.split(/[\\/]/);
          const chemin = /^([A-Za-z]:)?[\\/]/.test(x.apercu);
          return chemin && parts.length > 2 ? `…${x.apercu.includes("\\") ? "\\" : "/"}${parts.slice(-2).join(x.apercu.includes("\\") ? "\\" : "/")}` : x.apercu;
        }
        const n = Number(x.apercu);
        return x.apercu !== "" && !Number.isNaN(n) && /^[-+.\d]/.test(x.apercu) ? nombreDonnee(n) : x.apercu;
      };
      panneauVars.innerHTML = `<h3>Variables <button class="btn petit discret" data-a="fermer-vars" title="Fermer">✕</button></h3>` +
        (v.length ? v.map((x) => {
          const change = empreintesVars && empreintesVars.get(x.nom) !== empreinte(x);
          return `<div class="variable${change ? " change" : ""}"><b>${esc(x.nom)}</b><span class="capsule" title="${esc(x.type === "str" ? x.apercu : "")}">${esc(x.type)}${resume(x) ? ` · ${esc(resume(x))}` : ""}</span></div>`;
        }).join("") : `<p class="muet">Aucune variable pour l'instant : exécutez une cellule.</p>`);
      empreintesVars = new Map(v.map((x) => [x.nom, empreinte(x)]));
      panneauVars.querySelector("[data-a=fermer-vars]").addEventListener("click", basculerVariables);
    } catch { /* le noyau redémarre */ }
  };
  function basculerVariables() {
    variablesOuvertes = !variablesOuvertes;
    localStorage.setItem("variables", variablesOuvertes ? "1" : "0");
    app.querySelector(".mission").classList.toggle("avec-variables", variablesOuvertes);
    panneauVars.hidden = !variablesOuvertes;
    travail.querySelector("[data-a=vars]")?.classList.toggle("basculee", variablesOuvertes);
    rafraichirVariables();
  }
  carnet = new Carnet(travail.querySelector(".liste-cellules"), { pid, mid, cellules: cellulesInit,
    apresExecution: () => { rafraichirVariables(); majReseau(); }, etat: etatNoyau, ouvrirCours });
  travail.querySelector(".ajout").addEventListener("click", () => carnet.ajouter("", carnet.cellules[carnet.cellules.length - 1]));
  const afficherReussite = (gain) => {
    const z = travail.querySelector(".zone-reussite");
    if (z) z.innerHTML = `<span class="reussite">✓ Mission réussie${gain ? ` · +${gain} XP` : ""}</span>`;
  };
  if (d.suivi.statut === "reussie") afficherReussite(0);
  travail.querySelector(".outils-nb").addEventListener("click", async (e) => {
    const a = e.target.closest("[data-a]")?.dataset.a;
    if (a === "tout") carnet.executerTout();
    if (a === "plus") carnet.ajouter("", carnet.active || carnet.cellules[carnet.cellules.length - 1]);
    if (a === "vars") basculerVariables();
    if (a === "redemarrer") {
      if (!confirm("Redémarrer le noyau ? Vos variables seront effacées ; celles fournies par la mission seront replacées.")) return;
      etatNoyau(true, null, "Redémarrage…");
      await api(`/api/parties/${pid}/redemarrer`, { corps: {} });
      await api(`/api/parties/${pid}/missions/${mid}`);
      etatNoyau(false);
      carnet.compteur = 0;
      carnet.cellules.forEach((c) => carnet.vider(c));
      carnet.majInvites();
      toast("Noyau redémarré : les variables fournies par la mission sont de nouveau en place.");
      rafraichirVariables();
      majReseau();
    }
  });
  rafraichirVariables();
  majReseau();

  // -- Actions -----------------------------------------------------------------
  brief.addEventListener("click", async (e) => {
    const cours = e.target.closest("[data-cours]");
    if (cours) {
      // Compétence du brief, ou lien de cours de l'erreur d'une soumission (son thème peut n'être connu qu'ici).
      const theme = cours.dataset.theme || await themeDeSection(cours.dataset.cours);
      if (theme) ouvrirCours(theme, cours.dataset.cours);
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
        if (r.ok && d.type === "code") afficherReussite(r.gain);
        if (r.gain) {
          partie.xp += r.gain;
          majBarre({ partie, titre: d.titre, xp: partie.xp });
        }
      } catch (err) { montrerErreur(zoneVerdict, err); }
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
    const epilogue = r.epilogue ? `#/p/${pid}/epilogue` : null;
    const suite = r.ok ? `<div class="actions">${epilogue ? `<a class="btn primaire" href="${epilogue}">Lire la lettre du client →</a>` : ""}
      ${r.suivante && !epilogue ? `<a class="btn primaire" href="#/p/${pid}/m/${r.suivante}">Mission suivante →</a>` : ""}
      ${r.jury ? `<button type="button" class="btn" data-a="jury">Relire le retour du jury</button>` : ""}
      <a class="btn" href="#/p/${pid}">Carte des missions</a></div>` : "";
    if (r.message_jeu) {
      // Soumission impossible à évaluer (R-ER-15 : M-ER-01, M-ER-02, M-NO-06) : un message du jeu, pas un verdict ;
      // l'essai n'est pas compté.
      zoneVerdict.innerHTML = `<div class="verdict neutre">${blocJeu({ ...r.message_jeu, action: null, code: null })}</div>`;
      zoneVerdict.scrollIntoView({ behavior: "smooth", block: "nearest" });
      return;
    }
    zoneVerdict.innerHTML = `<div class="verdict ${r.ok ? "ok" : "ko"}">
      <div class="titre">${r.ok ? "✓ Mission réussie" : "✗ Pas encore"}${r.gain ? `<span class="gain">+${r.gain} XP</span>` : ""}</div>
      ${r.message ? `<div class="md">${md(r.message)}</div>` : ""}
      ${details ? `<ul>${details}</ul>` : ""}
      ${r.erreur ? `<div class="verdict-erreur">${rendreErreur(r.erreur)}</div>` : ""}
      ${r.bilan ? `<div class="retenir"><b>À retenir</b>${md(r.bilan)}</div>` : ""}
      ${suite}</div>`;
    (zoneVerdict.querySelector(".actions") || zoneVerdict).scrollIntoView({ behavior: "smooth", block: "nearest" });
    // Soutenance réussie : le jury répond (R-SC-12), puis, après la finale, la lettre de livraison (R-SC-13).
    if (r.jury) {
      montrerJury(r.jury, chapitre.nom.toLowerCase(), epilogue);
      zoneVerdict.querySelector("[data-a=jury]").addEventListener("click", (e) => {
        e.stopPropagation();
        montrerJury(r.jury, chapitre.nom.toLowerCase(), epilogue);
      });
    }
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
