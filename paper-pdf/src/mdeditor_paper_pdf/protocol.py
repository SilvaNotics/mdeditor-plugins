"""Line-delimited JSON messages for document-plugin protocol v1."""

import json

def send(kind, **fields):
    print(json.dumps({'type': kind, **fields}, ensure_ascii=True), flush=True)
