import base64
import hashlib
import hmac
import json
import logging
import os
import sqlite3
import uuid

from authlib.integrations.flask_client import OAuth
from dotenv import load_dotenv
from flask import Flask, redirect, render_template, request, session, url_for

load_dotenv()

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-change-me"),
    DATABASE=os.environ.get("DATABASE", "shop.db"),
    LIQPAY_PUBLIC_KEY=os.environ.get("LIQPAY_PUBLIC_KEY", ""),
    LIQPAY_PRIVATE_KEY=os.environ.get("LIQPAY_PRIVATE_KEY", ""),
    BASE_URL=os.environ.get("PUBLIC_BASE_URL", "http://localhost:5000").rstrip("/"),
)

log = logging.getLogger("payments")
log.setLevel(logging.INFO)
_fmt = logging.Formatter("%(asctime)s [PAYMENT] %(message)s", "%Y-%m-%d %H:%M:%S")
for _h in (logging.StreamHandler(), logging.FileHandler("payments.log", encoding="utf-8")):
    _h.setFormatter(_fmt)
    log.addHandler(_h)

LIQPAY_URL = "https://www.liqpay.ua/api/3/checkout"
PRICE = 1000

oauth = OAuth(app)
google = oauth.register(
    "google",
    client_id=os.environ.get("GOOGLE_CLIENT_ID", ""),
    client_secret=os.environ.get("GOOGLE_CLIENT_SECRET", ""),
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)

@app.route("/login")
def login():
    return google.authorize_redirect(app.config["BASE_URL"] + "/auth")

@app.route("/auth")
def auth():
    token = google.authorize_access_token()
    session["user"] = token["userinfo"]["email"]
    return redirect("/")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

def db():
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS product (id INTEGER PRIMARY KEY, name TEXT, stock INTEGER)")
        c.execute("CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, kind TEXT, amount REAL, status TEXT)")
        if c.execute("SELECT 1 FROM product").fetchone() is None:
            c.execute("INSERT INTO product (name, stock) VALUES ('ЗАЗ 968', 3)")

def sign(data):
    key = app.config["LIQPAY_PRIVATE_KEY"]
    return base64.b64encode(hashlib.sha1((key + data + key).encode()).digest()).decode()

def pay_page(order_id, amount, description, action):
    params = {
        "version": 3,
        "public_key": app.config["LIQPAY_PUBLIC_KEY"],
        "action": action,
        "amount": amount,
        "currency": "UAH",
        "description": description,
        "order_id": order_id,
        "sandbox": 1,
        "language": "uk",
        "result_url": f"{app.config['BASE_URL']}/result/{order_id}",
        "server_url": f"{app.config['BASE_URL']}/callback",
    }
    data = base64.b64encode(json.dumps(params).encode()).decode()
    return render_template("pay.html", url=LIQPAY_URL, data=data, signature=sign(data),
                           amount=amount, description=description)

def show_index(msg=None):
    with db() as c:
        product = c.execute("SELECT * FROM product").fetchone()
    return render_template("index.html", product=product, price=PRICE,
                           user=session.get("user"), msg=msg)

@app.route("/")
def index():
    return show_index()

@app.post("/buy")
def buy():
    if "user" not in session:
        return redirect(url_for("login"))
    with db() as c:
        if c.execute("SELECT stock FROM product").fetchone()["stock"] <= 0:
            return show_index("Товар закінчився")
        order_id = uuid.uuid4().hex
        c.execute("INSERT INTO orders VALUES (?, 'buy', ?, 'pending')", (order_id, PRICE))
    log.info("ORDER CREATED  order=%s kind=buy amount=%s user=%s", order_id, PRICE, session["user"])
    return pay_page(order_id, PRICE, "ЗАЗ 968", "pay")

@app.post("/donate")
def donate():
    try:
        amount = round(float(request.form["amount"].replace(",", ".")), 2)
    except (KeyError, ValueError):
        amount = 0
    if not 1 <= amount <= 100000:
        return show_index("Вкажіть суму від 1 до 100000 грн")
    order_id = uuid.uuid4().hex
    with db() as c:
        c.execute("INSERT INTO orders VALUES (?, 'donate', ?, 'pending')", (order_id, amount))
    log.info("ORDER CREATED  order=%s kind=donate amount=%s", order_id, amount)
    return pay_page(order_id, amount, "Пожертва", "paydonate")

@app.route("/result/<order_id>", methods=["GET", "POST"])
def result(order_id):
    with db() as c:
        order = c.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if order is None:
        return "Замовлення не знайдено", 404
    return render_template("result.html", order=order)

@app.post("/callback")
def callback():
    data = request.form.get("data", "")
    signature = request.form.get("signature", "")
    if not hmac.compare_digest(sign(data).encode(), signature.encode()):
        log.warning("REJECTED       bad signature from %s", request.remote_addr)
        return "bad signature", 400

    info = json.loads(base64.b64decode(data))
    amount = float(info["amount"])
    log.info("CALLBACK        order=%s status=%s amount=%s %s payment_id=%s card=%s",
             info.get("order_id"), info.get("status"), amount, info.get("currency"),
             info.get("payment_id"), info.get("sender_card_mask2", "-"))

    with db() as c:
        order = c.execute("SELECT * FROM orders WHERE id = ?", (info["order_id"],)).fetchone()
        if order is None:
            log.warning("REJECTED       unknown order %s", info["order_id"])
            return "unknown order", 400

        if info["status"] in ("success", "sandbox"):
            if order["kind"] == "buy" and amount != order["amount"]:
                log.warning("REJECTED       wrong amount for order %s: got %s, expected %s",
                            order["id"], amount, order["amount"])
                return "wrong amount", 400

            changed = c.execute("UPDATE orders SET status = 'paid', amount = ? WHERE id = ? AND status != 'paid'",
                                (amount, order["id"])).rowcount
            if not changed:
                log.info("DUPLICATE       order %s already paid, ignored", order["id"])
            elif order["kind"] == "buy":
                c.execute("UPDATE product SET stock = stock - 1 WHERE stock > 0")
                left = c.execute("SELECT stock FROM product").fetchone()["stock"]
                log.info("PAID            order=%s kind=buy amount=%s -> stock left: %s", order["id"], amount, left)
            else:
                log.info("PAID            order=%s kind=donate amount=%s (thank you!)", order["id"], amount)
        elif info["status"] in ("failure", "error"):
            c.execute("UPDATE orders SET status = 'failed' WHERE id = ? AND status = 'pending'", (order["id"],))
            log.info("FAILED          order=%s reason=%s -> stock unchanged",
                     order["id"], info.get("err_description") or info.get("err_code") or "-")
        else:
            log.info("OTHER STATUS    order=%s status=%s (order left as is)", order["id"], info["status"])
    return "ok"

init_db()

if __name__ == "__main__":
    app.run(port=5000)
