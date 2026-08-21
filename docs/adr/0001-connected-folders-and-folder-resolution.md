# Connected folders table and path-prefix folder resolution

The enumerated metadata schema had no table for registering folders to watch, so `POST /folders` would have had nowhere to persist and a registered folder would vanish on restart. We added a `connected_folders` table; `folderId` on files is computed at query time as the longest path-prefix match against that table rather than stored as a foreign key on `files`.

_Considered option:_ a `folder_id` column on `files`, rejected because every folder edit (rename, re-root) would require re-resolving all descendant files anyway, and a computed prefix match keeps the files table ignorant of folder hierarchy.

_Consequences:_ no FK integrity between files and folders (a file can match zero or one folder, resolved leniently to the longest prefix); but no migration or backfill is needed if folder nesting changes later. Per-folder stats in `GET /folders` derive from the same prefix match via a `LIKE` query.