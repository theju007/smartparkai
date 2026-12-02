"""Run SmartPark AI with optional local HTTPS for phone camera scanning.

Generate a certificate first (one option):
    mkcert -install
    mkcert -cert-file instance/certs/cert.pem -key-file instance/certs/key.pem <laptop-ip>

Or use OpenSSL:
    openssl req -x509 -newkey rsa:2048 -nodes -days 365 \
      -keyout instance/certs/key.pem -out instance/certs/cert.pem \
      -subj "/CN=<laptop-ip>"

Then set PUBLIC_BASE_URL=https://<laptop-ip>:5443 in .env and run:
    python run_https.py
"""

import os

from app import app


def main():
    base_dir = os.path.abspath(os.path.dirname(__file__))
    cert_dir = os.path.join(base_dir, "instance", "certs")
    cert_file = os.environ.get(
        "SSL_CERT",
        os.path.join(cert_dir, "cert.pem"),
    )
    key_file = os.environ.get(
        "SSL_KEY",
        os.path.join(cert_dir, "key.pem"),
    )

    ssl_context = None

    if os.path.exists(cert_file) and os.path.exists(key_file):
        ssl_context = (cert_file, key_file)
        print("Starting HTTPS with the configured certificate")
    else:
        # Flask's adhoc certificate is enough for local development. The
        # browser will show a certificate warning once; accept it on the
        # phone, then camera access is available on this secure origin.
        ssl_context = "adhoc"
        print("No certificate found; using a temporary local HTTPS certificate")

    port = int(os.environ.get("PORT", os.environ.get("HTTPS_PORT", "5443")))
    app.config["HTTPS_PORT"] = port

    app.run(
        host="0.0.0.0",
        port=port,
        debug=False,
        ssl_context=ssl_context,
    )


if __name__ == "__main__":
    main()
