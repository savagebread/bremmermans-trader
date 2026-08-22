import json
import logging
import os
import time
import threading
import os
import requests
import threading
import time
import trade
from alpaca.trading.client import TradingClient
import config
import schwab
import dotenv
import os
#from schwab_headless import client_from_headless_login
import requests
import threading
import time


logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)


def client_from_headless_login(
    api_key=None,
    app_secret=None,
    callback_url="https://127.0.0.1:8182",
    token_path="/tmp/token.json",
    username=None,
    password=None,
    headless=True,
    **kwargs,
):
    """Auto-fill Schwab login and return a client.

    Uses easy_client for token caching and client creation,
    Playwright to auto-fill the login form.
    """
    from schwab.auth import easy_client, client_from_token_file, client_from_received_url, get_auth_context

    api_key = api_key or os.getenv("SCHWAB_CLIENT_ID")
    app_secret = app_secret or os.getenv("SCHWAB_SECRET_KEY")
    username = username or os.getenv("SCHWAB_USER")
    password = password or os.getenv("SCHWAB_PASS")
    print(api_key,app_secret,username,password)
    if not all([api_key, app_secret, username, password]):
        raise ValueError("Need api_key, app_secret, username, password (args or env vars)")

    # Try existing token (same as easy_client)
    try:
        client = client_from_token_file(token_path, api_key, app_secret)
        client.account_history("1D", "DAY")
        log.info("Valid cached token, returning client")
        return client
    except Exception:
        log.info("No valid cached token, starting login flow")

    auth_context = get_auth_context(api_key, callback_url)

    # Start callback server (same as client_from_login_flow but in-thread)
    import flask
    import queue
    from urllib.parse import urlparse

    q = queue.Queue()
    parsed = urlparse(callback_url)
    callback_port = parsed.port or 443
    callback_path = parsed.path if parsed.path else "/"

    app = flask.Flask(__name__)

    @app.route(callback_path)
    def handle_token():
        q.put(flask.request.url)
        return "schwab-py callback received! You may now close this window/tab."

    @app.route("/schwab-py-internal/status")
    def status():
        return "running"

    # Run server in background thread with adhoc SSL (same as schwab-py)
    def run_server():
        app.run(port=callback_port, ssl_context="adhoc")

    thread = threading.Thread(target=run_server, daemon=True)
    thread.start()

    # Wait for server to be ready
    time.sleep(1)

    from playwright.sync_api import sync_playwright

    log.info("Opening browser to Schwab login...")

    with sync_playwright() as p:
        browser = p.firefox.launch(headless=True)
        page = browser.new_context(
            user_agent="Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0",
        ).new_page()

        page.goto(auth_context.authorization_url, wait_until="load", timeout=20000)
        time.sleep(3)

        # Fill login form
        for frame in page.frames:
            if "login" in frame.url.lower():
                target = frame
                break
        else:
            target = page

        target.locator("#loginIdInput").wait_for(timeout=15000)
        target.locator("#loginIdInput").fill(username)
        target.locator("#passwordInput").fill(password)
        target.locator('button:has-text("Log In")').click()

        # Wait for callback server to receive the auth code
        log.info("Waiting for callback...")
        received_url = q.get(timeout=120)
        browser.close()

    def write_token(t, *a, **k):
        with open(token_path, "w") as f:
            json.dump(t, f)

    client_from_received_url(
        api_key, app_secret, auth_context, received_url, write_token,
    )

    # Use easy_client to load the token with auto-refresh
    return easy_client(
        api_key=api_key,
        app_secret=app_secret,
        callback_url=callback_url,
        token_path=token_path,
        max_token_age=None,
    )

thread = threading.Thread(target=client_from_headless_login, kwargs={
    "api_key": os.getenv("SCHWAB_CLIENT_ID"),
    "app_secret": os.getenv("SCHWAB_SECRET_KEY"),
    "callback_url": "https://0.0.0.0:8182/",
    "token_path": "/tmp/token.json",
    "username": os.getenv("SCHWAB_USER"),
    "password": os.getenv("SCHWAB_PASS"),
    "headless": True,
})
thread.start()
time.sleep(15)
requests.get("https://127.0.0.1:8182/", verify=False)