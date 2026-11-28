"""Ollama client. Every call is appended to logs/llm-calls.jsonl (time, purpose, model, seconds, ok, tokens)."""
import json, time, urllib.request
from . import config as C
from .util import in_llm_window

def chat(prompt, purpose, system=None, fmt=None, temperature=0.7, keep_alive=None, num_ctx=8192):
    if not in_llm_window():
        raise RuntimeError(f"LLM call '{purpose}' outside allowed hours {C.LLM_HOURS}")
    msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    body = {"model": C.LLM_MODEL, "messages": msgs, "stream": False, "options": {"temperature": temperature, "num_ctx": num_ctx}}
    if fmt:
        body["format"] = fmt
    if keep_alive is not None:
        body["keep_alive"] = keep_alive
    t0 = time.time(); ok = False; tokens = None; err = None
    try:
        req = urllib.request.Request(C.OLLAMA_HOST + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
        r = json.load(urllib.request.urlopen(req, timeout=C.LLM_TIMEOUT))
        tokens = r.get("eval_count"); ok = True
        return r["message"]["content"]
    except Exception as e:
        err = str(e)[:200]
        raise
    finally:
        with open(C.LOGS / "llm-calls.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "purpose": purpose, "model": C.LLM_MODEL,
                                "secs": round(time.time() - t0, 1), "ok": ok, "tokens": tokens, "error": err}, ensure_ascii=False) + "\n")

def chat_json(prompt, purpose, schema=None, **kw):
    for attempt in range(3):
        out = chat(prompt, purpose + (f" (retry {attempt})" if attempt else ""), fmt=schema or "json", **kw)
        try:
            return json.loads(out)
        except json.JSONDecodeError:
            continue
    raise RuntimeError(f"{purpose}: LLM did not return valid JSON")

def unload():
    try:
        req = urllib.request.Request(C.OLLAMA_HOST + "/api/generate", json.dumps({"model": C.LLM_MODEL, "keep_alive": 0}).encode(),
                                     {"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=60).read()
    except Exception:
        pass
