import json
import sys


def main() -> None:
    for line in sys.stdin:
        message = json.loads(line)
        reply = {"type": "echo", "text": message["text"]}
        print(json.dumps(reply, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
