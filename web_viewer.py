import argparse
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
PUNCT_RE = re.compile(r"^[\s،؛؟.,:;!()\[\]{}«»\-]+|[\s،؛؟.,:;!()\[\]{}«»\-]+$")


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
