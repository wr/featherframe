-- A kit's serial number, as its label prints it (W-1267): 2650FFC01-001 is the
-- ISO year and week, FF, the kind (C color, G gray), the revision and the
-- count. register_kit.py sends it; until it did, the bench put it in the note.
-- The note is matched piece by piece: D1 refuses a GLOB this long ("pattern
-- too complex").
ALTER TABLE kits ADD COLUMN serial TEXT;
UPDATE kits SET serial = note, note = NULL
  WHERE length(note) = 13 AND substr(note, 5, 2) = 'FF' AND substr(note, 10, 1) = '-'
    AND substr(note, 7, 1) BETWEEN 'A' AND 'Z'
    AND trim(substr(note, 1, 4) || substr(note, 8, 2) || substr(note, 11, 3), '0123456789') = '';
