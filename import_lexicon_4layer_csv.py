import argparse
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
