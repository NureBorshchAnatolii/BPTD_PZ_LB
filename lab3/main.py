import json, os, random, re, struct, zipfile, zlib, io
from flask import Flask, render_template, request

M32 = 0xFFFFFFFF


def _fmix32(h):
    h ^= h >> 16; h = (h * 0x85EBCA6B) & M32
    h ^= h >> 13; h = (h * 0xC2B2AE35) & M32
    h ^= h >> 16
    return h


def hash_int(data: bytes, bits: int = 8) -> int:
    h = 0x811C9DC5
    for i, b in enumerate(data):
        h ^= (b + ((i & 0xFF) << 8)) & M32
        h = (h * 0x01000193) & M32
        h ^= h >> 15
        h = (h * 0x2C1B3C6D) & M32
        h ^= h >> 12
    h = _fmix32(h ^ (len(data) & M32))
    mask = (1 << bits) - 1
    r = 0
    while h:
        r ^= h & mask
        h >>= bits
    return r


def hash_bits(data: bytes, bits: int = 8) -> str:
    return format(hash_int(data, bits), "0{}b".format(bits))


def hash_file(path: str, bits: int = 8) -> str:
    with open(path, "rb") as f:
        return hash_bits(f.read(), bits)


def avalanche_test(bits=8, trials=20000, length=64, seed=1):
    rnd = random.Random(seed)
    sum_ratio, changed = 0.0, 0
    for _ in range(trials):
        d = bytearray(rnd.randrange(256) for _ in range(length))
        h1 = hash_int(bytes(d), bits)
        p = rnd.randrange(length)
        d[p] ^= rnd.randrange(1, 256)
        diff = h1 ^ hash_int(bytes(d), bits)
        sum_ratio += bin(diff).count("1") / bits
        changed += diff != 0
    return sum_ratio / trials, changed / trials


SOURCE_EXT = {".py", ".c", ".cpp", ".h", ".java", ".js", ".cs", ".go", ".rs", ".php", ".sh", ".txt"}
SLASH_EXT = {".c", ".cpp", ".h", ".java", ".js", ".cs", ".go", ".rs", ".php"}

def file_kind(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".docx":
        return "docx"
    if ext == ".png":
        return "png"
    if ext in (".jpg", ".jpeg"):
        return "jpeg"
    if ext in SOURCE_EXT:
        return "source"
    raise ValueError(f"Непідтримуваний тип файлу: {ext}")


def _invisible(k, alphabet):
    return "".join(alphabet[int(c)] for c in bin(k)[2:])


def _docx_rewrite(data, transform):
    zin = zipfile.ZipFile(io.BytesIO(data))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            content = zin.read(info.filename)
            content = transform(info.filename, content)
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = info.external_attr
            zout.writestr(zi, content)
    return out.getvalue()


def mod_docx_invisible(data, k):
    text = _invisible(k, [" ", "\u00a0"])
    def tr(name, c):
        if name != "docProps/core.xml":
            return c
        s = c.decode("utf-8")
        s = re.sub(r"<dc:description>.*?</dc:description>|<dc:description\s*/>", "", s, flags=re.S)
        s = s.replace("</cp:coreProperties>",
                      '<dc:description xml:space="preserve">%s</dc:description></cp:coreProperties>' % text)
        return s.encode("utf-8")
    return _docx_rewrite(data, tr)


def mod_docx(data, k):
    par = ('<w:p><w:r><w:t xml:space="preserve">Зміна №%d: цей абзац додано для колізії.'
           '</w:t></w:r></w:p>' % k)
    def tr(name, c):
        if name != "word/document.xml":
            return c
        s = c.decode("utf-8")
        i = s.rfind("<w:sectPr")
        i = i if i != -1 else s.rfind("</w:body>")
        return (s[:i] + par + s[i:]).encode("utf-8")
    return _docx_rewrite(data, tr)


def mod_source_invisible(data, k):
    return data + _invisible(k, [" ", "\t"]).encode()


def mod_source_visible(data, k, ext=".py"):
    c = "//" if ext in SLASH_EXT else "#"
    return data + ("\n%s змінено, ітерація %d\n" % (c, k)).encode("utf-8")


def _png_chunk(typ, payload):
    return struct.pack(">I", len(payload)) + typ + payload + struct.pack(">I", zlib.crc32(typ + payload) & M32)


def _png_insert(data, text):
    i = data.rfind(b"IEND") - 4
    return data[:i] + _png_chunk(b"tEXt", b"Comment\x00" + text) + data[i:]


def _jpeg_insert(data, text):
    pos = 2
    if data[2:4] == b"\xff\xe0":
        pos = 4 + struct.unpack(">H", data[4:6])[0]
    seg = b"\xff\xfe" + struct.pack(">H", len(text) + 2) + text
    return data[:pos] + seg + data[pos:]


def mod_image_invisible(data, k, kind="png"):
    text = _invisible(k, [" ", "\xa0"]).encode("latin-1")
    return _png_insert(data, text) if kind == "png" else _jpeg_insert(data, text)


def mod_image_visible(data, k, kind="png"):
    text = ("changed %d" % k).encode("latin-1")
    return _png_insert(data, text) if kind == "png" else _jpeg_insert(data, text)


def modify(data, kind, ext, k, visible=False):
    if kind == "docx":
        return mod_docx(data, k)
    if kind == "source":
        return (mod_source_visible if visible else mod_source_invisible)(data, k, ext)
    return (mod_image_visible if visible else mod_image_invisible)(data, k, kind)


def make_collision_bytes(data, kind, ext, bits, visible=False, max_tries=100000):
    target = hash_int(data, bits)
    for k in range(1, max_tries + 1):
        cand = modify(data, kind, ext, k, visible)
        if cand != data and hash_int(cand, bits) == target:
            return cand, k
    raise RuntimeError("Колізію не знайдено за %d спроб" % max_tries)


def make_collision(path, bits=8, out=None, visible=False):
    kind, ext = file_kind(path), os.path.splitext(path)[1].lower()
    with open(path, "rb") as f:
        data = f.read()
    new, tries = make_collision_bytes(data, kind, ext, bits, visible)
    if out is None:
        root, e = os.path.splitext(path)
        out = root + ("_collision_visible" if visible else "_collision_invisible") + e
    with open(out, "wb") as f:
        f.write(new)
    return out, tries


def _is_prime(n, rounds=24):
    if n < 4:
        return n in (2, 3)
    if n % 2 == 0:
        return False
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for _ in range(rounds):
        a = random.randrange(2, n - 1)
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1: break
        else:
            return False
    return True

def _gen_prime(bits):
    while True:
        p = random.SystemRandom().getrandbits(bits) | (1 << (bits - 1)) | 1
        if _is_prime(p): return p

def rsa_keygen(bits=1024):
    e = 65537
    while True:
        p, q = _gen_prime(bits // 2), _gen_prime(bits // 2)
        phi = (p - 1) * (q - 1)
        if p != q and phi % e != 0:
            return {"n": p * q, "e": e, "d": pow(e, -1, phi)}

def _digest_to_m(digest_bits):
    return int("1" + digest_bits, 2)


def rsa_sign(digest_bits, key):
    return pow(_digest_to_m(digest_bits), key["d"], key["n"])


def rsa_verify(digest_bits, signature, key):
    return pow(signature, key["e"], key["n"]) == _digest_to_m(digest_bits)

KEYFILE = "rsa_keys.json"
def load_keys():
    if os.path.exists(KEYFILE):
        with open(KEYFILE) as f: return json.load(f)
    k = rsa_keygen()
    with open(KEYFILE, "w") as f: json.dump(k, f)
    return k


def ask_bits():
    while True:
        bits = input("Оберіть довжину хешу (2, 4 або 8 біт): ").strip()
        if bits in ("2", "4", "8"):
            return int(bits)
        print("Помилка! Можна вибрати тільки 2, 4 або 8.")


def ask_file():
    while True:
        path = input("Введіть шлях до файлу: ").strip().strip('"')
        if os.path.isfile(path):
            return path
        print("Файл не знайдено. Спробуйте ще раз.")


def ask_choice(question, options):
    while True:
        choice = input(question).strip()
        if choice in options:
            return choice
        print("Некоректний вибір. Спробуйте ще раз.")

app = Flask(__name__)

@app.route("/", methods=["GET", "POST"])
def index():
    digest = None
    filename = None
    error = None

    if request.method == "POST":
        file = request.files.get("file")
        bits = request.form.get("bits", "8")

        try:
            if not file or not file.filename:
                raise ValueError("Оберіть файл.")

            if bits not in ("2", "4", "8"):
                raise ValueError("Некоректна довжина хешу.")

            filename = os.path.basename(file.filename)
            file_kind(filename)
            data = file.read()
            digest = hash_bits(data, int(bits))

        except ValueError as ex:
            error = str(ex)

    return render_template(
        "index.html",
        digest=digest,
        filename=filename,
        error=error,
        bits=request.form.get("bits", "8")
    )

def run_console():
    while True:
        print("\nОберіть операцію:")
        print("1. Обчислити хеш файлу")
        print("2. Створити колізію")
        print("3. Перевірити лавинний ефект")
        print("4. Згенерувати RSA-ключі")
        print("5. Підписати файл")
        print("6. Перевірити цифровий підпис")
        print("0. Вийти")

        choice = ask_choice(
            "\nВаш вибір: ",
            ("0", "1", "2", "3", "4", "5", "6")
        )

        try:
            if choice == "1":
                path = ask_file()
                bits = ask_bits()
                digest = hash_file(path, bits)
                print(f"Хеш: {digest}")

            elif choice == "2":
                path = ask_file()
                bits = ask_bits()

                visible = ask_choice(
                    "\nТип колізії:\n"
                    "1. Непомітна зміна властивостей\n"
                    "2. Видима зміна змісту\n"
                    "Ваш вибір: ",
                    ("1", "2")
                ) == "2"

                out, tries = make_collision(
                    path,
                    bits=bits,
                    visible=visible
                )

                print("\nКолізію успішно створено!")
                print("Новий файл:", out)
                print("Кількість спроб:", tries)
                print("Хеш оригіналу:", hash_file(path, bits))
                print("Хеш нового файлу:", hash_file(out, bits))

            elif choice == "3":
                bits = ask_bits()
                avg, changed = avalanche_test(bits)
                print("Середня частка змінених біт: %.1f%%" % (avg * 100))
                print("Хеш змінився у %.1f%% випадків" % (changed * 100))

            elif choice == "4":
                if os.path.exists(KEYFILE):
                    confirm = ask_choice(
                        "Ключі вже існують. Перегенерувати їх? (1 - так, 2 - ні): ",
                        ("1", "2")
                    )
                    if confirm == "2":
                        print("Генерацію скасовано.")
                        continue
                    os.remove(KEYFILE)

                load_keys()
                print("\nRSA-ключі успішно згенеровано!")
                print("Файл з ключами:", KEYFILE)

            elif choice == "5":
                path = ask_file()
                bits = ask_bits()

                digest = hash_file(path, bits)
                signature = rsa_sign(digest, load_keys())

                print("\nФайл успішно підписано!")
                print("Хеш:", digest)
                print("Підпис (HEX):", format(signature, "x"))

            elif choice == "6":
                path = ask_file()
                bits = ask_bits()

                signature = input("Введіть цифровий підпис (HEX): ").strip()

                try:
                    signature = int(signature, 16)
                except ValueError:
                    print("Некоректний формат підпису.")
                    continue

                digest = hash_file(path, bits)
                valid = rsa_verify(digest, signature, load_keys())

                print("\nРезультат перевірки:")
                print("Хеш файлу:", digest)
                print("Підпис:", "ВІРНИЙ" if valid else "НЕВІРНИЙ")

            elif choice == "0":
                print("Завершення роботи програми.")
                break

        except (ValueError, RuntimeError, OSError, zipfile.BadZipFile) as ex:
            print("\nПомилка:", ex)


if __name__ == "__main__":
    mode = input("1 - Консоль, 2 - Вебінтерфейс: ")

    if mode == "1":
        run_console()
    elif mode == "2":
        app.run(debug=False)
