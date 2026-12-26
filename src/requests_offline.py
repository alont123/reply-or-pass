"""Write JSON Lines request bodies to stdout. No network or credential access."""
import argparse
import sys

import design as d


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=d.MODELS)
    parser.add_argument("--scene", choices=d.BYID)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    for m in d.MODELS:
        if args.model and m != args.model:
            continue
        for j in d.jobs_for(m):
            if not args.scene or j["id"] == args.scene:
                q = d.request(j)
                print(d.dump({"key": j["key"], "request": q, "sha": d.sha(q)}))


if __name__ == "__main__":
    main()
