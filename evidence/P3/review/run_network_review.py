#!/usr/bin/env python3
"""Observe le chargement de Studio et vérifie la sensibilité du contrôle réseau."""
import hashlib
import argparse
from http.server import ThreadingHTTPServer
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import threading
import time
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[3]
INDEX = Path('studio/index.html')
INJECTED_URL = 'https://microalbert-review.invalid/probe'
INJECTION = '<script type="module" src="/studio/review-injection.mjs"></script>'
PROBE = Path('studio/review-injection.mjs')


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_production_handler(copy):
    spec = importlib.util.spec_from_file_location('review_target_server', copy / 'tools/serve.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    class Handler(module.LocalStudio):
        def log_message(self, *_):
            pass

    return Handler


def audit(browser, origin, fixture, probe_vision):
    with browser.new_context(service_workers='block') as context:
        page = context.new_page()
        page_errors, requests, external, bad_http = [], [], [], []
        local_endpoint = urlsplit(origin).netloc

        def intercept(route):
            url = route.request.url
            requests.append(url)
            if urlsplit(url).netloc == local_endpoint:
                route.continue_()
            else:
                external.append(url)
                route.abort('blockedbyclient')

        context.route('**/*', intercept)
        def on_response(response):
            if response.status >= 400 and urlsplit(response.url).path != '/favicon.ico':
                bad_http.append({'url': response.url, 'status': response.status})

        page.on('response', on_response)
        page.on('pageerror', lambda error: page_errors.append(str(error)))
        page.add_init_script('''
            window.reviewBlockedResources = [];
            document.addEventListener('securitypolicyviolation', event => {
                window.reviewBlockedResources.push({ uri: event.blockedURI, directive: event.effectiveDirective });
            });
        ''')
        response = page.goto(origin + '/studio/?' + fixture, wait_until='domcontentloaded')
        deadline = time.monotonic() + 35
        while not page.evaluate('Boolean(window.microAlbert || window.microAlbertError)'):
            if time.monotonic() >= deadline:
                page_errors.append('Le moteur n’a signalé aucun état après 35 secondes.')
                break
            page.wait_for_timeout(100)
        page.wait_for_load_state('networkidle')
        ready = page.evaluate('window.microAlbert?.info || null')
        vision = None
        if probe_vision:
            vision = page.evaluate('''async () => {
                try {
                    const { createLocalFaceLandmarker } = await import('/studio/tracking.mjs');
                    const detector = await createLocalFaceLandmarker();
                    try {
                        const frame = document.createElement('canvas');
                        frame.width = frame.height = 96;
                        const result = detector.detectForVideo(frame, performance.now());
                        return { status: 'PASS', blankFaces: result.faceLandmarks.length };
                    } finally {
                        detector.close();
                    }
                } catch (error) {
                    return { status: 'FAIL', error: String(error) };
                }
            }''')
        blocked = page.evaluate('window.reviewBlockedResources')
        flagged = sorted(set(external + [event['uri'] for event in blocked if event['uri'].startswith(('http:', 'https:'))]))
        return {
            'statut': 'PASS' if (response.status == 200 and ready and not flagged and not blocked
                                and not page_errors and not bad_http and (vision is None or vision == {
                                    'status': 'PASS', 'blankFaces': 0,
                                })) else 'FAIL',
            'document HTTP': response.status,
            'runtime': ready,
            'inférence sans webcam': vision,
            'en-tête CSP': response.headers.get('content-security-policy'),
            'erreurs HTTP': bad_http,
            'requêtes': requests,
            'externe interrompu': external,
            'violations CSP': blocked,
            'cibles signalées': flagged,
            'erreurs JavaScript': page_errors,
        }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--engine', choices=['pixi', 'three'], default='pixi')
    cli.add_argument('--witness', action='store_true', help='Charge le témoin plutôt que les actifs P1.')
    cli.add_argument('--probe-vision', action='store_true', help='Charge MediaPipe local et analyse une trame vide.')
    args = cli.parse_args()
    fixture = 'engine=' + args.engine + ('&witness=1' if args.witness else '')
    if not all((ROOT / path).is_file() for path in (INDEX, 'tools/serve.py')):
        print(json.dumps({'statut': 'BLOCKED', 'motif': 'Page ou serveur Studio manquant'}))
        return 2
    before = fingerprint(ROOT / INDEX)
    with tempfile.TemporaryDirectory(prefix='microalbert-network-review-') as tmp:
        copy = Path(tmp) / 'copie'
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns('.git', '__pycache__', 'evidence'))
        html = (copy / INDEX).read_text(encoding='utf-8')
        with ThreadingHTTPServer(('127.0.0.1', 0), load_production_handler(copy)) as server:
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(
                        executable_path=os.getenv('CHROMIUM', '/usr/bin/chromium'),
                        args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
                    )
                    version = browser.version
                    origin = f'http://127.0.0.1:{server.server_port}'
                    baseline = audit(browser, origin, fixture, args.probe_vision)
                    (copy / INDEX).write_text(html + '\n' + INJECTION, encoding='utf-8')
                    (copy / PROBE).write_text(f'fetch({json.dumps(INJECTED_URL)}).catch(() => {{}});', encoding='utf-8')
                    injected = audit(browser, origin, fixture, args.probe_vision)
                    (copy / PROBE).unlink()
                    shutil.copy2(ROOT / INDEX, copy / INDEX)
                    restored = audit(browser, origin, fixture, args.probe_vision)
                    restored_hash = fingerprint(copy / INDEX)
                    browser.close()
            finally:
                server.shutdown()
                worker.join()
    after = fingerprint(ROOT / INDEX)
    passed = (
        baseline['statut'] == restored['statut'] == 'PASS'
        and injected['statut'] == 'FAIL'
        and all(phase['en-tête CSP'] for phase in (baseline, injected, restored))
        and any(INJECTED_URL.startswith(target) for target in injected['cibles signalées'])
        and before == restored_hash == after
    )
    print(json.dumps({
        'statut': 'PASS' if passed else 'FAIL',
        'portée': 'Chargement de Studio sans accès webcam. Requêtes externes interceptées ou bloquées par CSP.',
        'chromium': version,
        'profil': fixture,
        'témoin': baseline,
        'requête injectée': injected,
        'restauration': restored,
        'sha256 document': {'initial': before, 'copie restaurée': restored_hash, 'source finale': after},
    }, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    sys.exit(main())
