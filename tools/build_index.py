#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Builds the BlockSmith content store from the packages/ folder.

    python tools/build_index.py [--packages packages] [--site site] [--out dist] [--base-url https://you.github.io/store]

Reads every packages/*.bsmod, checks it the way the game does (one folder, one config file, allowed file types, required config keys,
sizes), works out its SHA-256, and writes:

    dist/index.json     { "format": 1, "content": [ {type,id,title,author,version,license,description,download,sha256,size,icon,updated} ] }
    dist/index.html     the website (copied from site/)
    dist/packages/      the packages themselves (the "download" addresses point here)
    dist/icons/<id>.png <id>/icon.png from inside the package, if it has one

Exit code 1 (and a list of problems) when any package is bad, so a pull request with a broken package fails. Standard library only.
"""
import argparse, hashlib, json, os, re, shutil, sys, zipfile

ALLOWED = {"lua", "json", "txt", "md", "conf", "png", "jpg", "jpeg", "ogg", "wav", "bbmodel", "obj", "b3d"}
RESERVED = {"default", "base", "clientmods", "cache", "saves", "mods", "games", "lualib", "api", "server", "servers"}
CONF = {"mod": "mod.conf", "texturepack": "pack.conf", "game": "game.conf"}
MAX_PACKAGE = 16 * 1024 * 1024          # the game refuses bigger ones
MAX_FILES = 4000


def valid_id(i):
    return bool(re.fullmatch(r"[a-z][a-z0-9_]{1,39}", i or ""))


def valid_version(v):
    return bool(re.fullmatch(r"\d+(\.\d+){0,3}", v or ""))


def version_key(v):
    return tuple(int(p) for p in v.split("."))


def parse_conf(text):
    kv = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        kv[k.strip().lower()] = v.strip()
    return kv


def inspect(path):
    """-> (entry dict, icon bytes or None) or raises ValueError with the reason."""
    size = os.path.getsize(path)
    if size > MAX_PACKAGE:
        raise ValueError("bigger than 16 MB (%.1f MB)" % (size / 1048576))
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise ValueError("not a zip file")
    with z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        names = [i.filename for i in infos]
        if not names:
            raise ValueError("empty")
        if len(names) > MAX_FILES:
            raise ValueError("more than %d files" % MAX_FILES)
        tops = {n.split("/")[0] for n in names}
        if len(tops) != 1:
            raise ValueError("a package holds exactly one top-level folder (found %d)" % len(tops))
        pid = next(iter(tops))
        if not valid_id(pid) or pid in RESERVED:
            raise ValueError("folder name '%s' is not a valid id (a-z, 0-9, _; starts with a letter; not reserved)" % pid)
        for n in names:
            if "\\" in n or n.startswith("/") or ".." in n.split("/") or any(p.startswith(".") for p in n.split("/")):
                raise ValueError("bad file name: " + n)
            ext = n.rsplit(".", 1)[-1].lower() if "." in n.rsplit("/", 1)[-1] else ""
            if ext not in ALLOWED:
                raise ValueError("file type not allowed: " + n)
        lowered = [n.lower() for n in names]
        if len(set(lowered)) != len(lowered):
            raise ValueError("two files differ only by capital letters")
        confs = [(k, pid + "/" + c) for k, c in CONF.items() if pid + "/" + c in names]
        if len(confs) != 1:
            raise ValueError("needs exactly one of mod.conf, pack.conf, game.conf in the folder")
        kind, conf_name = confs[0]
        kv = parse_conf(z.read(conf_name).decode("utf-8", "replace"))
        for key in ("title", "author", "license", "version"):
            if not kv.get(key):
                raise ValueError("%s needs a %s" % (CONF[kind], key))
        if not valid_version(kv["version"]):
            raise ValueError("version must be numbers and dots (1.2.0), not '%s'" % kv["version"])
        if kind == "texturepack" and any(n.lower().endswith(".lua") for n in names):
            raise ValueError("a texture pack holds no Lua files")
        icon = z.read(pid + "/icon.png") if pid + "/icon.png" in names and z.getinfo(pid + "/icon.png").file_size < 262144 else None
        entry = {
            "type": kind, "id": pid, "title": kv["title"][:60], "author": kv["author"][:60], "version": kv["version"],
            "license": kv["license"][:60], "description": kv.get("description", "")[:600], "size": size,
        }
        if kv.get("homepage", "").startswith("https://"):
            entry["homepage"] = kv["homepage"][:200]
    return entry, icon


def build(packages, site, out, base_url=""):
    problems, best = [], {}
    files = sorted(f for f in os.listdir(packages) if f.lower().endswith(".bsmod")) if os.path.isdir(packages) else []
    seen = set()
    for f in files:
        path = os.path.join(packages, f)
        try:
            entry, icon = inspect(path)
        except ValueError as e:
            problems.append("%s: %s" % (f, e))
            continue
        key = (entry["id"], entry["version"])
        if key in seen:
            problems.append("%s: id %s version %s is already in the store" % (f, key[0], key[1]))
            continue
        seen.add(key)
        with open(path, "rb") as fh:
            entry["sha256"] = hashlib.sha256(fh.read()).hexdigest()
        entry["file"] = f
        entry["_icon"] = icon
        cur = best.get(entry["id"])
        if cur is None or version_key(entry["version"]) > version_key(cur["version"]):
            if cur is not None:
                entry["older"] = sorted(set(cur.get("older", []) + [cur["version"]]), key=version_key)
            best[entry["id"]] = entry
        else:
            cur["older"] = sorted(set(cur.get("older", []) + [entry["version"]]), key=version_key)
        # every version stays downloadable, only the newest is in the list
    if problems:
        return None, problems
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(os.path.join(out, "packages"))
    os.makedirs(os.path.join(out, "icons"))
    base = base_url.rstrip("/") + "/" if base_url else ""
    content = []
    for pid in sorted(best, key=lambda i: (best[i]["type"], best[i]["title"].lower())):
        e = best[pid]
        icon = e.pop("_icon")
        e["download"] = base + "packages/" + e["file"]
        if icon:
            open(os.path.join(out, "icons", pid + ".png"), "wb").write(icon)
            e["icon"] = base + "icons/" + pid + ".png"
        del e["file"]
        content.append(e)
    for f in files:
        shutil.copy2(os.path.join(packages, f), os.path.join(out, "packages", f))
    with open(os.path.join(out, "index.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"format": 1, "content": content}, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    if os.path.isdir(site):
        for name in os.listdir(site):
            src = os.path.join(site, name)
            if os.path.isfile(src):
                shutil.copy2(src, os.path.join(out, name))
    open(os.path.join(out, ".nojekyll"), "w").close()
    return content, []


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the BlockSmith content store.")
    ap.add_argument("--packages", default="packages")
    ap.add_argument("--site", default="site")
    ap.add_argument("--out", default="dist")
    ap.add_argument("--base-url", default=os.environ.get("STORE_BASE_URL", ""),
                    help="where the finished site will live (https://you.github.io/store); makes the download addresses absolute, which the game needs")
    a = ap.parse_args(argv)
    content, problems = build(a.packages, a.site, a.out, a.base_url)
    if problems:
        for p in problems:
            print("ERROR " + p)
        return 1
    for e in content:
        print("OK %-12s %-24s %-8s %6.1f KB  %s" % (e["type"], e["id"], e["version"], e["size"] / 1024, e["sha256"][:12]))
    print("%d package(s) -> %s" % (len(content), os.path.join(a.out, "index.json")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
