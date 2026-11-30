import base64
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import unittest

from playwright.sync_api import sync_playwright


class LocalPage(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write("<!doctype html><title>炉况复核联调</title>".encode())

    def log_message(self, *args):
        pass


def capture(account, challenge):
    """使用本机浏览器的虚拟认证器产生一份登记和断言。"""
    with ThreadingHTTPServer(("127.0.0.1", 0), LocalPage) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page()
                    page.goto(f"http://localhost:{server.server_port}")
                    session = page.context.new_cdp_session(page)
                    session.send("WebAuthn.enable")
                    session.send("WebAuthn.addVirtualAuthenticator", {
                        "options": {
                            "protocol": "ctap2",
                            "transport": "internal",
                            "hasResidentKey": True,
                            "hasUserVerification": True,
                            "isUserVerified": True,
                            "automaticPresenceSimulation": True,
                        },
                    })
                    return page.evaluate(
                        """async ({account, challenge}) => {
                          const bytes = new TextEncoder();
                          const b64 = data => btoa(String.fromCharCode(...new Uint8Array(data)));
                          const enrollment = await navigator.credentials.create({publicKey: {
                            rp: {name: '炉况联调', id: 'localhost'},
                            user: {id: bytes.encode(account), name: account, displayName: account},
                            challenge: bytes.encode('enrollment-' + challenge),
                            pubKeyCredParams: [{type: 'public-key', alg: -7}],
                            authenticatorSelection: {userVerification: 'required'}
                          }});
                          const assertion = await navigator.credentials.get({publicKey: {
                            challenge: bytes.encode(challenge), rpId: 'localhost',
                            userVerification: 'required',
                            allowCredentials: [{type: 'public-key', id: enrollment.rawId}]
                          }});
                          return {
                            origin: location.origin, account, credential_id: enrollment.id,
                            public_key_der: b64(enrollment.response.getPublicKey()),
                            authenticator_data: b64(assertion.response.authenticatorData),
                            client_data: b64(assertion.response.clientDataJSON),
                            signature: b64(assertion.response.signature)
                          };
                        }""",
                        {"account": account, "challenge": challenge},
                    )
                finally:
                    browser.close()
        finally:
            server.shutdown()
            thread.join()


class AuthenticatorTest(unittest.TestCase):
    def test_browser_capture_and_directory_inputs(self):
        crew = json.loads(Path("materials/crew.json").read_text())
        record = capture(crew["crew"][0]["account"], "synthetic-review-contract")
        data = json.loads(base64.b64decode(record["client_data"]))
        self.assertEqual(data["type"], "webauthn.get")
        self.assertEqual(data["origin"], record["origin"])
        self.assertEqual(base64.urlsafe_b64decode(data["challenge"] + "==="), b"synthetic-review-contract")
        self.assertGreater(len(base64.b64decode(record["signature"])), 64)
        self.assertGreater(len(base64.b64decode(record["public_key_der"])), 60)
        self.assertEqual(crew["crew"][0]["person"], crew["crew"][3]["person"])


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="输出虚拟认证器的合成断言")
    parser.add_argument("account")
    parser.add_argument("challenge")
    args = parser.parse_args()
    print(json.dumps(capture(args.account, args.challenge), ensure_ascii=False))
