"""
One-time local OAuth2 PKCE helper to obtain TikTok access & refresh tokens.

Usage:
  python scripts/get_tiktok_token.py --client-key YOUR_KEY --client-secret YOUR_SECRET

Uses redirect URI: http://localhost:3455/callback/
(Make sure http://localhost:3455/callback/ is added under Login Kit -> Desktop Redirect URI.)
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import secrets
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

REDIRECT_URI = "http://localhost:3455/callback/"
AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"


def make_pkce() -> tuple[str, str]:
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~"
    verifier = "".join(secrets.choice(alphabet) for _ in range(64))
    # TikTok Desktop OAuth requires lowercase SHA-256 hex for code_challenge
    challenge = hashlib.sha256(verifier.encode("utf-8")).hexdigest()
    return verifier, challenge


def exchange_code(
    client_key: str, client_secret: str, code: str, code_verifier: str
) -> dict:
    data = urllib.parse.urlencode(
        {
            "client_key": client_key,
            "client_secret": client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": REDIRECT_URI,
            "code_verifier": code_verifier,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        TOKEN_URL,
        data=data,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Token exchange failed HTTP {exc.code}: {body}") from exc


def main() -> None:
    parser = argparse.ArgumentParser(description="Get TikTok OAuth2 access & refresh tokens")
    parser.add_argument("--client-key", help="TikTok App Client Key")
    parser.add_argument("--client-secret", help="TikTok App Client Secret")
    parser.add_argument(
        "--scopes",
        default="user.info.basic,video.upload,video.publish",
        help="Comma-separated scopes (default: user.info.basic,video.upload,video.publish)",
    )
    args = parser.parse_args()

    client_key = (args.client_key or input("Enter TikTok Client Key: ")).strip()
    client_secret = (args.client_secret or input("Enter TikTok Client Secret: ")).strip()

    state = secrets.token_urlsafe(24)
    verifier, challenge = make_pkce()

    params = urllib.parse.urlencode(
        {
            "client_key": client_key,
            "scope": args.scopes,
            "response_type": "code",
            "redirect_uri": REDIRECT_URI,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
    )
    full_auth_url = f"{AUTH_URL}?{params}"

    result: dict = {}

    class CallbackHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/callback/":
                self.send_response(404)
                self.end_headers()
                return
            qs = urllib.parse.parse_qs(parsed.query)
            if "error" in qs:
                result["error"] = qs.get("error_description", qs["error"])[0]
                msg = f"Authorization error: {result['error']}"
            elif qs.get("state", [""])[0] != state:
                result["error"] = "State mismatch"
                msg = "State mismatch error."
            else:
                result["code"] = qs.get("code", [""])[0]
                msg = "Success! You can close this tab and return to your terminal."

            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(f"<h2>{msg}</h2>".encode("utf-8"))

        def log_message(self, format: str, *args: object) -> None:
            return

    server = HTTPServer(("127.0.0.1", 3455), CallbackHandler)
    print(f"\nOpening browser for TikTok authorization:\n{full_auth_url}\n")
    print("Waiting for callback on http://localhost:3455/callback/ ...")
    webbrowser.open(full_auth_url)

    while "code" not in result and "error" not in result:
        server.handle_request()
    server.server_close()

    if "error" in result:
        raise RuntimeError(result["error"])

    tokens = exchange_code(client_key, client_secret, result["code"], verifier)
    print("\n=== TikTok OAuth Tokens ===")
    print(json.dumps(tokens, indent=2))
    print("\nCopy 'access_token' into GitHub Secret: TIKTOK_ACCESS_TOKEN")
    print("(Tip: save 'refresh_token' too — access tokens expire in 24h.)")


if __name__ == "__main__":
    main()
