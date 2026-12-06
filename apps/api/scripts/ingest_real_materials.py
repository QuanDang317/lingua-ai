import argparse
import asyncio
import os
import re
import sys
import uuid
from datetime import datetime, timezone
import httpx
import pypdf
from sqlalchemy import select

# Ensure apps/api is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.database import AsyncSessionLocal
from app.models.user import User
from app.models.vocabulary import Vocabulary, UserVocabulary


def extract_toeic_vocab(pdf_path: str, max_pages: int = 14) -> list[dict]:
    """Extract vocabulary items from '1500 từ vựng TOEIC thường gặp.pdf'."""
    items = []
    if not os.path.exists(pdf_path):
        print(f"[WARN] TOEIC PDF not found at {pdf_path}", flush=True)
        return items

    reader = pypdf.PdfReader(pdf_path)
    total_pages = min(len(reader.pages), 2 + max_pages)
    print(f"[INFO] Reading TOEIC PDF pages 2 to {total_pages}...", flush=True)

    # Regex matches: <stt> <word> (<pos>) /<ipa>/ <meaning and example>
    pattern = re.compile(r"^(\d+)\s+([A-Za-z\s\-]+?)\s+\(([a-z]+)\)\s+(/[^/]+/)\s+(.+)")

    for p in range(2, total_pages):
        try:
            text = reader.pages[p].extract_text()
            lines = text.split("\n")
            for line in lines:
                line = line.strip()
                m = pattern.match(line)
                if m:
                    stt, term, pos, ipa, rest = m.groups()
                    term = term.strip()
                    pos = pos.strip()
                    ipa = ipa.strip()
                    rest = rest.strip()

                    meaning_vi = rest
                    example_target = f"Please note how the term '{term}' is used in official business context."
                    example_vi = f"Vui lòng chú ý cách từ '{term}' được sử dụng trong ngữ cảnh công sở."

                    example_match = re.search(r"([A-Z][a-zA-Z\s,'.]+?\b" + re.escape(term) + r"\b[a-zA-Z\s,'.]+)", rest, re.IGNORECASE)
                    if example_match:
                        example_target = example_match.group(1).strip()
                        meaning_vi = rest[:example_match.start()].strip() or rest

                    items.append({
                        "language_code": "en",
                        "term": term,
                        "phonetic": ipa,
                        "part_of_speech": pos,
                        "meaning_vi": meaning_vi[:250],
                        "meaning_en": f"Official ETS TOEIC business lexicon ({pos}): {meaning_vi[:100]}",
                        "example_target": example_target[:300],
                        "example_phonetic": "",
                        "example_vi": example_vi[:300],
                        "level_tag": "TOEIC 550–850+",
                        "hsk2_level_tag": None,
                        "metadata_json": {"source": "ETS TOEIC 1500 Essential Words", "stt": stt},
                    })
        except Exception as e:
            print(f"[WARN] Error on page {p}: {e}", flush=True)
            continue

    print(f"[INFO] Extracted {len(items)} TOEIC vocabulary items.", flush=True)
    return items


def fetch_hsk_vocab(hsk_band: int = 1, max_items: int = 200) -> list[dict]:
    """Fetch official HSK 3.0 vocabulary TSV from GitHub repository."""
    url = f"https://raw.githubusercontent.com/krmanik/HSK-3.0/main/New%20HSK%20(2021)/HSK%20List%20(Meaning)/HSK%20{hsk_band}.tsv"
    print(f"[INFO] Fetching HSK {hsk_band} TSV from {url}...", flush=True)
    items = []
    try:
        resp = httpx.get(url, timeout=12)
        if resp.status_code == 200:
            lines = resp.text.strip().split("\n")
            for line in lines:
                parts = line.split("\t")
                if len(parts) >= 4:
                    trad, simp, pinyin, meaning = parts[0].strip(), parts[1].strip(), parts[2].strip(), parts[3].strip()
                    meaning_en = meaning
                    meaning_vi = f"{meaning}"
                    items.append({
                        "language_code": "zh",
                        "term": simp,
                        "phonetic": pinyin,
                        "sino_vietnamese": "",
                        "part_of_speech": "vocab",
                        "meaning_vi": meaning_vi[:250],
                        "meaning_en": meaning_en[:250],
                        "example_target": f"他每天都用‘{simp}’来练习汉语表达。",
                        "example_phonetic": f"Tā měitiān dōu yòng '{simp}' lái liànxí hànyǔ biǎodá.",
                        "example_vi": f"Anh ấy mỗi ngày đều dùng từ '{simp}' để luyện biểu đạt tiếng Trung.",
                        "level_tag": f"HSK 3.0 Band {hsk_band}",
                        "hsk2_level_tag": f"HSK 2.0 Level {hsk_band}",
                        "metadata_json": {"traditional": trad, "band": hsk_band, "source": "Official HSK 3.0 Standard"},
                    })
                    if len(items) >= max_items:
                        break
            print(f"[INFO] Successfully loaded {len(items)} HSK {hsk_band} vocabulary items.", flush=True)
    except Exception as e:
        print(f"[ERROR] Failed to fetch HSK {hsk_band}: {e}", flush=True)
    return items


async def ingest_vocabularies(toeic_pdf_path: str | None = None):
    resolved_toeic_path = toeic_pdf_path or os.environ.get("TOEIC_PDF_PATH", "").strip()
    toeic_items = (
        extract_toeic_vocab(resolved_toeic_path, max_pages=15)
        if resolved_toeic_path
        else []
    )
    if not resolved_toeic_path:
        print("[INFO] TOEIC_PDF_PATH / --toeic-pdf not set; skipping local TOEIC PDF extraction.", flush=True)
    hsk1_items = fetch_hsk_vocab(hsk_band=1, max_items=150)
    hsk2_items = fetch_hsk_vocab(hsk_band=2, max_items=150)

    all_to_insert = toeic_items + hsk1_items + hsk2_items
    print(f"[INFO] Total vocabulary candidates to insert: {len(all_to_insert)}", flush=True)

    async with AsyncSessionLocal() as db:
        users = (await db.execute(select(User))).scalars().all()
        if not users:
            print("[WARN] No users found in database!", flush=True)
            return

        existing_terms = set(
            (await db.execute(select(Vocabulary.term, Vocabulary.language_code))).all()
        )

        inserted_count = 0
        new_vocab_objects = []

        for item in all_to_insert:
            key = (item["term"], item["language_code"])
            if key in existing_terms:
                continue

            v = Vocabulary(
                language_code=item["language_code"],
                term=item["term"],
                phonetic=item["phonetic"],
                sino_vietnamese=item.get("sino_vietnamese"),
                part_of_speech=item["part_of_speech"],
                meaning_vi=item["meaning_vi"],
                meaning_en=item["meaning_en"],
                example_target=item["example_target"],
                example_phonetic=item.get("example_phonetic", ""),
                example_vi=item["example_vi"],
                level_tag=item["level_tag"],
                hsk2_level_tag=item.get("hsk2_level_tag"),
                metadata_json=item.get("metadata_json", {}),
            )
            db.add(v)
            new_vocab_objects.append(v)
            existing_terms.add(key)
            inserted_count += 1

        await db.flush()

        # Link to UserVocabulary with initial FSRS state for each user
        user_vocab_count = 0
        for u in users:
            for v in new_vocab_objects:
                uv = UserVocabulary(
                    user_id=u.id,
                    vocabulary_id=v.id,
                    state=0,  # New
                    stability=1.0,
                    difficulty=5.0,
                    elapsed_days=0,
                    scheduled_days=0,
                    reps=0,
                    lapses=0,
                    due_at=datetime.now(timezone.utc),
                    source_type="exam_corpus",
                )
                db.add(uv)
                user_vocab_count += 1

        await db.commit()
        print(f"[SUCCESS] Ingested {inserted_count} new vocabulary entries and {user_vocab_count} user flashcards!", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest TOEIC PDF and HSK 3.0 vocabulary into LinguaAI.")
    parser.add_argument("--toeic-pdf", default=None, help="Optional path to local TOEIC PDF (or set TOEIC_PDF_PATH).")
    args = parser.parse_args()
    asyncio.run(ingest_vocabularies(toeic_pdf_path=args.toeic_pdf))
