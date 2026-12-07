import jwt
from fastapi import HTTPException, status
from server.config.config import SECRET_KEY, TOKEN_LIFESPAN_HOURS, ALGORITHM, TOKEN_LIFESPAN_HOURS_FORGOT
from server.models.DTO.user_dto import UserDTO
from server.repositories.user_repository import UserRepository
from server.models.enum.user_type import UserType
from datetime import datetime, timedelta, timezone

SET_PASSWORD = "set_password"

def generate_token(user: UserDTO) -> str:
    payload = {
        "sub": user.email,
        "role": user.role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=TOKEN_LIFESPAN_HOURS)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

async def process_token(auth_header: str, allowed_roles: list[UserType] = []):
    token = extract_bearer_token(auth_header)
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email = payload.get("sub")
        role = payload.get("role")

        # the token of the password change opens only that page, not the rest of the site
        if not email or payload.get("purpose"):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

        user_repo = UserRepository()
        user_dao = await user_repo.get_user_by_email(email)

        if not user_dao:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

        if allowed_roles and user_dao.role not in allowed_roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient rights")

        return user_dao

    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except jwt.InvalidTokenError:
        # the decoding error stays inside the server, it only tells an attacker what to try next
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

def generate_token_forgot_password(mail:str)->str:
    payload={
        "sub":mail,
        "purpose":SET_PASSWORD,
        "exp": datetime.now(timezone.utc)+timedelta(hours=TOKEN_LIFESPAN_HOURS_FORGOT)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

async def process_token_forgot_password(auth_header: str):
    token = extract_bearer_token(auth_header)
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email = payload.get("sub")

        # only the token made for the password change, not the one of a normal login
        if not email or payload.get("purpose") != SET_PASSWORD:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

        user_repo = UserRepository()
        user_dao = await user_repo.get_user_by_email(email)

        if not user_dao:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

        # a new account (first_login) or a recovery asked and not cancelled by a normal login (must_change_password)
        if not (user_dao.first_login or user_dao.must_change_password):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient rights")

        return user_dao

    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except jwt.InvalidTokenError:
        # the decoding error stays inside the server, it only tells an attacker what to try next
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    
def extract_bearer_token(auth_header: str) -> str:
    if not auth_header:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No token provided")

    parts = auth_header.split(" ")
    if len(parts) != 2 or parts[0] != "Bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token format")

    return parts[1]
