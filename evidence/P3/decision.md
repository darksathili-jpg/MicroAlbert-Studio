# P3 — Recette du pilote

**Gate P3 : BLOCKED.** Le prototype local, le rig et les contrôles reproductibles sont livrables. Le seuil artistique reste en défaut sur le visage. Les essais physiques et la validation humaine de la vidéo sont en attente. P4 n’a pas été lancé. [Revue indépendante](review/decision.md)

## Rig et intégration

Three.js est le moteur par défaut par décision P2. PixiJS reste accessible depuis le même point d’entrée local. P3 a repris le portrait pour renforcer les textures et ajouté la déformation différentielle du visage en yaw. Les décisions s’appuient sur le comparatif P2 figé à la révision `473a7c8` et sur les poses de la version révisée. [Comparatif](../P2/decision.md) · [Rig P3](rig.md) · [Poses P3](poses.png)

Le replay des deux moteurs et le chargement local du modèle ont passé le test Chromium. Le navigateur sans caméra a signalé `NotFoundError`. Une session séparée avec les périphériques synthétiques de Chromium a produit un WebM VP8/Opus à 1920 × 1080, puis détecté les événements injectés de déconnexion et de refus de permission. Les essais ont supprimé le fichier WebM temporaire. [Replay et modèle](browser-smoke.json) · [Capture et anomalies injectées](recording-smoke.json) · [Tests unitaires](verification.log)

## Mesures et limites

Les deux moteurs étaient sous le seuil de cadence temps réel sur Linux avec SwiftShader. Three.js a atteint 16,68–17,24 i/s, avec un p95 d’intervalle de 100 ms. PixiJS a atteint 12,51–13,36 i/s, avec un p95 de 133,2–150 ms. Les six séries utilisaient le même portrait P2 à 1920 × 1080. La cadence du fichier pilote est évaluée indépendamment de celle du rendu en direct. [Séries et seuils](../P2/decision.md)

Le p95 d’inférence isolée MediaPipe était de 36,50 ms sur 30 appels à partir d’une image d’exemple. La répétition avec P3, pendant l’encodage vidéo et les vérifications, a donné 220,1 ms dans ces conditions concurrentes. Sur cette image fixe, l’écart-type observé sous P3 était d’au plus 0,019° sur les trois rotations et 0,00051 pour l’ouverture de bouche. Les mesures sur image fixe ne caractérisent ni le jitter d’une webcam réelle ni la latence mouvement-écran. [Inférence P2](../P2/mediapipe-inference.json) · [Série fixe P3](tracking-static/mediapipe-inference.json) · [Protocole physique](latency-physical.json)

Le poste Cloud ne présente pas de caméra ni de micro physiques. La latence mouvement-écran, les mesures avec webcam et voix réelles, le poste Windows cible et la transparence OBS restent à recetter. La synchronisation vérifiée dans le pilote porte sur une voix de synthèse et le rendu du replay.

## Vidéo et synchronisation

Le pilote dure 60,000 s et contient 1 800 images H.264 à 1920 × 1080 et 30 i/s, avec une piste AAC de voix française synthétique. Le contrôle par corrélation audio et comparaison des trames décodées a passé les 12 événements mesurables. L’écart absolu maximal est de 16,009 ms pour un seuil de 80 ms. [Pilote](pilote.mp4) · [FFprobe](pilot-ffprobe.json) · [Mesures de synchronisation](sync-results.json)

La revue indépendante a décalé la piste audio de 200 ms sur une copie du pilote. Le contrôle a rejeté cette copie et mesuré une variation médiane de 200,0 ms. Le pilote d’origine a repassé le contrôle après restauration. [Essai contradictoire](review/audio-observations.json)
