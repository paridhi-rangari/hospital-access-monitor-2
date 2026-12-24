from backend.app.blockchain import anchor_latest

if __name__ == "__main__":
    try:
        result = anchor_latest()
    except RuntimeError as error:
        raise SystemExit(str(error))
    if result is None:
        print("Nothing new to anchor.")
    else:
        print(f"Anchored logs {result['first']} to {result['last']}")
        print("Transaction:", result["tx"])