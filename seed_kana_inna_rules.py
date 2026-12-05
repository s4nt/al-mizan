import argparse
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
