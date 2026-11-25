#!/usr/bin/env python3
"""Cliente mínimo del MCP de PDG por HTTP (JSON-RPC sin sesión). Solo lectura salvo lo que llame quien lo use.

Uso: python3 pdg.py <herramienta> '<json de argumentos>'   → imprime el resultado (JSON).
Credencial: PDG_MCP_URL y PDG_API_KEY del entorno; si faltan, la entrada `pdg` de mcpServers en ~/.claude.json
(la misma que usa Claude Code). La clave nunca se imprime.
"""
import json, os, sys, urllib.request

def _cred():
    url, key = os.environ.get("PDG_MCP_URL"), os.environ.get("PDG_API_KEY")
    if url and key:
        return url, key
    try:
        cfg = json.load(open(os.path.expanduser("~/.claude.json")))
        s = cfg["mcpServers"]["pdg"]
        return s["url"], s["headers"]["x-api-key"]
    except Exception as e:  # sin credencial: error visible, nunca la clave
        raise SystemExit(f"pdg.py: falta credencial de PDG (PDG_MCP_URL/PDG_API_KEY o mcpServers.pdg): {type(e).__name__}")

def call(name, args=None, timeout=60):
    url, key = _cred()
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": name, "arguments": args or {}}}).encode()
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "x-api-key": key, "content-type": "application/json", "accept": "application/json, text/event-stream",
        # Cloudflare responde 403 al User-Agent por defecto de urllib.
        "user-agent": "mi-dia/1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode()
    if raw.lstrip().startswith("event:") or raw.lstrip().startswith("data:"):
        raw = next(l[5:] for l in raw.splitlines() if l.startswith("data:"))
    msg = json.loads(raw)
    if "error" in msg:
        raise RuntimeError(f"{name}: {msg['error'].get('message')}")
    res = msg["result"]
    text = "".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
    try:
        data = json.loads(text)
    except ValueError:
        data = {"texto": text}
    if res.get("isError"):
        raise RuntimeError(f"{name}: {text[:300]}")
    # Algunas herramientas (bandeja_listar) mandan texto legible en content y el JSON en structuredContent.
    return res.get("structuredContent") or data

if __name__ == "__main__":
    print(json.dumps(call(sys.argv[1], json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}),
                     ensure_ascii=False, indent=2))
