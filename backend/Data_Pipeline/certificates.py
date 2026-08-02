"""Certificate helpers for outbound data downloads."""

from __future__ import annotations

import os
import ssl
from pathlib import Path

import certifi


def configure_requests_ca_bundle() -> None:
    """
    Make requests trust certifi plus Windows machine/user roots.

    Python's bundled certifi store can miss locally trusted roots on Windows,
    especially on managed networks. Requests honors REQUESTS_CA_BUNDLE and
    SSL_CERT_FILE, so create a combined bundle without disabling TLS checks.
    """
    if os.environ.get("REQUESTS_CA_BUNDLE"):
        return

    if not hasattr(ssl, "enum_certificates"):
        return

    bundle_path = Path(__file__).resolve().parents[1] / ".certs" / "ca-bundle.pem"
    bundle_path.parent.mkdir(parents=True, exist_ok=True)

    certifi_path = Path(certifi.where())
    seen_certificates: set[str] = set()
    pem_blocks: list[str] = []

    if certifi_path.exists():
        certifi_text = certifi_path.read_text(encoding="ascii")
        pem_blocks.append(certifi_text.rstrip())

    for store_name in ("ROOT", "CA"):
        try:
            certificates = ssl.enum_certificates(store_name)
        except OSError:
            continue

        for certificate, encoding, _trust in certificates:
            if encoding != "x509_asn":
                continue

            pem_certificate = ssl.DER_cert_to_PEM_cert(certificate).strip()

            if pem_certificate in seen_certificates:
                continue

            seen_certificates.add(pem_certificate)
            pem_blocks.append(pem_certificate)

    bundle_path.write_text(
        "\n\n".join(pem_blocks) + "\n",
        encoding="ascii",
    )

    os.environ["REQUESTS_CA_BUNDLE"] = str(bundle_path)
    os.environ.setdefault("SSL_CERT_FILE", str(bundle_path))
