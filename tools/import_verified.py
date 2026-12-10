"""Import manually verified direct URLs. Does not use Spotify API or assert playback availability."""
import csv,json,re,datetime,argparse
from pathlib import Path
root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('csv',type=Path);p.add_argument('--write',action='store_true');args=p.parse_args()
tracks=json.loads((root/'catalog.json').read_text());indexed={str(x['id']):x for x in tracks};confirmed=set()
with args.csv.open(encoding='utf-8-sig',newline='') as f:
 for row in csv.DictReader(f,delimiter=';'):
  if row['afspeelbaar NL (ja/nee)'].strip().lower()!='ja':continue
  track=indexed.get(row['id']);url=row['geverifieerde tracklink'].strip();date=row['datum controle'].strip()
  if not track or track['artist']!=row['artiest'] or track['title']!=row['titel'] or not re.fullmatch(r'https://open\.spotify\.com/track/[A-Za-z0-9]{22}',url):raise SystemExit('Ongeldige rij: '+row['id'])
  try:datetime.date.fromisoformat(date)
  except ValueError:raise SystemExit('Datum vereist (YYYY-MM-DD) bij '+row['id'])
  track['spotify_url']=url;track['spotify_checked_nl']=date;confirmed.add(row['id'])
print(f'{len(confirmed)}/{len(tracks)} handmatig afgevinkte nummers. Geen automatische beschikbaarheidscontrole.')
if args.write:(root/'catalog.json').write_text(json.dumps(tracks,ensure_ascii=False,indent=2)+'\n')
