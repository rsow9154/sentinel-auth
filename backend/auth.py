from fastapi import APIRouter, HTTPException, Depends, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from datetime import datetime, timedelta
import pyotp
import qrcode
import io
import base64
from models import UserLogin, Token, MFASetup, MFAVerify, UserInDB

SECRET_KEY = "sentinel-auth-secret-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")
router = APIRouter()

# Faux DB en mémoire (remplace par PostgreSQL en prod)
fake_users_db: dict[str, UserInDB] = {
    "admin": UserInDB(
        username="admin",
        hashed_password=pwd_context.hash("admin123"),
        totp_secret=pyotp.random_base32(),
        mfa_enabled=True,
    )
}


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def get_user(username: str) -> UserInDB | None:
    return fake_users_db.get(username)


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=15))
    to_encode.update({"exp": expire, "iat": datetime.utcnow()})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide ou expiré",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(token: str = Depends(oauth2_scheme)) -> UserInDB:
    payload = decode_token(token)
    username = payload.get("sub")
    if not username:
        raise HTTPException(status_code=401, detail="Token invalide")
    user = get_user(username)
    if not user:
        raise HTTPException(status_code=401, detail="Utilisateur introuvable")
    return user


@router.post("/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    user = get_user(form_data.username)
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiants incorrects",
        )
    # Si MFA activé, retourner un token temporaire (step 1)
    if user.mfa_enabled:
        temp_token = create_access_token(
            {"sub": user.username, "mfa_required": True},
            expires_delta=timedelta(minutes=5),
        )
        return Token(access_token=temp_token, token_type="bearer", mfa_required=True)

    access_token = create_access_token(
        {"sub": user.username},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    return Token(access_token=access_token, token_type="bearer", mfa_required=False)


@router.post("/mfa/verify", response_model=Token)
async def verify_mfa(body: MFAVerify, current_user: UserInDB = Depends(get_current_user)):
    totp = pyotp.TOTP(current_user.totp_secret)
    if not totp.verify(body.code, valid_window=1):
        raise HTTPException(status_code=401, detail="Code TOTP invalide")

    access_token = create_access_token(
        {"sub": current_user.username, "mfa_verified": True},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    return Token(access_token=access_token, token_type="bearer", mfa_required=False)


@router.post("/mfa/setup", response_model=MFASetup)
async def setup_mfa(current_user: UserInDB = Depends(get_current_user)):
    secret = pyotp.random_base32()
    fake_users_db[current_user.username].totp_secret = secret
    fake_users_db[current_user.username].mfa_enabled = True

    totp = pyotp.TOTP(secret)
    provisioning_uri = totp.provisioning_uri(
        name=current_user.username,
        issuer_name="SENTINEL-AUTH"
    )

    # Générer QR code en base64
    qr = qrcode.make(provisioning_uri)
    buf = io.BytesIO()
    qr.save(buf, format="PNG")
    qr_b64 = base64.b64encode(buf.getvalue()).decode()

    return MFASetup(secret=secret, qr_code=qr_b64, provisioning_uri=provisioning_uri)


@router.get("/me")
async def me(current_user: UserInDB = Depends(get_current_user)):
    return {"username": current_user.username, "mfa_enabled": current_user.mfa_enabled}


@router.post("/register")
async def register(user: UserLogin):
    if user.username in fake_users_db:
        raise HTTPException(status_code=400, detail="Utilisateur déjà existant")
    fake_users_db[user.username] = UserInDB(
        username=user.username,
        hashed_password=pwd_context.hash(user.password),
        totp_secret=pyotp.random_base32(),
        mfa_enabled=False,
    )
    return {"message": f"Utilisateur '{user.username}' créé avec succès"}
