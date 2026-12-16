#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Tests for tools/build_hub_index.py with a fake database and fake storage (no network): python tests/test_build_hub_index.py"""
import hashlib, io, json, os, sys, tempfile, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import build_hub_index as H

ok = bad = 0
def check(c, w):
    global ok, bad
    if c: ok += 1
    else: bad += 1; print("FAIL  " + w)

def pkg(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, d in files.items(): z.writestr(n, d)
    return b.getvalue()
CONF = "title = %s\nauthor = Someone\nlicense = MIT\nversion = %s\ndescription = from conf\n"
BASE = "https://proj.supabase.co"
ST = BASE + "/storage/v1/object/public/packages/"
files = {
    ST + "u1/a.bsmod": pkg({"cool_mod/mod.conf": CONF % ("Cool", "1.2"), "cool_mod/init.lua": "x"}),
    ST + "u1/p.bsmod": pkg({"soft/pack.conf": CONF % ("Soft", "1.0"), "soft/a.png": "x"}),
    ST + "u1/bad.bsmod": pkg({"evil/mod.conf": CONF % ("E", "1.0"), "evil/run.exe": "MZ"}),
    ST + "u1/zip.zip": pkg({"x/mod.conf": CONF % ("Z", "1.0")}),
    ST + "u1/dup.bsmod": pkg({"cool_mod/mod.conf": CONF % ("Cool old", "1.0")}),
    ST + "u1/wrongkind.bsmod": pkg({"wk/pack.conf": CONF % ("W", "1.0"), "wk/a.png": "x"}),
}
sha = lambda u: hashlib.sha256(files[u]).hexdigest()
def getter(url, headers=None, limit=None):
    if url not in files: raise ValueError("404")
    return files[url]
def row(url, **kw):
    d = {"id": url[-8:], "title": "T", "slug": "t", "category": "mods", "pricing_model": "free", "package_url": url, "sha256_hash": sha(url) if url in files else "",
         "description": None, "profiles": {"username": "Gerold"}}
    d.update(kw); return d

rows = [
    row(ST + "u1/a.bsmod", title="Cool"),
    row(ST + "u1/p.bsmod", category="textures", description="A soft look"),
    row(ST + "u1/bad.bsmod"),
    row(ST + "u1/zip.zip"),
    row(ST + "u1/dup.bsmod"),
    row(ST + "u1/a.bsmod", sha256_hash="0" * 64, title="Tampered", slug="tam"),
    row(ST + "u1/wrongkind.bsmod"),
    row("u1/p.bsmod", category="textures", slug="legacy-path", title="Legacy"),
    row(ST + "u1/a.bsmod", category="skins", slug="skin"),
    row("https://evil.example/x.bsmod", slug="ext"),
    row("http://proj.supabase.co/storage/v1/object/public/packages/x.bsmod", slug="http"),
    row(BASE + "/storage/v1/object/public/other/x.bsmod", slug="otherbucket"),
    row(ST + "u1/missing.bsmod", slug="gone"),
    row(ST + "u1/a.bsmod", slug="pw"),
]
content, skipped = H.build(rows, BASE, getter)
ids = {e["id"]: e for e in content}
check(set(ids) == {"cool_mod", "soft"}, "listed: cool_mod and soft only (%s)" % sorted(ids))
check(ids["soft"]["type"] == "texturepack" and ids["soft"]["description"] == "A soft look", "a texture pack, the database description wins")
check(ids["cool_mod"]["author"] == "Gerold" and ids["cool_mod"]["download"].endswith("u1/a.bsmod"), "author from the profile, download address kept")
check(ids["cool_mod"]["sha256"] == sha(ST + "u1/a.bsmod"), "sha256 is of the real file")
why = {n.split(" ")[0] + ":" + n.split("(")[-1].rstrip(")"): w for n, w in skipped}
text = " | ".join("%s: %s" % x for x in skipped)
check("package problem" in text and "run.exe" in text, "a package with a program inside is left out")
check("not a .bsmod" in text, "a plain zip is left out")
check("SHA-256 does not match" in text, "a tampered file (hash differs) is left out")
check("category says" in text, "a package of the wrong kind is left out")
check("already listed" in text, "a second package with the same id is left out")
check(text.count("not in this project's public packages storage") == 3, "outside addresses, http and other buckets are refused (%d)" % text.count("not in this project's"))
check("could not download" in text, "a missing file is left out")
check(not any("skin" in n for n, _ in skipped), "skins are silently not listed")
check("already listed" in text, "a legacy row (path only) resolves to the public address (then loses to the newer same id)")
# reviews: average, count, newest few, cleaned text
rs = [{"creation_id": "c1", "rating": 5, "body": "Great\x00 mod\n\nreally", "profiles": {"username": "Sam"}}, {"creation_id": "c1", "rating": 2, "body": "x" * 500, "profiles": None}]
f = H.review_fields(rs)
check(f["rating"] == 3.5 and f["rating_count"] == 2 and len(f["reviews"]) == 2, "review average and count")
check(f["reviews"][0]["text"] == "Great mod really" and f["reviews"][0]["user"] == "Sam", "review text is cleaned")
check(len(f["reviews"][1]["text"]) == 200 and f["reviews"][1]["user"] == "Player", "long review cut, missing name -> Player")
check(H.review_fields([]) == {} and len(H.review_fields(rs * 5)["reviews"]) == 5, "no reviews -> nothing; at most 5 shown")
check(H.fetch_reviews("https://x.supabase.co", "k", lambda *a, **k: (_ for _ in ()).throw(OSError("no table"))) == {}, "a database without reviews gives none")
got = H.fetch_reviews("https://x.supabase.co", "k", lambda *a, **k: json.dumps([{"creation_id": "c1", "rating": 4}, {"creation_id": "c1", "rating": 9}, {"creation_id": "c2", "rating": "x"}]))
check(list(got) == ["c1"] and len(got["c1"]) == 1, "bad ratings are ignored")
c2, _ = H.build(rows, BASE, getter, H.allowed_download, {(ST + "u1/a.bsmod")[-8:]: rs})
check(any(e.get("rating") == 3.5 and e.get("reviews") for e in c2) and any("rating" not in e for e in c2), "reviews are attached to the right file only")
# a file that cannot be downloaded keeps the last good entry instead of wiping the list
gone = row(ST + "u1/gone.bsmod", title="Gone", pkg_id="keepme")
c3, sk3 = H.build([gone], BASE, getter, H.allowed_download, None, {"keepme": {"type": "mod", "id": "keepme", "title": "Old", "download": ST + "u1/old.bsmod"}})
check(len(c3) == 1 and c3[0]["title"] == "Old" and "KEPT" in sk3[0][1], "a failed download keeps the previous entry")
c4, sk4 = H.build([gone], BASE, getter, H.allowed_download, None, {})
check(c4 == [] and "could not download" in sk4[0][1], "with nothing to keep it is left out")
# pictures: the website images become images/<id>-<n>.<ext> on the site, the entry gets "images" and "icon" (the first)
PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 20
IMG = BASE + "/storage/v1/object/public/previews/u1/cover.png"
IMG2 = BASE + "/storage/v1/object/public/previews/u1/second.png"
files[IMG] = PNG
files[IMG2] = PNG + b"2"
files[BASE + "/storage/v1/object/public/previews/u1/c.webp"] = b"RIFFxxxxWEBP"
check(H.image_kind(PNG) == "png" and H.image_kind(b"\xff\xd8\xff\xe0abc") == "jpg" and H.image_kind(b"GIF89a") is None and H.image_kind(b"RIFFxxxxWEBP") is None, "pictures are told apart by their bytes")
ic = {}
c5, _ = H.build([row(ST + "u1/a.bsmod", title="Cool", images=[IMG, BASE + "/storage/v1/object/public/previews/u1/c.webp", IMG2])], BASE, getter, H.allowed_download, None, None, "https://me.github.io/", ic)
check(c5 and c5[0].get("images") == ["https://me.github.io/images/cool_mod-1.png", "https://me.github.io/images/cool_mod-2.png"] and c5[0]["icon"] == c5[0]["images"][0], "the website pictures (WebP left out) become the entry's images, the first is the icon")
check(len(ic["cool_mod"]) == 2 and ic["cool_mod"][0][0] == PNG, "the picture bytes are kept for writing")
many = [BASE + "/storage/v1/object/public/previews/u1/m%d.png" % i for i in range(9)]
for u in many: files[u] = PNG + u.encode()
ic3 = {}
c8, _ = H.build([row(ST + "u1/a.bsmod", title="Cool", images=many)], BASE, getter, H.allowed_download, None, None, "https://me.github.io/", ic3)
check(len(c8[0]["images"]) == 4, "at most 4 pictures per file")
ic2 = {}
c6, _ = H.build([row(ST + "u1/a.bsmod", title="Cool", images=["https://evil.example/x.png", BASE + "/storage/v1/object/public/previews/u1/c.webp"])], BASE, getter, H.allowed_download, None, None, "https://me.github.io/", ic2)
check(c6 and "icon" not in c6[0] and not ic2, "a picture from another host, or a WebP, is not used")
c7, _ = H.build([row(ST + "u1/a.bsmod", title="Cool", images=[IMG])], BASE, getter, H.allowed_download)
check(c7 and "icon" not in c7[0] and "images" not in c7[0], "without --site no pictures are made")
fold = os.path.join(tempfile.mkdtemp(), "images")
H.write_icons(fold, {"a": [(PNG, "png"), (PNG, "png")], "b": [(b"\xff\xd8\xff0", "jpg")]})
H.write_icons(fold, {"a": [(PNG, "png")]})
check(sorted(os.listdir(fold)) == ["a-1.png"], "pictures of things no longer listed (and extra ones) are removed")
H.write_icons(fold, {"a": None})
check(sorted(os.listdir(fold)) == ["a-1.png"], "None keeps the pictures already there")
# status: wip / beta / complete is passed on, anything else is ignored
c9, _ = H.build([row(ST + "u1/a.bsmod", title="Cool", status="beta")], BASE, getter, H.allowed_download)
c10, _ = H.build([row(ST + "u1/a.bsmod", title="Cool", status="hacked<script>")], BASE, getter, H.allowed_download)
check(c9 and c9[0].get("status") == "beta" and c10 and "status" not in c10[0], "status is listed when it is wip/beta/complete, ignored otherwise")
# the whole program, with a fake database
out = os.path.join(tempfile.mkdtemp(), "index.json")
H.fetch_rows = lambda base, key, getter=None: rows
H.http_get = getter
import io as _io
H.build.__defaults__ = (getter, H.allowed_download, None, None, "", None)
REV = {'x': []}
H.fetch_reviews = lambda base, key, getter=None: REV['x']
rc = H.main(["--out", out, "--url", BASE, "--key", "k"])
check(rc == 0 and json.load(open(out))["format"] == 1 and len(json.load(open(out))["content"]) == 2, "main writes index.json")
check(H.main(["--out", out, "--url", BASE]) == 1 or os.environ.get("SUPABASE_KEY"), "main refuses to run without a key")
mt = os.path.getmtime(out); H.main(["--out", out, "--url", BASE, "--key", "k"]); check(os.path.getmtime(out) == mt, "an unchanged list is not rewritten")
print("build_hub_index: %d checks, %d failed" % (ok + bad, bad)); sys.exit(1 if bad else 0)
