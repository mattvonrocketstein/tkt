-- a page's metadata, one json object per page name, whatever version it is at; its tags are in it too
DROP VIEW IF EXISTS wiki_tags;
DROP TABLE IF EXISTS fx_wiki_tags;
CREATE TABLE IF NOT EXISTS fx_wiki_metadata(
  page TEXT PRIMARY KEY,
  meta TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(meta) AND json_type(meta)='object'),
  mtime TEXT NOT NULL DEFAULT (datetime('now'))
) WITHOUT ROWID;
