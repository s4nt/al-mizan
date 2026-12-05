PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS nahwu_rules (
    rule_id TEXT PRIMARY KEY,
    mazhab TEXT NOT NULL DEFAULT 'BASRAH' CHECK (mazhab = 'BASRAH'),
    rule_name TEXT NOT NULL,
    trigger_json TEXT NOT NULL DEFAULT '{}',
    outputs_json TEXT NOT NULL DEFAULT '{}',
    audit_json TEXT NOT NULL DEFAULT '{}',
    chapter_name TEXT NOT NULL DEFAULT 'Umum Nahwu Basrah',
    tarkib_role TEXT NOT NULL DEFAULT 'MUBTADA',
    irab_default TEXT NOT NULL DEFAULT 'MARFU_DHAMMAH',
    layer_level INTEGER NOT NULL DEFAULT 1 CHECK (layer_level BETWEEN 1 AND 5),
    priority_order INTEGER NOT NULL DEFAULT 100,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

CREATE TABLE IF NOT EXISTS rule_alfiyah_refs (
    ref_id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_id TEXT NOT NULL,
    bait_no INTEGER NOT NULL CHECK (bait_no BETWEEN 1 AND 1002),
    bait_summary TEXT,
    FOREIGN KEY (rule_id) REFERENCES nahwu_rules(rule_id) ON DELETE CASCADE,
    UNIQUE (rule_id, bait_no)
);

CREATE TABLE IF NOT EXISTS javanese_lexicon_entries (
    entry_id TEXT PRIMARY KEY,
    arabic_lemma TEXT NOT NULL,
    lemma_normalized TEXT NOT NULL,
    root_letters TEXT,
    pos_tag TEXT NOT NULL DEFAULT 'ISIM',
    needs_tahqiq INTEGER NOT NULL DEFAULT 0 CHECK (needs_tahqiq IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS javanese_lexicon_layers (
    layer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_id TEXT NOT NULL,
    layer_no INTEGER NOT NULL CHECK (layer_no BETWEEN 1 AND 4),
    layer_code TEXT NOT NULL CHECK (layer_code IN ('LEKSIKAL', 'QURANI', 'KITAB_FAN', 'KONTEKSTUAL')),
    fan_domain TEXT NOT NULL DEFAULT 'UMUM',
    priority_rank INTEGER NOT NULL DEFAULT 1,
    meaning_jv TEXT NOT NULL,
    gandul_text_pegon TEXT NOT NULL,
    rumuz_code TEXT NOT NULL DEFAULT 'م',
    required_context_tag TEXT,
    bait_ref_id INTEGER,
    FOREIGN KEY (entry_id) REFERENCES javanese_lexicon_entries(entry_id) ON DELETE CASCADE,
    FOREIGN KEY (bait_ref_id) REFERENCES rule_alfiyah_refs(ref_id) ON DELETE SET NULL,
    UNIQUE (entry_id, layer_no, fan_domain, priority_rank, required_context_tag),
    CHECK (instr(gandul_text_pegon, '[') = 0 AND instr(gandul_text_pegon, ']') = 0),
    CHECK (
        (layer_no < 4 AND required_context_tag IS NULL) OR
        (layer_no = 4 AND required_context_tag IS NOT NULL AND trim(required_context_tag) <> '')
    )
);

INSERT OR IGNORE INTO nahwu_rules (
    rule_id, mazhab, rule_name, trigger_json, outputs_json, audit_json,
    chapter_name, tarkib_role, irab_default, layer_level, priority_order, is_active
) VALUES
('BAS.MUB.001', 'BASRAH', 'Mubtada Marfu Amil Ibtida', '{}', '{}', '{}', 'Mubtada dan Khabar', 'MUBTADA', 'MARFU_DHAMMAH', 1, 10, 1),
('L5.DSC.001', 'BASRAH', 'Discourse Graph Kohesi Lapis 5', '{}', '{}', '{}', 'Discourse Graph (Lapis 5)', 'DISCOURSE_LINK', 'DISC_REF', 5, 900, 1);

INSERT OR IGNORE INTO rule_alfiyah_refs (rule_id, bait_no, bait_summary) VALUES
('BAS.MUB.001', 105, 'Bab Al-Mubtada wal-Khabar'),
('L5.DSC.001', 1002, 'Kohesi Wacana Alfiyah');
