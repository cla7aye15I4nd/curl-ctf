#!/bin/sh
# One sandboxed, throw-away instance (stdin/stdout wired to the client).
# /data is the only place curl may write (-o) or upload from (-T): a fresh, small, non-executable tmpfs.
exec docker run --rm -i --read-only \
  --tmpfs /home/ctf:rw,noexec,nosuid,nodev,mode=0755,uid=1000,gid=1000,size=1m \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,mode=1777,size=16m \
  --tmpfs /data:rw,noexec,nosuid,nodev,mode=0755,uid=1000,gid=1000,size=16m \
  --user ctf --cap-drop ALL \
  --memory 256m --pids-limit 128 --cpus 0.5 \
  -v ctf-out:/var/log/ctf ${IMAGE:-curl-ctf}
