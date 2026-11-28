// The official CSP compatibility script patches the browser distribution in place.
const dist = new URL('../node_modules/pixi.js/dist/', import.meta.url);
let loading;

function loadScript(path) {
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = new URL(path, dist).href;
    script.onload = resolve;
    script.onerror = () => {
      script.remove();
      reject(new Error('Dépendance PixiJS locale indisponible : ' + path));
    };
    document.head.appendChild(script);
  });
}

export function loadPixi() {
  loading ??= loadScript('pixi.min.js')
    .then(() => loadScript('packages/unsafe-eval.min.js'))
    .then(() => globalThis.PIXI)
    .catch(error => {
      loading = undefined;
      throw error;
    });
  return loading;
}
