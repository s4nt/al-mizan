import json
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
DATA_DIR = BASE_DIR / "data"
EXPORTS_DIR = BASE_DIR / "exports"
BACKUPS_DIR = BASE_DIR / "backups"

SCHEMA_SQL = """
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
"""

INITIAL_LEXICON = [
    ("LEX_ZAKAH_001", "زكاة", "زكاة", "ز ك و", "ISIM", 3, "KITAB_FAN", "FIQH", 1, "utawi zakat / zakat", "زَكَاةٌ", "م", None),
    ("LEX_NISAB_001", "نصاب", "نصاب", "ن ص ب", "ISIM", 3, "KITAB_FAN", "FIQH", 1, "nishab / watese bandha", "نِصَابٌ", "خ", None),
    ("LEX_ILAM_001", "اعلم", "اعلم", "ع ل م", "FIIL", 1, "LEKSIKAL", "FIQH", 1, "weruha sira", "اِعْلَمْ", "ع", None),
    ("LEX_ANNA_001", "أن", "ان", "", "HARF", 1, "LEKSIKAL", "FIQH", 1, "ing setuhune", "أَنَّ", "ح", None),
    ("LEX_AWAMIR_001", "أوامر", "اوامر", "أ م ر", "ISIM", 1, "LEKSIKAL", "FIQH", 1, "pira-pira perintahe", "أَوَامِرَ", "م", None),
    ("LEX_ALLAH_001", "الله", "الله", "أ ل ه", "ISIM", 1, "LEKSIKAL", "FIQH", 1, "Gusti Allah", "اللّٰهِ", "مض اليه", None),
    ("LEX_TAALA_001", "تعالى", "تعالي", "ع ل و", "FIIL", 1, "LEKSIKAL", "FIQH", 1, "Maha Luhur Sapa Allah", "تَعَالَى", "ج", None),
    ("LEX_FARAID_001", "فرائض", "فرائض", "ف ر ض", "ISIM", 3, "KITAB_FAN", "FIQH", 1, "iku pira-pira perkara fardhu", "فَرَائِضُ", "خ", None),
    ("LEX_NAWAFIL_001", "نوافل", "نوافل", "ن ف ل", "ISIM", 3, "KITAB_FAN", "FIQH", 1, "lan pira-pira perkara sunnah", "نَوَافِلُ", "ت", None),
    ("LEX_FARD_001", "الفرض", "الفرض", "ف ر ض", "ISIM", 3, "KITAB_FAN", "FIQH", 1, "utawi perkara fardhu", "اَلْفَرْضُ", "م", None),
    ("LEX_RAS_001", "رأس", "راس", "ر أ س", "ISIM", 1, "LEKSIKAL", "FIQH", 1, "iku pokoke / modhale", "رَأْسُ", "خ", None),
    ("LEX_MAL_001", "المال", "المال", "م و ل", "ISIM", 1, "LEKSIKAL", "FIQH", 1, "bandha / dagangan", "اَلْمَالِ", "مض اليه", None),
]

SAMPLE_CSV = """entry_id,arabic_lemma,lemma_normalized,root_letters,pos_tag,layer_no,layer_code,fan_domain,priority_rank,meaning_jv,gandul_text_pegon,rumuz_code,required_context_tag
LEX_ZAKAH_001,زكاة,زكاة,ز ك و,ISIM,3,KITAB_FAN,FIQH,1,utawi zakat / zakat,زَكَاةٌ,م,
LEX_NISAB_001,نصاب,نصاب,ن ص ب,ISIM,3,KITAB_FAN,FIQH,1,nishab / watese bandha,نِصَابٌ,خ,
LEX_ILAM_001,اعلم,اعلم,ع ل م,FIIL,1,LEKSIKAL,FIQH,1,weruha sira,اِعْلَمْ,ع,
LEX_ANNA_001,أن,ان,,HARF,1,LEKSIKAL,FIQH,1,ing setuhune,أَنَّ,ح,
LEX_AWAMIR_001,أوامر,اوامر,أ م ر,ISIM,1,LEKSIKAL,FIQH,1,pira-pira perintahe,أَوَامِرَ,م,
LEX_ALLAH_001,الله,الله,أ ل ه,ISIM,1,LEKSIKAL,FIQH,1,Gusti Allah,اللّٰهِ,مض اليه,
LEX_TAALA_001,تعالى,تعالي,ع ل و,FIIL,1,LEKSIKAL,FIQH,1,Maha Luhur Sapa Allah,تَعَالَى,ج,
LEX_FARAID_001,فرائض,فرائض,ف ر ض,ISIM,3,KITAB_FAN,FIQH,1,iku pira-pira perkara fardhu,فَرَائِضُ,خ,
LEX_NAWAFIL_001,نوافل,نوافل,ن ف ل,ISIM,3,KITAB_FAN,FIQH,1,lan pira-pira perkara sunnah,نَوَافِلُ,ت,
LEX_FARD_001,الفرض,الفرض,ف ر ض,ISIM,3,KITAB_FAN,FIQH,1,utawi perkara fardhu,اَلْفَرْضُ,م,
LEX_RAS_001,رأس,راس,ر أ س,ISIM,1,LEKSIKAL,FIQH,1,iku pokoke / modhale,رَأْسُ,خ,
LEX_MAL_001,المال,المال,م و ل,ISIM,1,LEKSIKAL,FIQH,1,bandha / dagangan,اَلْمَالِ,مض اليه,
"""

WEB_VIEWER_PY = '''import argparse
import hashlib
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
app = FastAPI(title="Al-Mizan Web Viewer (Mazhab Basrah)")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

TASHKEEL_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06DC\u06DF-\u06E8\u06EA-\u06ED\u0640]")
PUNCT_RE = re.compile(r"^[\s،؛؟.,:;!\"\'()\[\]{}«»\-]+|[\s،؛؟.,:;!\"\'()\[\]{}«»\-]+$")


def get_db_path() -> Path:
    return Path(getattr(app.state, "db_path", BASE_DIR / "almizan.db"))


def ensure_db(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    schema_file = BASE_DIR / "schema_almizan_v1.sql"
    if schema_file.exists():
        conn = sqlite3.connect(str(db_path))
        try:
            conn.executescript(schema_file.read_text(encoding="utf-8"))
            conn.commit()
        finally:
            conn.close()


def clean_pegon(text: str) -> str:
    return text.replace("[", "").replace("]", "").strip()


def normalize_arabic(text: str) -> str:
    s = PUNCT_RE.sub("", text.strip())
    s = TASHKEEL_RE.sub("", s)
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ٱ", "ا")
    s = s.replace("ى", "ي")
    return s


def build_candidates(raw_tok: str) -> List[str]:
    cleaned = PUNCT_RE.sub("", raw_tok.strip())
    if not cleaned:
        return []
    no_harakat = TASHKEEL_RE.sub("", cleaned)
    norm = normalize_arabic(cleaned)
    cands = []
    for item in (cleaned, no_harakat, norm):
        if item and item not in cands:
            cands.append(item)
    for base in list(cands):
        if len(base) > 3 and base[0] in ("و", "ف", "ب", "ل", "ك"):
            stripped = base[1:]
            if stripped not in cands:
                cands.append(stripped)
            norm_stripped = normalize_arabic(stripped)
            if norm_stripped not in cands:
                cands.append(norm_stripped)
    return cands


class AnalyzeRequest(BaseModel):
    arabic_text: str = Field(..., min_length=1)
    fan_domain: str = "FIQH"
    context_tags: List[str] = Field(default_factory=list)


class LexiconRequest(BaseModel):
    entry_id: str = Field(..., min_length=1)
    arabic_lemma: str = Field(..., min_length=1)
    lemma_normalized: Optional[str] = None
    root_letters: Optional[str] = None
    pos_tag: str = "ISIM"
    layer_no: int = Field(..., ge=1, le=4)
    layer_code: Optional[str] = None
    fan_domain: str = "FIQH"
    priority_rank: int = Field(1, ge=1)
    meaning_jv: str = Field(..., min_length=1)
    gandul_text_pegon: str = Field(..., min_length=1)
    rumuz_code: str = "م"
    required_context_tag: Optional[str] = None


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    db_path = get_db_path()
    ensure_db(db_path)
    viewer_path = TEMPLATES_DIR / "viewer.html"
    if not viewer_path.exists():
        raise HTTPException(status_code=500, detail=f"Template tidak ditemukan: {viewer_path}")
    return templates.TemplateResponse(
        request=request,
        name="viewer.html",
        context={"db_file": str(db_path)},
    )


@app.post("/api/analyze")
def api_analyze(payload: AnalyzeRequest):
    db_path = get_db_path()
    ensure_db(db_path)
    tokens = [t for t in payload.arabic_text.strip().split() if t]
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        results = []
        pegon_parts = []
        active_tags = [str(tag).strip() for tag in (payload.context_tags or []) if str(tag).strip()]
        placeholders = ",".join("?" for _ in active_tags) or "NULL"
        for tok in tokens:
            candidates = build_candidates(tok)
            row = None
            if candidates:
                cand_placeholders = ",".join("?" for _ in candidates)
                row = conn.execute(
                    f"""
                    SELECT e.entry_id, e.arabic_lemma, e.lemma_normalized,
                           l.layer_no, l.layer_code, l.fan_domain, l.meaning_jv,
                           l.gandul_text_pegon, l.rumuz_code, l.required_context_tag
                    FROM javanese_lexicon_entries e
                    JOIN javanese_lexicon_layers l ON l.entry_id = e.entry_id
                    WHERE e.arabic_lemma IN ({cand_placeholders})
                       OR e.lemma_normalized IN ({cand_placeholders})
                    ORDER BY
                        CASE WHEN l.layer_no = 4 AND l.required_context_tag IN ({placeholders}) THEN 0
                             WHEN l.layer_no = 3 AND UPPER(l.fan_domain) = UPPER(?) THEN 1
                             ELSE 2 END,
                        l.layer_no ASC, l.priority_rank ASC
                    LIMIT 1
                    """,
                    (*candidates, *candidates, *active_tags, payload.fan_domain),
                ).fetchone()
            if row:
                pg = clean_pegon(row["gandul_text_pegon"])
                rz = clean_pegon(row["rumuz_code"])
                item = dict(row)
                item["raw_token"] = tok
                item["status"] = "MAPPED"
                results.append(item)
                pegon_parts.append(f"{tok} ({rz}: {pg})")
            else:
                results.append({"raw_token": tok, "status": "UNMAPPED"})
                pegon_parts.append(tok)
        return {
            "arabic_raw": payload.arabic_text,
            "gandul_rendered": " ".join(pegon_parts),
            "tokens": results,
        }
    finally:
        conn.close()


@app.post("/api/lexicon")
def api_lexicon(payload: LexiconRequest):
    db_path = get_db_path()
    ensure_db(db_path)
    pg = clean_pegon(payload.gandul_text_pegon)
    rz = clean_pegon(payload.rumuz_code) or "م"
    layer_map = {1: "LEKSIKAL", 2: "QURANI", 3: "KITAB_FAN", 4: "KONTEKSTUAL"}
    l_code = payload.layer_code or layer_map[payload.layer_no]
    ctx = payload.required_context_tag.strip() if (payload.layer_no == 4 and payload.required_context_tag) else None
    if payload.layer_no == 4 and not ctx:
        raise HTTPException(status_code=400, detail="Lapis 4 wajib menyertakan required_context_tag")
    norm = normalize_arabic(payload.lemma_normalized or payload.arabic_lemma)

    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            """
            INSERT INTO javanese_lexicon_entries (entry_id, arabic_lemma, lemma_normalized, root_letters, pos_tag)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(entry_id) DO UPDATE SET
                arabic_lemma = excluded.arabic_lemma,
                lemma_normalized = excluded.lemma_normalized,
                root_letters = COALESCE(excluded.root_letters, javanese_lexicon_entries.root_letters),
                pos_tag = excluded.pos_tag
            """,
            (payload.entry_id, payload.arabic_lemma.strip(), norm, payload.root_letters, payload.pos_tag),
        )
        conn.execute(
            """
            INSERT INTO javanese_lexicon_layers (
                entry_id, layer_no, layer_code, fan_domain, priority_rank,
                meaning_jv, gandul_text_pegon, rumuz_code, required_context_tag
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(entry_id, layer_no, fan_domain, priority_rank, required_context_tag) DO UPDATE SET
                layer_code = excluded.layer_code,
                meaning_jv = excluded.meaning_jv,
                gandul_text_pegon = excluded.gandul_text_pegon,
                rumuz_code = excluded.rumuz_code
            """,
            (payload.entry_id, payload.layer_no, l_code, payload.fan_domain, payload.priority_rank, payload.meaning_jv, pg, rz, ctx),
        )
        conn.commit()
        return {"status": "ok", "entry_id": payload.entry_id, "layer_no": payload.layer_no, "gandul_text_pegon": pg}
    finally:
        conn.close()


@app.get("/api/alfiyah/coverage")
def api_coverage(mazhab: str = "BASRAH", status: str = "ACTIVE"):
    if mazhab.upper() != "BASRAH":
        raise HTTPException(status_code=400, detail="Hanya mendukung mazhab BASRAH")
    db_path = get_db_path()
    ensure_db(db_path)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT r.rule_id, r.mazhab, r.chapter_name, r.rule_name, r.tarkib_role, r.layer_level,
                   COALESCE(GROUP_CONCAT(a.bait_no, ', '), '') AS bait_list
            FROM nahwu_rules r
            LEFT JOIN rule_alfiyah_refs a ON a.rule_id = r.rule_id
            WHERE r.mazhab = 'BASRAH' AND r.is_active = ?
            GROUP BY r.rule_id
            ORDER BY r.priority_order ASC
            """,
            (1 if status.upper() == "ACTIVE" else 0,),
        ).fetchall()
        return {"mazhab": "BASRAH", "bait_universe": "1-1002", "rules": [dict(x) for x in rows]}
    finally:
        conn.close()


@app.post("/api/backup")
def api_backup():
    db_path = get_db_path()
    ensure_db(db_path)
    backup_dir = BASE_DIR / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = backup_dir / f"almizan_{ts}.db"
    src_conn = sqlite3.connect(str(db_path))
    dst_conn = sqlite3.connect(str(dst))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()
    sha256 = hashlib.sha256(dst.read_bytes()).hexdigest()
    return {"status": "ok", "backup_file": str(dst), "sha256": sha256}


def main():
    parser = argparse.ArgumentParser(description="Jalankan Al-Mizan Web Viewer")
    parser.add_argument("--db", default=str(BASE_DIR / "almizan.db"))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    app.state.db_path = Path(args.db)
    ensure_db(app.state.db_path)
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
'''

VIEWER_HTML = '''<!DOCTYPE html>
<html lang="id" dir="rtl">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Al-Mizan — Alfiyah Mazhab Basrah</title>
  <style>
    body { margin:0; padding:20px; background:#f8fafc; color:#0f172a; font-family:system-ui,sans-serif; }
    .wrap { max-width:1080px; margin:0 auto; }
    .top { background:#064e3b; color:#fff; padding:14px 18px; border-radius:10px; display:flex; justify-content:space-between; align-items:center; margin-bottom:16px; }
    .grid { display:grid; grid-template-columns:1fr 1fr; gap:16px; }
    @media (max-width:800px) { .grid { grid-template-columns:1fr; } }
    .box { background:#fff; border:1px solid #cbd5e1; border-radius:10px; padding:16px; }
    input, select, textarea { width:100%; padding:8px; margin-bottom:10px; border:1px solid #cbd5e1; border-radius:6px; box-sizing:border-box; }
    button { background:#064e3b; color:#fff; border:none; padding:8px 14px; border-radius:6px; cursor:pointer; }
    button.alt { background:#10b981; color:#052e16; font-weight:600; }
    .pegon-miring { display:inline-block; transform:skewX(-18deg); font-size:22px; color:#064e3b; background:#ecfdf5; padding:6px 12px; border-radius:6px; margin-top:8px; }
    pre { background:#f1f5f9; padding:10px; border-radius:6px; overflow:auto; font-size:12px; }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="top">
      <div><strong>AL-MIZAN</strong> — Alfiyah Mazhab Basrah (Bait 1–1002)</div>
      <div dir="ltr">
        <button class="alt" onclick="cekCakupan()">Cakupan Basrah</button>
        <button onclick="buatBackup()">Backup SHA-256</button>
      </div>
    </div>
    <div class="grid" dir="ltr">
      <div class="box">
        <h3>Analisis Teks</h3>
        <textarea id="txtArab" rows="3" dir="rtl">زَكَاة نِصَاب</textarea>
        <input id="fanDomain" value="FIQH" placeholder="fan_domain" />
        <input id="ctxTags" placeholder="context_tags (pisah koma)" />
        <button onclick="jalankanAnalisis()">Analisis</button>
        <div class="pegon-miring" id="outPegon" dir="rtl">مَعْنَى غَنْدُولْ</div>
        <pre id="outJson"></pre>
      </div>
      <div class="box">
        <h3>Kurasi Kamus 4 Lapis</h3>
        <input id="entryId" placeholder="entry_id (mis: LEX_ZAKAH_001)" />
        <input id="lemmaArab" placeholder="arabic_lemma" dir="rtl" />
        <select id="layerNo">
          <option value="1">1: LEKSIKAL</option>
          <option value="2">2: QURANI</option>
          <option value="3">3: KITAB_FAN</option>
          <option value="4">4: KONTEKSTUAL</option>
        </select>
        <input id="meaningJv" placeholder="meaning_jv" />
        <input id="gandulPegon" placeholder="gandul_text_pegon (tanpa [...])" dir="rtl" />
        <input id="rumuzCode" value="م" placeholder="rumuz_code" dir="rtl" />
        <input id="ctxTag" placeholder="required_context_tag (wajib jika Lapis 4)" />
        <button onclick="simpanLeksikon()">Simpan</button>
        <pre id="outCurate"></pre>
      </div>
    </div>
  </div>
  <script>
    async function jalankanAnalisis() {
      const arabic_text = document.getElementById("txtArab").value;
      const fan_domain = document.getElementById("fanDomain").value || "FIQH";
      const context_tags = document.getElementById("ctxTags").value.split(",").map(s => s.trim()).filter(Boolean);
      const r = await fetch("/api/analyze", { method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({arabic_text, fan_domain, context_tags}) });
      const d = await r.json();
      document.getElementById("outPegon").textContent = d.gandul_rendered || "";
      document.getElementById("outJson").textContent = JSON.stringify(d, null, 2);
    }
    async function simpanLeksikon() {
      const layer_no = parseInt(document.getElementById("layerNo").value, 10);
      const payload = {
        entry_id: document.getElementById("entryId").value.trim(),
        arabic_lemma: document.getElementById("lemmaArab").value.trim(),
        layer_no,
        fan_domain: document.getElementById("fanDomain").value.trim() || "FIQH",
        meaning_jv: document.getElementById("meaningJv").value.trim(),
        gandul_text_pegon: document.getElementById("gandulPegon").value.trim(),
        rumuz_code: document.getElementById("rumuzCode").value.trim() || "م",
        required_context_tag: document.getElementById("ctxTag").value.trim() || null
      };
      const r = await fetch("/api/lexicon", { method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload) });
      const d = await r.json();
      document.getElementById("outCurate").textContent = JSON.stringify(d, null, 2);
    }
    async function cekCakupan() {
      const r = await fetch("/api/alfiyah/coverage?mazhab=BASRAH&status=ACTIVE");
      const d = await r.json();
      alert(JSON.stringify(d, null, 2));
    }
    async function buatBackup() {
      const r = await fetch("/api/backup", { method:"POST" });
      const d = await r.json();
      alert(JSON.stringify(d, null, 2));
    }
  </script>
</body>
</html>
'''

IMPORTER_CSV_PY = '''import argparse
import csv
import sqlite3

VALID_RUMUZ = {"م", "خ", "فا", "نف", "مف", "ظ", "حال", "تم", "مستث", "ت", "ب", "ف", "ص", "ج", "مض اليه"}
LAYER_NAMES = {1: "LEKSIKAL", 2: "QURANI", 3: "KITAB_FAN", 4: "KONTEKSTUAL"}


def main():
    parser = argparse.ArgumentParser(description="Impor CSV 4 Lapis Al-Mizan")
    parser.add_argument("--db", required=True)
    parser.add_argument("--csv", required=True)
    parser.add_argument("--strict-rumuz", action="store_true")
    args = parser.parse_args()

    conn = sqlite3.connect(args.db)
    inserted = 0
    try:
        with open(args.csv, encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader, start=2):
                entry_id = row["entry_id"].strip()
                lemma = (row.get("lemma_arabic") or row.get("arabic_lemma") or "").strip()
                norm = (row.get("lemma_normalized") or lemma).strip()
                root = (row.get("root_arabic") or row.get("root_letters") or "").strip() or None
                pos = (row.get("pos") or row.get("pos_tag") or "ISIM").strip()
                layer_no = int(row["layer_no"])
                layer_code = (row.get("layer_name") or row.get("layer_code") or LAYER_NAMES[layer_no]).strip()
                fan = (row.get("fan_domain") or "FIQH").strip()
                prio = int(row.get("priority_rank") or 1)
                meaning_jv = (row.get("meaning_jv_krama") or row.get("meaning_jv") or row.get("meaning_jv_ngoko") or "").strip()
                pegon = row["gandul_text_pegon"].strip()
                rumuz = (row.get("default_rumuz_code") or row.get("rumuz_code") or "م").strip()
                ctx = (row.get("required_context_tag") or "").strip() or None

                if "[" in pegon or "]" in pegon or "[" in rumuz or "]" in rumuz:
                    raise ValueError(f"Baris {idx}: ditemukan tanda kurung siku [...]")
                if args.strict_rumuz and rumuz not in VALID_RUMUZ:
                    raise ValueError(f"Baris {idx}: rumuz tidak valid '{rumuz}'")
                if layer_no == 4 and not ctx:
                    raise ValueError(f"Baris {idx}: Lapis 4 wajib memiliki required_context_tag")

                conn.execute(
                    """
                    INSERT INTO javanese_lexicon_entries (entry_id, arabic_lemma, lemma_normalized, root_letters, pos_tag)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(entry_id) DO UPDATE SET
                        arabic_lemma = excluded.arabic_lemma,
                        lemma_normalized = excluded.lemma_normalized,
                        root_letters = COALESCE(excluded.root_letters, javanese_lexicon_entries.root_letters),
                        pos_tag = excluded.pos_tag
                    """,
                    (entry_id, lemma, norm, root, pos),
                )
                conn.execute(
                    """
                    INSERT INTO javanese_lexicon_layers (
                        entry_id, layer_no, layer_code, fan_domain, priority_rank,
                        meaning_jv, gandul_text_pegon, rumuz_code, required_context_tag
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(entry_id, layer_no, fan_domain, priority_rank, required_context_tag) DO UPDATE SET
                        layer_code = excluded.layer_code,
                        meaning_jv = excluded.meaning_jv,
                        gandul_text_pegon = excluded.gandul_text_pegon,
                        rumuz_code = excluded.rumuz_code
                    """,
                    (entry_id, layer_no, layer_code, fan, prio, meaning_jv, pegon, rumuz, ctx if layer_no == 4 else None),
                )
                inserted += 1
        conn.commit()
        print(f"[OK] Berhasil mengimpor {inserted} baris ke {args.db}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
'''

SEED_RULES_PY = '''import argparse
import json
import sqlite3


def main():
    parser = argparse.ArgumentParser(description="Seed aturan Nahwu Mazhab Basrah")
    parser.add_argument("--json", required=True)
    parser.add_argument("--db", required=True)
    args = parser.parse_args()

    data = json.loads(open(args.json, encoding="utf-8").read())
    rules = data.get("rules", [])
    conn = sqlite3.connect(args.db)
    try:
        for r in rules:
            if r.get("mazhab", "BASRAH").upper() != "BASRAH":
                raise ValueError(f"Aturan {r.get('rule_id')} bukan Mazhab Basrah")
            b_start = int(r["bait_start"])
            b_end = int(r["bait_end"])
            if not (1 <= b_start <= b_end <= 1002):
                raise ValueError(f"Rentang bait {b_start}-{b_end} di luar 1..1002")

            conn.execute(
                """
                INSERT INTO nahwu_rules (
                    rule_id, mazhab, rule_name, trigger_json, outputs_json, audit_json,
                    chapter_name, tarkib_role, irab_default, layer_level, is_active
                )
                VALUES (?, 'BASRAH', ?, ?, ?, ?, ?, ?, ?, ?, 1)
                ON CONFLICT(rule_id) DO UPDATE SET
                    rule_name = excluded.rule_name,
                    trigger_json = excluded.trigger_json,
                    outputs_json = excluded.outputs_json,
                    audit_json = excluded.audit_json,
                    chapter_name = excluded.chapter_name,
                    tarkib_role = excluded.tarkib_role,
                    irab_default = excluded.irab_default
                """,
                (
                    r["rule_id"],
                    r["rule_name"],
                    json.dumps(r.get("trigger_json", {}), ensure_ascii=False),
                    json.dumps(r.get("outputs_json", {}), ensure_ascii=False),
                    json.dumps(r.get("audit_json", {}), ensure_ascii=False),
                    r.get("chapter_name", "Alfiyah Basrah"),
                    r.get("tarkib_role", "TABI"),
                    r.get("irab_case", "TABI"),
                    int(r.get("outputs_json", {}).get("layer_level", 2)),
                ),
            )
            for bait in range(b_start, b_end + 1):
                conn.execute(
                    "INSERT OR IGNORE INTO rule_alfiyah_refs (rule_id, bait_no, bait_summary) VALUES (?, ?, ?)",
                    (r["rule_id"], bait, r.get("basrah_notes", "")[:200]),
                )
        conn.commit()
        print(f"[OK] Berhasil menyemai {len(rules)} aturan Basrah ke {args.db}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
'''

LAUNCHER_BAT = r"""@echo off
cd /d "%~dp0"
start "" "http://127.0.0.1:8000"
"C:\Users\s4nt0\AppData\Local\Python\pythoncore-3.15-64\python.exe" web_viewer.py
pause
"""


def install():
    for d in (TEMPLATES_DIR, DATA_DIR, EXPORTS_DIR, BACKUPS_DIR):
        d.mkdir(parents=True, exist_ok=True)

    (BASE_DIR / "schema_almizan_v1.sql").write_text(SCHEMA_SQL.strip() + "\n", encoding="utf-8")
    (BASE_DIR / "web_viewer.py").write_text(WEB_VIEWER_PY.strip() + "\n", encoding="utf-8")
    (TEMPLATES_DIR / "viewer.html").write_text(VIEWER_HTML.strip() + "\n", encoding="utf-8")
    (BASE_DIR / "import_lexicon_4layer_csv.py").write_text(IMPORTER_CSV_PY.strip() + "\n", encoding="utf-8")
    (BASE_DIR / "seed_kana_inna_rules.py").write_text(SEED_RULES_PY.strip() + "\n", encoding="utf-8")
    (DATA_DIR / "lexicon_awal.csv").write_text(SAMPLE_CSV.strip() + "\n", encoding="utf-8")
    (BASE_DIR / "jalankan_almizan.bat").write_text(LAUNCHER_BAT.strip() + "\n", encoding="utf-8")

    db_path = BASE_DIR / "almizan.db"
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(SCHEMA_SQL)
        for item in INITIAL_LEXICON:
            (
                entry_id, lemma, norm, root, pos, layer_no, layer_code,
                fan_domain, priority_rank, meaning_jv, pegon, rumuz, ctx
            ) = item
            conn.execute(
                """
                INSERT INTO javanese_lexicon_entries (entry_id, arabic_lemma, lemma_normalized, root_letters, pos_tag)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(entry_id) DO UPDATE SET
                    arabic_lemma = excluded.arabic_lemma,
                    lemma_normalized = excluded.lemma_normalized,
                    root_letters = excluded.root_letters,
                    pos_tag = excluded.pos_tag
                """,
                (entry_id, lemma, norm, root or None, pos),
            )
            conn.execute(
                """
                INSERT INTO javanese_lexicon_layers (
                    entry_id, layer_no, layer_code, fan_domain, priority_rank,
                    meaning_jv, gandul_text_pegon, rumuz_code, required_context_tag
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(entry_id, layer_no, fan_domain, priority_rank, required_context_tag) DO UPDATE SET
                    layer_code = excluded.layer_code,
                    meaning_jv = excluded.meaning_jv,
                    gandul_text_pegon = excluded.gandul_text_pegon,
                    rumuz_code = excluded.rumuz_code
                """,
                (entry_id, layer_no, layer_code, fan_domain, priority_rank, meaning_jv, pegon, rumuz, ctx),
            )
        conn.commit()
    finally:
        conn.close()

    print("[OK] Seluruh file Al-Mizan, data awal leksikon, dan jalankan_almizan.bat berhasil dibuat di:", BASE_DIR)


if __name__ == "__main__":
    install()
