# MicroAlbert Studio

Pilote local de microAlbert. Le portrait frontal reprend les éléments d’identité de la planche A01. Le moteur déforme des calques indépendants pour les poses, le regard, les clignements et la bouche. La fidélité du portrait et des expressions reste soumise à la recette vidéo.

## Démarrer le prototype

Prérequis : Python 3.11+, Node.js 24 avec npm et Chromium ou Chrome avec WebGL 2. Depuis la racine du dépôt :

```sh
npm ci
python tools/install_model.py
python tools/serve.py
```

Ouvrir [MicroAlbert sur localhost](http://127.0.0.1:3000/studio/). La préparation télécharge les dépendances épinglées et vérifie le SHA-256 du modèle. Le serveur se limite à la boucle locale. En mode webcam, le navigateur demande l’autorisation et traite les images en mémoire. Le bouton de calibration prend des échantillons du visage au repos. L’enregistrement du portrait et du micro démarre sur action explicite pendant une session webcam. Le fichier WebM s’enregistre depuis la page sur cet appareil. Le replay est déterministe et accessible sans webcam. Three.js est le moteur par défaut. Le paramètre `?engine=pixi` permet de lancer PixiJS pour comparaison.

## Sources et preuves

- [Source SVG éditable](assets/avatar/microalbert.svg), [calques](assets/avatar/layers/) et [manifeste](assets/avatar/manifest.json).
- [Prévol P0](evidence/P0/decision.md), [reconstruction P1](evidence/P1/decision.md), [comparatif P2](evidence/P2/) et [recette P3](evidence/P3/).
- [Contrats de production](contracts/) et [plan des phases](PLANS.md).

```sh
python -m pip install -r requirements-dev.txt
python tools/check.py
python tools/check_avatar.py
python tools/export_avatar.py --verify
npm test
python -m unittest discover -s tools -v
python tools/smoke_browser.py --chromium /chemin/vers/chromium
python tools/smoke_recording.py --chromium /chemin/vers/chromium
```

Inkscape 1.4 est requis pour réexporter les calques et vérifier leur concordance avec le SVG. Blender 4.3.2 peut régénérer le modèle de grille glTF utilisé par Three.js. FFmpeg et FFprobe servent à la capture et aux contrôles de la vidéo. Le test navigateur utilise Chromium installé localement. Sur un poste sans webcam, ajouter `--check-no-camera` pour vérifier le chargement de MediaPipe et le traitement du cas sans périphérique.

Le prototype s’arrête au pilote P3. Les mesures comparatives P2 se reproduisent depuis la révision `473a7c8`, avec les entrées détaillées dans [le manifeste P2](evidence/P2/inputs.sha256). La fluidité matérielle Windows, la latence mouvement-écran, la prise de son réelle et OBS ont des critères de recette propres. Consulter les décisions de phase pour les mesures observées et les cas encore bloqués.
