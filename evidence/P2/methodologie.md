# Comparatif des moteurs · protocole

La comparaison utilise les 19 calques RGBA issus du portrait reconstruit en P1. Les deux moteurs reçoivent exactement le même repère 2D, les mêmes pivots, la même composition et les mêmes valeurs d'expression. La pose de départ et huit poses significatives sont exportées en PNG 1920 × 1080 avec transparence. Les différences de pixels vérifient la cohérence entre moteurs sur ces images. L'inspection visuelle et la recette indépendante restent nécessaires pour la fidélité à A01.

| Candidat | Implémentation et statut |
| --- | --- |
| A · Live2D | **Non exécuté.** L'éditeur officiel propose Windows et macOS. Aucun éditeur Linux ni modèle Cubism compatible issu des calques P1 n'était installé. Le SDK de diffusion Web a des conditions de publication distinctes. La faisabilité d'un essai reste ouverte sur une machine compatible et aucun score n'est attribué ici. [Téléchargement de l'éditeur](https://www.live2d.com/en/cubism/download/editor/) · [licence de publication](https://www.live2d.com/en/sdk/license/) |
| B · PixiJS | **Exécuté.** PixiJS 8.23.0 sous licence MIT. Chaque calque dispose d'une grille WebGL de 25 sommets. La bouche, le visage et la moustache utilisent une déformation continue du maillage. Le module officiel de compatibilité CSP évite l'évaluation dynamique. [Documentation PixiJS](https://pixijs.com/) |
| C · Blender et Three.js | **Exécuté en adaptation 2,5D.** Blender 4.3.2 fournit la grille et les morph targets en glTF. Three.js 0.187.0 rend les mêmes textures planes en WebGL 2. Cette adaptation permet de comparer le moteur et les morph targets sans transformer la planche A01 en modèle 3D volumétrique. [Manuel glTF Blender](https://docs.blender.org/manual/en/latest/addons/import_export/scene_gltf2.html) · [documentation Three.js](https://threejs.org/docs/) |

## Mesures et limites

- Trois répétitions séquentielles de 60 s par moteur, chacune après 10 s d'échauffement. Même Chromium 156.0.8078.79, viewport 1920 × 1080 et mêmes animations. Environnement Linux x86-64 AMD EPYC 9V74, 3 processeurs logiques exposés avec quota effectif de 2 CPU (`cpu.max` vaut `200000 100000`). Aucun périphérique `/dev/dri`. Chromium utilise ANGLE SwiftShader et le rendu est logiciel.
- Les intervalles mesurés séparent les callbacks `requestAnimationFrame`. La durée de soumission du rendu borne le travail synchrone côté JavaScript et WebGL, avec des commandes graphiques asynchrones. Les mesures d'inférence de MediaPipe chronomètrent l'appel modèle sur une image fixe. La latence mouvement-écran et la fluidité de la chaîne webcam sur Windows restent **BLOCKED**.
- La mesure MediaPipe utilise localement un JPEG d'exemple public 820 × 1024 en mode modèle VIDEO. Le test réduit l'image à un canvas 640 × 480 avec conservation des proportions et fournit des horodatages distincts. Il mesure 30 appels après 10 appels d'échauffement, puis présente des images vides au modèle. L'image source reste hors du dépôt. [Exemple MediaPipe](https://storage.googleapis.com/mediapipe-assets/portrait.jpg) · [documentation Face Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker)
- Toutes les requêtes navigateur hors boucle locale sont bloquées et journalisées pendant l'essai. Le test d'inférence ne transmet aucune image à l'extérieur.

## Reproduction

```sh
npm ci --ignore-scripts
python tools/install_model.py
curl --fail https://storage.googleapis.com/mediapipe-assets/portrait.jpg -o /tmp/microalbert-mediapipe-portrait.jpg
python tools/benchmark_renderers.py --port 8022 --out evidence/P2 --inference-image /tmp/microalbert-mediapipe-portrait.jpg
python tools/serve.py --port 8000
# Dans un second terminal
python tools/export_engine_comparison.py --port 8000
```

Ces commandes de comparaison utilisent Chromium avec Playwright pour Python, Pillow et FFmpeg. `tools/build_morph_plane.py` régénère les ressources Blender et GLB en lançant `blender --background --factory-startup --python tools/build_morph_plane.py`.
