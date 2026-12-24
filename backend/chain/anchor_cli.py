"""python -m backend.chain.anchor_cli deploy | anchor | status"""
import sys

from backend.chain.anchor_client import (anchor_chain_head, deploy_contract,
                                         get_contract_address, read_anchors)


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        if command == "deploy":
            print("Contract deployed at", deploy_contract())
        elif command == "anchor":
            r = anchor_chain_head()
            print(f"Anchored logs {r['first_log_id']} to {r['last_log_id']}" if r else "Nothing new to anchor.")
        elif command == "status":
            anchors = read_anchors(get_contract_address())
            print(f"{len(anchors)} anchor(s) on the blockchain")
            for a in anchors:
                print(f"  #{a['anchor_id']}: logs {a['first_log_id']}-{a['last_log_id']}")
        else:
            print(__doc__)
    except RuntimeError as exc:
        print("Error:", exc)


if __name__ == "__main__":
    main()
