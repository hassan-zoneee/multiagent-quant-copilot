import time
from pathlib import Path

from copilot.parsing import parse_file

SOURCE_DIRS = [Path("data/raw"), Path("data/extra")]
HTML_TYPES = {".htm", ".html"}
TEXT_DIR = Path("data/text")
MIN_CHARS = 50_000


def main() -> None:
    files = sorted(
        p
        for d in SOURCE_DIRS
        if d.exists()
        for p in d.glob("*")
        if p.is_file() and "Zone.Identifier" not in p.name
    )
    if not files:
        raise SystemExit("data/raw is empty. Run scripts/download_filings.py first.")
    TEXT_DIR.mkdir(parents=True, exist_ok=True)

    done = skipped = failed = flagged = 0
    for i, path in enumerate(files, start=1):
        out = TEXT_DIR / f"{path.stem}.txt"
        if out.exists():
            skipped += 1
            continue

        start = time.time()
        try:
            text = parse_file(path)
        except Exception as exc:  # noqa: BLE001 - one bad file must not stop the batch
            failed += 1
            print(f"[{i}/{len(files)}] FAILED {path.name}: {exc}")
            continue

        out.write_text(text, encoding="utf-8")
        done += 1

        flags = []
        if not text.strip():
            flags.append("EMPTY")
        if path.suffix.lower() in HTML_TYPES:
            if len(text) < MIN_CHARS:
                flags.append("SHORT")
            if "risk factors" not in text.lower():
                flags.append("NO-RISK-FACTORS")
            if "us-gaap:" in text:
                flags.append("XBRL-JUNK")
        if flags:
            flagged += 1

        seconds = time.time() - start
        print(
            f"[{i}/{len(files)}] {path.name} | {len(text):,} chars | {seconds:.0f}s | {' '.join(flags)}"
        )
        if path.suffix.lower() not in HTML_TYPES:
            print("    preview:", text[:150].replace("\n", " / "))

    print(f"\nParsed: {done} | Skipped: {skipped} | Failed: {failed} | Flagged: {flagged}")


if __name__ == "__main__":
    main()
