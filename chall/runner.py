#!/usr/bin/env python3
"""Blind curl runner (runs as unprivileged `ctf`; see Dockerfile / run-instance.sh).
Reads up to MAX_CMDS lines (one curl command each; input ends at EOF, an empty line or the limit), all of them
BEFORE running anything, so the reading itself reveals nothing about how earlier commands went. Each command is
allowlisted (see parse), invalid ones are silently skipped, and the valid ones run one after another with no shell.
All output is discarded, exit codes and crashes are ignored, and nothing is ever sent back.
A 30s alarm armed at start ends the whole container no matter what.
Success = getting curl to execute `/flag` (exec-only, setuid root), which records the flag."""
import os, re, resource, shlex, signal, subprocess, sys, time

TIMEOUT = 30          # whole instance
CMD_TIMEOUT = 10      # one curl command
MAX_CMDS = 5
MAX_LINE = 4096
CURL = "/usr/bin/curl"
DATA_DIR = "/data"    # -T reads and -o writes only directly in this folder (per-instance tmpfs, noexec)
HOME = "/home/ctf"    # must stay outside DATA_DIR: curl reads $HOME/.curlrc, which -o must never be able to write

# https URL per RFC 3986 characters: DNS-style host (or IPv4), optional :port, path, query. No userinfo and no
# `{}[]` (those would trigger curl's URL globbing). Fragment is not allowed (never sent anyway).
_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
_PCHAR = r"[A-Za-z0-9._~!$&'()*+,;=:@%/-]"
URL_RE = re.compile(
    rf"https://{_LABEL}(?:\.{_LABEL})*(?::[0-9]{{1,5}})?(?:/{_PCHAR}*)?(?:\?[A-Za-z0-9._~!$&'()*+,;=:@%/?-]*)?",
    re.ASCII)
# A file directly in DATA_DIR: no subfolders, no `#` (curl's -o #1 globbing references), no `-` (stdout/stdin).
DATA_FILE_RE = re.compile(r"/data/[A-Za-z0-9._-]{1,64}", re.ASCII)

def valid_url(u):
    if len(u) > 2048 or not URL_RE.fullmatch(u):
        return False
    m = re.match(r"https://[^/?:]+(?::([0-9]+))?", u)
    return not (m.group(1) and int(m.group(1)) > 65535)

def valid_data_file(path):
    if not DATA_FILE_RE.fullmatch(path) or os.path.basename(path) in (".", ".."):
        return False
    real = os.path.realpath(path)      # resolves symlinks too (the curl user cannot create any)
    return os.path.dirname(real) == DATA_DIR

def limits():
    os.setsid()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))

def parse(line):
    """Allowlist: only `-Z`, `--http3-only`, `-T <file in /data>`, `-o <file in /data>` and regex-validated
    https:// URLs, at least one URL. Anything else -> None. The command is always started with -sS."""
    try:
        toks = shlex.split(line)
    except ValueError:
        return None
    if toks and os.path.basename(toks[0]) == "curl":
        toks = toks[1:]
    args, i = [], 0
    while i < len(toks):
        t = toks[i]
        if t in ("-Z", "--http3-only"):
            args.append(t)
        elif t in ("-T", "-o"):
            if i + 1 >= len(toks) or not valid_data_file(toks[i + 1]):
                return None
            args += [t, toks[i + 1]]   # curl consumes exactly one value for -T / -o, same as here
            i += 1
        elif valid_url(t):
            args.append(t)
        else:
            return None
        i += 1
    if not any(valid_url(a) for a in args):      # at least one URL is required
        return None
    return ["-sS"] + args

def read_commands():
    """Read every command first. Stops at EOF, an empty line, MAX_CMDS lines or an over-long line."""
    lines = []
    while len(lines) < MAX_CMDS:
        line = sys.stdin.buffer.readline(MAX_LINE + 1)
        if not line.strip() or len(line) > MAX_LINE:
            break
        lines.append(line.decode("utf-8", "replace"))
    return lines

def run(argv):
    p = subprocess.Popen(
        [CURL] + argv, executable=CURL, shell=False,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        env={"PATH": "/usr/bin:/bin", "HOME": HOME, "LANG": "C"},
        cwd=HOME, preexec_fn=limits, close_fds=True)
    try:
        p.wait(timeout=CMD_TIMEOUT)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)   # its own session (setsid), so this kills the whole group
        p.wait()

def main():
    # PID 1 ignores default signal actions, so use an explicit handler; exiting PID 1 kills the container.
    signal.signal(signal.SIGALRM, lambda *_: os._exit(0))
    signal.alarm(TIMEOUT)
    try:
        with open(os.path.join(DATA_DIR, "hello.txt"), "w") as f:   # DATA_DIR is an empty per-instance tmpfs
            f.write("hello\n")
        for line in read_commands():
            argv = parse(line)
            if argv is not None:
                run(argv)
    except Exception:
        pass  # never reveal anything, not even errors
    while True:      # always hold until the alarm: same behaviour whatever happened (no timing oracle)
        time.sleep(60)

if __name__ == "__main__":
    main()
