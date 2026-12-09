-- A kit's serial number, as its label prints it (W-1267): 2650FFC01-001 is the
-- ISO year and week, FF, the kind (C color, G gray), the revision and the
-- count. register_kit.py sends it; until it did, the bench put it in the note.
ALTER TABLE kits ADD COLUMN serial TEXT;
UPDATE kits SET serial = note, note = NULL
  WHERE note GLOB '[0-9][0-9][0-9][0-9]FF[A-Z][0-9][0-9]-[0-9][0-9][0-9]';
