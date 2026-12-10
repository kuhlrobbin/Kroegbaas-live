"""Local gift-code/card generator. Never deploy the secret or printed codes to GitHub."""
import os, secrets, hmac, hashlib, argparse, base64, io, html, re
from pathlib import Path
from urllib.parse import quote
ROOT=Path(__file__).parent
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--new-secret',action='store_true');p.add_argument('--count',type=int,default=1);p.add_argument('--email',help='E-mailadres huurder: bindt de code persoonlijk');p.add_argument('--card',type=Path,help='Maak printbare A6-cadeaukaart (HTML)');p.add_argument('--example',action='store_true',help='Voorbeeldkaart zonder werkende code');a=p.parse_args()
if a.new_secret:print(secrets.token_hex(32));raise SystemExit
secret=os.environ.get('KB_GIFT_SECRET','');url=os.environ.get('KB_PUBLIC_URL','https://kroegbaas-live.onrender.com').rstrip('/')
if not a.example and len(secret)<32:p.error('Stel eerst KB_GIFT_SECRET in (minimaal 32 tekens).')
if not 1<=a.count<=1000:p.error('Aantal moet tussen 1 en 1000 liggen.')
if (a.email or a.card or a.example) and a.count!=1:p.error('Eén persoonlijke kaart per e-mailadres.')
if a.card and not (a.email or a.example):p.error('Gebruik --email of --example voor een kaart.')
if a.email and (len(a.email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',a.email)):p.error('Ongeldig e-mailadres.')
def card(path,code,example):
    import qrcode
    destination=url+'/?shop=1'+('' if example else '#gift='+quote(code,safe=''))
    buf=io.BytesIO();qrcode.make(destination).save(buf,format='PNG');qr=base64.b64encode(buf.getvalue()).decode();logo=base64.b64encode((ROOT/'web/assets/logo.png').read_bytes()).decode()
    stamp='VOORBEELD · NIET ACTIVEERBAAR' if example else 'EXCLUSIEF VOOR JOU ALS TAPKAR-HUURDER'
    path.write_text(f'''<!doctype html><html lang="nl"><head><meta charset="utf-8"><title>Kroegbaas cadeaukaart</title><style>@page{{size:A6 landscape;margin:0}}*{{box-sizing:border-box}}body{{margin:0;background:#eee;font-family:Arial,sans-serif}}.card{{position:relative;width:148mm;height:105mm;padding:7mm 8mm;background:radial-gradient(ellipse at 10% 12%,#572078,transparent 58%),radial-gradient(ellipse at 90% 90%,#07637a,transparent 54%),#160e2b;color:white;overflow:hidden;print-color-adjust:exact;-webkit-print-color-adjust:exact;display:grid;grid-template-columns:1.55fr 1fr;gap:7mm;align-items:center}}h1{{font-size:29pt;line-height:.95;color:#ffcf63;letter-spacing:-1.6pt;text-shadow:0 2px #a96321;margin:3mm 0 1mm}}.tag{{font-size:8pt;letter-spacing:1pt;color:#6cecff;font-weight:bold}}.logo{{display:block;width:65mm;height:47mm;object-fit:contain;margin:0 0 2mm}}.qr{{width:39mm;height:39mm;background:#fff;border-radius:4mm;padding:1mm}}p{{font-size:10pt;line-height:1.25;margin:2mm 0}}.price{{color:#ffdc76;font-size:13pt;font-weight:bold}}.scan{{text-align:center}}.scan strong{{font-size:11pt;color:#ffdc76}}.small{{font-size:7.7pt;color:#dccaf5}}.code{{overflow-wrap:anywhere;font-size:5.7pt;line-height:1.2;color:#fff;max-width:45mm}}.border{{position:absolute;inset:2mm;border:.4mm solid #d38cf8;border-radius:4mm;pointer-events:none}}@media print{{body{{background:none}}}}</style></head><body><main class="card"><div class="border"></div><section><img class="logo" src="data:image/png;base64,{logo}" alt="De Kroegbaas Live – De Tapkar"><div class="tag">{stamp}</div><p class="price">BASISSPEL CADEAU · €9,95</p><p>Ken de hit. Sla de bel. Pak de macht.</p><p class="small">100 hits · 2–12 personen · één koper, alle vrienden gratis. Geen installatie nodig. Activeer met het e-mailadres van je boeking.</p></section><section class="scan"><img class="qr" src="data:image/png;base64,{qr}" alt="Scan QR-code"><p><strong>SCAN &amp; SPEEL!</strong></p><p class="small">Verifieer je e-mailadres en activeer je cadeau.</p><p class="code">{html.escape(code if not example else 'Voorbeeld – geen activatiecode')}</p></section></main></body></html>''',encoding='utf-8')
if a.example:
    if not a.card:p.error('Gebruik --example samen met --card bestand.html')
    card(a.card,'',True);raise SystemExit
for _ in range(a.count):
    ident=('gift_e_'+hmac.new(secret.encode(),a.email.strip().lower().encode(),hashlib.sha256).hexdigest()[:40]) if a.email else 'gift_'+secrets.token_urlsafe(18)
    code=ident+'.'+hmac.new(secret.encode(),ident.encode(),hashlib.sha256).hexdigest()
    if a.card:card(a.card,code,False)
    print(code)
