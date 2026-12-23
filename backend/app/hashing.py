import hashlib

GENESIS = "0" * 64


def compute_hash(prev_hash, log_id, staff_id, patient_id, action,
                 accessed_at, ip_address, is_emergency):
    """Fingerprint of one log row, linked to the previous row's fingerprint."""
    payload = "|".join(str(x) for x in [prev_hash, log_id, staff_id, patient_id,
                                        action, accessed_at, ip_address, is_emergency])
    return hashlib.sha256(payload.encode()).hexdigest()