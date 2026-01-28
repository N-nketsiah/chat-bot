// DOM Elements
const statusEl = document.getElementById("user-status");
const messagesEl = document.getElementById("messages");
const attachmentsEl = document.getElementById("attachments");
const chatListEl = document.getElementById("chat-list");
const chatTitleEl = document.getElementById("chat-title");
const authSection = document.getElementById("auth-section");
const chatSection = document.getElementById("chat-section");
const logoutBtn = document.getElementById("logout-btn");
const userNameEl = document.getElementById("user-name");
const userAvatarEl = document.getElementById("user-avatar");

const loginEmail = document.getElementById("login-email");
const loginPassword = document.getElementById("login-password");
const registerEmail = document.getElementById("register-email");
const registerPassword = document.getElementById("register-password");

const loginBtn = document.getElementById("login-btn");
const registerBtn = document.getElementById("register-btn");
const sendBtn = document.getElementById("send-btn");
const newChatBtn = document.getElementById("new-chat-btn");
const fileInput = document.getElementById("file-input");
const messageInput = document.getElementById("message-input");

let token = localStorage.getItem("token") || "";
let currentUserEmail = "";
let chatId = null;
let attachedFiles = [];
let chats = [];

function setAuthState(isAuthed, email = "") {
  authSection.classList.toggle("hidden", isAuthed);
  chatSection.classList.toggle("hidden", !isAuthed);
  logoutBtn.style.display = isAuthed ? "flex" : "none";
  
  if (isAuthed) {
    currentUserEmail = email;
    const initial = email.charAt(0).toUpperCase();
    userAvatarEl.textContent = initial;
    userNameEl.textContent = email.split("@")[0];
    statusEl.textContent = "Signed in";
  } else {
    userNameEl.textContent = "Guest";
    userAvatarEl.textContent = "A";
    statusEl.textContent = "Guest mode";
  }
}

function authHeaders() {
  return token ? { Authorization: `Bearer ${token}` } : {};
}

function appendMessage(role, text) {
  const div = document.createElement("div");
  div.className = `message ${role}`;
  div.textContent = text;
  messagesEl.appendChild(div);
  messagesEl.parentElement.scrollTop = messagesEl.parentElement.scrollHeight;
  return div;
}

function renderAttachments() {
  attachmentsEl.innerHTML = "";
  attachedFiles.forEach((file) => {
    const tag = document.createElement("div");
    tag.className = "attachment";
    tag.innerHTML = `<i class="fas fa-file"></i> ${file.original_name || `File ${file.id}`}`;
    attachmentsEl.appendChild(tag);
  });
}

function renderChats() {
  chatListEl.innerHTML = "";
  chats.forEach((chat) => {
    const item = document.createElement("div");
    item.className = "chat-item" + (chat.id === chatId ? " active" : "");
    
    const titleSpan = document.createElement("span");
    titleSpan.textContent = chat.title || "Untitled";
    titleSpan.style.flex = "1";
    titleSpan.style.cursor = "pointer";
    titleSpan.addEventListener("click", () => loadChat(chat.id));
    
    const deleteBtn = document.createElement("button");
    deleteBtn.className = "chat-delete-btn";
    deleteBtn.innerHTML = '<i class="fas fa-trash"></i>';
    deleteBtn.title = "Delete chat";
    deleteBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      deleteChat(chat.id);
    });
    
    item.appendChild(titleSpan);
    item.appendChild(deleteBtn);
    chatListEl.appendChild(item);
  });
}

async function fetchMe() {
  const res = await fetch("/me", { headers: { ...authHeaders() } });
  if (!res.ok) {
    token = "";
    localStorage.removeItem("token");
    setAuthState(false);
    return null;
  }
  const data = await res.json();
  setAuthState(true, data.email);
  return data;
}

async function register() {
  const email = registerEmail.value.trim();
  const password = registerPassword.value.trim();
  if (!email || !password) {
    alert("Please fill in all fields");
    return;
  }
  if (password.length < 8) {
    alert("Password must be at least 8 characters.");
    return;
  }
  const res = await fetch("/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    let detail = `Registration failed (status ${res.status})`;
    try {
      const text = await res.text();
      if (text) {
        try {
          const data = JSON.parse(text);
          if (data && data.detail) {
            detail = Array.isArray(data.detail)
              ? data.detail.map((d) => d.msg || d.detail || JSON.stringify(d)).join(", ")
              : data.detail;
          } else {
            detail = text;
          }
        } catch (parseErr) {
          detail = text;
        }
      }
    } catch (err) {
      // ignore
    }
    alert(detail);
    return;
  }
  alert("Account created! You can now sign in.");
  registerEmail.value = "";
  registerPassword.value = "";
}

async function login() {
  const email = loginEmail.value.trim();
  const password = loginPassword.value.trim();
  if (!email || !password) {
    alert("Please enter email and password");
    return;
  }
  const res = await fetch("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    alert("Login failed. Invalid email or password.");
    return;
  }
  const data = await res.json();
  token = data.access_token;
  localStorage.setItem("token", token);
  setAuthState(true, email);
  loginEmail.value = "";
  loginPassword.value = "";
  await loadChats();
}

async function loadChats() {
  if (!token) return;
  const res = await fetch("/chats", { headers: { ...authHeaders() } });
  if (!res.ok) return;
  chats = await res.json();
  renderChats();
  if (!chatId && chats.length) {
    await loadChat(chats[0].id);
  }
}

async function loadChat(id) {
  chatId = id;
  renderChats();
  const res = await fetch(`/chats/${id}`, { headers: { ...authHeaders() } });
  if (!res.ok) return;
  const chat = await res.json();
  chatTitleEl.textContent = chat.title || "Chat";
  messagesEl.innerHTML = "";
  chat.messages.forEach((msg) => appendMessage(msg.role, msg.content));
}

async function createChat() {
  if (!token) {
    alert("Please log in first.");
    return;
  }
  const res = await fetch("/chats", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ title: "New Chat" }),
  });
  if (!res.ok) {
    alert("Failed to create chat");
    return null;
  }
  const data = await res.json();
  chatId = data.id;
  await loadChats();
  messagesEl.innerHTML = "";
  chatTitleEl.textContent = data.title;
  attachedFiles = [];
  renderAttachments();
  messageInput.value = "";
  return chatId;
}

async function deleteChat(id) {
  if (!confirm("Are you sure you want to delete this chat?")) {
    return;
  }
  
  const res = await fetch(`/chats/${id}`, {
    method: "DELETE",
    headers: { ...authHeaders() },
  });
  
  if (!res.ok) {
    alert("Failed to delete chat");
    return;
  }
  
  if (chatId === id) {
    chatId = null;
    messagesEl.innerHTML = "";
    chatTitleEl.textContent = "New Chat";
    messageInput.value = "";
    attachedFiles = [];
    renderAttachments();
  }
  
  await loadChats();
}

async function updateChatTitle(id, newTitle) {
  if (!newTitle.trim()) return;
  
  const res = await fetch(`/chats/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ title: newTitle.trim() }),
  });
  
  if (!res.ok) {
    alert("Failed to update chat title");
    return;
  }
  
  const data = await res.json();
  if (chatId === id) {
    chatTitleEl.textContent = data.title;
  }
  await loadChats();
}

function makeChartTitleEditable() {
  const currentTitle = chatTitleEl.textContent;
  
  const input = document.createElement("input");
  input.type = "text";
  input.value = currentTitle;
  input.className = "chat-title-input";
  input.style.fontSize = "1.3rem";
  input.style.fontWeight = "600";
  input.style.color = "var(--text-primary)";
  input.style.border = "1px solid var(--accent-color)";
  input.style.borderRadius = "6px";
  input.style.padding = "0.5rem";
  input.style.fontFamily = "inherit";
  
  chatTitleEl.replaceWith(input);
  input.focus();
  input.select();
  
  const saveTitle = async () => {
    const newTitle = input.value.trim();
    if (newTitle && newTitle !== currentTitle && chatId) {
      await updateChatTitle(chatId, newTitle);
    }
    await loadChats();
  };
  
  input.addEventListener("blur", saveTitle);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      saveTitle();
    } else if (e.key === "Escape") {
      const titleEl = document.createElement("h2");
      titleEl.id = "chat-title";
      titleEl.textContent = currentTitle;
      titleEl.style.cursor = "pointer";
      titleEl.title = "Click to rename";
      titleEl.addEventListener("click", makeChartTitleEditable);
      input.replaceWith(titleEl);
    }
  });
}

async function ensureChat() {
  if (chatId) return chatId;
  return createChat();
}

async function uploadFile() {
  if (!fileInput.files.length) return;
  const formData = new FormData();
  formData.append("upload", fileInput.files[0]);
  const res = await fetch("/files", {
    method: "POST",
    headers: { ...authHeaders() },
    body: formData,
  });
  if (!res.ok) {
    alert("Upload failed");
    return;
  }
  const data = await res.json();
  attachedFiles.push(data);
  renderAttachments();
  fileInput.value = "";
}

async function sendMessageFallback(id, text, assistantEl) {
  const res = await fetch(`/chats/${id}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ message: text, file_ids: attachedFiles.map((f) => f.id) }),
  });
  if (!res.ok) {
    const detail = await res.text();
    assistantEl.textContent = detail || "Request failed.";
    return;
  }
  const data = await res.json();
  assistantEl.textContent = data.content || "(empty)";
}

async function sendMessage() {
  const text = messageInput.value.trim();
  if (!text) return;
  if (!token) {
    alert("Please log in first.");
    return;
  }
  const id = await ensureChat();
  if (!id) return;

  // Auto-name chat on first message if it's still "New Chat"
  if (chatId && chats.find(c => c.id === chatId)?.title === "New Chat") {
    const autoTitle = text.substring(0, 50);
    await updateChatTitle(chatId, autoTitle);
    await loadChats();
  }

  appendMessage("user", text);
  messageInput.value = "";
  messageInput.style.height = "auto";

  const assistantEl = appendMessage("assistant", "Thinking...");

  const res = await fetch(`/chats/${id}/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream", ...authHeaders() },
    body: JSON.stringify({ message: text, file_ids: attachedFiles.map((f) => f.id) }),
  });

  if (!res.ok || !res.body) {
    const detail = await res.text();
    if (detail) {
      assistantEl.textContent = detail;
    } else {
      assistantEl.textContent = "Error: Unable to get response";
    }
    await sendMessageFallback(id, text, assistantEl);
    return;
  }

  attachedFiles = [];
  renderAttachments();

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  assistantEl.textContent = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() || "";
    for (const part of parts) {
      const line = part.split("\n").find((l) => l.startsWith("data: "));
      const event = part.split("\n").find((l) => l.startsWith("event: "));
      if (!line) continue;
      const chunk = line.replace("data: ", "");
      if (event && event.includes("error")) {
        assistantEl.textContent += `\n[Error] ${chunk}`;
        continue;
      }
      if (chunk === "[DONE]") continue;
      assistantEl.textContent += chunk;
      messagesEl.parentElement.scrollTop = messagesEl.parentElement.scrollHeight;
    }
  }

  await loadChats();
}

function logout() {
  token = "";
  chatId = null;
  chats = [];
  attachedFiles = [];
  localStorage.removeItem("token");
  messagesEl.innerHTML = "";
  chatListEl.innerHTML = "";
  attachmentsEl.innerHTML = "";
  chatTitleEl.textContent = "New Chat";
  messageInput.value = "";
  setAuthState(false);
}

// Auto-resize textarea
messageInput.addEventListener("input", () => {
  messageInput.style.height = "auto";
  messageInput.style.height = Math.min(messageInput.scrollHeight, 150) + "px";
});

// Send on Enter, new line on Shift+Enter
messageInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
});

// Make chat title editable
chatTitleEl.addEventListener("click", makeChartTitleEditable);

// Event listeners
loginBtn.addEventListener("click", login);
registerBtn.addEventListener("click", register);
sendBtn.addEventListener("click", sendMessage);
newChatBtn.addEventListener("click", createChat);
logoutBtn.addEventListener("click", logout);
fileInput.addEventListener("change", uploadFile);

// Initialize
if (token) {
  fetchMe().then(loadChats);
} else {
  setAuthState(false);
}
