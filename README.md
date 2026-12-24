<div align="center">

# 🌸 Hospital Patient Record Access Monitor

**Patient privacy, protected.** Catches suspicious access to patient records and exposes tampering with the audit trail.

![Python](https://img.shields.io/badge/Python-3.13-ec4899) ![FastAPI](https://img.shields.io/badge/FastAPI-API-db2777) ![scikit-learn](https://img.shields.io/badge/scikit--learn-Random%20Forest-c084fc) ![Solidity](https://img.shields.io/badge/Solidity-Hardhat-be185d)

![Dashboard](docs/dashboard.png)

*Screenshot with sample data.*

</div>

## The problem
Hospital staff can open records they have no reason to see. This project records every access, flags the unusual ones and makes secret edits to the log detectable.

## How it works
```mermaid
flowchart LR
  A[Staff opens a record] --> B[FastAPI logs it]
  B --> C[(PostgreSQL hash chain)]
  B --> D[Random Forest risk score]
  D --> E[Alert on dashboard]
  C --> F[Hash anchored on a smart contract]
```

## Features
- Role-based login (JWT, bcrypt)
- Risk score with a plain-English reason
- SHA-256 hash chain anchored to a Solidity contract
- Security officer dashboard with alert review
- Tamper demo: rewrite the database and watch verification fail

## Run it
1. `pip install -r requirements.txt` and fill `.env` (`DATABASE_URL`, `JWT_SECRET`, `DEMO_PASSWORD`)
2. New database only: `python backend/db/init_db.py`, `python ml/generate_data.py`, `python backend/db/load_data.py`, `python backend/db/migrate.py`, `python backend/db/seed_auth.py`
3. `python ml/train_model.py`, then `python ml/score_logs.py`
4. In `contracts`: `npm install`, `npx hardhat compile`, `npx hardhat node`
5. `python -m backend.chain.anchor_cli deploy`, then `anchor`
6. `uvicorn backend.app.main:app` and open http://127.0.0.1:8000

## Limitations
All data is synthetic, so model results do not show real-world accuracy. The blockchain is a local test chain that resets when stopped.
