import base64
import json

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from flask import Flask, jsonify, request, send_file

app = Flask(__name__)

USERS = {"admin": "12345", "user": "qwerty"}

private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
public_der = private_key.public_key().public_bytes(
    serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
)

OAEP = padding.OAEP(
    mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None
)


@app.get("/")
def index():
    return send_file("index.html")


@app.get("/public-key")
def get_public_key():
    return jsonify(key=base64.b64encode(public_der).decode())


@app.post("/login")
def login():
    data = request.get_json()

    encrypted = base64.b64decode(data["data"])
    creds = json.loads(private_key.decrypt(encrypted, OAEP))
    print("Received (encrypted):", data["data"][:40], "...")
    print("Decrypted:", creds)

    ok = USERS.get(creds["login"]) == creds["password"]
    answer = "Welcome, " + creds["login"] if ok else "Wrong login or password"

    client_key = serialization.load_der_public_key(base64.b64decode(data["client_key"]))
    encrypted_answer = client_key.encrypt(json.dumps({"ok": ok, "message": answer}).encode(), OAEP)
    return jsonify(data=base64.b64encode(encrypted_answer).decode())


if __name__ == "__main__":
    app.run(port=5000)
