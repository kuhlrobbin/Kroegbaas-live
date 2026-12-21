#!/usr/bin/env python3
"""De Kroegbaas 1.2 scorekaart-update: check uploaded runtime at Docker build.
The source files in this update are final; do not overwrite them with a legacy bundle.
No database, payment, environment or other configuration changes.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REQUIRED = {
    'server.py': ('def normalize_conjunctions(', 'normalize_conjunctions(v)'),
    'web/app.js': ('function drawHitScoreCard(', 'function hitPosterRecord(', 'function drawGroupScoreCard(', 'function hitConjunctions('),
    'web/index.html': ('app.js?v=1.2-score2', '/analytics.js?v=1', 'id="kb-style-fix-v1"'),
    'web/style.css': ('.kb-arcade-brand','.kb-mode-icon','.kb-mode-copy'),
    'web/sw.js': ('kroegbaas-static-v1.2-score2-stylefix1',),
    'web/analytics.js': ('G-EB4VPS5C63',),
}
for name, markers in REQUIRED.items():
    path = ROOT / name
    if not path.is_file() or not all(marker in path.read_text(encoding='utf-8') for marker in markers):
        raise SystemExit(f'Kroegbaas update: ontbrekend of verouderd bestand: {name}')
img = ROOT / 'web/assets/kraak-de-hit-share.png'
if not img.is_file() or img.read_bytes()[:8] != b'\x89PNG\r\n\x1a\n':
    raise SystemExit('Kroegbaas update: scoreafbeelding ontbreekt')
for font_file in ('score-display.ttf', 'score-display-OFL.txt'):
    if not (ROOT / 'web/assets' / font_file).is_file():
        raise SystemExit(f'Kroegbaas update: ontbrekend bestand: {font_file}')
style = (ROOT / 'web/style.css').read_text(encoding='utf-8')
index = (ROOT / 'web/index.html').read_text(encoding='utf-8')
if '<style id="kb-style-fix-v1">\n' + style + '\n</style>' not in index:
    raise SystemExit('Kroegbaas update: stylesheet in HTML komt niet overeen met web/style.css')
print('Kroegbaas 1.2: scorekaart, antwoordherkenning en Analytics gecontroleerd.')
