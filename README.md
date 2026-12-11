# curl-ctf
The challenge uses Debian 13 (trixie)'s stock curl package, `curl`/`libcurl4t64` `8.14.1-2+deb13u7` (default Debian
build, all protocols), with OpenSSL `3.5.10-1~deb13u1` and glibc pinned to `2.41-12+deb13u5`, packaged as a blind-curl CTF
challenge. The build fails unless `curl -V` shows exactly this version line and protocol list:

    curl 8.14.1 (x86_64-pc-linux-gnu) libcurl/8.14.1 OpenSSL/3.5.10 zlib/1.3.1 brotli/1.1.0 zstd/1.5.7 libidn2/2.3.8 libpsl/0.21.2 libssh2/1.11.1 nghttp2/1.64.0 nghttp3/1.8.0 librtmp/2.3 OpenLDAP/2.6.10
    Protocols: dict file ftp ftps gopher gophers http https imap imaps ipfs ipns ldap ldaps mqtt pop3 pop3s rtmp rtsp scp sftp smb smbs smtp smtps telnet tftp ws wss

## Challenge (blind curl, goal: RCE)
Players send up to 5 lines, one curl command each (input ends at EOF, an empty line or the 5th line). All lines are
read before anything runs. Each command is allowlisted: it always starts with `-sS`, and only `-Z`, `--http3-only`,
`-T <file in /data>`, `-o <file in /data>` and RFC 3986-validated `https://` URLs are accepted. A command with
anything else is silently skipped. Valid commands run one after another (10s each) with no shell as user `ctf` (all
capabilities dropped, read-only rootfs). All output is discarded, nothing is ever sent back, and the instance is
destroyed 30s after it starts.

`/data` is a fresh 16 MiB tmpfs per instance (`noexec,nosuid,nodev`), seeded with `hello.txt`. `-o` may only write
files directly in it (no subfolders, no `#`), so state can be passed between commands only through those files.
`$HOME` (`/home/ctf`) stays outside `/data`, so `-o` can never write a `.curlrc`.

Success = getting curl to **execute `/flag`**. `/flag` is a static setuid-root, exec-only (mode 4111) binary
that takes no arguments: it reads the flag from `/root/flag` (root-only) and appends `[SUCCESS] flag=...` to
`/var/log/ctf/success.log` on the root-owned `ctf-out` volume, which the curl user can neither read nor write.
There is no readable flag file to exfiltrate with plain curl.

    echo -n 'flag{...}' > flag.txt
    docker build --secret id=flag,src=flag.txt -t curl-ctf .      # without --secret the flag is flag{test_flag}
    ./serve.sh 1337                        # needs socat; one container per connection
    printf 'curl -o /data/a https://example.com/\ncurl -T /data/a https://example.com/\n\n' | nc localhost 1337
    docker run --rm -v ctf-out:/o debian:trixie-slim cat /o/success.log     # see successes

Notes: setuid requires `no-new-privileges` to be off (the other limits stay). The flag is baked into the image
(via a build secret), so keep the image private. For a public deployment, block private/metadata ranges on egress.
