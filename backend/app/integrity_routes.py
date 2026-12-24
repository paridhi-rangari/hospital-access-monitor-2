from fastapi import APIRouter, Depends, HTTPException

from backend.app.integrity import verify_chain
from backend.app.security import require_roles
from backend.chain.anchor_client import anchor_chain_head, verify_with_blockchain

router = APIRouter(prefix="/integrity", tags=["integrity"])
officer = require_roles("security_officer")


@router.get("/verify")
def database_check(user=Depends(officer)):
    return verify_chain()


@router.get("/blockchain")
def blockchain_check(user=Depends(officer)):
    return verify_with_blockchain()


@router.post("/anchor")
def anchor_now(user=Depends(officer)):
    try:
        return anchor_chain_head() or {"message": "Nothing new to anchor"}
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
