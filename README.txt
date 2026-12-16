Site fix v8: the page works again, and everything is free (like Luanti's ContentDB)
==================================================================================
index.html replaces your index.html (copy the other files into the same repo, keeping the folders).

WHY IT WAS BROKEN: in your uploaded file the whole main <script> stopped at "Unexpected end of input", so nothing on the page ran. A block of
about 110 lines had been cut out: the end of renderAccountAvatar() and three functions (createDefaultBlankSkinDataUrl, initThreeSkinViewer,
resizeThreeSkinViewer). I put them back from your earlier file; everything else of yours (the new skin rig code) is kept.

NOTHING IS SOLD NOW: removed Stripe (checkout, Connect ID field, tips), pricing models and filters, the support modal, the library of
"purchases", the signed-download function and the claim RPC. Instead (as on ContentDB):
  - every creation has a plain Download link to its public file; no account is needed; the downloads counter goes up through bump_downloads()
  - sign in only to publish and to manage skins; the license is read from the package (mod.conf / pack.conf / game.conf) and shown on the card
  - publishing takes a .bsmod for mods, texture packs and games (checked in the browser with the same rules as the game), .png for skins
  - rows already in your database that were "fixed price" or hold only a storage path are shown as free with their public link
  - the game can sign in through the page (?engine_callback=...&state=...): the game side is not built yet

DO: 1) run supabase_store.sql in Supabase (read it first; the "packages" bucket must be marked Public)
    2) copy files into the repo (tools/, tests/, .github/workflows/hub-index.yml)  3) Settings > Actions > Workflow permissions: read and write
Tests here:  node tests/page_smoke_test.js (needs playwright; uses a fake database)   node test_bsmod_web.js   python tests/test_build_hub_index.py
NOT tested: your real Supabase project, a real browser session with tailwind loaded (the CDN is blocked here, so I checked behaviour, not looks).
