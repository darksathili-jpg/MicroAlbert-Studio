import { loadPixi } from './pixi-loader.mjs';
import { neutral, normalize } from './replay.mjs';

const rad = Math.PI / 180;
const manifestUrl = new URL('../assets/avatar/manifest.json', import.meta.url);
const curve = x => 4 * x * (1 - x);
const bow = (u, v) => .14 * curve(u) * curve(v);
const turnDisplacement = (u, v) => .08 * curve(u) * curve(v);
const clampUnit = value => Math.max(0, Math.min(1, value));

export const identity = [1, 0, 0, 1, 0, 0];

function combine(a, b) {
  return [
    a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1],
    a[0] * b[2] + a[2] * b[3], a[1] * b[2] + a[3] * b[3],
    a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5],
  ];
}

function orient(x, y, dx, dy, sx, sy, theta = 0) {
  const c = Math.cos(theta);
  const s = Math.sin(theta);
  return [
    c * sx, s * sx, -s * sy, c * sy,
    x + dx - c * sx * x + s * sy * y,
    y + dy - s * sx * x - c * sy * y,
  ];
}

export function layerPose(layer, dimensions, expressions, face = null) {
  const { width, height } = dimensions;
  const { id, pivot } = layer;
  const left = id.endsWith('-left');
  const side = left ? 1 : -1;
  const blink = left ? expressions.blinkLeft : expressions.blinkRight;
  const [px, py] = [pivot[0] * width, pivot[1] * height];
  const changes = { dx: 0, dy: 0, sx: 1, sy: 1, a: 1, bend: 0, theta: 0 };
  const e = expressions;
  if (id.startsWith('lid-')) changes.a = Math.min(1, blink * 1.33);
  if (id.startsWith('eye-')) changes.sy = 1 - .82 * blink;
  if (id.startsWith('pupil-')) {
    changes.a = 1 - blink;
    changes.sy = 1 - .7 * blink;
    changes.dx = e.gazeX * width * .004;
    changes.dy = e.gazeY * height * .004;
  }
  if (id.startsWith('brow-')) {
    changes.dy = -height * (.007 * e.smile + .003 * -e.gazeY);
    changes.theta = -side * .12 * e.smile;
  }
  if (id === 'mouth' || id === 'upper-teeth' || id === 'lower-lip') {
    changes.sx = 1 + .30 * e.mouthStretch + .25 * e.smile - .38 * e.mouthRound;
    changes.sy = .18 + 1.19 * e.jawOpen + .26 * e.mouthRound + .24 * e.smile;
    changes.dy = height * (.018 * e.jawOpen + .006 * e.mouthRound + .006 * e.smile);
    changes.bend = -.45 * e.smile + .56 * e.jawOpen;
    if (id === 'lower-lip') changes.dy += .008 * height * e.jawOpen;
    if (id === 'upper-teeth') changes.a = Math.min(1, 3.8 * e.jawOpen + .85 * e.smile);
  }
  if (id === 'moustache') {
    changes.sx = 1 + .08 * e.mouthStretch + .17 * e.smile - .08 * e.mouthRound;
    changes.dy = -(e.smile * .010 + e.jawOpen * .004) * height;
    changes.bend = -.7 * e.smile;
  }
  const turn = face ? e.yaw / 20 : 0;
  if (id === 'face') {
    changes.bend = .15 * e.jawOpen - .10 * e.smile;
  } else if (id.startsWith('ear-')) {
    changes.dx -= turn * width * .014;
    changes.sx *= 1 - side * turn * .22;
  } else if (id === 'hair-back') {
    changes.dx -= turn * width * .006;
  } else if (id === 'hair-front') {
    changes.dx += turn * width * .006;
  } else if (face && id !== 'torso' && id !== 'neck') {
    // Follow the horizontal warp at each feature's pivot. Its nearby tangent
    // compresses the far side and expands the near side of the face.
    const u = clampUnit((px - face.x) / face.texture.width);
    const v = clampUnit((py - face.y) / face.texture.height);
    changes.dx += turn * face.texture.width * turnDisplacement(u, v);
    changes.sx *= 1 + turn * .32 * (1 - 2 * u) * curve(v);
  }
  const shape = { opacity: changes.a, bend: changes.bend, turn: id === 'face' ? turn : 0 };
  const local = orient(px, py, changes.dx, changes.dy, changes.sx, changes.sy, changes.theta);
  if (id === 'torso') return { transform: local, ...shape };
  const isNeck = id === 'neck';
  const strength = isNeck ? .23 : 1;
  const angle = strength * e.roll * rad;
  const head = orient(.5 * width, .60546875 * height,
    strength * e.yaw / 20 * width * .024, strength * e.pitch / 15 * height * .018,
    Math.cos(strength * e.yaw * rad * 1.62), Math.cos(strength * e.pitch * rad * 1.22), angle);
  return { transform: combine(head, local), ...shape };
}

function loadImage(url) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error('Calque illisible : ' + url.pathname));
    image.src = url.href;
  });
}

function cropImage(image) {
  const buffer = document.createElement('canvas');
  const width = buffer.width = image.width;
  const height = buffer.height = image.height;
  const context = buffer.getContext('2d', { willReadFrequently: true });
  context.drawImage(image, 0, 0);
  const data = context.getImageData(0, 0, width, height).data;
  let left = width, right = 0, top = height, bottom = 0;
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      if (data[(y * width + x) * 4 + 3] === 0) continue;
      left = Math.min(left, x);
      right = Math.max(right, x);
      top = Math.min(top, y);
      bottom = Math.max(bottom, y);
    }
  }
  if (left > right) throw new Error('Calque vide');
  left = Math.max(0, left - 2);
  right = Math.min(width - 1, right + 2);
  top = Math.max(0, top - 2);
  bottom = Math.min(height - 1, bottom + 2);
  const texture = document.createElement('canvas');
  texture.width = right - left + 1;
  texture.height = bottom - top + 1;
  texture.getContext('2d').drawImage(buffer, left, top, texture.width, texture.height, 0, 0, texture.width, texture.height);
  return { x: left, y: top, texture };
}

async function loadPortrait() {
  const response = await fetch(manifestUrl);
  if (!response.ok) throw new Error('Ressources du portrait indisponibles.');
  const manifest = await response.json();
  const layers = [];
  for (const layer of [...manifest.layers].sort((a, b) => a.z - b.z)) {
    const url = new URL(layer.file, manifestUrl);
    if (url.origin !== location.origin || !url.pathname.startsWith(new URL('.', manifestUrl).pathname)) {
      throw new Error('Le manifeste doit référencer des calques locaux.');
    }
    layers.push({ ...layer, ...cropImage(await loadImage(url)) });
  }
  return { canvas: manifest.canvas, layers };
}

function witnessPortrait() {
  const canvas = { width: 640, height: 640 };
  const layers = [];
  const circle = (x, y, rx, ry, color) => {
    const margin = 2;
    const texture = document.createElement('canvas');
    texture.width = rx * 2 + margin * 2;
    texture.height = ry * 2 + margin * 2;
    const context = texture.getContext('2d');
    context.beginPath();
    context.ellipse(rx + margin, ry + margin, rx, ry, 0, 0, Math.PI * 2);
    context.fillStyle = color;
    context.fill();
    return { pivot: [x / canvas.width, y / canvas.height], x: x - rx - margin, y: y - ry - margin, texture };
  };
  const add = (id, ...args) => layers.push({ id, ...circle(...args) });
  add('torso', 320, 561, 172, 80, '#644434');
  add('neck', 320, 455, 41, 73, '#d1a08b');
  add('face', 320, 328, 136, 175, '#e4bd9d');
  add('eye-left', 368, 300, 30, 20, '#fff');
  add('eye-right', 272, 300, 30, 20, '#fff');
  add('pupil-left', 368, 300, 10, 10, '#285777');
  add('pupil-right', 272, 300, 10, 10, '#775528');
  add('lid-left', 368, 300, 30, 20, '#b76b61');
  add('lid-right', 272, 300, 30, 20, '#b76b61');
  add('brow-left', 368, 260, 34, 6, '#503532');
  add('brow-right', 272, 260, 34, 6, '#503532');
  add('mouth', 320, 392, 38, 34, '#693c3d');
  add('moustache', 320, 354, 49, 10, '#eee');
  return { canvas, layers };
}

function grid() {
  const uvs = [], indices = [];
  for (let y = 0; y <= 4; y++) {
    for (let x = 0; x <= 4; x++) {
      uvs.push(x / 4, y / 4);
      const i = y * 5 + x;
      if (x < 4 && y < 4) indices.push(i, i + 1, i + 6, i, i + 6, i + 5);
    }
  }
  return { uvs: new Float32Array(uvs), indices: new Uint32Array(indices) };
}

function fit(target, dimensions) {
  const scale = Math.min(target.width / dimensions.width, target.height / dimensions.height);
  return [scale, 0, 0, scale, (target.width - dimensions.width * scale) / 2,
    (target.height - dimensions.height * scale) / 2];
}

function graphicsInfo(gl) {
  const debug = gl.getExtension('WEBGL_debug_renderer_info');
  return {
    vendor: debug ? gl.getParameter(debug.UNMASKED_VENDOR_WEBGL) : gl.getParameter(gl.VENDOR),
    renderer: debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
    version: gl.getParameter(gl.VERSION),
  };
}

async function pixiRenderer(canvas, portrait, perspective) {
  const { Application, Mesh, MeshGeometry, Texture, VERSION } = await loadPixi();
  const app = new Application();
  await app.init({ canvas, width: canvas.width, height: canvas.height, preference: 'webgl',
    backgroundAlpha: 0, antialias: false, autoStart: false, preserveDrawingBuffer: true,
  });
  const { uvs, indices } = grid();
  const layout = fit(canvas, portrait.canvas);
  const face = perspective ? portrait.layers.find(layer => layer.id === 'face') : null;
  const meshes = portrait.layers.map(layer => {
    const geometry = new MeshGeometry({ positions: new Float32Array(uvs.length), uvs, indices });
    const mesh = new Mesh({ geometry, texture: Texture.from(layer.texture) });
    app.stage.addChild(mesh);
    return mesh;
  });

  return {
    version: VERSION, graphics: graphicsInfo(app.renderer.gl),
    draw(expression) {
      for (let n = 0; n < portrait.layers.length; n++) {
        const layer = portrait.layers[n];
        const { transform, opacity, bend, turn } = layerPose(layer, portrait.canvas, expression, face);
        const [a, b, c, d, tx, ty] = combine(layout, transform);
        const mesh = meshes[n];
        mesh.alpha = opacity;
        const positions = mesh.geometry.positions;
        for (let i = 0; i < uvs.length; i += 2) {
          const u = uvs[i];
          const v = uvs[i + 1];
          const x = layer.x + layer.texture.width * (u + turn * turnDisplacement(u, v));
          const y = layer.y + layer.texture.height * (v + bend * bow(u, v));
          positions[i] = a * x + c * y + tx;
          positions[i + 1] = b * x + d * y + ty;
        }
        mesh.geometry.getBuffer('aPosition').update();
      }
      app.render();
    },
  };
}

async function threeRenderer(canvas, portrait, perspective) {
  const THREE = await import('../node_modules/three/build/three.module.js');
  const { GLTFLoader } = await import('../node_modules/three/examples/jsm/loaders/GLTFLoader.js');
  const rig = await new GLTFLoader().loadAsync(new URL('./three/morph-plane.glb', import.meta.url).href);
  const original = rig.scene.getObjectByName('PortraitLayer');
  if (!original?.isMesh || original.geometry.morphAttributes.position?.length !== 2) {
    throw new Error('Le GLB doit contenir le morph target de la grille.');
  }
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: false, preserveDrawingBuffer: true });
  renderer.setSize(canvas.width, canvas.height, false);
  renderer.setClearColor(0, 0);
  const scene = new THREE.Scene();
  const camera = new THREE.OrthographicCamera(0, canvas.width, 0, -canvas.height, .1, 10);
  camera.position.z = 2;
  const layout = fit(canvas, portrait.canvas);
  const face = perspective ? portrait.layers.find(layer => layer.id === 'face') : null;
  const meshes = portrait.layers.map((layer, index) => {
    const texture = new THREE.CanvasTexture(layer.texture);
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.flipY = false;
    texture.generateMipmaps = false;
    texture.minFilter = THREE.LinearFilter;
    const material = new THREE.MeshBasicMaterial({ map: texture, transparent: true,
      depthWrite: false, depthTest: false, side: THREE.DoubleSide, forceSinglePass: true });
    const mesh = new THREE.Mesh(original.geometry, material);
    mesh.frustumCulled = false;
    mesh.matrixAutoUpdate = false;
    mesh.renderOrder = index;
    scene.add(mesh);
    return mesh;
  });
  return {
    version: THREE.REVISION, graphics: graphicsInfo(renderer.getContext()),
    draw(expression) {
      for (let n = 0; n < portrait.layers.length; n++) {
        const layer = portrait.layers[n];
        const { transform, opacity, bend, turn } = layerPose(layer, portrait.canvas, expression, face);
        const preScale = [layer.texture.width, 0, 0, layer.texture.height, layer.x, layer.y];
        const [a, b, c, d, tx, ty] = combine(layout, combine(transform, preScale));
        const mesh = meshes[n];
        mesh.matrix.set(a, -c, 0, tx, -b, d, 0, -ty, 0, 0, 1, 0, 0, 0, 0, 1);
        mesh.matrixWorldNeedsUpdate = true;
        mesh.material.opacity = opacity;
        mesh.morphTargetInfluences[mesh.morphTargetDictionary.Bow] = bend;
        mesh.morphTargetInfluences[mesh.morphTargetDictionary.Turn] = turn;
      }
      renderer.render(scene, camera);
    },
  };
}

export async function createRenderer(canvas, { engine = 'pixi', witness = false, perspective = true } = {}) {
  const portrait = witness ? witnessPortrait() : await loadPortrait();
  const renderer = await (engine === 'three' ? threeRenderer : pixiRenderer)(canvas, portrait, perspective);
  return {
    engine, version: renderer.version, graphics: renderer.graphics,
    layerCount: portrait.layers.length, portraitDimensions: portrait.canvas,
    draw(frame = neutral) { renderer.draw(normalize(frame)); },
  };
}
