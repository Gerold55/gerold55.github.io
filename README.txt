CLICKABLE CREATIONS + REVIEWS (v15)
1) Supabase > SQL Editor: run supabase_reviews.sql (after supabase_store.sql and supabase_edit.sql). Safe to run again.
2) Upload index.html to your GitHub repo (the file itself, don't paste), then Ctrl+F5.

What players get
 - Click any creation card (or press Enter on it) to open its page: title, author, category, version, licence, downloads,
   big image with a thumbnail strip, the full description, Download, and the reviews.
 - Esc or a click outside closes it. Cards show the average stars.
 - Signed-in players can leave one review per creation (1-5 stars + optional text up to 1000 characters), change it, or delete it.
 - You cannot review your own creation (the database refuses it too). Review text is shown as plain text, never as HTML.
If supabase_reviews.sql has not been run, the page still works and says reviews are not switched on yet.

Verified: script parses; browser test with a stubbed database (card stars, open details, reviewer text escaped, own creation blocked,
5 stars shown on another's, review insert payload, Esc closes, no console errors). Not verified: the real Supabase project.
