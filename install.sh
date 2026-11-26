#!/usr/bin/env bash
# Install or update agentic-config for one tool.
# Idempotent: a rerun is an update. Copies (never symlinks), fills install-time
# tokens, prunes stale platform-std files, never touches settings/permissions/MCP.
set -eu

usage() {
  cat >&2 <<'EOF'
usage: install.sh claude|kiro|antigravity|codex
  claude       add/update the agentic-config marketplace, install/update its plugins
  kiro         copy adapters/kiro/generated into ${KIRO_HOME:-$HOME/.kiro}
  antigravity  copy adapters/antigravity/generated into ${AGY_HOME:-$HOME/.gemini/config}
  codex        install/update shared guidance in ${CODEX_HOME:-$HOME/.codex}
EOF
  exit 2
}

die() {
  echo "install.sh: $*" >&2
  exit 1
}

[ $# -eq 1 ] || usage
cmd=$1
case $cmd in
  claude | kiro | antigravity | codex) ;;
  *) usage ;;
esac

command -v python3 >/dev/null 2>&1 || die "python3 is required"

repo=$(cd "$(dirname "$0")" && pwd -P)

if [ "$cmd" = codex ]; then
  exec python3 -I "$repo/scripts/manage_install.py" install codex "$repo"
fi

# Refuse paths that could break JSON, shell or token filling.
check_path() {
  case $2 in
    *'"'* | *\\* | *'$'* | *'`'* | *$'\n'*)
      die "refusing $1: path contains a quote, backslash, dollar, backtick or newline" ;;
  esac
}
check_path "repo path" "$repo"

(cd "$repo" && python3 build.py --check) ||
  die "python3 build.py --check failed: generated trees are stale, run python3 build.py"

kiro_home=${KIRO_HOME:-$HOME/.kiro}
agy_home=${AGY_HOME:-$HOME/.gemini/config}

install_claude() {
  command -v claude >/dev/null 2>&1 || die "claude CLI not found on PATH"
  local mkts plugins p
  mkts=$(claude plugin marketplace list 2>&1) || die "claude plugin marketplace list failed"
  if printf '%s\n' "$mkts" | grep -q 'agentic-config'; then
    claude plugin marketplace update agentic-config
  else
    claude plugin marketplace add "$repo"
  fi
  plugins=$(claude plugin list 2>&1) || die "claude plugin list failed"
  if ! printf '%s\n' "$plugins" | grep -q 'platform-std@agentic-config'; then
    claude plugin install platform-std@agentic-config
  fi
  for p in $(printf '%s\n' "$plugins" | grep -o '[A-Za-z0-9._-]*@agentic-config' | sort -u || true); do
    claude plugin update "$p"
  done
  echo "note: for a directory marketplace, plugins are read live from this folder;"
  echo "      after a git pull, restart Claude Code or run /reload-plugins."
}

# Python does the copy/fill/prune: install_tree MODE SRC DST REPO KIRO_HOME AGY_HOME
install_tree() {
  python3 -I - "$@" <<'PY'
import fcntl
import json
import os
import shutil
import sys

mode, src, dst, repo, kiro_home, agy_home = sys.argv[1:7]
BAD = ('"', "\\", "$", "`", "\n")
TOKENS = {"{{KIRO_HOME}}": kiro_home, "{{AGY_HOME}}": agy_home, "{{CONTEXT_REPO}}": repo}

if mode == "kiro":
    order = ["platform-std", "hooks", "agents", "steering"]
    prune = [("agents", "platform-std-*"), ("steering", "platform-std-*"), ("hooks", "platform-std*.json")]
    keep_in_scripts = set()
else:
    order = ["platform-std", "rules", "agents", "hooks.json"]
    prune = [("rules", "platform-std-*"), ("agents", "platform-std-*")]
    keep_in_scripts = {"hooks.installed.json"}


def fill(name, data):
    if b"{{" not in data:
        return data
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    for tok, val in TOKENS.items():
        if tok not in text:
            continue
        if any(c in val for c in BAD):
            sys.exit("install.sh: refusing %s: path contains a forbidden character" % tok)
        text = text.replace(tok, json.dumps(val)[1:-1] if name.endswith(".json") else val)
    return text.encode("utf-8")


def write(path, data, srcmode):
    """Write only when content or mode differ. Returns True if changed."""
    if os.path.islink(path):
        os.unlink(path)
    perm = 0o755 if srcmode & 0o111 else 0o644
    changed = False
    try:
        with open(path, "rb") as f:
            same = f.read() == data
    except FileNotFoundError:
        same = False
    if not same:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp-install"
        with open(tmp, "wb") as f:
            f.write(data)
        os.chmod(tmp, perm)
        os.replace(tmp, path)
        changed = True
    elif (os.stat(path).st_mode & 0o777) != perm:
        os.chmod(path, perm)
        changed = True
    return changed


top = set(os.listdir(src))
unknown = top - set(order)
if unknown:
    sys.exit("install.sh: unexpected entries in %s: %s" % (src, ", ".join(sorted(unknown))))

expected = {}  # relative path -> filled bytes
for entry in order:
    base = os.path.join(src, entry)
    if os.path.isfile(base):
        files = [entry]
    elif os.path.isdir(base):
        files = []
        for root, dirs, names in os.walk(base):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for n in names:
                if n.endswith(".pyc"):
                    continue
                files.append(os.path.relpath(os.path.join(root, n), src))
    else:
        continue
    for rel in sorted(files):
        full = os.path.join(src, rel)
        with open(full, "rb") as f:
            expected[rel] = (fill(rel, f.read()), os.stat(full).st_mode)

os.makedirs(dst, exist_ok=True)
profile_fd = os.open(dst, os.O_RDONLY | os.O_DIRECTORY)
fcntl.flock(profile_fd, fcntl.LOCK_EX)
wrote = same = pruned = 0
blocked = None
for entry in order:
    for rel in sorted(r for r in expected if r == entry or r.startswith(entry + "/")):
        data, smode = expected[rel]
        path = os.path.join(dst, rel)
        if mode == "antigravity" and rel == "hooks.json":
            inst = os.path.join(dst, "platform-std", "hooks.installed.json")
            cur = None
            if os.path.exists(path):
                with open(path, "rb") as f:
                    cur = f.read()
            last = None
            if os.path.exists(inst):
                with open(inst, "rb") as f:
                    last = f.read()
            if cur is not None and cur != data and cur != last:
                blocked = data
                continue
            changed = write(path, data, smode)
            changed = write(inst, data, 0o644) or changed
        else:
            changed = write(path, data, smode)
        wrote += changed
        same += not changed


def expected_or_parent(rel):
    return rel in expected or any(k.startswith(rel + "/") for k in expected)


import fnmatch

for sub, pat in prune:
    d = os.path.join(dst, sub)
    if not os.path.isdir(d):
        continue
    for name in sorted(os.listdir(d)):
        rel = sub + "/" + name
        if fnmatch.fnmatch(name, pat) and not expected_or_parent(rel):
            p = os.path.join(d, name)
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p)
            else:
                os.unlink(p)
            pruned += 1

scripts = os.path.join(dst, "platform-std")
if os.path.isdir(scripts):
    for root, dirs, names in os.walk(scripts, topdown=False):
        for n in names:
            rel = os.path.relpath(os.path.join(root, n), dst)
            if rel not in expected and n not in keep_in_scripts:
                os.unlink(os.path.join(root, n))
                pruned += 1
        for dn in dirs:
            p = os.path.join(root, dn)
            if os.path.isdir(p) and not os.path.islink(p) and not os.listdir(p):
                os.rmdir(p)

os.close(profile_fd)
print("%s: %d written, %d unchanged, %d pruned (%s)" % (mode, wrote, same, pruned, dst))
if blocked is not None:
    sys.stderr.write(
        "install.sh: %s/hooks.json exists and was not written by this installer;\n"
        "left untouched. Merge these entries into it by hand:\n" % dst
    )
    sys.stderr.write(blocked.decode("utf-8", "replace") + "\n")
    sys.exit(1)
PY
}

install_dir() {
  local name=$1 target=$2 src=$3
  check_path "$name target" "$target"
  [ -d "$src" ] || die "$src not found: $name adapter is not built yet"
  install_tree "$name" "$src" "$target" "$repo" "$kiro_home" "$agy_home"
}

case $cmd in
  claude) install_claude ;;
  kiro)
    install_dir kiro "$kiro_home" "$repo/adapters/kiro/generated"
    echo "next: kiro-cli settings --global chat.defaultAgent platform-std-orchestrator"
    ;;
  antigravity)
    if [ ! -d "$repo/adapters/antigravity/generated" ]; then
      echo "install.sh: antigravity adapter not yet available (adapters/antigravity/generated missing)" >&2
      exit 2
    fi
    install_dir antigravity "$agy_home" "$repo/adapters/antigravity/generated"
    echo "next: select platform-std-orchestrator in /agents"
    ;;
esac
