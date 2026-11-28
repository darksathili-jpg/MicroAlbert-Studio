# P0 — Prévol

**PASS pour l’inventaire, le clonage et l’intégrité du kit.** Le dépôt GitHub officiel était public et sans référence Git. Le premier accès shell a échoué à joindre le proxy. La lecture et le clonage ont réussi via l’exécution autorisée. L’archive a passé le contrôle ZIP, les quatre SHA-256 correspondent au verrou et le test d’altération passe.

## Poste et outils

- Linux x86-64, 3 vCPU AMD EPYC 9V74, 9,7 Gio de mémoire. Aucun nœud caméra, audio ou GPU dans le conteneur. Une mesure de rendu logiciel ici ne vaut pas mesure Windows cible.
- Blender 4.3.2, Inkscape 1.4, GIMP 3.0.4 et Chromium 156 disponibles. FFmpeg et FFprobe 7.1.5, Node 24.22.3, npm 11.19.1 et Python 3.12.14 disponibles. OBS, Krita et exécutables eSpeak absents au prévol initial. Les chemins et sorties des sondes figurent dans `preflight.json`.
- Le kit fournit quatre images, dont A01 et l’original. Aucune source de production en calques ni modèle animé préexistant. L’identité se reconstruit sous contrôle visuel. Les deux planches explicatives restent des références de méthode.

## Candidats

- Live2D Cubism. Documentation et page officielle de licence accessibles. Live2D soumet le téléchargement à ses licences propriétaire et ouverte. La publication peut exiger un accord distinct, avec exceptions indiquées pour les particuliers et petites entreprises selon le type d’application. L’éditeur et un modèle Cubism sont absents au prévol. Aucun achat et aucun score à partir de la documentation seule. [Documentation du SDK](https://docs.live2d.com/en/cubism-sdk-manual/top/) · [Conditions de publication](https://www.live2d.com/en/sdk/license/)
- PixiJS/WebGL. Candidat 2D privilégié pour le comparatif, sous réserve d’une version locale épinglée et de l’exécution du même replay sur les mêmes calques. Le registre npm a répondu HTTP 200 par le réseau autorisé. [PixiJS](https://pixijs.com/)
- Blender/glTF et Three.js. Blender est installé et Three.js est documenté. Comparer sur adaptation 2D si faisable. Une reconstruction volumétrique fidèle demanderait une source supplémentaire et une recette artistique distincte. La page du manuel Blender a renvoyé HTTP 403 depuis cet environnement. [Manuel Blender](https://docs.blender.org/manual/en/latest/) · [Three.js](https://threejs.org/docs/)
- MediaPipe Face Landmarker. Vérifier dépendance et modèle locaux avant le branchement. Une exécution sur une fixture ne vaut pas validation du suivi physique. [Documentation Face Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker)
- OBS. Documentation accessible. Installation, transparence et capture OBS sur Windows à vérifier lorsque le poste cible est disponible. [OBS](https://obsproject.com/)

Aucun score moteur ni seuil de performance évalué en P0. Les constats expérimentaux et licences des versions effectivement employées sont consignés en P2/P3.
