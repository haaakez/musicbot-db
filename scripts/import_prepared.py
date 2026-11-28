"""Import a prepared migration CSV. Defaults to a preview; --apply makes a backup and writes."""
import argparse
from contextlib import closing
import csv
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit

from musicbot.library.metadata import link_identity
from musicbot.library.track_links import clean_link
from musicbot.paths import ROOT, DATABASE, BACKUPS
from musicbot.storage.backup import backup_database


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file',type=Path,nargs='?',default=ROOT/'downloads/migration/combined.csv')
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    with args.file.open(encoding='utf-8-sig') as source:
        rows=list(csv.DictReader(source))
    prepared={}
    for row in rows:
        url=row.get('url','').strip()
        if len(url)>2048 or urlsplit(url).scheme not in ('http','https') or not urlsplit(url).hostname:
            raise ValueError('Every entry must have a valid http or https recording link.')
        url,_=clean_link(url)
        title=(row.get('title') or '').strip() or None
        if title and len(title)>1000: raise ValueError('A title exceeds 1000 characters.')
        prepared.setdefault(link_identity(url),(title,url))
    with closing(sqlite3.connect(f'file:{DATABASE}?mode=ro',uri=True,timeout=30)) as conn:
        known={link_identity(url) for (url,) in conn.execute('SELECT url FROM songs WHERE url IS NOT NULL')}
    print(f'{len(prepared)} distinct recording links; {len(set(prepared)-known)} additions; existing ratings and play counts are preserved.')
    if not args.apply:
        print('preview only; use --apply to import')
        return
    backup=backup_database(str(DATABASE),str(BACKUPS),keep=28)
    imported=0
    with closing(sqlite3.connect(DATABASE,timeout=30)) as conn,conn:
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('BEGIN IMMEDIATE')
        # Recheck under the write lock so a dashboard import cannot race this one.
        known={link_identity(url) for (url,) in conn.execute('SELECT url FROM songs WHERE url IS NOT NULL')}
        before=conn.execute('SELECT COUNT(*) FROM songs').fetchone()[0]
        ratings_before=conn.execute('SELECT COUNT(*) FROM ratings').fetchone()[0]
        for key,(title,url) in prepared.items():
            if key in known: continue
            artwork='https://i.ytimg.com/vi/'+key[1]+'/mqdefault.jpg' if key[0]=='youtube' and len(key)==2 else None
            conn.execute('INSERT INTO songs(title,url,artwork_url) VALUES(?,?,?)',(title,url,artwork))
            known.add(key);imported+=1
        after=conn.execute('SELECT COUNT(*) FROM songs').fetchone()[0]
        ratings_after=conn.execute('SELECT COUNT(*) FROM ratings').fetchone()[0]
    report={'before':before,'imported':imported,'total':after,'ratings_before':ratings_before,
            'ratings_after':ratings_after,'backup':str(backup)}
    (ROOT/'downloads/migration/import-summary.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))


if __name__=='__main__': main()
