"""Private admin actions; authorization checked for every request."""
import os, secrets, time
from aiohttp import web
import registry, mailauth, payments
SECRET=os.getenv('KB_ADMIN_SECRET','')
async def endpoint(req):
    try:
        if len(SECRET)<32 or not registry.PATH:raise web.HTTPServiceUnavailable(text='Beheer nog niet ingesteld.')
        origin=req.headers.get('Origin')
        if origin and origin not in ('https://'+req.host,'http://'+req.host):raise web.HTTPForbidden()
        if not secrets.compare_digest(req.headers.get('Authorization',''),'Bearer '+SECRET):
            mailauth.limit('admin:'+str(req.remote),10,900);raise web.HTTPUnauthorized(text='Ongeldige beheersleutel.')
        action=req.match_info['action'];m=await req.json()
        if action=='overview':
            out=registry.overview();rooms=req.app.get('rooms',{})
            out.update(mode=registry.MODE,activeGames=len(rooms),activePlayers=sum(len(r['players']) for r in rooms.values()),paymentsEnabled=payments.ENABLED)
            out['trackReports']=registry.track_reports();out['runtimeStats']=req.app.get('stats',{});out['replacedTracks']=[{'id':k,'count':v,'label':req.app.get('track_labels',{}).get(k,k)} for k,v in sorted(req.app.get('missing_tracks',{}).items(),key=lambda x:-x[1])[:20]]
            return web.json_response(out)
        if action=='metrics':
            import asyncio
            saved=await asyncio.to_thread(registry.flush_metrics)
            daily=await asyncio.to_thread(registry.metrics_overview)
            return web.json_response({'daily':daily,'saved':saved,'days':30})
        if action=='catalog':
            import json
            from pathlib import Path
            groups={}
            for x in json.loads((Path(__file__).parent/'catalog.json').read_text()):groups.setdefault(x['genre'],[]).append({'artist':x['artist'],'title':x['title']})
            return web.json_response({'groups':groups})
        if action=='sales':
            query='?limit=250';data=await payments.mollie('GET',query=query);rows=[]
            for p in data.get('_embedded',{}).get('payments',[]):
                try:
                    md=payments.payment_meta(p)
                    if not secrets.compare_digest(str(md.get('orderSig','')),payments.order_signature(md,p.get('amount'))):continue
                    rows.append(dict(id=p['id'],email=md.get('buyerEmail',''),pack=md.get('pack'),amount=payments.cents(p.get('amount')),refunded=payments.cents(p.get('amountRefunded')),status=p.get('status'),date=p.get('createdAt')))
                except (ValueError,TypeError,KeyError):continue
            return web.json_response({'sales':rows,'partial':bool(data.get('_links',{}).get('next'))})
        if action=='customer':
            email=mailauth.email(m.get('email'));owner=mailauth.owner(email);s=await payments.recover(owner,email)
            return web.json_response({'owner':owner,'email':email,'devices':registry.devices(owner),**payments.public(s)})
        if action=='issue':
            email=mailauth.email(m.get('email'));pack=m.get('pack');code=registry.issue(mailauth.owner(email),email,pack,m.get('days',0));sent=False
            if m.get('send') is True:
                try:
                    await mailauth.send(email,'De Kroegbaas Live – jouw cadeau',f'Je krijgt {pack} cadeau!\nJouw persoonlijke, eenmalige code: {code}\nGa naar {os.getenv("KB_PUBLIC_URL","https://kroegbaas.de-tapkar.nl")}/?gift=1 en activeer met dit e-mailadres.');sent=True
                except ValueError:pass
            return web.json_response({'code':code,'sent':sent,'email':email,'pack':pack})
        if action=='resend':
            # Plaintext deliberately not stored. Admin supplies original code.
            email=mailauth.email(m.get('email'));code=str(m.get('code',''))[:150];g=registry.lookup(code,mailauth.owner(email))
            if g['redeemed'] or g['revoked'] or (g['expires'] and g['expires']<=time.time()):raise ValueError('Code is niet meer beschikbaar.')
            await mailauth.send(email,'De Kroegbaas Live – jouw cadeau',f'Jouw persoonlijke code voor {g["pack"]}: {code}\nActiveer via {os.getenv("KB_PUBLIC_URL","https://kroegbaas.de-tapkar.nl")}/?gift=1');return web.json_response({'ok':True})
        if action=='revoke':registry.revoke_gift(str(m.get('hash','')));return web.json_response({'ok':True})
        if action=='reset':
            if m.get('confirm') is not True:raise ValueError('Bevestig de reset.')
            owner=str(m.get('owner',''));registry.reset(owner,str(m.get('device','')));room=req.app['rooms'].get(req.app['active'].get(owner))
            if room:await req.app['close_room'](room,'Apparaatregistratie is door De Tapkar gereset.')
            return web.json_response({'ok':True})
        raise ValueError('Onbekende actie.')
    except (ValueError,TypeError,KeyError) as e:return web.json_response({'error':str(e)[:200]},status=400)
    except web.HTTPException:raise
    except Exception:return web.json_response({'error':'Beheer tijdelijk niet beschikbaar.'},status=503)
