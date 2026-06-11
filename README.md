# ⚡ NEXUS Desktop v2.0

A **native desktop app** — no browser, no server, no internet required for system control.

---

## 🚀 Quick Start (3 steps)

### 1. Run setup
Double-click **`SETUP.bat`**
- Creates a virtual environment
- Installs dependencies
- Opens `.env` for your API key

### 2. Add your Gemini API key (optional but recommended)
In `.env`, replace the placeholder:
```
GEMINI_API_KEY=your_key_here
```
Get a **free key** at: https://aistudio.google.com/

> **No key? No problem.** If you have [Ollama](https://ollama.com) installed with any model, NEXUS will use it automatically as an offline fallback.

### 3. Launch
Double-click **`NEXUS.bat`** — a native desktop window opens instantly.

### Optional: Create a Desktop shortcut
```bash
.venv\Scripts\python.exe create_shortcut.py
```
Then double-click the NEXUS icon on your Desktop anytime.

---

## 🧠 AI Brain

| Mode | When Used | Requirements |
|------|-----------|--------------|
| **Gemini 2.5 Flash** | Primary (online) | GEMINI_API_KEY in .env |
| **Ollama (local)** | Fallback (offline) | [Ollama](https://ollama.com) + a model |

**For full offline use:**
1. Install Ollama: https://ollama.com/download
2. Run: `ollama pull mistral` (or llama3, qwen2.5, etc.)
3. NEXUS will detect and use it automatically

---

## ✨ What's New in v2.0

- ✅ **Native window** — no browser tab, no address bar
- ✅ **No local server** — direct Python API bridge
- ✅ **Offline capable** — Ollama fallback for zero-internet use
- ✅ **Dual AI** — Gemini online + Ollama offline, auto-switches
- ✅ **Desktop shortcut** — one click to launch

---

## 💬 Example Commands

```
Show me the files on my Desktop
How much storage do I have?
Open VS Code
Find all PDF files in my Documents
What processes are using the most memory?
Take a screenshot
What's in my clipboard?
Search the web for Python tutorials
Create a file called notes.txt on my Desktop
How large is my Downloads folder?
Close Notepad
```

---

## 🏗️ Architecture

```
nexus_desktop/
├── nexus.py              ← Entry point (pywebview window)
├── api_bridge.py         ← Python ↔ JavaScript bridge
├── brain.py              ← Gemini + Ollama AI (dual brain)
├── tools/                ← All system tools (same as v1)
├── static/index.html     ← Desktop UI (renders in native window)
├── NEXUS.bat             ← Launch script
├── SETUP.bat             ← First-time setup
├── create_shortcut.py    ← Desktop shortcut creator
├── requirements.txt
└── .env                  ← API keys
```
