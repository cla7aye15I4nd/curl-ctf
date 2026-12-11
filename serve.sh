#!/bin/sh
# Usage: ./serve.sh [port]   (needs socat + docker; flag is baked into the image at build time)
# Every TCP connection gets its own container, destroyed after 30s.
cd "$(dirname "$0")"
exec socat TCP-LISTEN:${1:-1337},reuseaddr,fork,max-children=20 EXEC:./run-instance.sh
