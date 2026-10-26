import random
import secrets


def generate_key(length, seed=None):
    if seed:
        return random.Random(seed).randbytes(length)
    return secrets.token_bytes(length)


def xor(data, key):
    if len(key) < len(data):
        raise ValueError("Key must be at least as long as the data")
    return bytes(d ^ k for d, k in zip(data, key))


def encrypt(text, key):
    return xor(text.encode("utf-8"), key)


def decrypt(cipher, key):
    return xor(cipher, key).decode("utf-8")
