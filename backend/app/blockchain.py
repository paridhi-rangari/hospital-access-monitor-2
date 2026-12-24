import json
from pathlib import Path

from web3 import Web3

from backend.app.database import query
from backend.app.hashing import GENESIS, compute_hash

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT = ROOT / "contracts" / "artifacts" / "contracts" / "AuditAnchor.sol" / "AuditAnchor.json"
DEPLOYMENT = ROOT / "contracts" / "deployment.json"
RPC_URL = "http://127.0.0.1:8545"


def connect():
    w3 = Web3(Web3.HTTPProvider(RPC_URL))
    if not w3.is_connected():
        raise RuntimeError("Blockchain not running. Start it with: npx hardhat node")
    return w3


def get_contract(w3):
    """Use the deployed contract, or deploy it if this chain doesn't have it yet."""
    artifact = json.loads(ARTIFACT.read_text())
    if DEPLOYMENT.exists():
        address = json.loads(DEPLOYMENT.read_text())["address"]
        if w3.eth.get_code(address):
            return w3.eth.contract(address=address, abi=artifact["abi"])

    factory = w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])
    tx = factory.constructor().transact({"from": w3.eth.accounts[0]})
    address = w3.eth.wait_for_transaction_receipt(tx).contractAddress
    DEPLOYMENT.write_text(json.dumps({"address": address}))
    print("Contract deployed at", address)
    return w3.eth.contract(address=address, abi=artifact["abi"])


def recompute_chain():
    """Recalculate every fingerprint. Returns (hashes by log_id, first broken log_id)."""
    rows = query(
        """
        SELECT log_id, staff_id, patient_id, action,
               accessed_at AT TIME ZONE 'UTC' AS accessed_utc,
               ip_address, is_emergency, prev_hash, log_hash
        FROM access_logs ORDER BY log_id
        """
    )
    prev, hashes = GENESIS, {}
    for r in rows:
        stamp = r["accessed_utc"].strftime("%Y-%m-%d %H:%M:%S")
        expected = compute_hash(prev, r["log_id"], r["staff_id"], r["patient_id"],
                                r["action"], stamp, r["ip_address"], r["is_emergency"])
        if r["prev_hash"] != prev or r["log_hash"] != expected:
            return hashes, r["log_id"]
        hashes[r["log_id"]] = expected
        prev = expected
    return hashes, None


def anchor_latest():
    """Store the newest fingerprint on the blockchain."""
    w3 = connect()
    contract = get_contract(w3)
    hashes, broken = recompute_chain()
    if broken:
        raise RuntimeError(f"Log {broken} has been altered. Not anchoring.")
    if not hashes:
        raise RuntimeError("There are no logs to anchor.")

    first, latest = min(hashes), max(hashes)
    count = contract.functions.anchorCount().call()
    if count:
        _, last_id, last_hash, _ = contract.functions.getAnchor(count - 1).call()
        if hashes.get(last_id) != last_hash.hex():
            raise RuntimeError("Database no longer matches the blockchain!")
        first = last_id + 1
    if latest < first:
        return None

    tx = contract.functions.anchor(first, latest, bytes.fromhex(hashes[latest])).transact(
        {"from": w3.eth.accounts[0]})
    w3.eth.wait_for_transaction_receipt(tx)
    return {"first": first, "last": latest, "tx": tx.hex()}