# musicbot

English · [Русский](README.ru.md)

- play tracks and playlists in discord, or let radio pick from the library. each listener's rating must meet their own minimum. `b!unrated` controls whether missing ratings are allowed.
- use the dashboard to search and manage the library, import tracks, and edit your own ratings and minimum.
- sync playback across up to three voice channels with companion bots.

with a minimum of `2`, radio skips songs you rated `0` or `1`. you can still request them with `b!play`.

![dashboard showing the song library, personal ratings, and radio filters](docs/dashboard.png)

## run

you need python 3.11+, java 17+, and a discord bot with message content and server members intents enabled.

download `Lavalink.jar` from the [Lavalink 4.2.2 release](https://github.com/lavalink-devs/Lavalink/releases/tag/4.2.2) and put it in the project root. that's the version used with this project.

```bash
# on nix
nix-shell

# elsewhere
python -m venv venv
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

set `DISCORD_TOKEN` in `.env` and use the same `LAVALINK_PASSWORD` for the bot and lavalink. for local password login, set `ADMIN_USERNAME` and `ADMIN_PASSWORD`.

from the project root, use three terminals. activate the python environment and load `.env` in each.

```bash
set -a
source .env
set +a
```

start lavalink first, then run the bot and dashboard in separate terminals.

```bash
bash scripts/start-lavalink.sh
python -m musicbot.bot
python -m musicbot.web
```

open [the local dashboard](http://127.0.0.1:5000). to sign in with discord and rate tracks, fill in the oauth settings, `DISCORD_ALLOWED_USER_IDS`, and a permanent `FLASK_SECRET_KEY` in `.env`. register `http://127.0.0.1:5000/auth/discord/callback` in the discord developer portal and use it as `DISCORD_OAUTH_REDIRECT_URI`.

for voice sync, invite the companion bots to your server and set `DISCORD_SYNC_TOKEN_2` and, if needed, `DISCORD_SYNC_TOKEN_3` in `.env`. restart the bot, then run `b!sync` with the extra voice channel IDs.

for temporary sharing, run `bash scripts/share-dashboard.sh` and register the callback it prints.

## commands

```text
b!help
b!add <title or link>
b!play <title, link or search>             # b!p
b!radio                                   # b!r
b!queue [page]                            # b!q
b!remove <number>
b!move <from> <to>
b!shuffle
b!clear
b!skip                                    # b!s
b!stop                                    # b!st
b!leave                                   # b!l
b!pause                                   # b!pa
b!resume                                  # b!re
b!replay
b!recover
b!seek <seconds>
b!loop [track|queue|off]                   # b!lp
b!np
b!history
b!minrating <-1|0|1|2|3>                   # b!mr
b!unrated on|off
b!embedratings on|off
b!voicestatus on|off
b!radioinfo
b!rate <-1|0|1|2|3> <title or #song_id>
b!library [page]
b!sync <channel_id> [second_channel_id]
b!unsync
```

set `ENABLE_SLASH_COMMANDS=true` for `/play`, `/radio`, `/queue`, `/np`, `/history`, `/replay`, `/pause`, `/resume`, and `/skip`.
