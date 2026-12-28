"""Loopback-only Ollama REST client; no cloud APIs."""
import json
import urllib.request
import urllib.error
import time

BASE = "http://127.0.0.1:11434"

class OllamaError(RuntimeError): pass

def request(path, payload=None, timeout=300):
    req=urllib.request.Request(BASE+path, data=None if payload is None else json.dumps(payload).encode(),
                               headers={"Content-Type":"application/json"})
    try:
        # Do not use system proxy for loopback requests.
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=timeout) as response:
            return json.load(response)
    except (OSError, ValueError) as exc:
        raise OllamaError(f"Ollama request failed: {exc}") from exc

def models():
    return [m["name"] for m in request("/api/tags",timeout=4).get("models",[])]

def chat(model, system, payload, json_mode=True, timeout=300, num_ctx=8192):
    body={"model":model,"messages":[{"role":"system","content":system},
        {"role":"user","content":json.dumps(payload,ensure_ascii=False,default=str)}],
        "stream":False,"keep_alive":0,"think":False,
        "options":{"temperature":0,"num_ctx":num_ctx,"num_predict":1600}}
    if json_mode: body["format"]="json"
    start=time.perf_counter()
    response=request("/api/chat",body,timeout)
    content=response.get("message",{}).get("content","").strip()
    if not content: raise OllamaError("Model returned no content.")
    if json_mode:
        try: content=json.loads(content)
        except ValueError as exc: raise OllamaError("Model did not return valid JSON.") from exc
        if not isinstance(content,dict): raise OllamaError("Expected a JSON object.")
    return content, round(time.perf_counter()-start,2)
