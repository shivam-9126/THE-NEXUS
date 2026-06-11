"""
brain.py — NEXUS Brain v4.2
- Gemini 2.5 Flash (primary, fixed pydantic issue by using REST API directly)
- qwen2.5:0.5b Ollama fallback (tiny, fast, fits in 2GB RAM)
- Lazy loading — imports only when first needed
"""
import os, json
from dotenv import load_dotenv
load_dotenv()

from tools.file_tools    import file_list, file_read, file_write, file_move, file_copy, file_delete, file_search
from tools.storage_tools import storage_info, storage_large_files, folder_size
from tools.app_tools     import open_app, close_app, list_processes, open_document
from tools.system_tools  import system_info, run_command, clipboard_get, clipboard_set, screenshot
from tools.web_tools     import web_search

TOOL_FUNCTIONS = {
    "file_list": file_list, "file_read": file_read, "file_write": file_write,
    "file_move": file_move, "file_copy": file_copy, "file_delete": file_delete,
    "file_search": file_search, "storage_info": storage_info,
    "storage_large_files": storage_large_files, "folder_size": folder_size,
    "open_app": open_app, "close_app": close_app, "list_processes": list_processes,
    "open_document": open_document, "system_info": system_info,
    "run_command": run_command, "clipboard_get": clipboard_get,
    "clipboard_set": clipboard_set, "screenshot": screenshot, "web_search": web_search,
}

TOOL_DECLARATIONS = [
    {"name": "file_list",   "description": "List files in a directory.",          "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "file_read",   "description": "Read a text file.",                   "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "file_write",  "description": "Write content to a file.",            "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}},
    {"name": "file_move",   "description": "Move or rename a file.",              "parameters": {"type": "object", "properties": {"source": {"type": "string"}, "destination": {"type": "string"}}, "required": ["source", "destination"]}},
    {"name": "file_copy",   "description": "Copy a file.",                        "parameters": {"type": "object", "properties": {"source": {"type": "string"}, "destination": {"type": "string"}}, "required": ["source", "destination"]}},
    {"name": "file_delete", "description": "Delete a file (Recycle Bin).",        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "file_search", "description": "Search for files by pattern.",        "parameters": {"type": "object", "properties": {"directory": {"type": "string"}, "pattern": {"type": "string"}}, "required": ["directory", "pattern"]}},
    {"name": "storage_info","description": "Get disk usage for all drives.",      "parameters": {"type": "object", "properties": {}}},
    {"name": "storage_large_files", "description": "Find largest files.",         "parameters": {"type": "object", "properties": {"directory": {"type": "string"}}, "required": ["directory"]}},
    {"name": "folder_size", "description": "Get total size of a folder.",         "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "open_app",    "description": "Launch an application by name.",      "parameters": {"type": "object", "properties": {"app_name": {"type": "string"}}, "required": ["app_name"]}},
    {"name": "close_app",   "description": "Close a running application.",        "parameters": {"type": "object", "properties": {"process_name": {"type": "string"}}, "required": ["process_name"]}},
    {"name": "list_processes","description":"List running processes.",            "parameters": {"type": "object", "properties": {"sort_by": {"type": "string"}, "top_n": {"type": "integer"}}}},
    {"name": "open_document","description": "Open a file with default program.",  "parameters": {"type": "object", "properties": {"file_path": {"type": "string"}}, "required": ["file_path"]}},
    {"name": "system_info", "description": "Get CPU/RAM/OS info.",                "parameters": {"type": "object", "properties": {}}},
    {"name": "run_command", "description": "Run a shell command.",                "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}},
    {"name": "clipboard_get","description": "Read clipboard contents.",           "parameters": {"type": "object", "properties": {}}},
    {"name": "clipboard_set","description": "Set clipboard text.",                "parameters": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}},
    {"name": "screenshot",  "description": "Take a screenshot.",                  "parameters": {"type": "object", "properties": {}}},
    {"name": "web_search",  "description": "Search the web.",                     "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
]

SYSTEM_PROMPT = (
    "You are NEXUS, an autonomous desktop agent for Shivam on Windows. "
    "Use tools to fulfill requests. Be concise and action-oriented. "
    "Execute first, explain briefly after."
)

TOOLS_SLIM = "\n".join(
    f'- {t["name"]}: {t["description"]} | args: {list(t.get("parameters",{}).get("properties",{}).keys())}'
    for t in TOOL_DECLARATIONS
)


# ── Gemini via direct REST (avoids pydantic/grpc issues entirely) ─────────────
class GeminiBrain:
    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.model   = "gemini-2.5-flash"
        self.history = []
        self.ok      = bool(self.api_key and self.api_key != "your_key_here")
        if self.ok:
            print(f"[BRAIN] Gemini REST configured ({self.model})")

    def is_available(self): return self.ok

    def _call(self, contents, max_tokens=1024):
        import urllib.request
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
               f"{self.model}:generateContent?key={self.api_key}")
        body = json.dumps({
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": contents,
            "tools": [{"function_declarations": TOOL_DECLARATIONS}],
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.1}
        }).encode()
        req = urllib.request.Request(url, data=body,
              headers={"Content-Type": "application/json"}, method="POST")
        resp = urllib.request.urlopen(req, timeout=30)
        return json.loads(resp.read())

    def process(self, message: str):
        self.history.append({"role": "user", "parts": [{"text": message}]})
        actions = []

        for _ in range(6):
            try:
                data = self._call(self.history)
            except Exception as e:
                # Handle quota errors gracefully
                err = str(e)
                if "429" in err:
                    raise Exception("Gemini quota exceeded. Using Ollama fallback.")
                raise

            candidate = data.get("candidates", [{}])[0]
            content   = candidate.get("content", {})
            parts     = content.get("parts", [])

            # Check for function calls
            fn_parts   = [p for p in parts if "functionCall" in p]
            text_parts = [p for p in parts if "text" in p]

            if not fn_parts:
                # Pure text response
                text = " ".join(p["text"] for p in text_parts).strip()
                self.history.append({"role": "model", "parts": [{"text": text}]})
                if len(self.history) > 20: self.history = self.history[-20:]
                return text, actions

            # Execute all function calls
            self.history.append({"role": "model", "parts": parts})
            fn_results = []
            for p in fn_parts:
                fc      = p["functionCall"]
                fn_name = fc["name"]
                fn_args = fc.get("args", {})
                fn      = TOOL_FUNCTIONS.get(fn_name)
                try:
                    result = fn(**fn_args) if fn else {"error": f"Unknown tool: {fn_name}"}
                except Exception as e:
                    result = {"error": str(e)}
                actions.append({"tool": fn_name, "args": fn_args, "result": result,
                                 "status": "executed" if not (isinstance(result,dict) and result.get("error")) else "error"})
                fn_results.append({"functionResponse": {"name": fn_name,
                    "response": {"result": json.dumps(result, default=str)[:2000]}}})

            self.history.append({"role": "user", "parts": fn_results})

        return "Done.", actions


# ── OpenRouter via direct REST ──────────────────────────────────────────────
class OpenRouterBrain:
    def __init__(self):
        self.api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
        self.model = os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash").strip()
        self.history = []
        self.ok = bool(self.api_key and self.api_key != "your_key_here")
        if self.ok:
            print(f"[BRAIN] OpenRouter REST configured ({self.model})")

    def is_available(self): return self.ok

    def _call(self, messages, max_tokens=1024):
        import urllib.request
        url = "https://openrouter.ai/api/v1/chat/completions"
        
        tools = [{"type": "function", "function": t} for t in TOOL_DECLARATIONS]
        
        body = json.dumps({
            "model": self.model,
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}] + messages,
            "tools": tools,
            "max_tokens": max_tokens,
            "temperature": 0.1
        }).encode()
        
        req = urllib.request.Request(url, data=body,
              headers={
                  "Content-Type": "application/json",
                  "Authorization": f"Bearer {self.api_key}",
                  "HTTP-Referer": "http://localhost:5050",
                  "X-Title": "NEXUS Desktop"
              }, method="POST")
        resp = urllib.request.urlopen(req, timeout=30)
        return json.loads(resp.read())

    def process(self, message: str):
        self.history.append({"role": "user", "content": message})
        actions = []

        for _ in range(6):
            try:
                data = self._call(self.history)
            except Exception as e:
                err = str(e)
                if "429" in err:
                    raise Exception("OpenRouter quota exceeded. Using fallback.")
                raise

            choice = data.get("choices", [{}])[0]
            msg = choice.get("message", {})
            
            if "content" in msg and msg["content"]:
                text = msg["content"].strip()
                # Include tool_calls in history if present to satisfy API validation
                assistant_msg = {"role": "assistant", "content": text}
                if msg.get("tool_calls"):
                    assistant_msg["tool_calls"] = msg["tool_calls"]
                self.history.append(assistant_msg)
                
                if len(self.history) > 20: self.history = self.history[-20:]
                if not msg.get("tool_calls"):
                    return text, actions
            else:
                self.history.append({"role": "assistant", "content": "", "tool_calls": msg.get("tool_calls")})

            tool_calls = msg.get("tool_calls")
            if not tool_calls:
                break

            for tc in tool_calls:
                fn_name = tc["function"]["name"]
                try:
                    fn_args = json.loads(tc["function"]["arguments"])
                except:
                    fn_args = {}
                fn = TOOL_FUNCTIONS.get(fn_name)
                try:
                    result = fn(**fn_args) if fn else {"error": f"Unknown tool: {fn_name}"}
                except Exception as e:
                    result = {"error": str(e)}
                
                actions.append({"tool": fn_name, "args": fn_args, "result": result,
                                 "status": "executed" if not (isinstance(result,dict) and result.get("error")) else "error"})
                
                self.history.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "name": fn_name,
                    "content": json.dumps(result, default=str)[:2000]
                })

        return "Done.", actions


# ── Ollama — tiny model, low RAM ──────────────────────────────────────────────
class OllamaBrain:
    PREFERRED = ["qwen2.5:0.5b", "qwen2.5:1b", "phi3:mini", "tinyllama",
                 "mistral", "llama3.2", "llama3", "qwen2"]

    def __init__(self):
        self.model = None
        self.history = []
        self._init()

    def _init(self):
        try:
            import urllib.request
            data = json.loads(urllib.request.urlopen(
                "http://localhost:11434/api/tags", timeout=3).read())
            models = [m["name"] for m in data.get("models", [])]
            if not models:
                print("[BRAIN] Ollama: no models installed")
                return
            # Pick smallest preferred model available
            for pref in self.PREFERRED:
                for m in models:
                    if pref.split(":")[0] in m.lower():
                        self.model = m
                        break
                if self.model: break
            if not self.model:
                self.model = models[0]
            print(f"[BRAIN] Ollama ready: {self.model}")
        except Exception as e:
            print(f"[BRAIN] Ollama not available: {e}")

    def is_available(self): return self.model is not None

    def _call(self, prompt: str) -> str:
        import urllib.request
        payload = json.dumps({
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.1, "num_predict": 800},
        }).encode()
        req = urllib.request.Request(
            "http://localhost:11434/api/generate", data=payload,
            headers={"Content-Type": "application/json"}, method="POST")
        resp = urllib.request.urlopen(req, timeout=60)
        return json.loads(resp.read()).get("response", "").strip()

    def process(self, message: str):
        self.history.append({"role": "user", "content": message})
        actions = []

        ctx = "\n".join(
            f'{"User" if m["role"]=="user" else "NEXUS"}: {m["content"][:300]}'
            for m in self.history[-6:-1]
        )

        for round_num in range(5):
            if round_num == 0:
                prompt = (f"{SYSTEM_PROMPT}\n\nTOOLS — call by outputting ONLY JSON:\n{TOOLS_SLIM}\n\n"
                          f'JSON format: {{"tool":"name","args":{{"param":"value"}}}}\n'
                          f"Plain text if no tool needed.\n\n"
                          f"{('Context:\n'+ctx+'\n\n') if ctx else ''}"
                          f"User: {message}\nNEXUS:")
            else:
                recent = "\n".join(
                    f'{"User" if m["role"]=="user" else "NEXUS"}: {m["content"][:400]}'
                    for m in self.history[-6:])
                prompt = (f"{SYSTEM_PROMPT}\n\nTOOLS: {TOOLS_SLIM}\n"
                          f'JSON: {{"tool":"name","args":{{}}}} or plain text.\n\n'
                          f"{recent}\nNEXUS:")

            reply = self._call(prompt)

            # Extract JSON tool call
            s, e = reply.find("{"), reply.rfind("}")
            if s != -1 and e != -1:
                try:
                    parsed = json.loads(reply[s:e+1])
                    if "tool" in parsed and parsed["tool"] in TOOL_FUNCTIONS:
                        fn_name = parsed["tool"]
                        fn_args = parsed.get("args", {})
                        try:    result = TOOL_FUNCTIONS[fn_name](**fn_args)
                        except Exception as ex: result = {"error": str(ex)}
                        actions.append({"tool": fn_name, "args": fn_args, "result": result,
                            "status": "executed" if not (isinstance(result,dict) and result.get("error")) else "error"})
                        self.history.append({"role": "assistant", "content": f"[called {fn_name}]"})
                        self.history.append({"role": "user",
                            "content": f"Result: {json.dumps(result,default=str)[:1200]}\nNow answer."})
                        continue
                except (json.JSONDecodeError, KeyError):
                    pass

            self.history.append({"role": "assistant", "content": reply})
            if len(self.history) > 16: self.history = self.history[-16:]
            return reply, actions

        return "Done.", actions


# ── Unified Brain ─────────────────────────────────────────────────────────────
class NexusBrain:
    def __init__(self):
        self.openrouter = OpenRouterBrain()
        self.gemini = GeminiBrain()
        self.ollama = OllamaBrain()
        self._active = None

    def process(self, message: str):
        if self.openrouter.is_available():
            try:
                result = self.openrouter.process(message)
                self._active = "openrouter"
                return result
            except Exception as e:
                print(f"[BRAIN] OpenRouter failed: {e}, falling back to Gemini")
        if self.gemini.is_available():
            try:
                result = self.gemini.process(message)
                self._active = "gemini"
                return result
            except Exception as e:
                print(f"[BRAIN] Gemini failed: {e}, falling back to Ollama")
        if self.ollama.is_available():
            self._active = "ollama"
            return self.ollama.process(message)
        return ("⚠️ No AI available.\n\n"
                "**Fix options:**\n"
                "- Add `GEMINI_API_KEY` or `OPENROUTER_API_KEY` to `.env`\n"
                "- Or run: `ollama pull qwen2.5:0.5b` for a small offline model"), []

    def get_status(self):
        return {
            "gemini": self.gemini.is_available(),
            "openrouter": self.openrouter.is_available(),
            "ollama": self.ollama.is_available(),
            "active": self._active or ("openrouter" if self.openrouter.is_available() else "gemini" if self.gemini.is_available()
                       else "ollama" if self.ollama.is_available() else "none"),
            "model":  self.ollama.model,
        }
