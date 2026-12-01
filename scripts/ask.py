import argparse

from copilot.vector_search import vector_search


def main():
    parser = argparse.ArgumentParser(description="Search the filings...")
    parser.add_argument("question", nargs="+")
    parser.add_argument("--ticker")
    parser.add_argument("--section")
    parser.add_argument("-k", type=int, default=5)
    args = parser.parse_args()

    question = " ".join(args.question)
    results = vector_search(question, k=args.k, ticker=args.ticker, section=args.section)

    print(f"Question: {question}\n")
    for i, r in enumerate(results, start=1):
        print(
            f"{i}. [{r['score']:.3f}] {r['ticker']} | {r['section_name']} | "
            f"period {r['period']} | {r['chunk_id']}"
        )
        print("   " + r["text"][:300].replace("\n", " ") + "...\n")


if __name__ == "__main__":
    main()
