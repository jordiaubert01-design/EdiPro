"""Create and decrypt a machine-bound license.dat file.

Requires: pip install cryptography
The application must use the same LICENSE_SECRET and decrypt_license().
"""

import argparse
import base64
import hashlib
import json
import uuid
from datetime import date
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


# Replace this value with a private, application-specific secret. The same
# secret must be present in the application that reads license.dat.
LICENSE_SECRET = b"change-this-license-secret-before-use"
MAGIC = b"LIC1"

def _encryption_key() -> bytes:
	return hashlib.sha256(LICENSE_SECRET).digest()


def _computer_mac() -> str:
	return ":".join(f"{(uuid.getnode() >> shift) & 0xff:02x}" for shift in range(40, -1, -8))


def encrypt_license(expiration: date, mac_address: str) -> bytes:
	"""Return an authenticated, encrypted license payload."""
	payload = json.dumps(
		{"expires": expiration.isoformat(), "mac": mac_address.lower()},
		separators=(",", ":"),
	).encode("utf-8")
	nonce = AESGCM.generate_key(bit_length=128)[:12]
	ciphertext = AESGCM(_encryption_key()).encrypt(nonce, payload, MAGIC)
	return MAGIC + nonce + ciphertext


def decrypt_license(data: bytes) -> dict:
	"""Decrypt a payload produced by encrypt_license()."""
	if not data.startswith(MAGIC) or len(data) < len(MAGIC) + 12:
		raise ValueError("Invalid license file")
	nonce = data[len(MAGIC):len(MAGIC) + 12]
	plaintext = AESGCM(_encryption_key()).decrypt(nonce, data[len(MAGIC) + 12:], MAGIC)
	return json.loads(plaintext.decode("utf-8"))


def main() -> None:
	parser = argparse.ArgumentParser(description="Generate a computer-bound license.dat")
	parser.add_argument("expiration", help="Expiration date in YYYY-MM-DD format")
	args = parser.parse_args()

	try:
		expiration = date.fromisoformat(args.expiration)
	except ValueError as exc:
		parser.error(f"invalid expiration date: {exc}")

	license_data = encrypt_license(expiration, _computer_mac())
	Path("license.dat").write_bytes(license_data)
	print("Created license.dat")

if __name__ == "__main__":
	main()
