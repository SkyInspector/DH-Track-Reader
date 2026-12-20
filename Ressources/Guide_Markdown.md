# Guide pratique Markdown

Markdown permet de mettre en forme du texte avec quelques caractères. Les exemples ci-dessous sont prévus pour l'aperçu Markdown de VS Code.

## Titres

Ajoute des `#` au début de la ligne. Plus il y en a, plus le titre est petit.

```md
# Titre principal
## Sous-titre
### Titre de niveau 3
```

## Paragraphes, espaces et retours à la ligne

Une ligne vide sépare deux paragraphes :

```md
Premier paragraphe.

Deuxième paragraphe.
```

Pour forcer un retour à la ligne sans créer un nouveau paragraphe, termine la ligne par une barre oblique inversée :

```md
Première ligne\
Deuxième ligne
```

On peut aussi utiliser la balise HTML `<br>`.

## Listes et tirets

Une liste à puces peut utiliser `-`, `*` ou `+` :

```md
- Premier élément
- Deuxième élément
  - Sous-élément
```

Pour une liste numérotée :

```md
1. Première étape
2. Deuxième étape
3. Troisième étape
```

Une ligne composée de trois tirets crée un séparateur horizontal. Laisse une ligne vide avant et après pour éviter toute confusion avec une liste :

```md
Texte au-dessus.

---

Texte en dessous.
```

## Mise en évidence du texte

```md
**Gras**
*Italique*
~~Barré~~
`Code dans une phrase`
```

Pour surligner, la balise HTML fonctionne dans l'aperçu VS Code :

```html
<mark>Texte à retenir</mark>
```

La syntaxe suivante est parfois reconnue, mais dépend du moteur Markdown utilisé :

```md
==Texte à retenir==
```

## Citations

Commence une citation avec `>` :

```md
> Ceci est une citation.
> Elle peut s'étendre sur plusieurs lignes.
```

## Liens

```md
[Texte du lien](https://example.com)
```

Pour créer un lien vers un autre fichier du projet, indique son chemin relatif :

```md
[Voir le guide](./Guide_Markdown.md)
```

## Images

Le texte entre crochets sert de description de l'image :

```md
![Description de l'image](images/photo.jpg)
```

Le chemin de l'image est relatif au fichier Markdown.

## Tableaux

Les tirets sous les titres séparent l'en-tête du contenu. Les deux-points permettent d'aligner les colonnes.

```md
| Roue | Diamètre | Dureté |
|:-----|:--------:|-------:|
| Modèle A | 70 mm | 78A |
| Modèle B | 75 mm | 80A |
```

## Cases à cocher

Les listes de tâches sont pratiques pour un suivi :

```md
- [ ] À faire
- [x] Terminé
```

## Code

Pour du code dans une phrase, entoure-le d'accents graves : `console.log("Bonjour")`.

Pour plusieurs lignes, utilise trois accents graves. Tu peux préciser le langage pour activer la coloration syntaxique :

````md
```js
const message = "Bonjour";
console.log(message);
```
````

## Afficher un caractère Markdown sans le mettre en forme

Ajoute une barre oblique inversée devant le caractère :

```md
\*Ces astérisques restent visibles\*
```
