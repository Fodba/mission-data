# États d'une mission et d'un exercice

Lève l'ambiguïté du score (EF-09) : une solution vue avant réussite fige le score à 0, même si le joueur réussit ensuite ; une mission réussie peut être rejouée pour un meilleur score. Pour l'exercice, seul le premier passage fixe le résultat (R-EL-15).

```mermaid
stateDiagram-v2
    direction LR
    [*] --> a_faire
    a_faire --> en_cours : ouvrir
    en_cours --> en_cours : essai raté (−10 après le 1er) / indice (−20)
    en_cours --> reussie : soumettre juste\nscore = max(30, 100 − 20·indices − 10·(essais − 1))
    en_cours --> vue : voir la solution\nscore = 0
    vue --> vue : soumettre juste (score reste 0)
    reussie --> reussie : resoumettre\nseul un meilleur score remplace l'ancien
    reussie --> reussie : voir la solution (score gardé)
```

```mermaid
stateDiagram-v2
    direction LR
    [*] --> propose : tirage
    propose --> net : juste au 1er essai, sans indice
    propose --> en_travail : essai raté ou indice
    en_travail --> aide : juste
    propose --> vu : voir la solution
    en_travail --> vu : voir la solution
    propose --> passe : passer
    en_travail --> passe : passer
    net --> [*]
    aide --> [*]
    vu --> [*]
    passe --> [*]
```
