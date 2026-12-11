# Stock Debian curl (default Debian build, all protocols), pinned to the exact package revisions.
ARG CURL_DEB_VERSION=8.14.1-2+deb13u7
ARG OPENSSL_DEB_VERSION=3.5.10-1~deb13u1

# Debian 13 base with the challenge's exact glibc revision.
FROM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0 AS base
ARG GLIBC_VERSION=2.41-12+deb13u5
RUN test "$(dpkg-query -W -f='${Version}' libc6)" = "$GLIBC_VERSION" \
 && printf 'Package: src:glibc\nPin: version %s\nPin-Priority: 1001\n' "$GLIBC_VERSION" > /etc/apt/preferences.d/challenge-glibc

FROM base AS build
ARG GLIBC_VERSION=2.41-12+deb13u5
RUN apt-get update && apt-get install -y --no-install-recommends libc6-dev=${GLIBC_VERSION} gcc \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /src

# --- flag: static setuid-root helper (compiled here because gcc is already in this stage) ---
COPY chall/flag.c /src/flag.c
RUN gcc -static -O2 -s -o /flag /src/flag.c

# --- final challenge image: curl + runner + flag ---
FROM base AS runtime
ARG GLIBC_VERSION=2.41-12+deb13u5
ARG CURL_DEB_VERSION
ARG OPENSSL_DEB_VERSION
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates python3 \
    curl=${CURL_DEB_VERSION} libcurl4t64=${CURL_DEB_VERSION} libssl3t64=${OPENSSL_DEB_VERSION} \
 && test "$(dpkg-query -W -f='${Version}' libc6)" = "$GLIBC_VERSION" \
 && rm -rf /var/lib/apt/lists/* && useradd -m -s /usr/sbin/nologin ctf \
 && curl -V \
 && curl -V | head -1 | grep -qxF 'curl 8.14.1 (x86_64-pc-linux-gnu) libcurl/8.14.1 OpenSSL/3.5.10 zlib/1.3.1 brotli/1.1.0 zstd/1.5.7 libidn2/2.3.8 libpsl/0.21.2 libssh2/1.11.1 nghttp2/1.64.0 nghttp3/1.8.0 librtmp/2.3 OpenLDAP/2.6.10' \
 && curl -V | grep -qxF 'Protocols: dict file ftp ftps gopher gophers http https imap imaps ipfs ipns ldap ldaps mqtt pop3 pop3s rtmp rtsp scp sftp smb smbs smtp smtps telnet tftp ws wss' \
 && curl -V | grep -q '^Features:.* HTTP3'
COPY --from=build /flag /flag
COPY chall/runner.py /chall/runner.py
# flag lives in root's private area; /flag (setuid root, exec-only) is the only way to read it
# The flag comes from a build secret (not an ARG, so it does not appear in `docker history`).
RUN --mount=type=secret,id=flag \
    f="$(cat /run/secrets/flag 2>/dev/null || true)"; [ -n "$f" ] || f='flag{test_flag}'; \
    printf '%s\n' "$f" > /root/flag && chmod 0700 /root && chmod 0400 /root/flag \
 && chown root:root /flag && chmod 4111 /flag \
 && mkdir -p /var/log/ctf && chmod 0755 /var/log/ctf
# /data: the only folder -T reads from and -o writes to. run-instance.sh mounts a fresh per-instance tmpfs over it
# (noexec,nosuid,nodev, owned by ctf); the runner seeds /data/hello.txt.
RUN mkdir -p /data && chown ctf:ctf /data
USER ctf
WORKDIR /home/ctf
ENTRYPOINT ["/usr/bin/python3", "/chall/runner.py"]
