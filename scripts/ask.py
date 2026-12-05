import argparse

from copilot.search import MODES, retrieve
from copilot.security import ROLE_ACCESS, levels_for


def main():
    parser = argparse.ArgumentParser(description="Search the filings...")
    parser.add_argument("question", nargs="+")
    parser.add_argument("--ticker")
    parser.add_argument("--section")
    parser.add_argument("-k", type=int, default=5)
    parser.add_argument("--mode", default="vector-rerank", choices=MODES)
    parser.add_argument("--latest", action="store_true")
    parser.add_argument("--role", default="analyst", choices=list(ROLE_ACCESS))
    args = parser.parse_args()

    question = " ".join(args.question)
    results = retrieve(
        question,
        mode=args.mode,
        k=args.k,
        ticker=args.ticker,
        section=args.section,
        latest_only=args.latest,
        access_levels=levels_for(args.role),
    )

    print(f"Question: {question}\n")
    for i, r in enumerate(results, start=1):
        score = r.get("rerank_score", r.get("rrf_score", r.get("score")))
        print(
            f"{i}. [{score:.3f}] {r['ticker']} | {r['section_name']} | "
            f"period {r['period']} | {r['chunk_id']}"
        )
        print("   " + r["text"][:300].replace("\n", " ") + "...\n")


if __name__ == "__main__":
    main()
