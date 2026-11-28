# Revue indépendante du pilote P3

**Gate P3 BLOCKED.** La latence mouvement-écran sur le poste Windows cible et l’approbation artistique utilisateur restent à établir. Le visage du portrait révisé reste sous le seuil visuel contractuel de 4/5. Cette revue est menée par un agent distinct des auteurs des actifs, du rendu et de la vidéo.

## Contrôles contradictoires

| Défaut injecté en copie isolée | Observation | Statut du contrôle |
| --- | --- | --- |
| Planche A01 dans le calque visage | Le contrôleur initial rejetait la planche RGB brute et acceptait la planche convertie en RGBA aux bonnes dimensions. Le contrôle d’empreinte rejette désormais les deux. Un réexport indépendant rejette aussi la version RGBA accompagnée d’une empreinte recalculée. Les calques restaurés repassent les deux contrôles. | PASS |
| Calque RGBA opaque | L’absence de marge transparente est détectée. La restauration repasse le contrôle. | PASS |
| Inversion anatomique G/D | Le test des coefficients de clignement de l’adaptateur échoue après inversion. Dans Pixi puis Three, le clignement gauche affecte respectivement 4 328 et 4 360 pixels exclusivement à droite de l’écran. Le clignement droit affecte 4 616 et 4 641 pixels exclusivement à gauche. L’inversion des trames échoue aussi. | PASS |
| Paramètre `NaN` | L’adaptateur rejette un coefficient non fini. Le filtre rejette un yaw non fini et conserve le dernier état valide. | PASS |
| Latence artificielle supérieure à 150 ms | Sur la série synthétique de contrôle, le seuil rejette l’ajout de 200 ms. La mesure physique reste bloquée. | PASS du contrôle de seuil |
| Décalage audio ajouté de 200 ms | Le MP4 original et la copie restaurée passent sur 12 événements. Le retard injecté est rejeté. Le décalage absolu maximal passe de 16,009 à 214,422 ms, avec un déplacement médian de 200,000 ms. | PASS |
| Requête externe injectée | Dans Chromium et sur le serveur de Studio, Pixi et Three démarrent. La politique `connect-src` intercepte la requête injectée avant transfert. Le modèle MediaPipe local démarre aussi sur une trame vide, avec zéro visage détecté. Le document restauré démarre sans appel externe. | PASS sur les parcours exécutés |
| Preuve retirée | La suppression de la preuve de composition sur trois fonds bloque son contrôle. La copie restaurée présente l’empreinte SHA-256 initiale. | PASS |

Les journaux JSON consignent les commandes, les codes de retour, les observations et les vérifications de restauration. La première recette réseau a reproduit un démarrage Pixi bloqué par la CSP et une URL WASM avec double `/` rejetée par le serveur. Les essais suivants chargent Pixi et le modèle avec les corrections intégrées. [Journaux réseau Pixi](network-pixi.json) · [Journaux réseau Three](network-three.json) · [Données de structure](layer-observations.json) · [Adaptateur](tracking-observations.json) · [Trames Pixi et Three](eye-frame-observations.json) · [Seuil de latence](latency-observations.json) · [Injection audio](audio-observations.json) · [Pièces présentes et retirées](evidence-observations.json)

## Référence du comparatif P2

Échelle contractuelle de 0 à 5. Le montage neutre est inspecté sur noir, blanc et vert. Neuf trames de chaque moteur proviennent du même replay contractuel sur les 19 calques du comparatif figé au commit `473a7c8`. Les deux moteurs obtiennent les mêmes notes sur les poses examinées. [Montage neutre](../../P1/neutral-backgrounds.png) · [Planche A01](../../../references/A01-validee.png) · [Neutre Pixi](../../P2/pixi-neutral.png) · [Neutre Three](../../P2/three-neutral.png) · [Yaw +20°](../../P2/pixi-yaw-positive.png) · [Yaw −20°](../../P2/pixi-yaw-negative.png) · [Roll](../../P2/pixi-roll.png)

| Critère | Note | Observation |
| --- | ---: | --- |
| Silhouette | 4/5 | Le buste et la grande chevelure claire ébouriffée permettent d’identifier le personnage. Les contours se détachent sur chacun des trois fonds. |
| Visage | 3/5 | La moustache blanche, les rides et les sourcils sont présents. Les volumes et le dessin du visage lissent le caractère âgé et anguleux de la planche. |
| Texture | 3/5 | Le tweed a un motif visible. Les aplats et dégradés de peau et de cheveux restent plus réguliers que les hachures, l’encrage et le modelé de la planche. |
| Tenue | 4/5 | Le tweed marron, le gilet, le nœud bordeaux et le badge bleu sont lisibles. |
| Mouvement | 3/5 | Clignements séparés et inclinaison latérale lisibles. Aux deux extrêmes de yaw, le visage reste frontal et se translate et se comprime. L’absence d’asymétrie de perspective limite la lecture d’un véritable tour de tête. |
| Bouche | 4/5 sur poses | Les états neutre, ouvert et arrondi se distinguent. La moustache conserve sa lecture lors de l’ouverture. Synchronie et transitions à vérifier sur le MP4. |

[Clignement gauche](../../P2/pixi-blink-left.png) · [Clignement droit](../../P2/pixi-blink-right.png) · [Ouverture](../../P2/pixi-jaw.png) · [Arrondi](../../P2/pixi-round.png)

## Recette visuelle indépendante P3

Le portrait retouché introduit des hachures dans les cheveux, davantage de modelé de peau et une trame de tweed plus fine. Les rotations montrent une compression différenciée des yeux, un nez qui se déplace par rapport aux yeux et une asymétrie relative des joues. L’inspection porte sur le montage neutre, six poses rendues dans Three et des séquences de trames tirées du MP4 final. [Montage neutre P3](../neutral-backgrounds.png) · [Poses finales](../poses.png)

| Critère | Note P3 | Observation |
| --- | ---: | --- |
| Silhouette | 4/5 | Buste identifiable, grande chevelure ébouriffée et contours lisibles sur les trois fonds. |
| Visage | 3/5 | Les hachures donnent plus d’âge au visage. Les yeux ronds de grande taille et les volumes des joues gardent un caractère moins anguleux que les expressions de la planche A01. |
| Texture | 4/5 | Les mèches, les rides et le tweed sont maintenant lisibles à la taille du portrait. |
| Tenue | 4/5 | Les quatre éléments contractuels restent lisibles. |
| Mouvement | 4/5 | Le yaw est lisible des deux côtés avec déformation asymétrique. Les trames du pilote montrent le raccord cou/col tenu jusqu’aux inclinaisons opposées, le retour au neutre durant la perte scénarisée et la reprise annoncée. |
| Bouche | 4/5 | Ouverture et arrondi sont lisibles. La séquence rapprochée montre l’ouverture de l’articulation sous la moustache, puis la refermeture sans détachement des lèvres ou des dents dans les trames examinées. |

## Pilote et synchronisation

FFprobe identifie 1 800 trames H.264, 1920 × 1080, une cadence de 30 i/s, une piste AAC et une durée totale de 60,000 s. Les trames décodées couvrent l’introduction neutre, la phrase prescrite sous-titrée, les variations d’expression, les rotations et la perte/reprise du scénario. Les mentions de replay et de voix synthétique sont visibles. [Vidéo pilote](../pilote.mp4) · [Contrôle FFprobe](../pilot-ffprobe.json) · [Planches de séquences](video-scenes.jpg) · [Douze trames de bouche successives](video-mouth-sequence.jpg)

Le test contradictoire extrait de nouveau les données des deux pistes du MP4 de livraison. Les 12 événements sont mesurables et chacun respecte la limite de ±80 ms sur la version originale et sa restauration. L’ajout de +200 ms en réencodant exclusivement la piste audio laisse la piste vidéo intacte et échoue au contrôle. Les empreintes du fichier original et de la copie restaurée concordent. [Mesures d’origine](../sync-results.json) · [Contrôle contradictoire](audio-observations.json)

L’examen par l’agent repose sur des trames horodatées, des trames successives et des analyses des pistes décodées. Le visionnage humain avec son à vitesse normale et au quart de vitesse ainsi que l’approbation utilisateur restent en attente.

## Fluidité et latence

Le recalcul indépendant des CSV concorde avec les six répétitions du comparatif P2. La retouche et le yaw P3 ont suivi ces mesures. Le protocole utilise trois mesures de 60 s après 10 s d’échauffement par moteur, sur Chromium et SwiftShader en 1920 × 1080. [Recalcul et contrôles](metrics-observations.json) · [Pixi brut](../../P2/pixi-raw.csv) · [Three brut](../../P2/three-raw.csv)

| Moteur | Images par seconde observées | p95 entre trames | Trames > 100 ms | Minimum de recette dans cet environnement |
| --- | ---: | ---: | ---: | --- |
| PixiJS 8.23.0 | 12,51–13,36 | 133,2–150 ms | 12,97–15,82 % | FAIL |
| Three.js 0.187.0 | 16,68–17,24 | 100 ms | 3,40–3,86 % | FAIL |

Three est le moteur le plus rapide dans la comparaison observée. Le p95 de soumission CPU graphique varie entre 0,4 et 1,1 ms selon les répétitions. Les valeurs mesurent des appels internes et la cadence du replay logiciel. La mesure interne de l’inférence MediaPipe porte sur 30 appels sur une image publique de test. Les essais webcam physique, la latence mouvement-écran étalonnée et la performance Windows restent BLOCKED. [Protocole et blocage mesure physique](../latency-physical.json) · [Échantillons inférence](../../P2/mediapipe-inference.json)

Sur l’image d’essai fixe souriante, le recalcul des écarts types donne 0,0011° en yaw, 0,0184° en pitch, 0,0105° en roll et 0,00050 en ouverture de bouche normalisée. Cette mesure décrit 30 appels du modèle sur une image identique. La gigue et la réactivité physiques en webcam restent à mesurer. [Données brutes P3](../tracking-static/mediapipe-inference.json) · [Recalcul](metrics-observations.json)
