# Parole du pilote et contrôle audio/vidéo

Le replay utilise une voix française eSpeak NG 1.52.0, synthétisée localement avec un réglage de 140 mots/minute. La piste FLAC conserve l'échantillonnage d'origine à 22 050 Hz. Les événements phonétiques IPA sont lus dans le rappel du moteur de synthèse avec leur position en échantillons, puis traduits en ouvertures, arrondis et étirements de bouche. Une interpolation relie leurs centres temporisés. Les fermetures bilabiales ont un visème fermé. La voix est signalée dans la vidéo. Les données sont issues du texte du scénario et de la synthèse locale.

Le test compare, pour chaque événement, une zone de la bouche sur neuf trames avec les pixels effectivement décodés du MP4. Il repère séparément le même événement dans la piste AAC décodée par corrélation locale avec la piste FLAC. Les deux résultats utilisent les horodatages du MP4. Une détection ambiguë ou un décalage absolu supérieur à 80 ms fait échouer le contrôle. Une cadence de 30 images/s associe chaque centre phonétique à la trame la plus proche, avec une quantification maximale de 16,7 ms.

## Reproduction sous Debian

Le contrôle utilise Python avec NumPy, Pillow et Playwright, Chromium et FFmpeg avec libx264. Les dépendances des moteurs de rendu sont installées à la racine du projet. La synthèse utilise les paquets Debian `libespeak-ng1` et `espeak-ng-data`. Si les paquets sont extraits dans un dossier local, transmettre son dossier de bibliothèques dans `LD_LIBRARY_PATH` et le parent d'`espeak-ng-data` via `--data-parent`. Les versions et empreintes utilisées figurent dans [speech-dependencies.txt](speech-dependencies.txt).

Depuis la racine du projet avec les calques candidats installés

```bash
python tools/pilot_speech.py
python tools/pilot_capture.py --engine three
python tools/pilot_sync.py --video evidence/P3/pilote.mp4 --report evidence/P3/sync-results.json
python -m unittest discover -s tools -p test_pilot_sync.py -v
```

L'export ouvre un serveur éphémère sur 127.0.0.1, filtre les requêtes du navigateur et ferme le serveur après encodage. Il affiche la perte et la reprise du suivi scénarisé. Cette capture à pas de temps déterministe fournit le fichier de démonstration. La fluidité du rendu en temps réel et sa latence sont mesurées séparément. Le cadrage, les visèmes et l'intelligibilité du pilote restent soumis au visionnage.
