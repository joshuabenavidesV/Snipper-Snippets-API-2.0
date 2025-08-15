import datetime
from fastapi import FastAPI, HTTPException, Query, Request
import json
from pydantic import BaseModel
from typing import Optional
import os,jwt
import bcrypt
from dotenv import load_dotenv
from cryptography.fernet import Fernet
from authMiddleware import require_jwt_token
from authlib.integrations.starlette_client import OAuth
from starlette.middleware.sessions import SessionMiddleware
from fastapi.responses import RedirectResponse
from fastapi.responses import HTMLResponse
from fastapi import Depends


load_dotenv()

app = FastAPI() 

app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("AUTH0_SECRET"),
    max_age=3600,  # 1 hour
)
oauth = OAuth()

oauth.register(
    "auth0",
    client_id=os.getenv("AUTH0_CLIENT_ID"),
    client_secret=os.getenv("AUTH0_CLIENT_SECRET"),
    client_kwargs={
        "scope": "openid profile email"
    },
    server_metadata_url=f"{os.getenv('AUTH0_BASE_URL')}/.well-known/openid-configuration"
)

FERNET_KEY = os.getenv("FERNET_KEY")
if not FERNET_KEY:
    raise ValueError("FERNET_KEY not found in .env file")

fernet = Fernet(FERNET_KEY.encode())

def decrypt_snippet(snippet):
    try:
        decrypted_code = fernet.decrypt(snippet["code"].encode()).decode()
    except Exception:
        decrypted_code = snippet["code"]  
    return {
        "id": snippet["id"],
        "language": snippet["language"],
        "code": decrypted_code
    }

def load_data():
    data_file = "data.json"
    if not os.path.exists(data_file):
        # First-time fallback to seed data
        seed_data = "seedData.json"
        with open(seed_data, "r") as file:
            return json.load(file)
    with open(data_file, "r") as file:
        return json.load(file)

def save_data(data):
    file_name = "data.json"
    with open(file_name, "w") as file:
        json.dump(data, file)

data = load_data()

class Snippet(BaseModel):
    language: str
    code: str

@app.get("/auth")
async def auth(request: Request):
    token = await oauth.auth0.authorize_access_token(request)  
    user = await oauth.auth0.userinfo(token=token)            
    request.session["user"] = {
        "name": user.get("name"),
        "email": user.get("email"),
    }
    return RedirectResponse(url="/")

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    user = request.session.get("user")
    if not user:
        # Automatically redirect to Auth0 login
        return await login(request)
    
    # User is authenticated, show success
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Login</title>
    </head>
    <body>
        <h1>Login Successful</h1>
        <p>Welcome, {user['name']}!</p>
        <p>Email: {user['email']}</p>
        <p><a href='/snippets'>View Snippets</a></p>
        <p><a href='/logout'>Logout</a></p>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)

@app.get("/login")
async def login(request: Request):
    redirect_uri = request.url_for("auth")
    return await oauth.auth0.authorize_redirect(request, redirect_uri)

@app.get("/logout")
async def logout(request: Request):
    request.session.pop("user", None)

    auth0_base_url = os.getenv("AUTH0_BASE_URL")
    client_id = os.getenv("AUTH0_CLIENT_ID")
    return_to = str(request.base_url)  # Use base_url to ensure it's absolute

    logout_url = f"{auth0_base_url}/v2/logout?client_id={client_id}&returnTo={return_to}"

    return RedirectResponse(logout_url)

def get_current_user(request: Request):
    user = request.session.get("user")
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user

@app.get("/snippets", response_model=list[Snippet])
async def get_all_snippets(
    request: Request,
    lang: Optional[str] = Query(None),
    user: dict = Depends(get_current_user)  
):
    data = load_data()
    if lang:
        return [
            decrypt_snippet(snippet)
            for snippet in data
            if snippet.get("language", "").lower() == lang.lower()
        ]
    return [decrypt_snippet(snippet) for snippet in data]

@app.get("/snippets/{snippet_id}", response_model=Snippet)
async def get_snippets_id(
    snippet_id: int,
    request: Request,
    user: dict = Depends(get_current_user)  
):
    data = load_data()
    for snippet in data:
        if snippet.get("id") == snippet_id:
            return decrypt_snippet(snippet)
    raise HTTPException(status_code=404, detail="Snippet not found")



# @app.get("/snippets")
# def get_all_snippets(lang: Optional[str] = Query(None)):
#     data = load_data()
#     if lang:
#         return [
#             decrypt_snippet(snippet)
#             for snippet in data
#             if snippet.get("language", "").lower() == lang.lower()
#         ]
#     return [decrypt_snippet(snippet) for snippet in data]
# def get_all_snippets(lang: Optional[str] = None):
#     data = load_data()
#     language = lang
#     if language is not None:
#         return [
#             decrypt_snippet(snippet)
#             for snippet in data
#             if snippet.get("language", "").lower() == lang.lower()
#         ]
#     return [decrypt_snippet(snippet) for snippet in data]

# @app.get("/snippets/{snippet_id}")
# def get_snippets_id(snippet_id: int):
#     data = load_data()
#     for snippet in data:
#         if snippet.get("id") == snippet_id:
#             return decrypt_snippet(snippet)
#     return {"error": "Snippet not found"}

# @app.post("/snippets")
# @require_jwt_token
# async def create_snippet(request: Request, snippet: Snippet):
#     data = load_data()
#     encrypted_code = fernet.encrypt(snippet.code.encode()).decode()  # decode to string for JSON
#     new_snippet = {
#         "id": len(data) + 1,
#         "language": snippet.language,
#         "code": encrypted_code,
#     }
#     data.append(new_snippet)
#     save_data(data)
#     return new_snippet

# class User(BaseModel):
#     email: str
#     password: str

# def hash_password(password: str) -> str:
#     salt = bcrypt.gensalt()
#     hashed = bcrypt.hashpw(password.encode(), salt)
#     return hashed.decode('utf-8')

# @app.post("/user")
# def create_user(user: User):
#     user_data = {
#         "email": user.email,
#         "password": hash_password(user.password)
#     }

#     # Load existing users if file exists, else empty list
#     if os.path.exists("users.json"):
#         with open("users.json", "r") as f:
#             users = json.load(f)
#     else:
#         users = []

#     users.append(user_data)

#     # Saves updated user list
#     with open("users.json", "w") as f:
#         json.dump(users, f)

#     return {"message": f"User {user.email} created successfully"}


# @app.post("/login")
# def login_user(user: User):
#     if not os.path.exists("users.json"):
#         raise HTTPException(status_code=404, detail="No users found")
#     with open("users.json", "r") as f:
#         users = json.load(f)

#     # Find user by email
#     db_user = next((u for u in users if u["email"] == user.email), None)
#     if not db_user:
#         raise HTTPException(status_code=404, detail="User not found")

#     if not bcrypt.checkpw(user.password.encode(), db_user["password"].encode()):
#         raise HTTPException(status_code=401, detail="Invalid password")

#     secret = os.getenv('JWT_SECRET')
#     if not secret:
#         raise HTTPException(status_code=500, detail="JWT_SECRET not set")

#     payload = {'email': user.email, "exp": datetime.datetime.now(tz=datetime.timezone.utc) + datetime.timedelta(hours=24)}
#     encoded_jwt = jwt.encode(payload, secret, algorithm="HS256")
#     return {"access_token": encoded_jwt, "token_type": "bearer"}








