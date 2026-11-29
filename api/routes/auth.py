from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from api.services.auth import AuthenticationConfigurationError, authenticate_user, create_access_token

router = APIRouter(prefix="/auth", tags=["authentication"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=1024)


@router.post("/login", responses={401: {"description": "Kimlik bilgileri hatalı."}, 503: {"description": "Auth yapılandırması eksik."}})
def login(request: LoginRequest):
    try:
        user = authenticate_user(request.username, request.password)
        if user is None:
            raise HTTPException(status_code=401, detail="Kullanıcı adı veya parola hatalı.")
        token, expires_in = create_access_token(user["username"], user["role"])
    except AuthenticationConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return {"access_token": token, "token_type": "bearer", "expires_in": expires_in, "role": user["role"]}
