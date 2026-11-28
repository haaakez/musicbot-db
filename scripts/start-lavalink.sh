#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
# Keep Lavalink's bundled defaults when loading our configuration.
exec java -jar Lavalink.jar --spring.config.additional-location=file:config/application.yml "$@"
