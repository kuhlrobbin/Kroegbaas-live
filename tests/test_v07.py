import asyncio, os, sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));os.environ['KB_DEMO']='1'
import server as s
async def test():
 for mode,game,n in [('fixed','classic',2),('rotate','classic',2),('rotate','classic',12),('fixed','quiz',13),('fixed','quiz',100)]:
  r=s.room('123456',None,None);r['gameMode']=game;r['djMode']=mode;s.ROOMS[r['code']]=r
  for i in range(n):s.add(r,f'P{i}')
  h,p=r['players'][:2];r['host']=h['id']
  async def cmd(x,a,**kw):await s.command(r,x,dict(action=a,**kw))
  try:await cmd(h,'demoBuy',pack='Hollands');assert False
  except ValueError:pass
  await cmd(h,'demoBuy',pack='Basis');await cmd(h,'demoBuy',pack='Hollands');await cmd(h,'demoBuy',pack='Ultimate');assert len(r['ownedPacks'])==7
  r['tracks']=[x for x in s.CAT if x['genre']=='Basis'][:12];s.next_round(r);assert 'track' not in s.view(r,p);assert 'track' in s.view(r,h)
  if game=='quiz':
   await cmd(h,'open');t=r['tracks'][0];await cmd(p,'quizSubmit',artist=t['artist'],title=t['title'],round=1)
   try:await cmd(p,'quizSubmit',artist=t['artist'],title=t['title'],round=1);assert False
   except ValueError:pass
   q=r['players'][2];await cmd(q,'quizSubmit',artist=t['artist'],title='wrong',round=1)
   r['deadline']=int(time.time()*1000)-1
   try:await cmd(r['players'][3],'quizSubmit',artist=t['artist'],title=t['title'],round=1);assert False
   except ValueError:pass
   await s.quiz_end(r);assert p['points']==2 and q['points']==1 and r['phase']=='result';assert s.view(r,p)['quizFeedback']['points']==2
  else:
   await cmd(h,'open');await cmd(p,'buzz');await cmd(h,'judge',correct=True);assert p['coins']==6;s.advance(r);assert r['phase']=='ready';assert s.dj(r)==(h['id'] if mode=='fixed' else p['id'])
  s.ROOMS.clear();print('PASS',game,mode,n)
asyncio.run(test())
