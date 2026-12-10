import sys, asyncio, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server as s
async def reject(r,p,m):
    try: await s.command(r,p,m)
    except ValueError:return
    raise AssertionError('Forbidden action accepted')
async def main():
    for minutes,limit in s.STEAL_LIMIT.items():
        for mode in ('fixed','rotate'):
            for n in (2,3,12):
                r=s.room('123456',None,None);r['minutes']=minutes;r['djMode']=mode
                for i in range(n):s.add(r,str(i))
                h=r['players'][0];r['host']=h['id'];r['tracks']=s.CAT[:48]
                if mode=='fixed':r['bank']+=h['coins'];h['coins']=0
                s.next_round(r);a=r['players'][1];b=h if mode=='rotate' else (r['players'][2] if n>2 else None)
                await reject(r,a,{'action':'steal','target':a['id'],'round':1})
                for j,kind in enumerate(['title','artist','title','gold','sing']):
                    r['round']=j;s.next_round(r);assert r['kind']==kind;d=s.find(r,s.dj(r));p=s.find(r,r['eligible'][0]);before=p['coins'];await s.command(r,d,{'action':'open'});await s.command(r,p,{'action':'buzz'});await s.command(r,d,{'action':'judge','correct':True});assert p['coins']-before==s.TYPES[kind][2];assert s.view(r,p)['reward']==s.TYPES[kind][2]
                if b is None:
                    await reject(r,a,{'action':'steal','target':h['id'],'round':5});continue
                for j in range(limit):
                    r['round']=j; r['deadline']=int(time.time()*1000)+15000;r['phase']='result';b['coins']+=2;r['bank']-=2
                    before=a['coins'];victim=b['coins'];bank=r['bank'];m={'action':'steal','target':b['id'],'round':j+1}
                    await s.command(r,a,m);assert a['coins']==before+1 and b['coins']==victim-2 and r['bank']==bank+1
                    assert s.view(r,a)['stealsRemaining']==limit-j-1;await reject(r,a,m)
                r['round']=limit;r['deadline']=int(time.time()*1000)+15000;await reject(r,a,{'action':'steal','target':b['id'],'round':limit+1})
                assert sum(p['coins'] for p in r['players'])+r['bank']==s.COIN_TOTAL
    assert s.TYPES['title'][2]==s.TYPES['artist'][2]==1 and s.TYPES['gold'][2]==3 and s.TYPES['sing'][2]==4 and 'steal' not in s.TYPES
    print('PASS: 18 configurations; round rewards, theft costs, target selection, limits, same-round lock, phase checks, conservation')
asyncio.run(main())
