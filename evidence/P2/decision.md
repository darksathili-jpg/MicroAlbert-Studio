# P2 · Comparatif expérimental

**Comparaison exécutée. Seuil logiciel de fluidité FAIL pour les deux moteurs.**

Les deux moteurs ont rendu la version P2 du portrait sur les mêmes 19 calques, les mêmes poses et le même replay. L'alpha est identique dans les 9 paires de captures. L'erreur absolue moyenne maximale sur un canal RVB est de 0,150/255 sur la surface 1920 × 1080. Ces mesures décrivent l'écart entre moteurs. [Protocole](methodologie.md) · [Empreintes des entrées](inputs.sha256) · [Résultats bruts et métadonnées](renderer-benchmark.json) · [Comparaison vidéo](comparaison.mp4)

| Moteur | Rép. | Intervalles | FPS moyens | P95 intervalle | Intervalles >100 ms | P95 soumission |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PixiJS | 1 | 802 | 13,36 | 133,2 ms | 12,97 % | 0,7 ms |
| PixiJS | 2 | 752 | 12,51 | 150,0 ms | 15,82 % | 0,5 ms |
| PixiJS | 3 | 791 | 13,16 | 133,3 ms | 14,79 % | 0,4 ms |
| Blender/glTF + Three.js | 1 | 1001 | 16,68 | 100,0 ms | 3,40 % | 1,1 ms |
| Blender/glTF + Three.js | 2 | 1018 | 16,95 | 100,0 ms | 3,73 % | 0,7 ms |
| Blender/glTF + Three.js | 3 | 1036 | 17,24 | 100,0 ms | 3,86 % | 1,0 ms |

Three.js produit en moyenne 30,3 % d'intervalles rendus par seconde en plus sur ces répétitions, avec un meilleur P95 d’intervalle dans chaque essai. Les six séries dépassent 40 ms au P95, avec plus de 1 % d’intervalles supérieurs à 100 ms. Le quota CPU, SwiftShader et la plateforme Linux limitent ces résultats au rendu logiciel de cet environnement. La latence mouvement-écran et les performances sous Windows restent **BLOCKED**. [Intervalles PixiJS](pixi-raw.csv) · [Intervalles Three.js](three-raw.csv)

L'inférence MediaPipe locale sur image fixe produit 478 landmarks, 52 coefficients d’expression et une matrice de pose. Les trames vides produisent 0 visage détecté. Le P95 de 30 appels au modèle est de 36,50 ms. Les moteurs et le modèle se sont chargés pendant les essais sans requête navigateur externe. [Résultats MediaPipe](mediapipe-inference.json)

Les captures baseline présentent les mêmes limites dans les deux moteurs. Le portrait reste reconnaissable, mais les textures et les volumes du visage s'éloignent d'A01. Les deux clignements, les inclinaisons, l'ouverture et l'arrondi se lisent. La rotation horizontale bascule surtout par translation et raccourcissement du buste frontal. La note d'expression porte sur les poses faciales, la parole synchronisée est évaluée avec le pilote P3. [Recette indépendante de la baseline](../P3/review/decision.md) · [Extrait comparatif](comparaison.mp4)

| Critère | Poids | PixiJS | Blender/glTF et Three.js |
| --- | ---: | ---: | ---: |
| Art | 30 | 3/5 | 3/5 |
| Mouvement | 25 | 3/5 | 3/5 |
| Expression faciale | 20 | 4/5 | 4/5 |
| Performance logicielle dans cet environnement | 10 | 1/5 | 2/5 |
| Licence et autonomie | 10 | 5/5 | 5/5 |
| Maintenance | 5 | 4/5 | 3/5 |
| **Total pondéré** | **100** | **65/100** | **66/100** |

Three.js est retenu pour le pilote. Les images comparées présentent la même composition et le même alpha, et les mesures locales départagent les moteurs sur la cadence en faveur de Three.js. La variante PixiJS reste exécutable et plus légère à maintenir, avec un point d'avance sur ce critère. Le score du moteur compare les candidats et ne change pas le seuil contractuel de fluidité de la machine cible.
