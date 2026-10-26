from dotenv import load_dotenv

import mailer
import otp

load_dotenv()


def new_key(text):
    seed = input("Seed (Enter - truly random key): ").strip()
    return otp.generate_key(len(text.encode("utf-8")), seed)


def read_key(cipher):
    key = input("Key (hex, Enter - use seed instead): ").strip()
    if key:
        return bytes.fromhex(key)
    return otp.generate_key(len(cipher), input("Seed: ").strip())


def encrypt_action():
    text = input("Text: ")
    key = new_key(text)
    print("Cipher:", otp.encrypt(text, key).hex())
    print("Key:", key.hex())


def decrypt_action():
    cipher = bytes.fromhex(input("Cipher (hex): ").strip())
    print(otp.decrypt(cipher, read_key(cipher)))


def send_action():
    to = input("To: ").strip()
    subject = input("Subject: ")
    text = input("Text: ")
    key = new_key(text)
    mailer.send(to, subject, otp.encrypt(text, key).hex())
    print("Sent. Pass the seed or this key to the recipient by another channel:")
    print("Key:", key.hex())


def receive_action():
    mails = mailer.fetch()
    if not mails:
        print("No e-mails")
        return
    for i, mail in enumerate(mails, 1):
        print(i, mail["from"], "|", mail["subject"])
    mail = mails[int(input("Number: ")) - 1]
    try:
        cipher = bytes.fromhex(mail["body"])
    except ValueError:
        raise ValueError("This e-mail is not an encrypted message (body is not hex)")
    print(otp.decrypt(cipher, read_key(cipher)))


MENU = {
    "1": ("Encrypt", encrypt_action),
    "2": ("Decrypt", decrypt_action),
    "3": ("Send encrypted e-mail", send_action),
    "4": ("Receive and decrypt e-mail", receive_action),
}


def main():
    while True:
        print()
        for number, (title, _) in MENU.items():
            print(number, title)
        print("0 Exit")
        choice = input("> ").strip()
        if choice == "0":
            break
        if choice in MENU:
            try:
                MENU[choice][1]()
            except Exception as e:
                print("Error:", e)


if __name__ == "__main__":
    main()
