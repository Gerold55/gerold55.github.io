-- Run once in Supabase > SQL Editor.
-- The row for "Command Blocks" points at a file that was never stored (...-mxptydq1.bsmod, "Bucket not found").
-- This points it back at the file that exists and works, with that file's own hash, so the game list shows it again.
update public.creations
   set package_url = 'https://krlkhwezglktrrcawjpv.supabase.co/storage/v1/object/public/packages/dc09e281-c456-433c-b4cf-c81b3ad138d7/command-blocks-mxpqj4dq.bsmod',
       sha256_hash = '791b7cc10ccc436de912d8ca6b5d23a681fc4a58f778528bbbc2811966f48fd4'
 where slug = 'command-blocks-mxpqj4dq';
select title, package_url, sha256_hash from public.creations where slug = 'command-blocks-mxpqj4dq';
