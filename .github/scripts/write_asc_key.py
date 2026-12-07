"""Write the App Store Connect API key (.p8) from the ASC_PRIVATE_KEY secret.

Secrets pasted from a phone or web form often arrive damaged: line breaks lost or
turned into spaces, literal "\\n", Windows line endings, or "-----" auto-corrected
into long dashes. This rebuilds a clean PEM file from whatever was pasted, and
accepts the bare base64 body or a base64-encoded copy of the whole file.

It never prints the key, only what is wrong with it.
Usage: python3 write_asc_key.py <output-path>
"""
import base64
import binascii
import os
import re
import sys

DASHES = "-‐‑‒–—―−"  # hyphen plus common dash look-alikes
HEADER = re.compile(rf"[{DASHES}]*\s*BEGIN\s+(?:EC\s+)?PRIVATE\s+KEY\s*[{DASHES}]*", re.I)
FOOTER = re.compile(rf"[{DASHES}]*\s*END\s+(?:EC\s+)?PRIVATE\s+KEY\s*[{DASHES}]*", re.I)


def fail(message: str) -> None:
    print(f"::error::ASC_PRIVATE_KEY: {message}")
    sys.exit(1)


def extract_body(text: str) -> str:
    text = text.replace("\\n", "\n").replace("\r", "").strip().strip('"').strip("'")
    header, footer = HEADER.search(text), FOOTER.search(text)
    if header and footer and footer.start() > header.end():
        text = text[header.end():footer.start()]
    elif header or footer:
        fail("found only one of the BEGIN/END lines. Copy the whole .p8 file, from "
             "'-----BEGIN PRIVATE KEY-----' through '-----END PRIVATE KEY-----'.")
    return re.sub(r"\s+", "", text)


def main() -> None:
    raw = os.environ.get("ASC_PRIVATE_KEY", "")
    if not raw.strip():
        fail("the secret is empty.")

    body = extract_body(raw)
    try:
        der = base64.b64decode(body + "=" * (-len(body) % 4), validate=True)
    except (binascii.Error, ValueError):
        fail(f"the key text isn't valid base64 ({len(body)} characters after cleanup). "
             "Make sure you pasted the .p8 file's contents, not its name or the Key ID.")

    # Someone may have stored the whole file base64-encoded (e.g. `base64 AuthKey.p8`).
    if b"PRIVATE KEY" in der:
        body = extract_body(der.decode("utf-8", "replace"))
        der = base64.b64decode(body + "=" * (-len(body) % 4))

    # An App Store Connect key is a P-256 key in PKCS#8 form: a DER SEQUENCE of ~138 bytes.
    if not der.startswith(b"\x30") or not 100 <= len(der) <= 200:
        fail(f"decoded to {len(der)} bytes, but an App Store Connect key is about 138 bytes. "
             "The secret probably holds part of the key or a different value. "
             "Paste the full contents of AuthKey_<KeyID>.p8 again.")

    lines = [body[i:i + 64] for i in range(0, len(body), 64)]
    pem = "-----BEGIN PRIVATE KEY-----\n" + "\n".join(lines) + "\n-----END PRIVATE KEY-----\n"
    path = sys.argv[1]
    with open(path, "w") as f:
        f.write(pem)
    os.chmod(path, 0o600)
    print(f"App Store Connect key looks valid ({len(der)} bytes); written to {path}")


if __name__ == "__main__":
    main()
