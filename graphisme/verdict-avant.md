# Verdict de rendu : écran de mission, espace de code (avant)

Sources : `captures/code/avant/01_mission_vide.png` à `03_verdict.png` (mission 1, « Ouvrir l'export du client »).
Cible : `graphisme/maquettes/sorties.html`. Règles : `graphisme/charte-sorties.md`.
Panneau Variables : non visible sur les captures, défauts 22-23 tirés du CSS seul.

## Bloquant

1. **Sorties de `print` : un seul bloc de texte brut** (02_sorties_1, cellule [1]).
   Problème : cinq `print` donnent un seul `<pre>` de 18 lignes. On ne voit pas où finit un print et où commence le suivant. `dtype: object` et `dtype: int64` apparaissent comme du bruit. Les Series sont alignées avec des espaces, et la liste Python est affichée telle quelle avec crochets et guillemets.
   Correction : le noyau capture chaque appel à `print` à part, dans l'ordre, avec ses arguments d'origine. Chaque print devient un bloc à part :
   - un texte seul s'affiche en texte (police code, 13 px, interligne 1,55) ;
   - le motif `print('Libellé :', objet)` donne une ligne libellé/valeur `.so-kv` (libellé en `--encre-2`, valeur formatée en gras) ;
   - un objet imprimé seul (Series, DataFrame, liste, dict, ndarray, nombre) est rendu comme le même objet en résultat (voir 2 à 5), sans le texte `dtype:` ;
   - une liste de chaînes devient une rangée de puces `.so-puce` en police code.

2. **Nombres NumPy illisibles en dernière expression** (02_sorties_1, cellule [2]).
   Problème : `{'moyenne_age': np.float64(39.142636854279104), …}` affiche `np.float64(…)` et 15 décimales. Un joueur débutant ne retrouve pas sa valeur.
   Correction :
   - un dict de scalaires devient une table clé/valeur `.so-dict` : clé en code, valeur formatée selon la charte (`39.14`, `5.59`, `1 364`) ;
   - aucun `np.float64(`, `np.int64(` n'apparaît jamais ;
   - au survol d'une valeur, sa valeur exacte s'affiche (`title`).
   - un nombre seul en résultat s'affiche en grand (`.so-nombre`, 24 px, chiffres tabulaires).

3. **Erreur : pile interne de pandas, aucune explication** (02_sorties_2 et 02_sorties_3, cellule [5]).
   Problème :
   - on lit `KeyError : 'colonne_inexistante'` puis `frame.py, ligne 4113, dans __getitem__` et `base.py, ligne 3819, dans get_loc` ;
   - le joueur ne sait ni ce qui est faux ni quoi faire ;
   - le bloc rose pâle occupe une hauteur d'écran.

   Correction : un bloc `.so-erreur` avec :
   - un titre en français (« Colonne introuvable : `'colonne_inexistante'` ») ;
   - une phrase d'explication ;
   - la ligne fautive du code de la cellule, numérotée et surlignée ;
   - « Colonnes disponibles » en puces cliquables (un clic copie le nom) ;
   - « Vouliez-vous dire … ? », par proximité de nom (difflib), s'il y a un candidat ;
   - le nom technique (`KeyError`) et la pile replié dans « Détails techniques ». La pile ne garde que les frames de la cellule, jamais celles de `site-packages`.
   Les erreurs courantes ont toutes un message : liste minimale dans la charte, § Erreurs.

4. **On ne voit pas quelle sortie appartient à quelle cellule** (02_sorties_1 à 03).
   Problème : l'éditeur est une carte blanche et la sortie flotte en dessous sur le papier, sans cadre ni repère. Les sorties de [1] et [4] se confondent avec le fond. Les tableaux, eux, ont leur propre carte : il y a trois styles de conteneur pour un même rôle.
   Correction : la cellule est une seule carte `.carte-cellule`. L'éditeur est en haut. La zone de sortie `.sortie` est sous un filet `--filet-doux`, sur fond `--sortie-fond` (`#fcfbf8`), dans la même carte. Le pied `.pied-cellule` donne l'état et la durée. Les blocs de sortie sont espacés de 10 px. Les tableaux restent dans la carte, sans nouvelle ombre.

## Important

5. **Tableaux : 6 décimales, pas de séparateur de milliers, pas de forme** (02_sorties_1/2, `describe()`).
   Problème :
   - `1297.000000`, `13255.312182` ;
   - aucune indication de la taille du tableau ;
   - le tableau ne prend qu'un tiers de la largeur et laisse une carte vide à droite (`value_counts`, 02_sorties_2).
   Correction :
   - au-dessus du tableau, une ligne d'en-tête `.so-entete` donne le type et la forme (« DataFrame · 8 lignes × 3 colonnes ») ;
   - nombres formatés selon la charte (§ Nombres) : point décimal comme en Python, espace fine pour les milliers, 2 décimales au-delà de 1 ;
   - un flottant entier (`count`, `min`, `25%`) s'affiche sans décimales ;
   - la carte s'ajuste au tableau (`width: max-content; max-width: 100%`) ;
   - sous chaque nom de colonne, son type en petit ;
   - au-delà de 10 lignes, on montre les 5 premières et les 5 dernières, séparées par une ligne « ⋯ 1 354 lignes non affichées ».

6. **En-tête de `value_counts` décalé** (02_sorties_2, cellule [4]).
   Problème : la ligne `count` est en haut, la ligne `age` (nom de l'index) en dessous, et les âges sont affichés `18.0`.
   Correction : une Series ou un `value_counts` se rend en table à deux colonnes `.so-serie`, avec l'en-tête « age | nombre » sur une seule ligne. Les valeurs d'index flottantes entières s'affichent en entiers. Ajouter une barre de proportion discrète (`--accent-clair`) derrière les effectifs.

7. **Tableau NumPy imprimé avec des crochets et des retours à la ligne arbitraires** (02_sorties_2, `np.linspace`).
   Problème : `[0.         0.09090909 …  1.        ]` est coupé à l'endroit choisi par NumPy, et un crochet pend en fin de ligne.
   Correction : un bloc `.so-array` avec l'en-tête « array · 12 valeurs · float64 » et les valeurs en grille de cases, arrondies selon la charte (`0.0909`, `0.182`, `1`). Un tableau à 2 dimensions se rend comme un DataFrame sans index nommé, avec la forme `3 × 4`.

8. **L'avertissement n'est pas distingué et cite un nom interne** (02_sorties_3, cellule [6]).
   Problème : `<cellule-7>:2: UserWarning: …` s'affiche en noir comme un print. `cellule-7` ne correspond à aucun numéro visible, puisque la cellule affiche [6].
   Correction : un bandeau `.so-avert` sur fond `--ambre-clair`, avec un filet gauche `--ambre`, l'icône ⚠, « Avertissement » suivi de la ligne (« ligne 2 ») et le message. La catégorie (`UserWarning`) est en petit et grisée. Les avertissements sont toujours séparés du flux des prints. Deux avertissements identiques n'en font qu'un, avec un compteur ×n.

9. **Figure au style matplotlib par défaut** (02_sorties_3).
   Problème : les barres bleu `#1f77b4`, le cadre noir sur 4 côtés et « Frequency » en anglais tranchent avec la charte. La figure est collée au bord gauche et n'a pas d'action.
   Correction :
   - le noyau applique un style matplotlib à la charte : couleur 1 `--accent` `#1d6b66`, cycle `#1d6b66, #a8681a, #2f5f9e, #ad3b2b` ;
   - axes haut et droit masqués, grille horizontale `#ebe8e0`, police Segoe UI 10 pt, titre à gauche en 12 pt et 600 ;
   - fond blanc, DPI 144 affiché à la moitié pour la netteté.
   La figure va dans un cadre `.so-figure`, avec au survol les boutons « Agrandir » (fenêtre de zoom) et « Enregistrer l'image ».

10. **Aucun état d'exécution lisible sur la cellule** (toutes les captures).
    Problème :
    - pendant l'exécution, seul le crochet devient ambre ;
    - une cellule en erreur ([5]) affiche le même `[5]` gris qu'une cellule réussie ;
    - après une modification du code, l'ancienne sortie reste affichée comme si elle était à jour.
    Correction : quatre états visibles sur la carte, tous dans la maquette.
    - En cours : barre de progression indéterminée de 2 px `--ambre` en haut de la carte. Le pied affiche « Exécution… 2,1 s » avec un chrono et un bouton « Interrompre ». La gouttière montre une pastille ambre animée.
    - Réussie : pastille `--vert` dans la gouttière ; le pied affiche « ✓ 0,4 s ».
    - Erreur : filet gauche de 3 px `--rouge` sur la carte, pastille rouge, pied « Erreur ligne 1 ».
    - Périmée (code modifié depuis l'exécution) : sortie à 55 % d'opacité, pied « Code modifié : Maj+Entrée pour mettre à jour ».

11. **Ligne de code coupée sans indice** (02_sorties_1, cellule [2]).
    Problème : `np.int64(len(df_` est tronqué au bord de la carte, sans barre de défilement ni dégradé visible.
    Correction : activer le retour à la ligne avec retrait dans CodeMirror (`EditorView.lineWrapping`). La ligne poursuivie est en retrait de 4 ch, avec le marqueur ↪ en `--encre-3`.

12. **Barre d'outils du carnet : hiérarchie floue** (toutes les captures).
    Problème :
    - « Redémarrer le noyau » et « Variables » sont du texte nu à côté de deux boutons cadrés ;
    - aucun raccourci clavier n'est montré ;
    - « noyau prêt » est petit et grisé, alors que c'est le seul retour d'état global.
    Correction :
    - trois groupes : [▶ Tout exécuter] [+ Cellule] | [↻ Redémarrer] | à droite [Variables ▸] et l'état ;
    - tous sont des boutons de même hauteur (30 px) ; l'action dangereuse « Redémarrer » demande confirmation, car elle efface les variables ;
    - infobulles avec raccourci (« Exécuter la cellule — Maj+Entrée ») ;
    - l'état du noyau est une pastille (« Prêt », « Occupé… », « Redémarrage ») dans une capsule `--carte`.

13. **Outils de cellule : icônes muettes, suppression en rouge vif** (02_sorties_2/3).
    Problème : ▶ ↑ ↓ × sont sans libellé ni infobulle visible, et le × est accentué alors que c'est l'action destructive.
    Correction : icônes en `--encre-3`, survol en `--encre`. Chacune a une infobulle avec son raccourci. Le × ne passe en `--rouge` qu'au survol. La suppression s'annule par un toast « Cellule supprimée · Annuler » (5 s).

14. **État vide sans mode d'emploi** (01_mission_vide).
    Problème : une cellule pré-remplie, `[ ]`, et 700 px de papier vide. Le joueur ne sait pas qu'il faut Maj+Entrée ni comment ajouter une cellule.
    Correction :
    - sous la cellule non exécutée, une invite discrète `.invite` : « Maj+Entrée pour exécuter · Alt+Entrée pour exécuter et ajouter une cellule » ;
    - sous la dernière cellule, une zone « + Cellule de code » en pointillés, cliquable sur toute la largeur ;
    - la gouttière `[ ]` d'une cellule jamais exécutée montre une pastille creuse.

15. **Sorties longues non repliées** (02_sorties_1, cellule [1] : 18 lignes ; `describe()` : 8 lignes plus en-tête).
    Problème : une seule cellule pousse les suivantes hors de l'écran.
    Correction :
    - au-delà de 280 px de hauteur, la zone de sortie est repliée avec un dégradé vers le fond de la sortie ;
    - le bouton « Afficher tout (38 lignes) » la déplie, puis « Replier » ;
    - un tableau garde son propre plafond (420 px, défilement interne avec en-tête collant) et ne se replie pas en plus.

16. **Verdict : on le découvre en faisant défiler, sans lien avec le carnet** (03_verdict).
    Problème :
    - la colonne du brief défile et le fil d'Ariane du brief (avatar, numéro de mission) disparaît ;
    - « Mission suivante » est au ras du bas de l'écran ;
    - rien ne signale dans le carnet que la mission est réussie.
    Correction :
    - le verdict amène son propre défilement (`scrollIntoView({block:'nearest'})`) et garde le bouton « Mission suivante » visible ;
    - la barre d'outils du carnet affiche une capsule « ✓ Mission réussie · +100 XP » (`--vert-clair`) jusqu'au changement de mission ;
    - en cas d'échec, chaque point du verdict qui concerne une variable cite son nom en code, cliquable : il ouvre le panneau Variables sur cette variable.

## Mineur

17. **Durée minuscule et seulement au-delà d'1 s** (02_sorties_3 : « 1,2 s » en 11,5 px sous la figure).
    Correction : durée toujours affichée dans le pied de cellule, à droite, en 12 px `--encre-3` chiffres tabulaires. Elle passe en `--ambre` au-delà de 10 s.

18. **Double gouttière : `[n]` à gauche et numéros de ligne dans l'éditeur**.
    Problème : pour une cellule d'une ligne, le « 1 » est du bruit.
    Correction : masquer les numéros de ligne des cellules d'une à deux lignes, ou plus simplement les afficher en `#c9cdd2`. Les numéros de ligne cités par les erreurs doivent rester repérables : on les surligne au survol de l'erreur.

19. **« Voir la solution » et « en cours » sur une même ligne grise** (01, 03).
    Problème : le statut « en cours » se lit comme une étiquette du lien.
    Correction : statut sous forme de capsule (« En cours », puis « Réussie · 100 pts · 1 essai » en `--vert`), alignée à droite de l'en-tête « Mission 1 sur 95 ». « Voir la solution » devient un bouton tertiaire avec l'icône 👁 et l'infobulle « Coûte les points de la mission ».

20. **Contraste des métadonnées** : « Client, direction métier », « en cours » et « Cours 002 » sont en `--encre-3` `#87909b` sur blanc, soit ≈ 3,2:1, sous le seuil de 4,5:1 pour du texte de 12-13 px.
    Correction : `--encre-3` réservé aux textes décoratifs ou non essentiels (numéros de ligne, durée). Les métadonnées de 12-13 px passent en `--encre-2` `#48515d` (≈ 8,0:1).

21. **Crochets de correspondance de parenthèses en encadré** (02_sorties_3, cellule active, `plot(` … `)`).
    Problème : l'encadré gris épais se confond avec un curseur.
    Correction : style `.cm-matchingBracket` avec fond `--accent-clair` et sans bordure.

22. **Panneau Variables : valeur tronquée sans forme ni type lisible** (d'après `.variable em` : une ligne en ellipse).
    Correction : pour chaque variable, nom en code, puis type et forme en capsule (« DataFrame · 1 364 × 7 », « float · 39.14 »). Un clic sur un DataFrame affiche son aperçu (5 lignes) sous la ligne, au format `.so-df`.

23. **Panneau Variables : aucune mise en évidence de ce qui a changé**.
    Correction : après une exécution, les variables créées ou modifiées par la cellule ont un fond `--accent-clair` qui s'estompe en 1,5 s. Les variables attendues par « À rendre » (`df_brut`) sont épinglées en tête, avec une pastille verte quand elles existent.
