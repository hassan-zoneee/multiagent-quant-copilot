import re

ITEM_RE = re.compile(r"^[ \t]*item[ \t]+(\d{1,2}[abc]?)(?![a-z0-9])", re.IGNORECASE | re.MULTILINE)

SECTION_NAMES = {
    "1": "Business",
    "1A": "Risk Factors",
    "1B": "Unresolved Staff Comments",
    "1C": "Cybersecurity",
    "2": "Properties",
    "3": "Legal Proceedings",
    "4": "Mine Safety Disclosures",
    "5": "Market for Common Equity",
    "6": "Reserved",
    "7": "MD&A",
    "7A": "Market Risk",
    "8": "Financial Statements",
    "9": "Changes in Accountants",
    "9A": "Controls and Procedures",
    "9B": "Other Information",
    "9C": "Foreign Jurisdictions Inspections",
    "10": "Directors and Governance",
    "11": "Executive Compensation",
    "12": "Security Ownership",
    "13": "Related Transactions",
    "14": "Accountant Fees",
    "15": "Exhibits",
    "16": "Form 10-K Summary",
}


def split_sections(text: str, min_chars: int = 300) -> list[dict]:
    matches = list(ITEM_RE.finditer(text))
    groups: list[list] = []  # each entry is [item, start, end]
    for i, m in enumerate(matches):
        item = m.group(1).upper()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        if groups and groups[-1][0] == item:
            groups[-1][2] = end  # same heading again, like a page header: keep going
        else:
            groups.append([item, m.start(), end])

    best: dict[str, dict] = {}
    for item, start, end in groups:
        body = text[start:end].strip()
        if len(body) < min_chars:
            continue
        if item not in best or len(body) > len(best[item]["body"]):
            best[item] = {
                "item": item,
                "name": SECTION_NAMES.get(item, f"Item {item}"),
                "body": body,
                "start": start,
            }

    sections = sorted(best.values(), key=lambda s: s["start"])
    if not sections:
        return [{"item": "0", "name": "Full text", "body": text.strip(), "start": 0}]
    return sections


def build_chunks(text: str, meta: dict, access_level: str = "public") -> list[dict]:
    chunks = []
    for section in split_sections(text):
        for i, piece in enumerate(chunk_text(section["body"])):
            chunks.append(
                {
                    "chunk_id": f"{meta['accession']}-{section['item']}-{i}",
                    "ticker": meta["ticker"],
                    "company": meta["company"],
                    "cik": meta["cik"],
                    "form": meta["form"],
                    "filing_date": meta["filing_date"],
                    "period": meta["period"],
                    "accession": meta["accession"],
                    "section_item": section["item"],
                    "section_name": section["name"],
                    "chunk_index": i,
                    "access_level": access_level,
                    "text": piece,
                }
            )
    return chunks


def chunk_text(text: str, max_chars: int = 1500, overlap: int = 200) -> list[str]:
    units = []
    for line in text.split("\n"):
        line = line.strip()
        if line:
            units.extend(_split_long(line, max_chars))

    chunks = []
    current = ""

    for unit in units:
        if current and len(current) + len(unit) + 1 > max_chars:
            chunks.append(current)
            tail = current[-overlap:] if overlap else ""
            current = tail[tail.find(" ") + 1 :] if " " in tail else ""

        current = f"{current}\n{unit}".strip() if current else unit

    if current:
        chunks.append(current)
    return chunks


def _split_long(unit: str, max_chars: int) -> list[str]:
    if len(unit) < max_chars:
        return [unit]

    pieces = []
    current = ""

    for sentence in re.split(r"(?<=[.!?])\s+", unit):
        if current and len(current) + len(sentence) + 1 > max_chars:
            pieces.append(current)
            current = ""
        current = f"{current} {sentence}".strip()

        while len(current) > max_chars:
            pieces.append(current[:max_chars])
            current = current[max_chars:]

    if current:
        pieces.append(current)
    return pieces
