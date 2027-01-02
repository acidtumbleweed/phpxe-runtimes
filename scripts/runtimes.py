#!/usr/bin/env python3
"""The runtimes index: what to build, and publishing what was built. Standard library only.

  runtimes.py plan [--force] [--os linux|windows]
                                      prints the PHP minors to build as a JSON list (GitHub Actions matrix): every
                                      minor in minors.txt whose newest PHP (php.net) with this extensions.txt isn't in
                                      index.json yet for every target of that system (default: every target)
  runtimes.py extensions <target> [<php>]
                                      the extensions to build for a target and a PHP version, comma-separated
                                      (extensions.txt, minus the ones Windows doesn't have for that PHP)
  runtimes.py libs                    the extra libraries to compile in, comma-separated (libs.txt)
  runtimes.py publish <dir> [--dry]   every php-*.tar.gz in <dir> (each carries runtime.json): one release per PHP
                                      version and build (tag php-<version>-b<n>, never replaced), then index.json

A published file never changes: apps pin a runtime by its sha256, so a rebuild of the same PHP is a new build number
with new file names, and the old one stays. Targets are named as phpxe-desktop names them: <arch>-<os>
("x86_64-linux", "aarch64-linux", "x86_64-windows"); the archive holds bin/php (bin/php.exe) and runtime.json.
"""

import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, "index.json")
REPO = os.environ.get("GITHUB_REPOSITORY", "acidtumbleweed/phpxe-runtimes")
TARGETS = ["x86_64-linux", "aarch64-linux", "x86_64-windows"]
# Extensions PHP itself doesn't have on Windows (static-php-cli can't build them there).
NOT_ON_WINDOWS = {"pcntl", "posix"}
# Extensions that build on Windows only from a PHP version on: intl's ICU headers need C++17, which PHP's Windows
# build files give intl from 8.4 (8.3's nmake ends with "requires compiler flag '/std:c++17'").
NOT_ON_WINDOWS_BEFORE = {"intl": (8, 4)}


def lines(name):
    with open(os.path.join(ROOT, name)) as f:
        return [l.strip() for l in f if l.strip() and not l.startswith("#")]


def os_of(target):
    """"linux" or "windows" from "x86_64-linux"."""
    return target.split("-", 1)[1]


def requested_for(target, php=None):
    """
    The extensions a target's runtime is built with: extensions.txt, minus what the system doesn't have (for that PHP
    version, "8.3" or "8.3.26"; None = the newest PHP, with everything).
    """
    exts = lines("extensions.txt")
    if os_of(target) == "windows":
        exts = [e for e in exts if e not in NOT_ON_WINDOWS]
        if php is not None:
            v = tuple(int(x) for x in php.split(".")[:2])
            exts = [e for e in exts if v >= NOT_ON_WINDOWS_BEFORE.get(e, (0, 0))]
    return sorted(exts)


def libs():
    """The extra libraries every runtime is built with (libs.txt), sorted."""
    return sorted(lines("libs.txt"))


def load_index():
    try:
        with open(INDEX) as f:
            return json.load(f)
    except FileNotFoundError:
        return {"format": 1, "runtimes": []}


def save_index(index):
    index["updated"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    index["runtimes"].sort(key=lambda r: (version_key(r["php"]), r["build"], r["target"]), reverse=True)
    with open(INDEX, "w") as f:
        json.dump(index, f, indent=2)
        f.write("\n")


def version_key(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def newest(minor):
    """The newest release of a PHP minor, from php.net."""
    with urllib.request.urlopen(f"https://www.php.net/releases/index.php?json&version={minor}", timeout=30) as r:
        return json.load(r)["version"]


def plan(force, system=None):
    index = load_index()
    targets = [t for t in TARGETS if system is None or os_of(t) == system]
    out = []
    for minor in lines("minors.txt"):
        latest = newest(minor)
        # A runtime counts when it was built with today's extensions and today's libraries (older ones record none).
        have = {r["target"] for r in index["runtimes"] if r["php"] == latest
                and sorted(r.get("requested", [])) == requested_for(r["target"], latest) and sorted(r.get("libs", [])) == libs()}
        if force or not set(targets) <= have:
            out.append(minor)
        print(f"{minor}: newest {latest}, published for {sorted(have) or 'nothing'}", file=sys.stderr)
    print(json.dumps(out))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def runtime_json(path):
    with tarfile.open(path) as t:
        for name in ("./runtime.json", "runtime.json"):
            try:
                return json.load(t.extractfile(name))
            except KeyError:
                continue
    raise SystemExit(f"{path} has no runtime.json")


def gh(*args):
    subprocess.run(["gh", *args], check=True)


def publish(folder, dry):
    index = load_index()
    found = {}
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if name.startswith("php-") and name.endswith(".tar.gz"):
            path = os.path.join(folder, name)
            info = runtime_json(path)
            found.setdefault(info["version"], []).append((path, info))
    if not found:
        # Every build failed (or the folder never came): the run says so; nothing for this step to do.
        print(f"Nothing to publish in {folder}.")
        return
    today = datetime.date.today().isoformat()
    for php, files in sorted(found.items()):
        build = 1 + max([r["build"] for r in index["runtimes"] if r["php"] == php] or [0])
        tag = f"php-{php}-b{build}"
        assets, entries = [], []
        for path, info in files:
            arch = info["target"].split("-")[0]
            asset = f"php-{php}-b{build}-{info.get('kind') or 'static'}-{os_of(info['target'])}-{arch}.tar.gz"
            final = os.path.join(folder, asset)
            if path != final:
                os.replace(path, final)
            digest = sha256(final)
            with open(final + ".sha256", "w") as f:
                f.write(f"{digest}  {asset}\n")
            assets += [final, final + ".sha256"]
            entries.append({
                "name": asset[: -len(".tar.gz")],
                "php": php,
                "build": build,
                "kind": info.get("kind") or "static",
                "target": info["target"],
                "extensions": sorted(e.lower() for e in info.get("extensions", [])),
                "requested": requested_for(info["target"], info["version"]),
                "libs": libs(),
                "url": f"https://github.com/{REPO}/releases/download/{tag}/{asset}",
                "sha256": digest,
                "size": os.path.getsize(final),
                "published": today,
            })
        print(f"{tag}: {', '.join(e['target'] for e in entries)}")
        if not dry:
            gh("release", "create", tag, "-R", REPO, "--title", f"PHP {php} (build {build})",
               "--notes", f"Static PHP {php} for phpxe-desktop apps. Listed in index.json; never replaced.", *assets)
        index["runtimes"].extend(entries)
    save_index(index)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["plan"]:
        system = args[args.index("--os") + 1] if "--os" in args else None
        if system not in (None, "linux", "windows"):
            raise SystemExit("--os is linux or windows")
        plan("--force" in args, system)
    elif args[:1] == ["extensions"] and len(args) in (2, 3):
        print(",".join(requested_for(args[1], args[2] if len(args) == 3 else None)))
    elif args == ["libs"]:
        print(",".join(libs()))
    elif args[:1] == ["publish"] and len(args) >= 2:
        publish(args[1], "--dry" in args)
    else:
        raise SystemExit(__doc__)
