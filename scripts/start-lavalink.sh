#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
exec java -jar Lavalink.jar --spring.config.location=file:config/application.yml "$@"
