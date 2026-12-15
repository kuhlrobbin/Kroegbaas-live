import os,tempfile,asyncio,json,time
from pathlib import Path
from collections import Counter
with tempfile.TemporaryDirectory() as d:
 os.environ['KB_REGISTRY_PATH']=d+'/test.sqlite3'
 import server as s, registry as reg
 import payments,mailauth
 # Mock only entitlement and login; actual API handler and SQLite transactions.
 mailauth.session=lambda auth,device:{'owner':auth,'email':auth+'@example.test'}
 async def recover(owner,email):return {'solo':True}
 payments.recover=recover
 class Req:
  headers={};host='localhost';remote='127.0.0.1'
  def __init__(self,a,data):self.match_info={'action':a};self.data=data
  async def json(self):return self.data
 async def api(a,owner=None,expected=200,**kw):
  p=dict(device='d'*48,**kw)
  if owner:p['auth']=owner
  r=await s.solo_endpoint(Req(a,p));v=json.loads(r.body);assert r.status==expected,(a,r.status,v);return v
 def snapshot(owner,id):
  with reg.tx() as c:return json.loads(c.execute('SELECT snapshot FROM solo_runs WHERE mode=? AND owner=? AND id=?',(reg.MODE,owner,id)).fetchone()['snapshot'])
 def set_elapsed(owner,id,elapsed):
  with reg.tx() as c:
   v=s.solo_load(c,owner,id);v['deadline']=time.time()+30-elapsed;s.solo_save(c,owner,v)
 async def play(owner,level,correct=True,hints=0,elapsed=1):
  v=await api('start',owner,genre=s.SOLO_ALL,kind='mix',level=level,count=5,nick=owner,ranked=False)
  orig=snapshot(owner,v['id']);assert v['maxScore']==5*s.SOLO_MAX[level]
  for i,q in enumerate(orig['questions']):
   assert v['question']['difficulty']==level and v['question']['maxPoints']==s.SOLO_MAX[level]
   set_elapsed(owner,v['id'],elapsed)
   for _ in range(hints):v=await api('hint',owner,id=v['id'],idx=i)
   v=await api('answer',owner,id=v['id'],idx=i,answer=q['answer'] if correct else 'wrong999')
   assert v['result']['points']==(s.solo_speed_points(int(elapsed*1000),hints,level) if correct else 0),v
   dup=await api('answer',owner,id=v['id'],idx=i,answer=q['answer']);assert dup['score']==v['score']
   v=await api('next',owner,id=v['id'],idx=i)
  assert v['finished'];return v,orig
 async def main():
  # Threshold table and hint rounding
  for l,vals in [('easy',[100,85,70,55,35,20]),('normal',[150,128,105,83,53,30]),('hard',[200,170,140,110,70,40])]:
   assert [s.solo_speed_points(t,0,l) for t in (0,5001,10001,15001,20001,25001)]==vals
   assert s.solo_speed_points(30000,0,l)==0 and s.solo_speed_points(29000,3,l)==0
  assert s.solo_speed_points(1000,1,'hard')==170 and s.solo_speed_points(1000,1,'normal')==128
  print('PASS score tiers and hints',flush=True)
  a,first=await play('easyplayer','easy');b,_=await play('normalplayer','normal',False);c,_=await play('hardplayer','hard',False)
  v=await api('board','easyplayer',genre=s.SOLO_ALL,period='all',board='free',count=5,kind='mix');assert [r['level'] for r in v['top']]==['hard','normal','easy'];assert v['mine']['rank']==3
  assert (await api('board','easyplayer',genre=s.SOLO_ALL,period='all',board='free',count=10,kind='mix'))['top']==[]
  v,second=await play('easyplayer','easy');assert not ({q['track'] for q in first['questions']}&{q['track'] for q in second['questions']});assert all(x['kind']!=y['kind'] for x,y in zip(second['questions'],second['questions'][1:]));
  print('PASS ranking, separate lengths, no repeated tracks, varied puzzle types',flush=True)
  daily=await api('start','easyplayer',genre=s.SOLO_ALL,kind='mix',level='easy',count=5,nick='easyplayer',ranked=True)
  daily2=await api('start','normalplayer',genre=s.SOLO_ALL,kind='mix',level='hard',count=5,nick='normalplayer',ranked=True)
  x=snapshot('easyplayer',daily['id']);y=snapshot('normalplayer',daily2['id']);assert x['questions']==y['questions'];assert daily['maxScore']==750;assert [q['difficulty'] for q in x['questions']]==['easy','normal','normal','normal','hard'];
  for i,q in enumerate(x['questions']):
   set_elapsed('easyplayer',daily['id'],1)
   daily=await api('answer','easyplayer',id=daily['id'],idx=i,answer=q['answer']);daily=await api('next','easyplayer',id=daily['id'],idx=i)
  assert daily['score']==750 and daily['finished'];dailyboard=await api('board',genre=s.SOLO_ALL,period='day');assert dailyboard['top'][0]['score']==750
  code=(await api('share','easyplayer',id=daily['id']))['code'];info=await api('challengeInfo',code=code);assert info['maxScore']==750
  friend=await api('start',genre=s.SOLO_ALL,kind='mix',level='easy',count=5,nick='Friend',ranked=False,challenge=code)
  assert friend['maxScore']==750; assert friend['question']=={**{k:x['questions'][0][k] for k in ('kind','clue','prompt','options')},'label':s.SOLO_TYPES[x['questions'][0]['kind']],'difficulty':'easy','maxPoints':100}
  print('PASS identical daily questions, 750 max, challenge max and public board',flush=True)
  # Persistence, previous score separation and old-history migration.
  reg.init()
  with reg.tx() as c:assert len(s.solo_history(c,'easyplayer'))>=10
  # Seed a previous version's completed daily score and ensure new rankings ignore it.
  oldowner='legacyplayer';oldid='o'*32;old=x.copy();old.update(id=oldid,speedVersion=1,score=500,finished=True,ownerKey=oldowner,nick=oldowner)
  with reg.tx() as c:
   c.execute('INSERT INTO solo_runs (mode,owner,id,nick,genre,kind,level,n,ranked,timed,day,finished,score,updated,snapshot) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(reg.MODE,oldowner,oldid,oldowner,s.SOLO_ALL,'mix','normal',5,1,1,s.solo_day().isoformat(),1,500,time.time(),json.dumps(old)))
   c.execute('INSERT INTO solo_speed(mode,owner,id,duration_ms) VALUES (?,?,?,?)',(reg.MODE,oldowner,oldid,5000))
  assert all(r['name']!=oldowner for r in (await api('board',genre=s.SOLO_ALL,period='day'))['top'])
  await api('resume',oldowner,expected=400,id=oldid)
  nextday=await api('start',oldowner,genre=s.SOLO_ALL,kind='mix',level='normal',count=5,nick=oldowner,ranked=True)
  assert nextday['id']!=oldid and nextday['maxScore']==750
  assert snapshot(oldowner,oldid)['score']==500
  with reg.tx() as c:assert set(q['track'] for q in old['questions'])<=set(s.solo_history(c,oldowner))
  print('PASS persistent history, migration and old score isolation',flush=True)
 asyncio.run(main())
