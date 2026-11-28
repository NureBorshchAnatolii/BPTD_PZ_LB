(function (g) {
  const Q = BigInt("9481855666741034504738677450886348803805889466229470907324441495867665600613589308276792483090920309032375179957175128747132465909342360625671216505525119");
  const A = 19n;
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

  function genPrivate() {
    return big(toHex(rnd(72))) % (Q - 3n) + 2n;
  }
  const publicKey = (x) => modPow(A, x, Q);     
  const sharedSecret = (y, x) => modPow(y, x, Q);  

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
    }

    async handle(m) {
      if (m.type === "rekey") return this.rekey(m);
      if (m.type === "up" && m.epoch === this.epoch) {
        this.emit("raw", `GDH ← ${m.from}: проміжні значення (${m.list.length + 1} шт.)`);
        return this.up(m.list.map(big), big(m.cum));
      }
      if (m.type === "final" && m.epoch === this.epoch) {
        this.emit("raw", `GDH ← ${m.from}: фінальні значення`);
        return this.setKey(modPow(big(m.values[this.name]), this.x, Q), this.epoch);
      }
      if (m.type === "msg") {
        this.emit("raw", `MSG ← ${m.from}: iv=${m.iv.slice(0, 12)}… ct=${m.ct.slice(0, 40)}…`);
        return this.receive(m);
      }
    }

    async rekey(m) {
      this.epoch = m.epoch; this.members = m.members;
      this.x = genPrivate();
      this.key = null; this.pending = [];
      this.emit("members", this.members);
      this.emit("key", null);
      if (this.members.length < 2) return this.emit("system", "Ви в чаті самі. Чекаємо інших учасників…");
      this.emit("system", `Новий обмін ключами (епоха ${this.epoch}), учасників: ${this.members.length}`);
      if (this.members[0] === this.name) await this.up([], A);
    }

    async up(L, C) {
      const i = this.members.indexOf(this.name), n = this.members.length, x = this.x;
      if (i === n - 1) {
        const values = {};
        L.forEach((v, j) => (values[this.members[j]] = hx(modPow(v, x, Q))));
        this.send({ type: "final", epoch: this.epoch, values });
        await this.setKey(modPow(C, x, Q), this.epoch);
      } else {
        this.send({
          type: "up", epoch: this.epoch, to: this.members[i + 1],
          list: [...L.map((v) => modPow(v, x, Q)), C].map(hx), cum: hx(modPow(C, x, Q)),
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
        this.emit("system", `⚠ Повідомлення від ${m.from} не пройшло перевірку автентичності`);
      }
    }
  }

  g.DH = { Q, A, modPow, genPrivate, publicKey, sharedSecret, Peer };
})(typeof window !== "undefined" ? window : globalThis);
if (typeof module !== "undefined") module.exports = globalThis.DH;
