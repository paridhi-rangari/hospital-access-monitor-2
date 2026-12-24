"""Talk to the AuditAnchor smart contract over plain JSON-RPC."""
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
ARTIFACT = ROOT / "contracts" / "artifacts" / "contracts" / "AuditAnchor.sol" / "AuditAnchor.json"
DEPLOYMENT = Path(__file__).with_name("deployment.json")
RPC_URL = os.getenv("CHAIN_RPC_URL", "http://127.0.0.1:8545")
HINT = "Run: python -m backend.chain.anchor_cli deploy"


def rpc(method, params=None):
    try:
        resp = requests.post(RPC_URL, timeout=30, json={
            "jsonrpc": "2.0", "id": 1, "method": method, "params": params or []})
    except requests.RequestException:
        raise RuntimeError(f"Cannot reach the blockchain at {RPC_URL}. Is 'npx hardhat node' running?")
    body = resp.json()
    if "error" in body:
        raise RuntimeError(f"Blockchain error: {body['error'].get('message')}")
    return body["result"]


def selector(signature):
    return keccak.new(digest_bits=256, data=signature.encode()).digest()[:4]


def word(number):
    return int(number).to_bytes(32, "big")


def send(to, data):
    tx = {"from": rpc("eth_accounts")[0], "data": "0x" + data.hex()}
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
    raise RuntimeError("Timed out waiting for the transaction")


def call(address, data):
    result = rpc("eth_call", [{"to": address, "data": "0x" + data.hex()}, "latest"])
    return bytes.fromhex(result[2:])


def deploy_contract():
    if not ARTIFACT.exists():
        raise RuntimeError("Compiled contract not found. Run 'npx hardhat compile' in contracts.")
    code = json.loads(ARTIFACT.read_text())["bytecode"]
    receipt = send(None, bytes.fromhex(code[2:]))
    DEPLOYMENT.write_text(json.dumps({"address": receipt["contractAddress"]}))
    return receipt["contractAddress"]


def get_contract_address():
    if not DEPLOYMENT.exists():
        raise RuntimeError("No contract deployed yet. " + HINT)
    address = json.loads(DEPLOYMENT.read_text())["address"]
    if rpc("eth_getCode", [address, "latest"]) in (None, "0x", "0x0"):
        raise RuntimeError("Contract not on this chain (node restarted?). " + HINT)
    return address


def read_anchors(address):
    count = int.from_bytes(call(address, selector("anchorCount()")), "big")
    anchors = []
    for i in range(count):
        out = call(address, selector("getAnchor(uint256)") + word(i))
        anchors.append({"anchor_id": i,
                        "first_log_id": int.from_bytes(out[0:32], "big"),
                        "last_log_id": int.from_bytes(out[32:64], "big"),
                        "chain_hash": out[64:96].hex()})
    return anchors


def anchor_chain_head():
    check = verify_chain()
    if not check["valid"]:
        raise RuntimeError(f"Refusing to anchor: chain broken at log {check['first_broken_log_id']}")
    address = get_contract_address()
    anchors = read_anchors(address)
    first = anchors[-1]["last_log_id"] + 1 if anchors else 1
    last = check["head_log_id"]
    if last is None or last < first:
        return None
    receipt = send(address, selector("anchor(uint64,uint64,bytes32)")
                   + word(first) + word(last) + bytes.fromhex(check["head_hash"]))
    return {"first_log_id": first, "last_log_id": last, "tx_hash": receipt["transactionHash"]}


def verify_with_blockchain():
    """Check the database chain, then compare it with every on-chain anchor."""
    db = verify_chain()
    problems = [] if db["valid"] else [f"Database chain is broken at log {db['first_broken_log_id']}"]
    result = {"database_chain_valid": db["valid"], "database_logs_checked": db["checked"]}
    try:
        anchors = read_anchors(get_contract_address())
    except RuntimeError as exc:
        return {**result, "blockchain_available": False, "blockchain_message": str(exc),
                "anchors_checked": 0, "tampering_detected": bool(problems), "problems": problems}
    for a in anchors:
        row = query("SELECT log_hash FROM access_logs WHERE log_id = %s", (a["last_log_id"],), one=True)
        if row is None or row["log_hash"] != a["chain_hash"]:
            problems.append(f"Anchor #{a['anchor_id']}: database does not match the blockchain "
                            f"for logs {a['first_log_id']}-{a['last_log_id']}")
    newest = query("SELECT COALESCE(MAX(log_id), 0) AS n FROM access_logs", one=True)["n"]
    last = anchors[-1]["last_log_id"] if anchors else 0
    return {**result, "blockchain_available": True, "anchors_checked": len(anchors),
            "logs_not_yet_anchored": max(newest - last, 0),
            "tampering_detected": bool(problems), "problems": problems}
