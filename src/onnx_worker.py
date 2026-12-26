"""Private line-oriented ONNX worker for the local hybrid retriever."""
import json
import sys

from .hybrid import OnnxEncoder


def send(value):
    print(json.dumps(value, separators=(',', ':')), flush=True)


def main():
    try:
        encoder = OnnxEncoder()
    except Exception as exc:
        send({'error': f'{type(exc).__name__}: {exc}'})
        return
    send({'ready': True})
    for line in sys.stdin:
        try:
            request = json.loads(line)
            vectors = encoder.encode(request['texts'], request.get('normalize', True))
            send({'vectors': vectors.tolist()})
        except Exception as exc:
            send({'error': f'{type(exc).__name__}: {exc}'})


if __name__ == '__main__':
    main()
