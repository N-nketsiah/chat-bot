# AI Chat Application

A professional FastAPI-based chat application powered by Ollama's llama3.1 (free, local LLM).

## Features

- ✨ Professional, clean UI with sidebar chat history
- 🤖 AI responses powered by Ollama (llama3.1)
- 💾 Chat history and persistence
- 📝 Auto-naming chats on first message
- ✏️ Edit and delete chats
- 📎 File attachments support
- 🔐 User authentication with JWT
- 🎨 Beautiful, responsive design
- ⚡ Real-time streaming responses

## Tech Stack

**Backend:**
- FastAPI (Python web framework)
- SQLAlchemy (ORM)
- SQLite (Database)
- Ollama (Local LLM)

**Frontend:**
- HTML5
- CSS3 (Modern design system)
- Vanilla JavaScript
- Font Awesome (Icons)

## Local Setup

### Prerequisites
- Python 3.9+
- Ollama installed and running (`brew install ollama` on macOS)
- pip/virtualenv

### Installation

1. Clone the repository
```bash
cd chatBot-main
```

2. Create and activate virtual environment
```bash
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

3. Install dependencies
```bash
pip install -r requirements.txt
```

4. Start Ollama service
```bash
ollama serve &
ollama pull llama3.1
```

5. Run the server
```bash
python3 -m uvicorn app.main:app --reload
```

6. Open http://localhost:8000 in your browser

## Deployment

### Deploy to Railway

1. Push your code to GitHub
2. Go to [railway.app](https://railway.app)
3. Create new project → Import from GitHub
4. Select your chatBot repository
5. Add environment variables:
   - `JWT_SECRET`: Generate a secure key
   - `DATABASE_URL`: `sqlite:///./app.db`
   - `OPENAI_API_KEY`: (optional, if using OpenAI)
   - `LLM_PROVIDER`: `ollama`
   - `OLLAMA_URL`: `http://localhost:11434`

6. Railway will automatically detect and deploy

### Deploy to Other Platforms

For Render, Heroku, or other platforms, ensure:
- Python 3.9+ runtime
- `Procfile` is configured correctly
- Environment variables are set
- SQLite database path is writable

## Usage

1. **Create Account**: Sign up with email and password (min 8 chars)
2. **Start Chatting**: Create a new chat or select an existing one
3. **Auto-naming**: Your first message auto-generates the chat title
4. **Rename**: Click the chat title to edit it
5. **Attach Files**: Use the attach button to add files
6. **Delete**: Hover over chats in sidebar to delete them
7. **Sign Out**: Click the logout button in sidebar

## API Endpoints

- `POST /auth/register` - Create account
- `POST /auth/login` - Sign in
- `GET /me` - Current user info
- `POST /chats` - Create chat
- `GET /chats` - List chats
- `GET /chats/{id}` - Get chat with messages
- `PATCH /chats/{id}` - Update chat title
- `DELETE /chats/{id}` - Delete chat
- `POST /chats/{id}/messages` - Send message
- `POST /chats/{id}/stream` - Stream message response
- `POST /files` - Upload file
- `GET /files` - List files
- `GET /files/{id}` - Download file

## Environment Variables

```
OPENAI_API_KEY=your_key_here
JWT_SECRET=your_secret_key
OPENAI_MODEL=gpt-4-mini
DATABASE_URL=sqlite:///./app.db
UPLOAD_DIR=uploads
MAX_UPLOAD_MB=10
ALLOWED_ORIGINS=http://localhost:8000,http://127.0.0.1:8000
RATE_LIMIT_AUTH=10/minute
RATE_LIMIT_CHAT=30/minute
PASSWORD_MIN_LEN=8
LLM_PROVIDER=ollama
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1
```

## Troubleshooting

**Can't connect to Ollama:**
- Ensure Ollama is running: `ollama serve`
- Check Ollama URL in .env matches your setup
- Try: `curl http://localhost:11434/api/tags`

**Database errors:**
- Delete `app.db` to reset database
- Ensure `uploads/` directory exists

**Auth not working:**
- Generate new JWT_SECRET
- Clear browser localStorage
- Check email/password requirements

## License

MIT License
