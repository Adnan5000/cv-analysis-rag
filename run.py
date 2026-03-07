#!/usr/bin/env python3
"""CLI: load a CV PDF and run RAG queries."""

import argparse
import sys

from cv_rag import CVRAGService


def main() -> None:
    parser = argparse.ArgumentParser(
        description="CV Analysis RAG: load a CV PDF and answer questions.",
    )
    parser.add_argument(
        "pdf",
        type=str,
        help="Path to the CV PDF file",
    )
    parser.add_argument(
        "-q",
        "--query",
        type=str,
        help="Question to ask (if omitted, enter interactive mode)",
    )
    parser.add_argument(
        "--persist",
        type=str,
        default=None,
        help="Directory to persist Chroma DB (default: in-memory)",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=500,
        help="Text chunk size (default: 500)",
    )
    parser.add_argument(
        "--chunk-overlap",
        type=int,
        default=80,
        help="Chunk overlap (default: 80)",
    )
    args = parser.parse_args()

    try:
        service = CVRAGService(
            args.pdf,
            persist_directory=args.persist,
            chunk_size=args.chunk_size,
            chunk_overlap=args.chunk_overlap,
        )
        service.load()
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        sys.exit(1)

    if args.query:
        print(service.query(args.query))
        return

    print("Ready. Ask questions about the CV (empty line or Ctrl+C to exit).")
    while True:
        try:
            q = input("\nQ: ").strip()
            if not q:
                break
            print(f"A: {service.query(q)}")
        except KeyboardInterrupt:
            print()
            break


if __name__ == "__main__":
    main()
