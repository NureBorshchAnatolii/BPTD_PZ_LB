import json
import os
import queue
import secrets
import threading

from flask import Flask, Response, jsonify, render_template, request

from dhparams import generate_params

app = Flask(__name__)

Q, A = generate_params(int(os.environ.get("DH_BITS", "512")))
print(f"[server] Q: {Q.bit_length()} біт, A = {str(A)[:20]}...")

lock = threading.Lock()
clients = {} 
order = []
epoch = 0
traffic = []


def push(token, obj):
    clients[token]["q"].put(obj)


def broadcast(obj, exclude=None):
    for t in clients:
        if t != exclude:
            push(t, obj)


def new_epoch():
    global epoch
    epoch += 1
    broadcast({"type": "rekey", "epoch": epoch, "members": list(order), "q": str(Q), "a": str(A)})
    print(f"[server] епоха {epoch}, учасники: {order}")


def drop(token):
    with lock:
        c = clients.pop(token, None)
        if c and c["name"] in order:
            order.remove(c["name"])
            print(f"[server] {c['name']} вийшов")
            if order:
                new_epoch()


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/join")
def join():
    name = (request.get_json().get("name") or "").strip()[:24]
    with lock:
        if not name or name in order:
            return jsonify(error="Ім'я порожнє або вже зайняте"), 409
        token = secrets.token_hex(16)
        clients[token] = {"name": name, "q": queue.Queue()}
        order.append(name)
        new_epoch()
    return jsonify(token=token)


@app.get("/events")
def events():
    token = request.args.get("token", "")
    if token not in clients:
        return "unknown token", 403
    q = clients[token]["q"]

    def stream():
        try:
            while True:
                try:
                    yield f"data: {json.dumps(q.get(timeout=10))}\n\n"
                except queue.Empty:
                    yield ": ping\n\n"
        finally:
            drop(token)

    return Response(stream(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

@app.post("/send")
def send():
    m = request.get_json()
    with lock:
        me = clients.get(m.pop("token", ""))
        if not me:
            return jsonify(error="unknown token"), 403
        m["from"] = me["name"]
        t = m.get("type")
        if t == "up":
            target = next((k for k, c in clients.items() if c["name"] == m.get("to")), None)
            if target:
                push(target, m)
        elif t in ("final", "msg"):
            if t == "msg":
                traffic.append(m)
                del traffic[:-50]
                print(f"[server] {m['from']}: ct={m['ct'][:48]}... (сервер не може прочитати)")
            broadcast(m, exclude=next(k for k, c in clients.items() if c is me))
    return jsonify(ok=True)


@app.post("/leave")
def leave():
    token = (request.get_json(silent=True) or {}).get("token") or request.args.get("token", "")
    drop(token)
    return jsonify(ok=True)


@app.get("/server-view")
def server_view():
    return jsonify(traffic)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, threaded=True)