import json
from collections import Counter
from pathlib import Path

from copilot.chunking import build_chunks

MANIFEST = Path("data/manifest.json")
TEXT_DIR = Path("data/text")
OUT_FILE = Path("data/chunks.jsonl")


def main():
    filings = json.loads(MANIFEST.read_text())
    all_chunks = []

    for f in filings:
        path = TEXT_DIR / f"{f['ticker']}_{f['period']}_{f['accession']}.txt"
        if not path.exists():
            print(f"MISSING {path.name}")
            continue

        chunks = build_chunks(path.read_text(encoding="utf-8"), f)
        names = {c["section_name"] for c in chunks}
        flags = []
        if "Risk Factors" not in names:
            flags.append("NO-RISK-FACTORS")
        if "MD&A" not in names:
            flags.append("NO-MD&A")
        if "Full text" in names:
            flags.append("NO-SECTIONS")

        all_chunks.extend(chunks)
        print(
            f"{f['ticker']:6} {f['period']} | {len(names):2} sections | "
            f"{len(chunks):4} chunks | {' '.join(flags)}"
        )

    with OUT_FILE.open("w", encoding="utf-8") as out:
        for chunk in all_chunks:
            out.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    sizes = [len(c["text"]) for c in all_chunks]
    print(f"\nSaved {len(all_chunks)} chunks to {OUT_FILE}")
    if sizes:
        print(f"Chunk size: min {min(sizes)}, average {sum(sizes) // len(sizes)}, max {max(sizes)}")
    print("Chunks per section:")
    for name, count in Counter(c["section_name"] for c in all_chunks).most_common():
        print(f"  {name:30} {count}")


if __name__ == "__main__":
    main()
