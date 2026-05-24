from pydantic import BaseModel
from typing import Optional


# ── Auth ──────────────────────────────────────────────────────────────────────

class UserLogin(BaseModel):
    username: str
    password: str


class UserInDB(BaseModel):
    username: str
    hashed_password: str
    totp_secret: str
    mfa_enabled: bool = False


class Token(BaseModel):
    access_token: str
    token_type: str
    mfa_required: bool = False


class MFAVerify(BaseModel):
    code: str


class MFASetup(BaseModel):
    secret: str
    qr_code: str
    provisioning_uri: str


# ── Anomaly ───────────────────────────────────────────────────────────────────

class LoginAttempt(BaseModel):
    ip: Optional[str] = None
    username: Optional[str] = None
    hour: Optional[int] = None
    minute: Optional[int] = None
    day_of_week: Optional[int] = None
    geo_anomaly_score: Optional[float] = 0.1

    model_config = {
        "json_schema_extra": {
            "example": {
                "ip": "192.168.1.44",
                "username": "admin",
                "hour": 3,
                "minute": 22,
                "day_of_week": 6,
                "geo_anomaly_score": 0.85,
            }
        }
    }


class AnomalyDetail(BaseModel):
    model: str
    risk_score: float
    is_anomaly: bool


class AnomalyReport(BaseModel):
    ip: str
    username: str
    decision: str          # OK | ALERT | BLOCKED
    reason: str
    global_risk: float
    details: list[AnomalyDetail]
    timestamp: str
