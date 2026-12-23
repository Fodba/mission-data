// Éditeur de cellule (CodeMirror 6, empaqueté localement sous window.CM).

const C = window.CM;

const style = C.HighlightStyle.define([
  { tag: C.tags.keyword, color: "#8a3ffc", fontWeight: "500" },
  { tag: [C.tags.string, C.tags.special(C.tags.string)], color: "#1d7a46" },
  { tag: C.tags.number, color: "#b05a00" },
  { tag: C.tags.comment, color: "#8a929c", fontStyle: "italic" },
  { tag: [C.tags.function(C.tags.variableName), C.tags.function(C.tags.propertyName)], color: "#1f5fa8" },
  { tag: C.tags.definition(C.tags.variableName), color: "#1a1f26", fontWeight: "600" },
  { tag: [C.tags.bool, C.tags.null], color: "#b05a00" },
  { tag: C.tags.operator, color: "#5b6470" },
  { tag: C.tags.className, color: "#a8681a" },
  { tag: C.tags.propertyName, color: "#2b4a6f" },
]);

export function creerEditeur(parent, texte, { executer, executerEtSuivre, executerEtInserer, focus, changement } = {}) {
  const touches = C.Prec.highest(C.keymap.of([
    { key: "Shift-Enter", run: () => { executerEtSuivre?.(); return true; } },
    { key: "Mod-Enter", run: () => { executer?.(); return true; } },
    { key: "Alt-Enter", run: () => { executerEtInserer?.(); return true; } },
  ]));
  const vue = new C.EditorView({
    parent,
    state: C.EditorState.create({
      doc: texte || "",
      extensions: [
        touches,
        C.lineNumbers(),
        C.history(),
        C.drawSelection(),
        C.indentOnInput(),
        C.bracketMatching(),
        C.closeBrackets(),
        C.autocompletion(),
        C.indentUnit.of("    "),
        C.EditorState.tabSize.of(4),
        C.python(),
        C.syntaxHighlighting(style),
        C.EditorView.lineWrapping,
        C.placeholder("Écrivez du Python ici…"),
        C.keymap.of([...C.closeBracketsKeymap, ...C.defaultKeymap, ...C.historyKeymap, ...C.completionKeymap, C.indentWithTab]),
        C.EditorView.updateListener.of((u) => {
          if (u.focusChanged && u.view.hasFocus) focus?.();
          if (u.docChanged) changement?.();
        }),
      ],
    }),
  });
  let ligneMarquee = null;
  return {
    vue,
    get texte() { return vue.state.doc.toString(); },
    set texte(t) { vue.dispatch({ changes: { from: 0, to: vue.state.doc.length, insert: t } }); },
    focus() { vue.focus(); },
    /**
     * Surligne la ligne `n` (R-ER-02 : la ligne en cause d'une erreur). Le marquage est posé sur la ligne affichée,
     * sans décoration d'état : il disparaît dès que la ligne est redessinée, donc à la première modification du texte.
     */
    surlignerLigne(n) {
      this.effacerSurlignage();
      const ligne = vue.state.doc.line(Math.min(Math.max(1, n), vue.state.doc.lines));
      const { node } = vue.domAtPos(ligne.from);
      const noeud = (node.nodeType === 1 ? node : node.parentElement)?.closest(".cm-line");
      if (noeud) { noeud.classList.add("ligne-en-erreur"); ligneMarquee = noeud; }
    },
    /** Retire le surlignage de la ligne en cause. */
    effacerSurlignage() {
      ligneMarquee?.classList.remove("ligne-en-erreur");
      ligneMarquee = null;
    },
    /** Place le curseur au début d'une ligne (numérotée à partir de 1). */
    allerLigne(n) {
      const ligne = vue.state.doc.line(Math.min(Math.max(1, n), vue.state.doc.lines));
      vue.dispatch({ selection: { anchor: ligne.from }, scrollIntoView: true });
      vue.focus();
    },
  };
}

/**
 * Lecteur de code en lecture seule (cellules des cours, R-CO-15) : même coloration que l'éditeur, sans numéros de
 * ligne ni saisie (`contenteditable="false"`). Le texte reste sélectionnable et copiable.
 */
export function creerLecteur(parent, texte) {
  return new C.EditorView({
    parent,
    state: C.EditorState.create({
      doc: texte || "",
      extensions: [
        C.EditorState.readOnly.of(true),
        C.EditorView.editable.of(false),
        C.python(),
        C.syntaxHighlighting(style),
        C.EditorView.lineWrapping,
      ],
    }),
  });
}
