# Hospital Patient Record Access Monitor
Detects staff snooping on patient records and makes audit logs tamper-evident. All data is synthetic.

## Features
- Role-based API (FastAPI, JWT, bcrypt) that logs every record access
- Random Forest risk score with plain-English reasons
- SHA-256 hash chain in PostgreSQL, anchored to a Solidity contract on a local Hardhat chain
- Security officer dashboard

## Run
1. `pip install -r requirements.txt`, then fill `.env` (DATABASE_URL, JWT_SECRET, DEMO_PASSWORD)
2. `python ml/train_model.py`
3. In `contracts`: `npx hardhat compile` and `npx hardhat node`
4. `python -m backend.chain.anchor_cli deploy` then `anchor`
5. `uvicorn backend.app.main:app` and open http://127.0.0.1:8000

## Limits
Model results come from simulated data. The local blockchain resets when the node stops.
