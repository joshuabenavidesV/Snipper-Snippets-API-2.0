from fastapi import Request, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from functools import wraps
import os
import jwt

bearer_scheme = HTTPBearer(auto_error=False)  # ✅ Disable auto exception

def require_jwt_token(func):
    @wraps(func)
    async def wrapper(*args, **kwargs):
        request: Request = kwargs.get("request") or next((arg for arg in args if isinstance(arg, Request)), None)
        if not request:
         raise HTTPException(status_code=500, detail="Request object not found")

        credentials: HTTPAuthorizationCredentials = await bearer_scheme(request)
        if not credentials or credentials.scheme.lower() != "bearer":
         raise HTTPException(status_code=403, detail="Invalid authentication credentials")

        token = credentials.credentials
    

        secret = os.getenv("JWT_SECRET")
        if not secret:
            raise HTTPException(status_code=500, detail="JWT_SECRET not set")

        try:
            payload = jwt.decode(token, secret, algorithms=["HS256"])
            request.state.user = payload
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Token expired")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=401, detail="Invalid token")

        return await func(*args, **kwargs)

    return wrapper