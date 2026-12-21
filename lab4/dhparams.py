import secrets

SMALL_PRIMES = [p for p in range(3, 2000) if all(p % d for d in range(2, int(p ** 0.5) + 1))]


def is_prime(n, rounds=40):
    if n < 2:
        return False
    if n in (2, 3):
        return True
    if n % 2 == 0:
        return False
    for p in SMALL_PRIMES:
        if n == p:
            return True
        if n % p == 0:
            return False
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for _ in range(rounds):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def safe_prime(bits):
    while True:
        p = secrets.randbits(bits - 1) | (1 << (bits - 2)) | 1
        q = 2 * p + 1
        if any(p % s == 0 or q % s == 0 for s in SMALL_PRIMES):
            continue
        if pow(2, p - 1, p) == 1 and pow(2, q - 1, q) == 1 and is_prime(p) and is_prime(q):
            return q


def primitive_root(q):
    p = (q - 1) // 2
    while True:
        a = secrets.randbelow(q - 3) + 2
        if pow(a, 2, q) != 1 and pow(a, p, q) != 1:
            return a


def generate_params(bits=512):
    q = safe_prime(bits)
    return q, primitive_root(q)