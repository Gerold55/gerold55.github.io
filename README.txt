OWNERS CAN NOW EDIT THEIR CREATIONS (v11)

Files
  index.html        the site (replaces the one in your GitHub repo; this is the full file, upload it, don't paste it)
  supabase_edit.sql run once in Supabase > SQL Editor > Run. Adds an images column, lets owners update their own rows,
                    creates the public "previews" bucket for screenshots, lets owners replace their package file.
  tests/page_edit_test.js  the browser test I ran (stubbed Supabase)

Order: 1) run supabase_edit.sql (after supabase_store.sql and supabase_skins_fix.sql)  2) upload index.html  3) Ctrl+F5.

What owners get
  - "Edit" on their own cards in the Hub and "Edit / add images" under Account > your creations.
  - Change title and description (up to 2000 characters), add up to 6 PNG/JPG/WebP images (2 MB each),
    choose the cover, remove images, upload a new version of the package (checked with the same .bsmod rules,
    new SHA-256 stored), or delete the creation.
  - Nobody else can: row-level security limits updates to author_id = you; id, author, slug and downloads stay locked.
  - Cards show the cover image and up to three more thumbnails.

After you replace a package file the in-game list updates on the next hub-index run (every 15 minutes, or Run workflow).
Verified here: page script parses; browser test with a stubbed database (edit, image add, gif refused, save, title updated). 
Not verified: the real Supabase project.

v11b: the "Engine Scripting & C++ Integration" code-snippet panel (Lua / UI / C++ tabs) is removed from the Engine tab, with its script and button handlers.
