"""Resolve migration inputs and write a reviewable collection; never writes the database."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.request
from urllib.parse import urlencode

from musicbot.library.metadata import link_identity
from musicbot.library.track_links import clean_link, time_seconds
from musicbot.paths import ROOT

BASE = os.environ.get('LAVALINK_URI', 'http://localhost:2333').rstrip('/')
PASSWORD = os.environ.get('LAVALINK_PASSWORD', 'youshallnotpass')
DIRECTORY = ROOT / 'downloads/migration'
CACHE = DIRECTORY / 'lookup-cache'
CACHE.mkdir(parents=True, exist_ok=True)


def load(query):
    file = CACHE / (hashlib.sha256(query.encode()).hexdigest()+'.json')
    if file.exists():
        return json.loads(file.read_text())
    req = urllib.request.Request(BASE+'/v4/loadtracks?'+urlencode({'identifier':query}),
                                 headers={'Authorization':PASSWORD})
    try:
        with urllib.request.urlopen(req, timeout=35) as response:
            result = json.load(response)
    except (urllib.error.URLError, TimeoutError) as error:
        return {'loadType':'error', 'data':{'message':type(error).__name__}}
    # Keep unavailable-source responses for this run too; do not hammer failed links.
    file.write_text(json.dumps(result, ensure_ascii=False))
    return result


def youtube_search(title):
    file=CACHE/('web-'+hashlib.sha256(title.encode()).hexdigest()+'.json')
    if file.exists():
        cached=json.loads(file.read_text())
        if cached.get('data'):
            return cached
    request=urllib.request.Request('https://www.youtube.com/results?'+urlencode({'search_query':title}),
        headers={'User-Agent':'Mozilla/5.0','Accept-Language':'en-US,en;q=0.9'})
    try:
        with urllib.request.urlopen(request,timeout=25) as response: html=response.read().decode()
        match=re.search(r'(?:var\s+)?ytInitialData\s*=\s*',html)
        if not match: return {'loadType':'empty'}
        data,_=json.JSONDecoder().raw_decode(html[match.end():])
        results=[]
        def walk(node):
            if isinstance(node,dict):
                if 'videoRenderer' in node:
                    video=node['videoRenderer']
                    length=video.get('lengthText',{}).get('simpleText','')
                    if video.get('videoId') and re.fullmatch(r'\d+(?::\d{2}){1,2}',length):
                        results.append({'info':{'title':''.join(r.get('text','') for r in video.get('title',{}).get('runs',[])),
                            'author':''.join(r.get('text','') for r in video.get('ownerText',{}).get('runs',[])),
                            'uri':'https://www.youtube.com/watch?v='+video['videoId'],
                            'length':time_seconds(length)*1000}})
                for child in node.values(): walk(child)
            elif isinstance(node,list):
                for child in node: walk(child)
        walk(data)
        result={'loadType':'search','data':results[:20]}
        file.write_text(json.dumps(result,ensure_ascii=False))
        return result
    except (urllib.error.URLError,TimeoutError,ValueError):
        return {'loadType':'empty'}


def tracks(result):
    kind, data = result.get('loadType'), result.get('data', {})
    if kind == 'track': return [data]
    if kind == 'search': return data
    if kind == 'playlist': return data.get('tracks', [])
    return []


def normalize(value):
    value = value.casefold()
    value = re.sub(r'\b(official|audio|video|lyrics|hd|hq)\b',' ',value)
    return ' '.join(re.findall(r'\w+', value))


def similarity(wanted, info):
    a,b = normalize(wanted),normalize(info.get('title',''))
    if not a or not b: return 0
    score = max(difflib.SequenceMatcher(None,a,b).ratio(),
                difflib.SequenceMatcher(None,a,normalize(info.get('author','')+' '+info.get('title',''))).ratio())
    candidate_words=set(b.split())
    if len(candidate_words)>=2 and candidate_words<=set(a.split()):
        score=max(score,.9)
    return score


def read_csv(path):
    with path.open(encoding='utf-8-sig') as source:
        return list(csv.DictReader(source))


def write_csv(name, rows, fields):
    with (DIRECTORY/name).open('w', newline='', encoding='utf-8') as output:
        writer=csv.DictWriter(output,fieldnames=fields,extrasaction='ignore')
        writer.writeheader();writer.writerows(rows)


def main():
    raw=read_csv(DIRECTORY/'thread.csv')
    thread=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs={pool.submit(load,row['url']):(i,row) for i,row in enumerate(raw)}
        for job in as_completed(jobs):
            index,row=jobs[job];result=job.result();items=tracks(result)
            if result.get('loadType')=='playlist':
                # Each member is a recording, not a single playlist-shaped song.
                for track in items:
                    info=track.get('info',{})
                    if info.get('uri'):
                        thread.append({'title':info.get('title') or row['title'],'url':clean_link(info['uri'])[0],
                                       'duration_seconds':info.get('length',0)/1000,'source':'thread playlist',
                                       'metadata_status':'loaded','artwork_url':info.get('artworkUrl')})
            elif items:
                info=items[0].get('info',{})
                thread.append({**row,'title':info.get('title') or row['title'],
                               'duration_seconds':info.get('length',0)/1000,'source':'thread',
                               'metadata_status':'loaded','artwork_url':info.get('artworkUrl')})
            else:
                thread.append({**row,'duration_seconds':None,'source':'thread',
                               'metadata_status':result.get('loadType','error')})
            if (len(thread)%100)==0: print(f'thread metadata: {len(thread)} recordings',flush=True)
    write_csv('thread-metadata.csv',thread,['title','url','duration_seconds','metadata_status','source','artwork_url'])
    index={}
    for row in thread:
        name=normalize(row['title'])
        if name: index.setdefault(name,[]).append(row)
    source=[]
    for position,line in enumerate((DIRECTORY/'jockie.txt').read_text().splitlines()):
        match=re.fullmatch(r'\[(\d+:\d{2}(?::\d{2})?)\]\s*(.+)',line)
        if match: source.append({'original_title':match[2],'expected_seconds':time_seconds(match[1]), 'position':position})

    def find(row):
        title,seconds=row['original_title'],row['expected_seconds']
        tolerance=max(3,seconds*.02)
        candidates=[]
        for item in thread:
            if item['duration_seconds'] is None or abs(item['duration_seconds']-seconds)>tolerance:
                continue
            score=similarity(title, {'title':item['title']})
            if score>=.9:
                candidates.append({**item,'score':score,'difference':abs(item['duration_seconds']-seconds)})
        if not candidates:
            for prefix in ('youtube-web','ytmsearch','ytsearch','scsearch'):
                query=title
                if prefix=='youtube-web' and source[0]['original_title']=='Portal OST - Radio Loop' and 2<=row['position']<=11:
                    query='Minecraft '+title
                elif prefix=='youtube-web' and source[0]['original_title']=='Portal OST - Radio Loop' and 32<=row['position']<=41:
                    query='ULTRAKILL '+title
                result=youtube_search(query) if prefix=='youtube-web' else load(prefix+':'+query)
                for track in tracks(result)[:10]:
                    info=track.get('info',{});duration=info.get('length',0)/1000
                    if info.get('isStream') or not info.get('uri') or not duration: continue
                    score=similarity(title,info)
                    wanted=normalize(title).split();got=normalize(info.get('title','')).split()
                    # An exact short title inside a longer result can be useful, but needs review.
                    if wanted and set(wanted)<=set(got): score=max(score,.8)
                    context=normalize(info.get('author','')+' '+info.get('title',''))
                    if source[0]['original_title']=='Portal OST - Radio Loop' and wanted and set(wanted)<=set(got):
                        if 2<=row['position']<=11 and ('minecraft' in context or 'c418' in context): score=max(score,.95)
                        if 32<=row['position']<=41 and ('ultrakill' in context or 'heaven pierce her' in context): score=max(score,.95)
                    if any(word in got and word not in wanted for word in ('remix','cover','karaoke','instrumental','live','nightcore','slowed','sped')): continue
                    if abs(duration-seconds)>tolerance: continue
                    candidates.append({'title':info['title'],'url':clean_link(info['uri'])[0],
                                       'duration_seconds':duration,'score':score,'source':prefix,
                                       'difference':abs(duration-seconds),'artwork_url':info.get('artworkUrl')})
                if any(c['score']>=.85 for c in candidates): break
        unique={}
        for item in candidates:
            key=link_identity(item['url'])
            if key not in unique or item['score']>unique[key]['score']: unique[key]=item
        ranked=sorted(unique.values(),key=lambda item:(-item['score'],item['difference']))
        if not ranked:
            return {**row,'status':'not found','candidates':[]}
        best=ranked[0]
        same_recording = len(ranked)>1 and normalize(best['title'])==normalize(ranked[1]['title']) and abs(best['duration_seconds']-ranked[1]['duration_seconds'])<=2
        confident=(best['score']>=.97 and best['difference']<=2) or (best['score']>=.85 and (len(ranked)==1 or best['score']-ranked[1]['score']>=.06 or same_recording))
        return {**row,'status':'found' if confident else 'needs review','selected':best,'candidates':ranked[:3]}

    results=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs={pool.submit(find,row):i for i,row in enumerate(source)}
        for job in as_completed(jobs):
            results.append((jobs[job],job.result()))
            if len(results)%25==0: print(f'Jockie URLs: {len(results)}/{len(source)}',flush=True)
    results=[result for _,result in sorted(results)]
    (DIRECTORY/'jockie-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
    found=[{**r['selected'], 'title':r['original_title']} for r in results if r['status']=='found']
    write_csv('jockie-found.csv',found,['title','url'])
    review=[]
    for row in results:
        if row['status']=='found': continue
        suggestions=row.get('candidates') or [{}]
        for rank,item in enumerate(suggestions,1):
            review.append({**row,'candidate_rank':rank,'candidate_title':item.get('title',''),
                           'candidate_url':item.get('url',''),'candidate_seconds':item.get('duration_seconds',''),
                           'score':item.get('score','')})
    write_csv('jockie-review.csv',review,['original_title','expected_seconds','status','candidate_rank','candidate_title','candidate_url','candidate_seconds','score'])
    combined={}
    for row in [*thread,*found]:
        key=link_identity(row['url'])
        if key not in combined: combined[key]=row
    write_csv('combined.csv',combined.values(),['title','url'])
    found_ids={link_identity(row['url']) for row in found}
    write_csv('thread-only-unreviewed.csv',[row for row in thread if link_identity(row['url']) not in found_ids],['title','url','duration_seconds','metadata_status'])
    overlap={link_identity(row['url']) for row in thread}&{link_identity(row['url']) for row in found}
    summary={'thread_input_links':len(raw),'thread_recordings_after_playlist_expansion':len(thread),
             'thread_metadata_loaded':sum(row['metadata_status']=='loaded' for row in thread),
             'jockie_entries':len(source),'jockie_found':len(found),
             'jockie_review':sum(row['status']=='needs review' for row in results),
             'jockie_not_found':sum(row['status']=='not found' for row in results),
             'confirmed_link_overlap':len(overlap),'combined_unique_links':len(combined)}
    (DIRECTORY/'summary.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary,indent=2),flush=True)
    print('database unchanged; review uncertain results before importing',flush=True)


if __name__=='__main__': main()
