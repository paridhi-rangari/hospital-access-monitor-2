"""Talk to the AuditAnchor smart contract over plain JSON-RPC (no heavy blockchain libraries)."""
import json
import os
import time
from pathlib import Path

import requests
from Crypto.Hash import keccak
from dotenv import load_dotenv

from backend.app.database import query
from backend.app.integrity import verify_chain

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

ARTIFACT = (ROOT / "contracts" / "artifacts" / "contracts"
            / "AuditAnchor.sol" / "AuditAnchor.json")
DEPLOYMENT = Path(__file__).with_name("deployment.json")
RPC_URL = os.getenv("CHAIN_RPC_URL", "http://127.0.0.1:8545")
REDEPLOY_HINT = "Run: python -m backend.chain.anchor_cli deploy"


def rpc(method, params=None):
    """Send one request to the blockchain node and return its answer."""
    try:
        resp = requests.post(
            RPC_URL,
            json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []},
            timeout=30,
        )
    except requests.RequestException:
        raise RuntimeError(f"Cannot reach the blockchain at {RPC_URL}. "
                           "Is 'npx hardhat node' running?")
    body = resp.json()
    if "error" in body:
        raise RuntimeError(f"Blockchain error: {body['error'].get('message', body['error'])}")
    return body["result"]


# --- tiny helpers for the contract's message format (called ABI encoding) ---

def selector(signature):
    """The first 4 bytes of the hash of a function's signature name its call."""
    return keccak.new(digest_bits=256, data=signature.encode()).digest()[:4]


def word(number):
    """A number written as one 32-byte block."""
    return int(number).to_bytes(32, "big")


def to_hex(data):
    return "0x" + data.hex()


def from_hex(text):
    return bytes.fromhex(text.removeprefix("0x"))


# --- talking to the node ---

def get_account():
    accounts = rpc("eth_accounts")
    if not accounts:
        raise RuntimeError("The blockchain node has no accounts available")
    return accounts[0]


def send(to, data):
    """Send a transaction from the node's first test account and wait until it is mined."""
    tx = {"from": get_account(), "data": to_hex(data)}
    if to:
        tx["to"] = to
    tx_hash = rpc("eth_sendTransaction", [tx])
    for _ in range(60):
        receipt = rpc("eth_getTransactionReceipt", [tx_hash])
        if receipt:
            if int(receipt["status"], 16) != 1:
                raise RuntimeError("The transaction failed on the blockchain")
            return receipt
        time.sleep(0.5)
    raise RuntimeError("Timed out waiting for the transaction to be mined")


def call(address, data):
    """Read from the contract (free, changes nothing)."""
    result = rpc("eth_call", [{"to": address, "data": to_hex(data)}, "latest"])
    return from_hex(result)


def load_bytecode():
    if not ARTIFACT.exists():
        raise RuntimeError(f"Compiled contract not found at {ARTIFACT}. "
                           "Run 'npx hardhat compile' inside the contracts folder.")
    return from_hex(json.loads(ARTIFACT.read_text())["bytecode"])


# --- the contract ---

def deploy_contract():
    receipt = send(None, load_bytecode())
    address = receipt["contractAddress"]
    DEPLOYMENT.write_text(json.dumps({
        "address": address,
        "chain_id": int(rpc("eth_chainId"), 16),
        "deployer": receipt["from"],
    }, indent=2))
    return address, receipt["from"]


def get_contract_address():
    if not DEPLOYMENT.exists():
        raise RuntimeError("No contract deployed yet. " + REDEPLOY_HINT)
    address = json.loads(DEPLOYMENT.read_text())["address"]
    if rpc("eth_getCode", [address, "latest"]) in (None, "0x", "0x0"):
        raise RuntimeError("The contract is not on this blockchain (the node was probably "
                           "restarted). " + REDEPLOY_HINT)
    return address


def read_anchors(address):
    count = int.from_bytes(call(address, selector("anchorCount()")), "big")
    anchors = []
    for i in range(count):
        out = call(address, selector("getAnchor(uint256)") + word(i))
        anchors.append({
            "anchor_id": i,
            "first_log_id": int.from_bytes(out[0:32], "big"),
            "last_log_id": int.from_bytes(out[32:64], "big"),
            "chain_hash": out[64:96].hex(),
            "anchored_at": int.from_bytes(out[96:128], "big"),
        })
    return anchors


def anchor_chain_head():
    """Store the newest chain hash on the blockchain. Returns None if nothing is new."""
    check = verify_chain()
    if not check["valid"]:
        raise RuntimeError("Refusing to anchor: the database chain is already broken "
                           f"at log {check['first_broken_log_id']}")
    address = get_contract_address()
    anchors = read_anchors(address)
    first = anchors[-1]["last_log_id"] + 1 if anchors else 1
    last = check["head_log_id"]
    if last is None or last < first:
        return None

    data = (selector("anchor(uint64,uint64,bytes32)")
            + word(first) + word(last) + bytes.fromhex(check["head_hash"]))
    receipt = send(address, data)
    return {
        "first_log_id": first,
        "last_log_id": last,
        "chain_hash": check["head_hash"],
        "tx_hash": receipt["transactionHash"],
        "block": int(receipt["blockNumber"], 16),
    }


def verify_with_blockchain():
    """Check the database chain, then compare it with every anchor stored on the blockchain."""
    db = verify_chain()
    problems = []
    if not db["valid"]:
        problems.append(f"Database chain is broken at log {db['first_broken_log_id']}")
    result = {
        "database_chain_valid": db["valid"],
        "database_logs_checked": db["checked"],
        "blockchain_available": True,
    }

    try:
        anchors = read_anchors(get_contract_address())
    except RuntimeError as exc:
        result.update(
            blockchain_available=False,
            blockchain_message=str(exc),
            anchors_checked=0,
            anchors_matching=0,
            mismatched_anchor_ids=[],
            logs_not_yet_anchored=None,
            tampering_detected=not db["valid"],
            problems=problems,
        )
        return result

    mismatched = []
    for a in anchors:
        row = query("SELECT log_hash FROM access_logs WHERE log_id = %s",
                    (a["last_log_id"],), one=True)
        if row is None or row["log_hash"] != a["chain_hash"]:
            mismatched.append(a["anchor_id"])
            problems.append(
                f"Anchor #{a['anchor_id']}: the database no longer matches the blockchain "
                f"for logs {a['first_log_id']}-{a['last_log_id']}")

    newest = query("SELECT COALESCE(MAX(log_id), 0) AS newest FROM access_logs",
                   one=True)["newest"]
    last_anchored = anchors[-1]["last_log_id"] if anchors else 0
    result.update(
        anchors_checked=len(anchors),
        anchors_matching=len(anchors) - len(mismatched),
        mismatched_anchor_ids=mismatched,
        logs_not_yet_anchored=max(newest - last_anchored, 0),
        tampering_detected=bool(problems),
        problems=problems,
    )
    return result