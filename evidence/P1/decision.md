# P1 — Calques et portrait frontal

Le portrait a été redessiné à la main en SVG d’après la planche A01 et l’illustration d’origine. Les références d’entrée sont des images RGB aplaties de 1 199 × 1 312 et 1 024 × 1 536 pixels. Le format 2 048 × 2 048 des exports correspond au nouveau document vectoriel. Les détails des planches n’ont pas été agrandis et réutilisés comme pixels source.

[Source éditable](../../assets/avatar/microalbert.svg) · [Manifeste](../../assets/avatar/manifest.json) · [Montage neutre RGBA](../../assets/avatar/neutral.png) · [Montage sur trois fonds](neutral-backgrounds.png)

Le vêtement, le cou, le visage, les oreilles et les deux masses de cheveux ont des silhouettes indépendantes. Le visage contient la peau sous les éléments animables, le volume du nez et les rides. Chaque œil comporte un blanc indépendant, un calque mobile regroupant l’iris et la pupille, et une paupière fermée indépendante. La bouche est divisée en cavité et langue, dents supérieures, lèvre inférieure et moustache. Les contours des yeux figurent dans le manifeste pour le masquage des pupilles pendant le regard. Le montage utilise la bouche au repos et masque les dents et les paupières fermées. Les PNG individuels contiennent les éléments non posés pour le moteur.

Le premier montage révélait des aplats géométriques sur les joues, une moustache peu ample et des mèches sombres. La version revue adoucit le modelé des joues, augmente le volume du nez et de la moustache, ferme les lèvres au repos et rehausse les blancs dans les cheveux. L’inspection sur fonds noir et vert a repéré des traits décoratifs débordant des silhouettes capillaires. Les traits sont maintenant découpés sur la silhouette de chaque masse.

Les fonds noir, blanc et vert montrent les filets de silhouette et les ouvertures entre les pointes de cheveux. Sur le montage neutre, la jonction entre le col et le cou est continue. Le dessin conserve le tweed brun, le gilet, le nœud bordeaux, le badge bleu et le visage âgé. Il reste plus symétrique et moins détaillé dans le rendu des textures que la planche A01. Les fractions visibles aux poses extrêmes, le rendu de la parole et les notes artistiques relèvent des captures du rig et de la recette P3.

## Reproduction

```sh
inkscape --version
python -c 'from PIL import Image; print(Image.__version__)'
python tools/export_avatar.py
python tools/inspect_avatar_art.py
python tools/export_avatar.py --verify
```

L’export extrait chaque groupe en préservant son repère et ses définitions SVG. Le vérificateur régénère les 19 PNG et le montage dans un répertoire temporaire, compare les pixels RGBA, contrôle les SHA-256 enregistrés et vérifie la cohérence du manifeste. Le détail des contrôles est consigné dans [le journal](art.log). Exécution de référence avec Inkscape 1.4 et Pillow 13.0.0.

Le statut artistique humain demeure en attente jusqu’au visionnage de la vidéo P3.
