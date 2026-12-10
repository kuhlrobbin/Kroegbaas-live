import subprocess,sys,time,urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
proc=subprocess.Popen([sys.executable,'server.py'],cwd=root,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env={**__import__('os').environ,'PORT':'8767','KB_DEMO':'1'})
try:
 for _ in range(50):
  try:urllib.request.urlopen('http://127.0.0.1:8767/health',timeout=.2);break
  except Exception:time.sleep(.1)
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--no-proxy-server']);pages=[browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True).new_page() for i in range(3)];errs=[]
  for page in pages:page.on('pageerror',lambda e:errs.append(str(e)));page.goto('http://127.0.0.1:8767/');page.get_by_text('● Live').wait_for()
  pages[0].screenshot(path='/mnt/data/Kroegbaas-Live-start.png',full_page=True);pages[0].locator('#trialEntry').click();pages[0].locator('#nick').fill('Rob');pages[0].locator('#entry button').click();pages[0].locator('.code').wait_for();code=pages[0].locator('.code').inner_text()
  for i,page in enumerate(pages[1:],1):page.locator('#join').click();page.locator('#nick').fill('Speler '+str(i));page.locator('#code').fill(code);page.locator('#entry button').click();page.locator('.code').wait_for()
  pages[0].locator('#start').click();pages[0].locator('#open').wait_for();pages[0].screenshot(path='/mnt/data/Kroegbaas-Live-dj.png',full_page=True);pages[0].locator('#open').click();pages[1].locator('#buzz:not([disabled])').wait_for();pages[1].screenshot(path='/mnt/data/Kroegbaas-Live-bel.png',full_page=True);pages[1].locator('#buzz').click();pages[0].locator('#good').click();pages[1].locator('.rankrow').first.wait_for();pages[1].screenshot(path='/mnt/data/Kroegbaas-Live-tussenstand.png',full_page=True);assert 'Speler 1' in pages[1].locator('.rankrow').first.inner_text();pages[1].locator('#open').wait_for(timeout=20000);assert not errs,errs;print('PASS: 3 browsercontexten, lobby, bel, DJ, ranking, volgende DJ; geen JavaScript-fouten.');browser.close()
finally:proc.terminate();proc.wait()
