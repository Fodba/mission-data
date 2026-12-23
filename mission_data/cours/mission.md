# Comprendre la demande du client

## Ouverture {#intro}
### De quoi parle ce cours
Un client ne vous demande jamais « un modèle » : il vous raconte un problème. Dans le dossier que le cabinet vous confie, la lettre du client dit ce qu'il cherche à décider, avec quelles données et pour quand. Ce cours vous apprend à y repérer ce qu'on cherche à prédire, ce qui peut aider à le prédire, et ce qui n'a rien à faire dans l'analyse.

### Ce que vous saurez faire
- Distinguer la [[cible]], les [[variable explicative|variables explicatives]] et les colonnes à écarter dans un fichier.

### À lire avant
Rien : c'est le point de départ du parcours.

## Qui joue quel rôle dans le fichier {#prep.roles}
### L'essentiel
Dans un tableau de données, toutes les colonnes n'ont pas le même rôle. Une colonne est ce que le client veut connaître à l'avance : on l'appelle la [[cible]]. D'autres colonnes décrivent la situation et peuvent aider à deviner la cible : ce sont les [[variable explicative|variables explicatives]]. Enfin, certaines colonnes ne servent à rien, comme un numéro de ligne, ou trichent, parce qu'elles ne sont connues qu'après coup. Avant d'écrire la moindre ligne de code, il faut donc relire la lettre du client et trancher : que veut-il savoir, et que saura-t-il au moment de demander la réponse ?

### En pratique
```python
# on ouvre le fichier d'exemple du cabinet
import pandas as pd
df = pd.read_csv("assurance.csv")

# la question du client : « combien va coûter ce nouvel assuré ? »
cible = "charges"
explicatives = [c for c in df.columns if c != cible]
print("cible :", cible)
print("explicatives :", explicatives)
```
Comment lire ce résultat : le client veut prévoir le coût annuel d'un assuré, donc la colonne `charges` est la cible. Les six autres colonnes décrivent la personne (âge, corpulence, tabac, région…) : ce sont des informations qu'on connaît avant de signer le contrat, donc des variables explicatives légitimes.

### Le piège
Prendre pour variable explicative une colonne qui contient déjà la réponse, ou qui n'existera pas le jour de la prédiction. Le modèle paraîtrait excellent sur le papier et échouerait en situation réelle. La mission vous le signalera quand une colonne « trop belle » apparaît.

### À retenir
- Une cible, des variables explicatives, et des colonnes à écarter : on les nomme avant de coder.
- La question du client décide de la cible, pas la disposition du fichier.

## Sources {#sources}
- Brief métier sur la prédiction des charges d'assurance (PDF), `brief_assurance1.ipynb`, présentation 1, `brief-machine-learning/README.md` : adapté pour Mission Data.
