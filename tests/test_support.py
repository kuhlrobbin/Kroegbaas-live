from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit
import asyncio, os, sys
root=Path(__file__).resolve().parents[1]; web=root/'web';sys.path.insert(0,str(root))
class Parse(HTMLParser):
 def __init__(self):super().__init__();self.ids=set();self.links=[];self.questions=0
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if 'id' in a:self.ids.add(a['id'])
  if tag=='a' and 'href' in a:self.links.append(a['href'])
  if tag=='details':self.questions+=1
pages={}
for name in ['index.html','informatie.html','herroepen.html','hulp.html']:
 parser=Parse();parser.feed((web/name).read_text());pages[name]=parser
assert pages['hulp.html'].questions==18
for name,p in pages.items():
 assert '/hulp.html' in p.links
 for link in p.links:
  u=urlsplit(link)
  if u.scheme or u.netloc:continue
  target=u.path.lstrip('/') if u.path and u.path!='/' else ('index.html' if u.path=='/' else name)
  assert (web/target).exists(),(name,link)
  if u.fragment and target in pages:assert u.fragment in pages[target].ids,(name,link)
assert '16.00–17.00' in (web/'informatie.html').read_text()
assert 'tel:+31659143986' not in (web/'hulp.html').read_text()
assert 'tel:+31659143986' in (web/'informatie.html').read_text()
print('PASS: 18 FAQ, public support links, contact and anchors')
# Verify Resend JSON without making a real network call.
os.environ.update(RESEND_API_KEY='mock',KB_MAIL_FROM='Kroegbaas <test@example.test>',KB_LICENSE_SECRET='x'*64)
import mailauth as a
calls=[]
class Response:
 status=200
 async def __aenter__(self):return self
 async def __aexit__(self,*args):pass
class Client:
 def __init__(self,**kw):pass
 async def __aenter__(self):return self
 async def __aexit__(self,*args):pass
 def post(self,url,**kw):calls.append((url,kw));return Response()
a.ClientSession=Client
asyncio.run(a.send('test@example.test','Test','Test'))
assert calls[0][1]['json']['reply_to']=='info@de-tapkar.nl'
print('PASS: Reply-To in mocked Resend payload')
# Responsive static page checks with inline CSS/assets, no live server required.
from playwright.sync_api import sync_playwright
import base64
css=(web/'style.css').read_text();logo='data:image/webp;base64,'+base64.b64encode((web/'assets/kroegbaas-logo-v14.webp').read_bytes()).decode()
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
 for w,h in [(320,640),(390,844),(768,1024),(1440,900),(844,390)]:
  page=browser.new_page(viewport={'width':w,'height':h})
  for filename in ['hulp.html','informatie.html']:
   html=(web/filename).read_text().replace('/assets/kroegbaas-logo-v14.webp',logo).replace('<link rel="stylesheet" href="/style.css?v=18.1">','<style>'+css+'</style>')
   page.set_content(html,wait_until='domcontentloaded')
   if filename=='hulp.html':
    page.locator('summary').first.click();assert page.locator('details').first.get_attribute('open') is not None
   assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(w,h,filename)
  page.close();print(f'PASS {w}x{h}: support and contact layout',flush=True)
 browser.close()
