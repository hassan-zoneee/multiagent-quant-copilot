import argparse

from copilot.answer import answer_question
from copilot.search import MODES
from copilot.security import ROLE_ACCESS, levels_for


def main():
    parser = argparse.ArgumentParser(description="Ask a question and get a cited answer.")
    parser.add_argument("question", nargs="+")
    parser.add_argument("--ticker")
    parser.add_argument("--section")
    parser.add_argument("--mode", default="vector-rerank", choices=MODES)
    parser.add_argument("--latest", action="store_true")
    parser.add_argument("--role", default="analyst", choices=list(ROLE_ACCESS))
    parser.add_argument("-k", type=int, default=6)
    args = parser.parse_args()

    result = answer_question(
        " ".join(args.question),
        mode=args.mode,
        k=args.k,
        ticker=args.ticker,
        section=args.section,
        latest_only=args.latest,
        access_levels=levels_for(args.role),
    )

    print(f"\nANSWER ({args.role}, {result['seconds']:.0f}s)\n{result['answer']}\n")
    print("CHECKS:", result["checks"])
    print("\nSOURCES")
    for i, r in enumerate(result["sources"], start=1):
        print(f"[{i}] {r['ticker']} | {r['section_name']} | period {r['period']} | {r['chunk_id']}")
        print("    " + r["text"][:120].replace("\n", " ") + "...")


if __name__ == "__main__":
    main()
