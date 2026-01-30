from datetime import timedelta
from typing import Generator, List, Optional, Iterable
from fastapi import Depends, FastAPI, HTTPException, UploadFile, File, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from app.auth import create_access_token, get_current_user, hash_password, verify_password
from app.db import Base, engine, get_db
from app.models import Chat, File as StoredFile, Message, User
from app.llm_client import create_chat_completion, stream_chat_completion
from app.schemas import (
    ChatCreate,
    ChatOut,
    ChatWithMessages,
    FileOut,
    MessageCreate,
    MessageOut,
    TokenOut,
    UserCreate,
    UserOut,
)
from app.settings import settings
from app.storage import save_upload, ensure_upload_dir
import os

limiter = Limiter(key_func=get_remote_address)
app = FastAPI(title="chatBot", version="0.2.0")
app.state.limiter = limiter

app.add_middleware(SlowAPIMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.exception_handler(RateLimitExceeded)
def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})


@app.on_event("startup")
def startup() -> None:
    Base.metadata.create_all(bind=engine)
    ensure_upload_dir()


@app.get("/")
def index() -> FileResponse:
    return FileResponse("static/index.html")


@app.post("/auth/register", response_model=UserOut)
@limiter.limit(settings.rate_limit_auth)
def register(request: Request, payload: UserCreate, db: Session = Depends(get_db)) -> User:
    if len(payload.password) < settings.password_min_len:
        raise HTTPException(status_code=400, detail="Password too short")
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(email=payload.email, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.post("/auth/login", response_model=TokenOut)
@limiter.limit(settings.rate_limit_auth)
def login(request: Request, payload: UserCreate, db: Session = Depends(get_db)) -> TokenOut:
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token(
        {"sub": str(user.id)},
        expires_delta=timedelta(minutes=settings.access_token_exp_minutes),
    )
    return TokenOut(access_token=token)


@app.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user


@app.post("/chats", response_model=ChatOut)
@limiter.limit(settings.rate_limit_chat)
def create_chat(
    request: Request,
    payload: ChatCreate,
    db: Session = Depends(get_db),
) -> Chat:
    title = payload.title or "New chat"
    chat = Chat(user_id=1, title=title)
    db.add(chat)
    db.commit()
    db.refresh(chat)
    return chat


@app.get("/chats", response_model=List[ChatOut])
@limiter.limit(settings.rate_limit_chat)
def list_chats(
    request: Request,
    db: Session = Depends(get_db),
) -> List[Chat]:
    return db.query(Chat).filter(Chat.user_id == 1).order_by(Chat.created_at.desc()).all()


@app.get("/chats/{chat_id}", response_model=ChatWithMessages)
@limiter.limit(settings.rate_limit_chat)
def get_chat(
    request: Request,
    chat_id: int,
    db: Session = Depends(get_db),
) -> Chat:
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == 1).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    return chat


@app.delete("/chats/{chat_id}")
@limiter.limit(settings.rate_limit_chat)
def delete_chat(
    request: Request,
    chat_id: int,
    db: Session = Depends(get_db),
) -> dict:
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == 1).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    
    # Delete all messages in the chat
    db.query(Message).filter(Message.chat_id == chat_id).delete()
    
    # Delete the chat
    db.delete(chat)
    db.commit()
    return {"message": "Chat deleted successfully"}


@app.patch("/chats/{chat_id}", response_model=ChatOut)
@limiter.limit(settings.rate_limit_chat)
def update_chat(
    request: Request,
    chat_id: int,
    payload: ChatCreate,
    db: Session = Depends(get_db),
) -> Chat:
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == 1).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    
    if payload.title:
        chat.title = payload.title
        db.commit()
        db.refresh(chat)
    
    return chat


def build_llm_input(chat: Chat, message: str, file_texts: List[str]) -> list:
    messages = [{"role": "system", "content": "You are a helpful assistant."}]
    for item in chat.messages:
        messages.append({"role": item.role, "content": item.content})
    if file_texts:
        file_blob = "\n\n".join(file_texts)
        messages.append({"role": "user", "content": f"Attached files:\n{file_blob}"})
    messages.append({"role": "user", "content": message})
    return messages



def get_file_texts(db: Session, user_id: int, file_ids: Optional[List[int]]) -> List[str]:
    if not file_ids:
        return []
    files = (
        db.query(StoredFile)
        .filter(StoredFile.user_id == user_id, StoredFile.id.in_(file_ids))
        .all()
    )
    texts = []
    for stored in files:
        if stored.text_content:
            texts.append(f"[{stored.original_name}]\n{stored.text_content}")
        else:
            texts.append(f"[{stored.original_name}] (no text extracted)")
    return texts


@app.post("/chats/{chat_id}/messages", response_model=MessageOut)
def send_message(
    request: Request,
    chat_id: int,
    payload: MessageCreate,
    db: Session = Depends(get_db),
) -> Message:
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == 1).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")

    user_msg = Message(chat_id=chat.id, role="user", content=payload.message)
    db.add(user_msg)
    db.commit()
    db.refresh(user_msg)

    file_texts = get_file_texts(db, 1, payload.file_ids)
    input_messages = build_llm_input(chat, payload.message, file_texts)

    assistant_text = create_chat_completion(input_messages)

    assistant_msg = Message(chat_id=chat.id, role="assistant", content=assistant_text)
    db.add(assistant_msg)
    if chat.title == "New chat":
        chat.title = payload.message[:40]
    db.commit()
    db.refresh(assistant_msg)
    return assistant_msg


@app.post("/chats/{chat_id}/stream")
@limiter.limit(settings.rate_limit_chat)
def stream_message(
    request: Request,
    chat_id: int,
    payload: MessageCreate,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == 1).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")

    user_msg = Message(chat_id=chat.id, role="user", content=payload.message)
    db.add(user_msg)
    db.commit()

    file_texts = get_file_texts(db, 1, payload.file_ids)
    input_messages = build_llm_input(chat, payload.message, file_texts)
    
    def event_stream() -> Generator[str, None, None]:
        assistant_chunks: list[str] = []
        try:
            for delta in stream_chat_completion(input_messages):
                assistant_chunks.append(delta)
                yield f"data: {delta}\n\n"
            assistant_text = "".join(assistant_chunks).strip()
            if assistant_text:
                assistant_msg = Message(chat_id=chat.id, role="assistant", content=assistant_text)
                db.add(assistant_msg)
                if chat.title == "New chat":
                    chat.title = payload.message[:40]
                db.commit()
            yield "event: done\ndata: [DONE]\n\n"
        except Exception as exc:
            yield f"event: error\ndata: {str(exc)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.post("/files", response_model=FileOut)
@limiter.limit(settings.rate_limit_chat)
def upload_file(
    request: Request,
    upload: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> StoredFile:
    try:
        original_name, stored_name, size, text_content = save_upload(upload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    stored = StoredFile(
        user_id=user.id,
        original_name=original_name,
        stored_name=stored_name,
        mime_type=upload.content_type or "application/octet-stream",
        size=size,
        text_content=text_content,
    )
    db.add(stored)
    db.commit()
    db.refresh(stored)
    return stored


@app.get("/files", response_model=List[FileOut])
@limiter.limit(settings.rate_limit_chat)
def list_files(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> List[StoredFile]:
    return db.query(StoredFile).filter(StoredFile.user_id == user.id).order_by(StoredFile.created_at.desc()).all()


@app.get("/files/{file_id}")
@limiter.limit(settings.rate_limit_chat)
def download_file(
    request: Request,
    file_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FileResponse:
    stored = db.query(StoredFile).filter(StoredFile.id == file_id, StoredFile.user_id == user.id).first()
    if not stored:
        raise HTTPException(status_code=404, detail="File not found")
    path = f"{settings.upload_dir}/{stored.stored_name}"
    return FileResponse(path, filename=stored.original_name, media_type=stored.mime_type)
