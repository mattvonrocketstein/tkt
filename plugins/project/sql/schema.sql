-- the project's own config, one json object kept only here, never in tkt.json
CREATE TABLE IF NOT EXISTS fx_project_config(
  id INTEGER PRIMARY KEY CHECK (id = 1),
  config TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(config) AND json_type(config)='object'),
  mtime TEXT NOT NULL DEFAULT (datetime('now'))
);
INSERT OR IGNORE INTO fx_project_config(id) VALUES (1);
