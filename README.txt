WHY ONLINE CONTENT WAS EMPTY (v20)
Saving from the website's Edit window at 07:49 changed the Command Blocks row to a new file name that was never actually stored
(its address answers "Bucket not found"). The hub builder could not download it, skipped the mod, and wrote an empty list.

DO THESE, in order
1) Supabase > SQL Editor: run restore_command_blocks.sql  (points the row back at the working file).
2) GitHub repo gerold55.github.io:  replace tools/build_hub_index.py and tests/test_build_hub_index.py with the ones here,
   and replace index.html (upload the file, don't paste). Committing a file under tools/ starts the Action by itself.
3) When the run is green, https://gerold55.github.io/index.json lists command_block. In the game press Reload in Online content.
4) To give the mod a new version later: Edit > choose the file > Save. The site now checks that the file is really reachable at its
   public address BEFORE it saves the row, and says so if it is not.

WHAT CHANGED
 - build_hub_index.py: if one file can't be downloaded, the entry from the last good list is KEPT (and the run says so) instead of
   the mod vanishing from the list. A mod with no earlier entry is still left out, with the reason printed.
 - index.html: Publish and Edit check the uploaded file is reachable before saving.
Tests: python tests/test_build_hub_index.py  (25 checks).
