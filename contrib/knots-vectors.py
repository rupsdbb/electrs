#!/usr/bin/env python3
"""Write header test vectors taken from a running Bitcoin Knots node.

usage: contrib/knots-vectors.py --cookie FILE [--rpc HOST:PORT] FROM TO > vectors.json

Asks the node (read-only RPC: getblockhash, getblockheader) for every header in the
height range FROM..TO and writes [{"height", "serialized", "block_hash"}, ...]. The
Rust test knots::tests::knots_node_vectors then checks electrs's decoding, serialization
and hashing against them:

    KNOTS_NODE_VECTORS=vectors.json cargo test knots_node_vectors -- --nocapture

On mainnet the BLAKE2b fork is at 961640, e.g. 961600 961700 for both header kinds.
"""
import base64, json, sys, urllib.request

argv = sys.argv[1:]


def opt(name, default=None):
    if name in argv:
        i = argv.index(name)
        val = argv[i + 1]
        del argv[i:i + 2]
        return val
    return default


cookie = opt("--cookie")
rpc = opt("--rpc", "127.0.0.1:8332")
if not cookie or len(argv) != 2:
    sys.exit(__doc__)
start, end = int(argv[0]), int(argv[1])
if not 0 <= start <= end:
    sys.exit("FROM must be 0 or more and not above TO")
auth = base64.b64encode(open(cookie, "rb").read().strip()).decode()


def call(method, *params):
    req = urllib.request.Request(f"http://{rpc}/", data=json.dumps(
        {"jsonrpc": "1.0", "id": 1, "method": method, "params": list(params)}).encode(),
        headers={"Authorization": f"Basic {auth}", "Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=60))
    if r.get("error"):
        sys.exit(f"{method}: {r['error']}")
    return r["result"]


out = []
for h in range(start, end + 1):
    bh = call("getblockhash", h)
    out.append({"height": h, "serialized": call("getblockheader", bh, False), "block_hash": bh})
json.dump(out, sys.stdout, indent=0)
print(file=sys.stderr, end=f"{len(out)} headers ({sum(len(v['serialized']) == 328 for v in out)} v2)\n")
