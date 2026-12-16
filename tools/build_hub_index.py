#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Builds the game's list (index.json) from the Fair Creation Hub database.

    python tools/build_hub_index.py [--out index.json] [--url https://<project>.supabase.co] [--key <publishable key>]

Reads the public `creations` table (the publishable key is meant to be public; row-level security decides what it can see), keeps the
mods and texture packs (everything in the hub is free), DOWNLOADS each package and checks it exactly like tools/build_index.py does
(one folder, allowed file types, required config, 16 MB) and that its SHA-256 matches the database. Anything that fails is left out of
the list, with the reason printed: the game never gets a package address nobody has looked at.
Standard library only. Environment: SUPABASE_URL, SUPABASE_KEY (or the arguments).
"""
import argparse, hashlib, json, os, sys, tempfile, urllib.error, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_index as B

DEFAULT_URL = "https://krlkhwezglktrrcawjpv.supabase.co"
KIND_FOR_CATEGORY = {"mods": "mod", "textures": "texturepack"}
MAX_DOWNLOAD = B.MAX_PACKAGE + 4096
HOSTS_SUFFIX = (".supabase.co",)


def http_get(url, headers=None, limit=None):
    req = urllib.request.Request(url, headers=dict({"User-Agent": "blocksmith-hub-index"}, **(headers or {})))
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read((limit + 1) if limit else -1)
    if limit and len(data) > limit:
        raise ValueError("bigger than %d bytes" % limit)
    return data


def fetch_rows(base, key, getter=http_get):
    q = urllib.parse.urlencode({
        "select": "id,title,slug,category,pricing_model,package_url,sha256_hash,description,pkg_id,pkg_version,pkg_license,pkg_kind,images,status,created_at,profiles(username)",
        "order": "created_at.desc", "limit": "1000"})
    data = getter(base.rstrip("/") + "/rest/v1/creations?" + q, {"apikey": key, "Authorization": "Bearer " + key})
    rows = json.loads(data)
    if not isinstance(rows, list):
        raise ValueError("unexpected answer from the database: %s" % str(rows)[:200])
    return rows


def fetch_reviews(base, key, getter=http_get):
    """creation id -> list of reviews, newest first. Best effort: a database without the reviews table just gives no reviews."""
    q = urllib.parse.urlencode({"select": "creation_id,rating,body,created_at,profiles(username)", "order": "created_at.desc", "limit": "5000"})
    try:
        rows = json.loads(getter(base.rstrip("/") + "/rest/v1/reviews?" + q, {"apikey": key, "Authorization": "Bearer " + key}))
    except Exception:
        return {}
    out = {}
    if isinstance(rows, list):
        for r in rows:
            if isinstance(r, dict) and isinstance(r.get("rating"), int) and 1 <= r["rating"] <= 5:
                out.setdefault(str(r.get("creation_id")), []).append(r)
    return out


def clean_text(t, n):
    t = "".join(c if c >= " " or c in "\n" else " " for c in str(t or "")).replace("\r", "")
    return " ".join(t.split())[:n]


def review_fields(rs, show=5):
    """what the game shows under a file: the average, the count and the newest few"""
    if not rs:
        return {}
    return {"rating": round(sum(r["rating"] for r in rs) / len(rs), 2), "rating_count": len(rs),
            "reviews": [{"user": clean_text(((r.get("profiles") or {}).get("username")) or "Player", 24), "rating": r["rating"],
                         "text": clean_text(r.get("body"), 200)} for r in rs[:show]]}


MAX_IMAGE = 2 * 1024 * 1024


def image_kind(data):
    """'png' or 'jpg' by the file's own first bytes (never by its name), else None. (WebP is left to the website.)"""
    if data[:8] == b"\x89PNG\r\n\x1a\n": return "png"
    if data[:3] == b"\xff\xd8\xff": return "jpg"
    return None


def allowed_image(url, base):
    u = urllib.parse.urlparse(url); b = urllib.parse.urlparse(base)
    return u.scheme == "https" and u.hostname == b.hostname and u.path.startswith("/storage/v1/object/public/previews/")


MAX_IMAGES = 4


def website_images(row, base, getter):
    """the pictures the creator put on the website (the first MAX_IMAGES) -> [(bytes, 'png'|'jpg'), ...]. Never raises; a picture that
    is not from this project's previews storage, is too big, or is not a PNG/JPG (WebP stays on the website) is just left out."""
    out = []
    for url in (row.get("images") or []):
        if len(out) >= MAX_IMAGES: break
        try:
            if not isinstance(url, str) or not allowed_image(url, base): continue
            data = getter(url, None, MAX_IMAGE)
            kind = image_kind(data)
            if kind: out.append((data, kind))
        except Exception:
            pass
    return out


def allowed_download(url, base):
    """Only package files from this project's own storage (or https hosts given with --allow-host for tests)."""
    u = urllib.parse.urlparse(url)
    b = urllib.parse.urlparse(base)
    return u.scheme == "https" and u.hostname == b.hostname and u.path.startswith("/storage/v1/object/public/packages/")


def build(rows, base, getter=http_get, allow=allowed_download, reviews=None, previous=None, site="", icons=None):
    content, skipped, seen = [], [], set()
    for row in rows:
        name = "%s (%s)" % (row.get("title") or "?", row.get("slug") or row.get("id"))
        want = KIND_FOR_CATEGORY.get(row.get("category"))
        if not want:
            continue
        url = row.get("package_url") or ""
        if url and not url.startswith("http"):                 # older rows hold only the path inside the bucket
            url = base.rstrip("/") + "/storage/v1/object/public/packages/" + url.lstrip("/")
        if not allow(url, base):
            skipped.append((name, "the package address is not in this project's public packages storage")); continue
        if not url.lower().endswith(".bsmod"):
            skipped.append((name, "not a .bsmod file (publish mods and texture packs as .bsmod)")); continue
        try:
            data = getter(url, None, MAX_DOWNLOAD)
        except Exception as e:
            # a file that is missing or a hiccup must not wipe the list: keep the entry the last good run made for this package
            old = (previous or {}).get(row.get("pkg_id") or "")
            if old and old.get("id") not in seen:
                seen.add(old["id"]); content.append(old)
                if site and icons is not None and old.get("icon"): icons[old["id"]] = None      # (None: keep the picture file already there)
                skipped.append((name, "could not download (%s): KEPT the entry from the last good list (its file: %s)" % (e, old.get("download", "?")))); continue
            skipped.append((name, "could not download: %s" % e)); continue
        sha = hashlib.sha256(data).hexdigest()
        if row.get("sha256_hash") and row["sha256_hash"].lower() != sha:
            skipped.append((name, "the file's SHA-256 does not match the database")); continue
        with tempfile.NamedTemporaryFile(suffix=".bsmod", delete=False) as f:
            f.write(data); tmp = f.name
        try:
            entry, icon = B.inspect(tmp)
        except ValueError as e:
            skipped.append((name, "package problem: %s" % e)); continue
        finally:
            os.remove(tmp)
        if entry["type"] != want:
            skipped.append((name, "the package is a %s but the category says %s" % (entry["type"], row["category"]))); continue
        if entry["id"] in seen:
            skipped.append((name, "id '%s' is already listed (newest wins)" % entry["id"])); continue
        seen.add(entry["id"])
        author = ((row.get("profiles") or {}).get("username")) or entry["author"]
        entry.update({"author": author[:60], "sha256": sha, "download": url,
                      "description": (row.get("description") or entry["description"])[:600]})
        if row.get("status") in ("wip", "beta", "complete"):
            entry["status"] = row["status"]                       # how finished the creator says it is
        entry.update(review_fields((reviews or {}).get(str(row.get("id")))))
        # the pictures in the game: the ones from the website (the first is the cover), else the package's own icon.png
        pics = website_images(row, base, getter) or ([(icon, "png")] if icon else [])
        if pics and site and icons is not None:
            icons[entry["id"]] = pics
            urls = [site.rstrip("/") + "/images/%s-%d.%s" % (entry["id"], n + 1, k) for n, (_, k) in enumerate(pics)]
            entry["icon"] = urls[0]
            entry["images"] = urls
        content.append(entry)
    content.sort(key=lambda e: (e["type"], e["title"].lower()))
    return content, skipped


def write_icons(folder, icons):
    """images/<id>-<n>.<png|jpg> next to index.json; pictures of things no longer listed are removed; unchanged files are not rewritten.
    icons[id] = [(bytes, kind), ...], or None to keep the files that are already there."""
    os.makedirs(folder, exist_ok=True)
    want = set()
    for pid, pics in icons.items():
        if pics is None:
            want.update(f for f in os.listdir(folder) if f.rsplit("-", 1)[0] == pid); continue
        for n, (data, kind) in enumerate(pics):
            name = "%s-%d.%s" % (pid, n + 1, kind)
            want.add(name)
            path = os.path.join(folder, name)
            if not (os.path.exists(path) and open(path, "rb").read() == data):
                open(path, "wb").write(data)
    for f in os.listdir(folder):
        if f not in want and f.rsplit(".", 1)[-1] in ("png", "jpg"):
            os.remove(os.path.join(folder, f))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build index.json from the Fair Creation Hub.")
    ap.add_argument("--out", default="index.json")
    ap.add_argument("--url", default=os.environ.get("SUPABASE_URL", DEFAULT_URL))
    ap.add_argument("--key", default=os.environ.get("SUPABASE_KEY", ""))
    ap.add_argument("--site", default=os.environ.get("SITE_URL", ""), help="the address of the site that serves index.json (e.g. https://gerold55.github.io/); enables pictures")
    a = ap.parse_args(argv)
    if not a.key:
        print("ERROR no key: pass --key or set SUPABASE_KEY (the project's PUBLISHABLE key, the one the website uses)"); return 1
    try:
        rows = fetch_rows(a.url, a.key)
    except Exception as e:
        print("ERROR could not read the database: %s" % e); return 1
    previous = {}
    try:
        for e in json.load(open(a.out, encoding="utf-8")).get("content", []):
            if isinstance(e, dict) and e.get("id"): previous[e["id"]] = e
    except Exception:
        pass
    icons = {}
    content, skipped = build(rows, a.url, reviews=fetch_reviews(a.url, a.key), previous=previous, site=a.site, icons=icons)
    for name, why in skipped:
        print("SKIP  %s: %s" % (name, why))
    for e in content:
        print("OK    %-12s %-22s v%-8s %s" % (e["type"], e["id"], e["version"], e["sha256"][:12]))
    text = json.dumps({"format": 1, "content": content}, indent=2, ensure_ascii=False) + "\n"
    old = open(a.out, encoding="utf-8").read() if os.path.exists(a.out) else ""
    if old != text:
        open(a.out, "w", encoding="utf-8", newline="\n").write(text)
 
    if a.site:
        write_icons(os.path.join(os.path.dirname(os.path.abspath(a.out)), "images"), icons)
    print("%d listed, %d skipped -> %s (%s)" % (len(content), len(skipped), a.out, "changed" if old != text else "unchanged"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
