import math

INITIAL_PERMUTATION = [58, 50, 42, 34, 26, 18, 10, 2,
                       60, 52, 44, 36, 28, 20, 12, 4,
                       62, 54, 46, 38, 30, 22, 14, 6,
                       64, 56, 48, 40, 32, 24, 16, 8,
                       57, 49, 41, 33, 25, 17, 9, 1,
                       59, 51, 43, 35, 27, 19, 11, 3,
                       61, 53, 45, 37, 29, 21, 13, 5,
                       63, 55, 47, 39, 31, 23, 15, 7]

FINAL_PERMUTATION = [40, 8, 48, 16, 56, 24, 64, 32,
                     39, 7, 47, 15, 55, 23, 63, 31,
                     38, 6, 46, 14, 54, 22, 62, 30,
                     37, 5, 45, 13, 53, 21, 61, 29,
                     36, 4, 44, 12, 52, 20, 60, 28,
                     35, 3, 43, 11, 51, 19, 59, 27,
                     34, 2, 42, 10, 50, 18, 58, 26,
                     33, 1, 41, 9, 49, 17, 57, 25]

EXPANSION_PERMUTATION = [32, 1, 2, 3, 4, 5,
                         4, 5, 6, 7, 8, 9,
                         8, 9, 10, 11, 12, 13,
                         12, 13, 14, 15, 16, 17,
                         16, 17, 18, 19, 20, 21,
                         20, 21, 22, 23, 24, 25,
                         24, 25, 26, 27, 28, 29,
                         28, 29, 30, 31, 32, 1]

P_PERMUTATION = [16, 7, 20, 21, 29, 12, 28, 17,
                 1, 15, 23, 26, 5, 18, 31, 10,
                 2, 8, 24, 14, 32, 27, 3, 9,
                 19, 13, 30, 6, 22, 11, 4, 25]

PERMUTED_CHOICE_1 = [57, 49, 41, 33, 25, 17, 9,
                     1, 58, 50, 42, 34, 26, 18,
                     10, 2, 59, 51, 43, 35, 27,
                     19, 11, 3, 60, 52, 44, 36,
                     63, 55, 47, 39, 31, 23, 15,
                     7, 62, 54, 46, 38, 30, 22,
                     14, 6, 61, 53, 45, 37, 29,
                     21, 13, 5, 28, 20, 12, 4]

PERMUTED_CHOICE_2 = [14, 17, 11, 24, 1, 5,
                     3, 28, 15, 6, 21, 10,
                     23, 19, 12, 4, 26, 8,
                     16, 7, 27, 20, 13, 2,
                     41, 52, 31, 37, 47, 55,
                     30, 40, 51, 45, 33, 48,
                     44, 49, 39, 56, 34, 53,
                     46, 42, 50, 36, 29, 32]

SHIFTS = [1, 1, 2, 2, 2, 2, 2, 2, 1, 2, 2, 2, 2, 2, 2, 1]

S_BOXES = [
    [
        [14, 4, 13, 1, 2, 15, 11, 8, 3, 10, 6, 12, 5, 9, 0, 7],
        [0, 15, 7, 4, 14, 2, 13, 1, 10, 6, 12, 11, 9, 5, 3, 8],
        [4, 1, 14, 8, 13, 6, 2, 11, 15, 12, 9, 7, 3, 10, 5, 0],
        [15, 12, 8, 2, 4, 9, 1, 7, 5, 11, 3, 14, 10, 0, 6, 13]
    ],
    [
        [15, 1, 8, 14, 6, 11, 3, 4, 9, 7, 2, 13, 12, 0, 5, 10],
        [3, 13, 4, 7, 15, 2, 8, 14, 12, 0, 1, 10, 6, 9, 11, 5],
        [0, 14, 7, 11, 10, 4, 13, 1, 5, 8, 12, 6, 9, 3, 2, 15],
        [13, 8, 10, 1, 3, 15, 4, 2, 11, 6, 7, 12, 0, 5, 14, 9]
    ],
    [
        [10, 0, 9, 14, 6, 3, 15, 5, 1, 13, 12, 7, 11, 4, 2, 8],
        [13, 7, 0, 9, 3, 4, 6, 10, 2, 8, 5, 14, 12, 11, 15, 1],
        [13, 6, 4, 9, 8, 15, 3, 0, 11, 1, 2, 12, 5, 10, 14, 7],
        [1, 10, 13, 0, 6, 9, 8, 7, 4, 15, 14, 3, 11, 5, 2, 12]
    ],
    [
        [7, 13, 14, 3, 0, 6, 9, 10, 1, 2, 8, 5, 11, 12, 4, 15],
        [13, 8, 11, 5, 6, 15, 0, 3, 4, 7, 2, 12, 1, 10, 14, 9],
        [10, 6, 9, 0, 12, 11, 7, 13, 15, 1, 3, 14, 5, 2, 8, 4],
        [3, 15, 0, 6, 10, 1, 13, 8, 9, 4, 5, 11, 12, 7, 2, 14]
    ],
    [
        [2, 12, 4, 1, 7, 10, 11, 6, 8, 5, 3, 15, 13, 0, 14, 9],
        [14, 11, 2, 12, 4, 7, 13, 1, 5, 0, 15, 10, 3, 9, 8, 6],
        [4, 2, 1, 11, 10, 13, 7, 8, 15, 9, 12, 5, 6, 3, 0, 14],
        [11, 8, 12, 7, 1, 14, 2, 13, 6, 15, 0, 9, 10, 4, 5, 3]
    ],
    [
        [12, 1, 10, 15, 9, 2, 6, 8, 0, 13, 3, 4, 14, 7, 5, 11],
        [10, 15, 4, 2, 7, 12, 9, 5, 6, 1, 13, 14, 0, 11, 3, 8],
        [9, 14, 15, 5, 2, 8, 12, 3, 7, 0, 4, 10, 1, 13, 11, 6],
        [4, 3, 2, 12, 9, 5, 15, 10, 11, 14, 1, 7, 6, 0, 8, 13]
    ],
    [
        [4, 11, 2, 14, 15, 0, 8, 13, 3, 12, 9, 7, 5, 10, 6, 1],
        [13, 0, 11, 7, 4, 9, 1, 10, 14, 3, 5, 12, 2, 15, 8, 6],
        [1, 4, 11, 13, 12, 3, 7, 14, 10, 15, 6, 8, 0, 5, 9, 2],
        [6, 11, 13, 8, 1, 4, 10, 7, 9, 5, 0, 15, 14, 2, 3, 12]
    ],
    [
        [13, 2, 8, 4, 6, 15, 11, 1, 10, 9, 3, 14, 5, 0, 12, 7],
        [1, 15, 13, 8, 10, 3, 7, 4, 12, 5, 6, 11, 0, 14, 9, 2],
        [7, 11, 4, 1, 9, 12, 14, 2, 0, 6, 10, 13, 15, 3, 5, 8],
        [2, 1, 14, 7, 4, 10, 8, 13, 15, 12, 9, 0, 3, 5, 6, 11]
    ],
]


WEAK_KEYS_HEX = [
    # 4 слабкі ключі
    "0101010101010101",
    "FEFEFEFEFEFEFEFE",
    "E0E0E0E0F1F1F1F1",
    "1F1F1F1F0E0E0E0E",
    # 12 напівслабких ключів
    "011F011F010E010E", "1F011F010E010E01",
    "01E001E001F101F1", "E001E001F101F101",
    "01FE01FE01FE01FE", "FE01FE01FE01FE01",
    "1FE01FE00EF10EF1", "E01FE01FF10EF10E",
    "1FFE1FFE0EFE0EFE", "FE1FFE1FFE0EFE0E",
    "E0FEE0FEF1FEF1FE", "FEE0FEE0FEF1FEF1",
]


def _strip_parity(key: bytes) -> bytes:
    return bytes(b & 0xFE for b in key)


_WEAK_SET = {_strip_parity(bytes.fromhex(h)) for h in WEAK_KEYS_HEX}


def is_weak_key(key: bytes) -> bool:
    return _strip_parity(key) in _WEAK_SET


def bytes_to_bits(data):
    return [
        (byte >> (7 - i)) & 1
        for byte in data
        for i in range(8)
    ]


def bits_to_bytes(bits: list) -> bytes:
    out = bytearray()
    for i in range(0, len(bits), 8):
        v = 0
        for b in bits[i:i + 8]:
            v = (v << 1) | b
        out.append(v)
    return bytes(out)


def permute(bits: list, table: list) -> list:
    return [bits[i - 1] for i in table]


def xor(a: list, b: list) -> list:
    return [x ^ y for x, y in zip(a, b)]


def left_circular_shift(bits: list, n: int) -> list:
    return bits[n:] + bits[:n]


def check_key_requirements(key):
    if len(key) != 8:
        raise ValueError("Ключ має бути довжиною 64 біта (8 байт)")
    if is_weak_key(key):
        raise ValueError("Слабкий/напівслабкий ключ DES - використання заборонено!")


def generate_subkeys(key: bytes) -> list:
    check_key_requirements(key)
    key_56_bit = permute(bytes_to_bits(key), PERMUTED_CHOICE_1)
    c, d = key_56_bit[:28], key_56_bit[28:]
    subkeys = []
    for shift in SHIFTS:
        c, d = left_circular_shift(c, shift), left_circular_shift(d, shift)
        subkeys.append(permute(c + d, PERMUTED_CHOICE_2))
    return subkeys


def feistel(r: list, subkey: list) -> list:
    x = xor(permute(r, EXPANSION_PERMUTATION), subkey)
    out = []
    for box in range(8):
        chunk = x[box * 6:(box + 1) * 6]
        row = (chunk[0] << 1) | chunk[5]
        col = (chunk[1] << 3) | (chunk[2] << 2) | (chunk[3] << 1) | chunk[4]
        value = S_BOXES[box][row][col]
        out += [(value >> 3) & 1, (value >> 2) & 1, (value >> 1) & 1, value & 1]
    return permute(out, P_PERMUTATION)


def bit_entropy(bits: list) -> tuple:
    num_of_1 = sum(bits)
    p = num_of_1 / len(bits)
    if p in (0.0, 1.0):
        return num_of_1, p, 0.0
    h = -p * math.log2(p) - (1 - p) * math.log2(1 - p)
    return num_of_1, p, h


def _process_block(block: bytes, subkeys: list, trace: list = None) -> bytes:
    bits = permute(bytes_to_bits(block), INITIAL_PERMUTATION)
    l, r = bits[:32], bits[32:]
    if trace is not None:
        trace.append((0,) + bit_entropy(l + r))
    for round, key in enumerate(subkeys, start=1):
        l, r = r, xor(l, feistel(r, key))
        if trace is not None:
            trace.append((round,) + bit_entropy(l + r))
    return bits_to_bytes(permute(r + l, FINAL_PERMUTATION))


def pad(data: bytes) -> bytes:
    n = 8 - len(data) % 8
    return data + bytes([n]) * n


def unpad(data: bytes) -> bytes:
    if not data or len(data) % 8:
        raise ValueError("Некоректна довжина шифртексту")
    n = data[-1]
    if n < 1 or n > 8 or data[-n:] != bytes([n]) * n:
        raise ValueError("Некоректне доповнення (невірний ключ або пошкоджені дані)")
    return data[:-n]


def encrypt(data: bytes, key: bytes, trace: list = None) -> bytes:
    subkeys = generate_subkeys(key)
    data = pad(data)
    out = b""
    for i in range(0, len(data), 8):
        out += _process_block(
            data[i:i + 8],
            subkeys,
            trace if i == 0 else None
        )
    return out


def decrypt(data: bytes, key: bytes, trace: list = None) -> bytes:
    if len(data) % 8:
        raise ValueError("Довжина шифртексту має бути кратною 8 байтам")
    subkeys = generate_subkeys(key)[::-1]
    out = b""
    for i in range(0, len(data), 8):
        out += _process_block(
            data[i:i + 8],
            subkeys,
            trace if i == 0 else None
    )
    return unpad(out)


# ---------------------------------------------------------------------------
# Інтерфейс користувача # NOT STUDIED YET
# ---------------------------------------------------------------------------
def print_entropy(trace: list):
    print("\nЕнтропія появи біта '1' по раундах (64-бітний стан L||R, перший блок):")
    print("+-------+-----------+--------+-----------+")
    print("| Раунд | к-сть '1' |   p1   | H (біт)   |")
    print("+-------+-----------+--------+-----------+")
    for rnd, n1, p, h in trace:
        name = "IP" if rnd == 0 else str(rnd)
        print(f"| {name:>5} | {n1:>9} | {p:.4f} | {h:.7f} |")
    print("+-------+-----------+--------+-----------+")
    avg = sum(t[3] for t in trace[1:]) / (len(trace) - 1)
    print(f"Середня ентропія за 16 раундів: {avg:.7f} біт (ідеал = 1)")


def read_key():
    while True:
        try:
            key = input("Ключ: ").strip().encode("utf-8")
            check_key_requirements(key)
            return key
        except ValueError as e:
            print(f"Помилка: {e}")


if __name__ == "__main__":
    print("СТВОРЕННЯ ПРОГРАМНОЇ РЕАЛІЗАЦІЇ АЛГОРИТМУ ШИФРУВАННЯ DES")
    while True:
        print("\n1 - Зашифрувати\n2 - Розшифрувати\n0 - Вихід")
        option = input("Вибір: ").strip()

        if option == "0":
            break

        elif option == "1":
            key = read_key()
            text = input("Текст для шифрування: ").encode("utf-8")
            trace = []
            encrypted_text = encrypt(text, key, trace)
            print("Шифртекст (hex):", encrypted_text.hex().upper())
            print_entropy(trace)

        elif option == "2":
            key = read_key()
            try:
                encrypted_text = bytes.fromhex(input("Шифртекст (hex): ").strip())
                trace = []
                decrypted_text = decrypt(encrypted_text, key, trace)
                print("Відкритий текст:", decrypted_text.decode("utf-8", errors="replace"))
                print_entropy(trace)
            except ValueError as e:
                print(f"Помилка: {e}")

        else:
            print("Невідома опція")
