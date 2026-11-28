"""Export music links from a readable Discord thread without changing the database."""
import argparse
import csv
import json
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from musicbot.paths import TOKEN_FILE, ROOT
from musicbot.library.track_links import clean_link
from musicbot.library.metadata import link_identity


def read_messages(channel_id, token):
    before = None
    retries = 0
    while True:
        url = f'https://discord.com/api/v10/channels/{channel_id}/messages?limit=100'
        if before:
            url += '&before=' + before
        request = urllib.request.Request(url, headers={
            'Authorization': 'Bot ' + token, 'User-Agent': 'Musicbot thread export'})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                page = json.load(response)
        except urllib.error.HTTPError as error:
            if error.code == 429 and retries < 10:
                data = json.load(error)
                time.sleep(min(60, max(1, float(data.get('retry_after', 2)))))
                retries += 1
                continue
            raise RuntimeError(f'Discord returned HTTP {error.code}; check the bot can view the thread and read message history.') from None
        retries = 0
        if not page:
            break
        yield from page
        before = page[-1]['id']
        print(f'read through message {before}', flush=True)
        if len(page) < 100:
            break
        time.sleep(.5)


def music_link(url):
    host = (urlsplit(url).hostname or '').lower().removeprefix('www.')
    return host in {'youtube.com', 'm.youtube.com', 'music.youtube.com', 'youtu.be',
                    'soundcloud.com', 'm.soundcloud.com', 'open.spotify.com',
                    'music.apple.com', 'bandcamp.com'} or host.endswith('.bandcamp.com')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('thread', help='Discord thread URL or channel ID')
    parser.add_argument('--output', type=Path, default=ROOT / 'downloads/migration/thread.csv')
    args = parser.parse_args()
    match = re.fullmatch(r'(?:https://discord.com/channels/\d+/)?(\d+)(?:/\d+)?/?', args.thread)
    if not match:
        parser.error('use a Discord thread link or channel ID')
    token = os.environ.get('DISCORD_TOKEN', '').strip()
    if not token and TOKEN_FILE.exists():
        token = TOKEN_FILE.read_text().strip()
    if not token:
        parser.error('load DISCORD_TOKEN from .env or provide token.txt')
    messages = list(read_messages(match[1], token))
    seen, rows, occurrences = set(), [], 0
    for message in reversed(messages):
        candidates = [(url, '') for url in re.findall(r'https?://[^\s<>\"]+', message.get('content', ''))]
        for embed in message.get('embeds', []):
            if embed.get('url'):
                candidates.append((embed['url'], embed.get('title', '')))
        # Prefer available embed metadata for the same recording.
        titles = {}
        for url, title in candidates:
            try:
                if title: titles[link_identity(url)] = title
            except ValueError:
                pass
        for url, title in candidates:
            url = url.rstrip('.,!;)]}')
            try:
                if not music_link(url): continue
                cleaned, _ = clean_link(url)
                identity = link_identity(cleaned)
            except ValueError:
                continue
            occurrences += 1
            if identity in seen: continue
            seen.add(identity)
            rows.append({'title': titles.get(identity, title), 'url': cleaned})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('w', newline='', encoding='utf-8') as output:
        writer = csv.DictWriter(output, fieldnames=['title', 'url'])
        writer.writeheader()
        writer.writerows(rows)
    print(f'{len(messages)} messages; {len(rows)} unique music links; {occurrences-len(rows)} repeated links or embed references.')
    print(f'preview this file in dashboard bulk import: {args.output}')
    print('database unchanged; names may still require review, especially across platforms.')


if __name__ == '__main__':
    main()
