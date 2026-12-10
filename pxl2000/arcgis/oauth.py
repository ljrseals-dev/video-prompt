"""ArcGIS OAuth 2.0 Authorization Code + PKCE for an explicit local CLI login."""
from __future__ import annotations
import base64, hashlib, json, os, secrets, time, webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlencode, urlparse, parse_qs
import httpx

class ArcGISOAuthError(RuntimeError):
    pass

def _portal() -> str:
    value=os.getenv("PXL_ARCGIS_PORTAL_URL", "https://www.arcgis.com").rstrip("/")
    parsed=urlparse(value)
    if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ArcGISOAuthError("ArcGIS portal URL must be HTTPS without embedded credentials or query parameters")
    return value

def _token_path() -> Path:
    return Path(os.getenv("PXL_ARCGIS_TOKEN_FILE", "~/.config/pxl2000/arcgis-token.json")).expanduser()

def _client_id() -> str:
    value=os.getenv("PXL_ARCGIS_CLIENT_ID","").strip()
    if not value: raise ArcGISOAuthError("set PXL_ARCGIS_CLIENT_ID to your registered ArcGIS OAuth app ID")
    return value

def _redirect() -> str:
    value=os.getenv("PXL_ARCGIS_REDIRECT_URI","http://127.0.0.1:8765/callback").strip()
    p=urlparse(value)
    if p.scheme!="http" or p.hostname not in ("127.0.0.1","localhost") or not p.port or p.path!="/callback":
        raise ArcGISOAuthError("redirect URI must be a registered loopback URL like http://127.0.0.1:8765/callback")
    return value

def _save_token(data: dict) -> None:
    path=_token_path()
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(data),encoding="utf-8")
    try: os.chmod(tmp,0o600)
    except OSError: pass
    tmp.replace(path)
    try: os.chmod(path,0o600)
    except OSError: pass

def _read_token() -> dict | None:
    path=_token_path()
    try:
        data=json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data,dict) else None
    except (OSError,ValueError):
        return None

def _token_request(payload: dict, timeout_s: float=20.0) -> dict:
    url=_portal()+"/sharing/rest/oauth2/token"
    try:
        response=httpx.post(url,data={"f":"json",**payload},timeout=timeout_s,follow_redirects=False)
        response.raise_for_status()
        data=response.json()
    except (httpx.HTTPError,ValueError) as exc:
        raise ArcGISOAuthError(f"ArcGIS token request failed: {type(exc).__name__}") from exc
    if not isinstance(data,dict) or not data.get("access_token"):
        code=(data.get("error") or {}).get("code","unknown") if isinstance(data,dict) else "invalid"
        raise ArcGISOAuthError(f"ArcGIS token exchange rejected (code {code})")
    data["expires_at"]=int(time.time())+int(data.get("expires_in",1800))
    return data

def refresh_saved_token() -> str | None:
    data=_read_token()
    if not data: return None
    if data.get("access_token") and int(data.get("expires_at",0))-60>int(time.time()):
        return data["access_token"]
    refresh=data.get("refresh_token")
    if not refresh: return None
    try:
        fresh=_token_request({"client_id":_client_id(),"grant_type":"refresh_token","refresh_token":refresh})
    except ArcGISOAuthError:
        return None
    if "refresh_token" not in fresh: fresh["refresh_token"]=refresh
    _save_token(fresh)
    return fresh["access_token"]

def login(timeout_s: int=180) -> dict:
    """Open browser for user consent and receive the code on a loopback callback."""
    client_id=_client_id()
    redirect=_redirect()
    parsed=urlparse(redirect)
    verifier=base64.urlsafe_b64encode(secrets.token_bytes(48)).rstrip(b"=").decode("ascii")
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    state=secrets.token_urlsafe(32)
    received={}
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            q=parse_qs(urlparse(self.path).query)
            if q.get("state",[""])[0]!=state:
                self.send_response(400); self.end_headers(); self.wfile.write(b"OAuth state mismatch"); return
            if q.get("error"):
                received["error"]=q["error"][0]
            else:
                received["code"]=q.get("code",[""])[0]
            self.send_response(200); self.send_header("Content-Type","text/plain; charset=utf-8")
            self.end_headers(); self.wfile.write(b"ArcGIS sign-in response received. You may close this browser window.")
        def log_message(self,*args): pass
    server=HTTPServer((parsed.hostname,parsed.port),Handler)
    server.timeout=1
    auth_url=_portal()+"/sharing/rest/oauth2/authorize?"+urlencode({
        "client_id":client_id,"response_type":"code","redirect_uri":redirect,
        "code_challenge":challenge,"code_challenge_method":"S256","state":state})
    print("Opening ArcGIS sign-in. Review the requested access and approve only if you consent.")
    webbrowser.open(auth_url)
    deadline=time.monotonic()+timeout_s
    try:
        while time.monotonic()<deadline and not received:
            server.handle_request()
    finally:
        server.server_close()
    if received.get("error"): raise ArcGISOAuthError("ArcGIS authorization was denied or failed")
    code=received.get("code")
    if not code: raise ArcGISOAuthError("timed out waiting for ArcGIS OAuth callback")
    token=_token_request({"client_id":client_id,"grant_type":"authorization_code",
                          "code":code,"redirect_uri":redirect,"code_verifier":verifier})
    _save_token(token)
    return {"username":token.get("username"),"expires_at":token.get("expires_at"),
            "token_file":str(_token_path()),"stored_with_mode":"0600 where supported"}
