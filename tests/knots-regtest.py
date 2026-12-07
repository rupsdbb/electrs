#!/usr/bin/env python3
"""electrs against a Bitcoin Knots regtest node across the BLAKE2b fork.

usage: tests/knots-regtest.py ELECTRS BITCOIND [BITCOIN_CLI] [--vectors FILE] [--keep]

Starts a Knots regtest node with -testactivationheight=blake2b@FORK in a scratch directory,
mines legacy (80-byte header) blocks and BLAKE2b (164-byte v2 header) blocks, and checks
electrs over the Electrum protocol against the node itself:

  - every header from genesis to the tip, byte for byte, as Knots serializes it
    (blockchain.block.header, and blockchain.block.headers in chunks that span the fork);
  - blockchain.headers.subscribe, and its notification when a v2 block arrives;
  - a payment confirmed in a v2 block: history, balance, merkle proof, transaction.get,
    transaction.id_from_pos;
  - restarts with the index ending just before the fork and just after it;
  - a reorg of v2 blocks, and a reorg that replaces the last legacy block and the first
    v2 blocks (across the fork itself).

--vectors FILE writes every header with the block hash Knots reports (getblockhash), in the
format the Rust test knots::tests::knots_node_vectors reads (KNOTS_NODE_VECTORS=FILE).
Needs only Python 3; runs as the calling user and touches nothing outside its scratch
directory. Exit status 0 when every check passed.
"""
import json, os, shutil, signal, socket, subprocess, sys, tempfile, time

FORK = 120          # first v2 height
RPC, P2P, ELECTRUM, MONITOR = 28443, 28444, 28401, 28424
OP_TRUE = "raw(51)"
P2WSH_OP_TRUE = "0020" + __import__("hashlib").sha256(b"\x51").hexdigest()

args = [a for a in sys.argv[1:] if not a.startswith("--")]
if len(args) < 2:
    sys.exit(__doc__)
ELECTRS, BITCOIND = (os.path.abspath(a) for a in args[:2])
CLI = os.path.abspath(args[2]) if len(args) > 2 else os.path.join(os.path.dirname(BITCOIND), "bitcoin-cli")
VECTORS = sys.argv[sys.argv.index("--vectors") + 1] if "--vectors" in sys.argv else None
KEEP = "--keep" in sys.argv

T = tempfile.mkdtemp(prefix="knots-regtest.")
NODE = os.path.join(T, "node")
os.makedirs(NODE)
passed, failed = 0, []


def check(name, cond, detail=""):
    global passed
    if cond:
        passed += 1
        print("PASS", name)
    else:
        failed.append(name)
        print("FAIL", name, detail)
    return cond


def cli(*a):
    out = subprocess.run([CLI, "-regtest", f"-datadir={NODE}", f"-rpcport={RPC}", *map(str, a)],
                         capture_output=True, text=True)
    if out.returncode:
        raise RuntimeError(f"bitcoin-cli {' '.join(map(str, a))}: {out.stderr.strip()}")
    return out.stdout.strip()


def mine(n, desc=OP_TRUE):
    return json.loads(cli("generatetodescriptor", n, desc))


def height():
    return int(cli("getblockcount"))


def knots_header(h):
    return cli("getblockheader", cli("getblockhash", h), "false")


# ------------------------------------------------------------------ electrs process and RPC
electrs = None


def start_electrs():
    global electrs
    log = open(os.path.join(T, "electrs.log"), "a")
    electrs = subprocess.Popen([
        ELECTRS, "--skip-default-conf-files", "--network", "regtest", "--db-dir", os.path.join(T, "db"),
        "--daemon-rpc-addr", f"127.0.0.1:{RPC}", "--daemon-p2p-addr", f"127.0.0.1:{P2P}",
        "--cookie-file", os.path.join(NODE, "regtest", ".cookie"),
        "--electrum-rpc-addr", f"127.0.0.1:{ELECTRUM}", "--monitoring-addr", f"127.0.0.1:{MONITOR}",
        "--log-filters", "INFO"], stdout=log, stderr=log)


def stop_electrs():
    global electrs
    if electrs:
        electrs.send_signal(signal.SIGTERM)
        electrs.wait(timeout=60)
        electrs = None


class Conn:
    """One Electrum connection; notifications are kept apart from replies."""

    def __init__(self):
        for _ in range(120):
            try:
                self.s = socket.create_connection(("127.0.0.1", ELECTRUM), timeout=10)
                break
            except OSError:
                time.sleep(0.5)
        else:
            raise RuntimeError("electrs does not accept connections")
        self.f = self.s.makefile("rw")
        self.notes, self.next_id = [], 0

    def call(self, method, *params):
        self.next_id += 1
        self.f.write(json.dumps({"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": list(params)}) + "\n")
        self.f.flush()
        while True:
            r = json.loads(self.f.readline())
            if "id" not in r:
                self.notes.append(r)
                continue
            if r.get("error"):
                raise RuntimeError(f"{method}{list(params)}: {r['error']}")
            return r["result"]

    def notification(self, method, timeout):
        self.s.settimeout(timeout)
        try:
            while True:
                for n in self.notes:
                    if n.get("method") == method:
                        self.notes.remove(n)
                        return n
                self.notes.append(json.loads(self.f.readline()))
        except (socket.timeout, TimeoutError):
            return None
        finally:
            self.s.settimeout(10)

    def close(self):
        self.s.close()


def wait_tip(h, timeout=180):
    end = time.time() + timeout
    while time.time() < end:
        try:
            c = Conn()
            tip = c.call("blockchain.headers.subscribe")["height"]
            c.close()
            if tip == h:
                return True
        except (OSError, RuntimeError, ValueError):
            pass
        time.sleep(1)
    return False


def all_headers_match(c, upto, label):
    """Every header 0..upto, one by one and in chunks across the fork, equals Knots'."""
    want = [knots_header(h) for h in range(upto + 1)]
    single = [c.call("blockchain.block.header", h) for h in range(upto + 1)]
    bad = [h for h in range(upto + 1) if single[h] != want[h]]
    check(f"{label}: blockchain.block.header equals Knots for all {upto + 1} headers", not bad, f"first mismatch at {bad[:1]}")
    sizes = {len(x) // 2 for x in want[:FORK]}, {len(x) // 2 for x in want[FORK:]}
    check(f"{label}: Knots' headers are 80 bytes before the fork and 164 after", sizes[0] == {80} and sizes[1] <= {164}, str(sizes))
    ok = True
    for start, count in [(0, upto + 1), (FORK - 3, 6), (FORK - 1, 2), (FORK, 3), (upto - 1, 5)]:
        start = max(0, start)
        r = c.call("blockchain.block.headers", start, count)
        n = max(0, min(count, upto + 1 - start))
        ok &= r["count"] == n and r["hex"] == "".join(want[start:start + n])
    check(f"{label}: blockchain.block.headers chunks (also across the fork) equal Knots", ok)
    return want


def main():
    node = subprocess.run([BITCOIND, "-regtest", f"-datadir={NODE}", f"-rpcport={RPC}", f"-port={P2P}", "-bind=127.0.0.1",
                           "-listen=1", "-rpcbind=127.0.0.1", "-rpcallowip=127.0.0.1", f"-testactivationheight=blake2b@{FORK}",
                           "-fallbackfee=0.0001", "-daemon"], capture_output=True, text=True)
    if node.returncode:
        sys.exit(f"bitcoind did not start: {node.stderr}")
    for _ in range(120):
        try:
            height()
            break
        except RuntimeError:
            time.sleep(0.5)
    print("node:", cli("-version").splitlines()[0])

    # legacy chain, then a restart with the index ending just before the fork
    mine(FORK - 1)                                       # tip FORK - 1: the last legacy block
    start_electrs()
    check("indexes the legacy chain", wait_tip(FORK - 1))
    stop_electrs()
    start_electrs()
    check("restart with the index ending at the last legacy block", wait_tip(FORK - 1))

    # across the fork, with a subscriber waiting for the first v2 tip
    c = Conn()
    c.call("blockchain.headers.subscribe")
    mine(1)
    n = c.notification("blockchain.headers.subscribe", 60)
    check("headers.subscribe notifies the first v2 block", n is not None and n["params"][0]["height"] == FORK
          and n["params"][0]["hex"] == knots_header(FORK), str(n)[:200])
    c.close()
    mine(19)
    tip = FORK + 19
    check("follows the chain across the fork", wait_tip(tip))
    stop_electrs()
    start_electrs()
    check("restart with the index ending after the fork", wait_tip(tip))

    # a payment confirmed in a v2 block (a coinbase paid to P2WSH(OP_TRUE))
    blockhash = mine(1, f"raw({P2WSH_OP_TRUE})")[0]
    tip += 1
    txid = json.loads(cli("getblock", blockhash))["tx"][0]
    check("tip after the payment block", wait_tip(tip))
    c = Conn()
    sh = __import__("hashlib").sha256(bytes.fromhex(P2WSH_OP_TRUE)).digest()[::-1].hex()
    hist = c.call("blockchain.scripthash.get_history", sh)
    check("history has the payment confirmed in a v2 block", [(x["tx_hash"], x["height"]) for x in hist] == [(txid, tip)], str(hist))
    check("balance of that payment", c.call("blockchain.scripthash.get_balance", sh)["confirmed"] > 0)
    check("merkle proof for a transaction in a v2 block", c.call("blockchain.transaction.get_merkle", txid, tip)["block_height"] == tip)
    check("transaction.get returns the transaction from a v2 block", c.call("blockchain.transaction.get", txid) == cli("getrawtransaction", txid, 0, blockhash))
    # (electrs 0.11 needs all three parameters; the Electrum protocol makes merkle optional)
    pos = c.call("blockchain.transaction.id_from_pos", tip, 0, False)
    check("transaction.id_from_pos in a v2 block", pos.get("tx_hash") == txid, str(pos))
    pos = c.call("blockchain.transaction.id_from_pos", tip, 0, True)
    merkle = c.call("blockchain.transaction.get_merkle", txid, tip)
    check("transaction.id_from_pos with merkle agrees with get_merkle", pos.get("tx_hash") == txid and pos.get("merkle") == merkle["merkle"], str(pos))
    want = all_headers_match(c, tip, "after the fork")
    c.close()

    # reorg of v2 blocks: drop the last 3, mine 5 others (to another script, so they differ)
    cli("invalidateblock", cli("getblockhash", tip - 2))
    mine(5, "raw(5152)")
    tip = tip - 3 + 5
    check("follows a reorg of v2 blocks", wait_tip(tip))
    c = Conn()
    all_headers_match(c, tip, "after a v2 reorg")
    check("the payment left the chain with its block", c.call("blockchain.scripthash.get_history", sh) == [])
    c.close()

    # reorg across the fork itself: replace the last legacy block and everything after it
    cli("invalidateblock", cli("getblockhash", FORK - 1))
    mine(FORK + 25 - (FORK - 1) + 1, "raw(5153)")       # back to FORK - 1, then past the old tip
    tip = FORK + 25
    check("follows a reorg that replaces the last legacy block and the v2 blocks", wait_tip(tip))
    c = Conn()
    want = all_headers_match(c, tip, "after a reorg across the fork")
    c.close()
    stop_electrs()

    log = open(os.path.join(T, "electrs.log")).read()
    # "failed to notify peer" is not a fault: wait_tip() subscribes to headers and hangs up,
    # and a block that arrives before electrs has noticed the hang-up cannot be sent to it.
    errors = [line for line in log.splitlines() if ("panicked" in line or " ERROR " in line)
              and "failed to notify peer" not in line]
    check("electrs log has no errors or panics", not errors, "\n".join(errors[:5]))

    if VECTORS:
        with open(VECTORS, "w") as out:
            json.dump([{"height": h, "serialized": want[h], "block_hash": cli("getblockhash", h)} for h in range(tip + 1)], out, indent=0)
        print(f"wrote {tip + 1} headers with Knots' block hashes to {VECTORS}")


try:
    main()
finally:
    try:
        stop_electrs()
    except Exception:
        pass
    try:
        cli("stop")
        time.sleep(3)
    except Exception:
        pass
    if failed and os.path.exists(os.path.join(T, "electrs.log")):
        print("--- last lines of the electrs log")
        print("".join(open(os.path.join(T, "electrs.log")).readlines()[-20:]))
    if KEEP:
        print("kept", T)
    else:
        shutil.rmtree(T, ignore_errors=True)

print(f"\n{passed} passed, {len(failed)} failed")
for f in failed:
    print("  FAILED:", f)
sys.exit(1 if failed else 0)
