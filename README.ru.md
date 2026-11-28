# musicbot

[English](README.md) · Русский

- слушай треки и плейлисты в discord или включай радио. радио выбирает треки из библиотеки по оценкам слушателей. оценка каждого должна быть не ниже его личного минимума. команда `b!unrated` задаёт, можно ли включать треки без оценки.
- в дашборде можно искать и добавлять треки, импортировать списки, менять свои оценки и личный минимум.
- дополнительные боты могут синхронно воспроизводить музыку в трёх голосовых каналах.

например, с минимумом `2` радио пропустит треки, которым ты поставил `0` или `1`. их всё равно можно включить через `b!play`.

![дашборд с библиотекой, оценками и фильтрами](docs/dashboard.png)

## запуск

понадобятся python 3.11+, java 17+ и бот discord с включёнными привилегированными интентами **Message Content** и **Server Members**.

скачай `Lavalink.jar` из [релиза Lavalink 4.2.2](https://github.com/lavalink-devs/Lavalink/releases/tag/4.2.2) и положи в корень проекта. в проекте используется эта версия.

```bash
# на nix
nix-shell

# в других системах
python -m venv venv
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

укажи `DISCORD_TOKEN` в `.env`. бот и lavalink должны использовать один пароль `LAVALINK_PASSWORD`. для локального входа по паролю укажи `ADMIN_USERNAME` и `ADMIN_PASSWORD`.

открой три терминала в корне проекта. в каждом активируй окружение python и загрузи `.env`.

```bash
set -a
source .env
set +a
```

сначала запусти lavalink, затем бота и дашборд. каждую команду запусти в отдельном терминале.

```bash
bash scripts/start-lavalink.sh
python -m musicbot.bot
python -m musicbot.web
```

открой [локальный дашборд](http://127.0.0.1:5000). чтобы входить через discord и ставить оценки, заполни настройки oauth, `DISCORD_ALLOWED_USER_IDS` и постоянный `FLASK_SECRET_KEY` в `.env`. добавь `http://127.0.0.1:5000/auth/discord/callback` в список перенаправлений в discord developer portal и укажи тот же адрес в `DISCORD_OAUTH_REDIRECT_URI`.

для синхронизации пригласи дополнительных ботов на сервер и добавь `DISCORD_SYNC_TOKEN_2` и, если нужен третий бот, `DISCORD_SYNC_TOKEN_3` в `.env`. перезапусти бота и передай id дополнительных голосовых каналов команде `b!sync`.

для временного доступа по ссылке запусти `bash scripts/share-dashboard.sh` и добавь адрес перенаправления, который выведет скрипт, в discord developer portal.

## команды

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

чтобы включить слеш-команды, установи `ENABLE_SLASH_COMMANDS=true`. доступны `/play`, `/radio`, `/queue`, `/np`, `/history`, `/replay`, `/pause`, `/resume` и `/skip`.
