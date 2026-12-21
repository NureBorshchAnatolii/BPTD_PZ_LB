(function (g) {
  const MIN_BITS = 256;
  const te = new TextEncoder(), td = new TextDecoder();
  const subtle = (g.crypto || require("crypto").webcrypto).subtle;
  const rnd = (n) => (g.crypto || require("crypto").webcrypto).getRandomValues(new Uint8Array(n));

  function modPow(b, e, m) {
    let r = 1n; b %= m;
    while (e > 0n) { if (e & 1n) r = r * b % m; b = b * b % m; e >>= 1n; }
    return r;
  }
  const toHex = (u8) => [...u8].map((b) => b.toString(16).padStart(2, "0")).join("");
  const fromHex = (s) => Uint8Array.from(s.match(/../g) || [], (h) => parseInt(h, 16));
  const big = (hex) => BigInt("0x" + hex);
  const hx = (n) => n.toString(16);

  function genPrivate(Q) {
    const bytes = Math.ceil(Q.toString(2).length / 8) + 8;
    return big(toHex(rnd(bytes))) % (Q - 3n) + 2n;
  }
  const publicKey = (x, A, Q) => modPow(A, x, Q);
  const sharedSecret = (y, x, Q) => modPow(y, x, Q);

  function isProbablePrime(n, rounds = 24) {
    if (n < 2n) return false;
    for (const p of [2n, 3n, 5n, 7n, 11n, 13n, 17n, 19n, 23n, 29n, 31n, 37n]) {
      if (n === p) return true;
      if (n % p === 0n) return false;
    }
    let d = n - 1n, s = 0;
    while ((d & 1n) === 0n) { d >>= 1n; s++; }
    for (let i = 0; i < rounds; i++) {
      const a = big(toHex(rnd(Math.ceil(n.toString(2).length / 8) + 8))) % (n - 3n) + 2n;
      let x = modPow(a, d, n);
      if (x === 1n || x === n - 1n) continue;
      let composite = true;
      for (let r = 1; r < s; r++) {
        x = x * x % n;
        if (x === n - 1n) { composite = false; break; }
      }
      if (composite) return false;
    }
    return true;
  }

  function validateParams(Q, A) {
    if (Q.toString(2).length < MIN_BITS) return "Q закороткий";
    const p = (Q - 1n) / 2n;
    if (!isProbablePrime(Q) || !isProbablePrime(p)) return "Q не є безпечним простим числом";
    if (A <= 1n || A >= Q - 1n) return "A поза допустимим діапазоном";
    if (modPow(A, 2n, Q) === 1n || modPow(A, p, Q) === 1n) return "A не є примітивним коренем";
    return null;
  }

  async function sha256hex(s) {
    return toHex(new Uint8Array(await subtle.digest("SHA-256", te.encode(s))));
  }
  async function fingerprint(k) {
    const h = (await sha256hex("fp|" + k)).slice(0, 12).toUpperCase();
    return h.match(/.{4}/g).join("-");
  }
  async function aesKey(k, epoch) {
    const raw = await subtle.digest("SHA-256", te.encode(`DH-CHAT|${epoch}|${k}`));
    return subtle.importKey("raw", raw, "AES-GCM", false, ["encrypt", "decrypt"]);
  }

  class Peer {
    constructor(name, send, emit) {
      this.name = name; this.send = send; this.emit = emit;
      this.epoch = 0; this.members = []; this.x = null; this.key = null; this.pending = [];
      this.Q = null; this.A = null; this.paramsId = null;
    }

    async handle(m) {
      if (m.type === "rekey") return this.rekey(m);
      if (m.type === "up" && m.epoch === this.epoch) {
        this.emit("raw", `GDH ← ${m.from}: проміжні значення (${m.list.length + 1} шт.)`);
        return this.up(m.list.map(big), big(m.cum));
      }
      if (m.type === "final" && m.epoch === this.epoch) {
        this.emit("raw", `GDH ← ${m.from}: фінальні значення`);
        return this.setKey(modPow(big(m.values[this.name]), this.x, this.Q), this.epoch);
      }
      if (m.type === "msg") {
        this.emit("raw", `MSG ← ${m.from}: iv=${m.iv.slice(0, 12)}… ct=${m.ct.slice(0, 40)}…`);
        return this.receive(m);
      }
    }

    async rekey(m) {
      this.epoch = m.epoch; this.members = m.members;
      this.key = null; this.pending = [];
      const id = m.q + "|" + m.a;
      if (id !== this.paramsId) {
        const Q = BigInt(m.q), A = BigInt(m.a);
        const err = validateParams(Q, A);
        if (err) {
          this.members = [];
          this.emit("key", null);
          return this.emit("system", `Параметри від сервера відхилено: ${err}`);
        }
        this.Q = Q; this.A = A; this.paramsId = id;
        this.emit("params", { Q, A });
      }
      this.x = genPrivate(this.Q);
      this.emit("members", this.members);
      this.emit("key", null);
      if (this.members.length < 2) return this.emit("system", "Ви в чаті самі. Чекаємо інших учасників…");
      this.emit("system", `Новий обмін ключами (епоха ${this.epoch}), учасників: ${this.members.length}`);
      if (this.members[0] === this.name) await this.up([], this.A);
    }

    async up(L, C) {
      const i = this.members.indexOf(this.name), n = this.members.length, x = this.x;
      if (i === n - 1) {
        const values = {};
        L.forEach((v, j) => (values[this.members[j]] = hx(modPow(v, x, this.Q))));
        this.send({ type: "final", epoch: this.epoch, values });
        await this.setKey(modPow(C, x, this.Q), this.epoch);
      } else {
        this.send({
          type: "up", epoch: this.epoch, to: this.members[i + 1],
          list: [...L.map((v) => modPow(v, x, this.Q)), C].map(hx), cum: hx(modPow(C, x, this.Q)),
        });
      }
    }

    async setKey(k, epoch) {
      const key = await aesKey(k, epoch);
      if (epoch !== this.epoch) return;
      this.key = key;
      const fp = await fingerprint(k);
      this.emit("key", { fp, k, x: this.x, epoch });
      this.emit("system", `Спільний ключ встановлено. Відбиток: ${fp}`);
      const p = this.pending; this.pending = [];
      for (const m of p) await this.receive(m);
    }

    aad(epoch, from) { return te.encode(`${epoch}|${from}`); }

    async say(text) {
      if (!this.key) { this.emit("system", "Ключ ще не встановлено – повідомлення не надіслано"); return false; }
      const iv = rnd(12);
      const ct = await subtle.encrypt({ name: "AES-GCM", iv, additionalData: this.aad(this.epoch, this.name) },
        this.key, te.encode(text));
      const pkt = { type: "msg", epoch: this.epoch, iv: toHex(iv), ct: toHex(new Uint8Array(ct)) };
      this.send(pkt);
      this.emit("raw", `MSG → iv=${pkt.iv.slice(0, 12)}… ct=${pkt.ct.slice(0, 40)}…`);
      return true;
    }

    async receive(m) {
      if (m.epoch !== this.epoch) return;
      if (!this.key) { this.pending.push(m); return; }
      try {
        const pt = await subtle.decrypt({ name: "AES-GCM", iv: fromHex(m.iv), additionalData: this.aad(m.epoch, m.from) },
          this.key, fromHex(m.ct));
        this.emit("chat", { from: m.from, text: td.decode(pt) });
      } catch (e) {
        this.emit("system", `Повідомлення від ${m.from} не пройшло перевірку автентичності`);
      }
    }
  }

  g.DH = { modPow, genPrivate, publicKey, sharedSecret, isProbablePrime, validateParams, Peer };
})(typeof window !== "undefined" ? window : globalThis);
if (typeof module !== "undefined") module.exports = globalThis.DH;