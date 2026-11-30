import { createRequire } from "module";
const DH = createRequire(import.meta.url)("./static/dhcore.js");
const base = "http://127.0.0.1:5000";
const post = (p, b) => fetch(base + p, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) });

const xb = DH.genPrivate(), xc = DH.genPrivate();
console.assert(DH.sharedSecret(DH.publicKey(xc), xb) === DH.sharedSecret(DH.publicKey(xb), xc), "2-party DH");

async function client(name) {
  const log = { keys: [], chat: [] };
  const { token } = await (await post("/join", { name })).json();
  const peer = new DH.Peer(name, (o) => post("/send", { ...o, token }), (k, d) => {
    if (k === "key" && d) log.keys.push(d.fp); if (k === "chat") log.chat.push(d);
  });
  const res = await fetch(base + "/events?token=" + token);
  (async () => {
    const dec = new TextDecoder(); let buf = "";
    for await (const chunk of res.body) {
      buf += dec.decode(chunk, { stream: true });
      let i; while ((i = buf.indexOf("\n\n")) >= 0) {
        const ev = buf.slice(0, i); buf = buf.slice(i + 2);
        if (ev.startsWith("data: ")) await peer.handle(JSON.parse(ev.slice(6)));
      }
    }
  })().catch(() => {});
  return { name, token, peer, log, res };
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const cs = [];
for (const n of ["Anna", "Bob", "Carol", "Dave"]) cs.push(await client(n));
await sleep(1500);
const fps = cs.map((c) => c.log.keys.at(-1));
console.log("відбитки:", fps);
console.assert(fps.every((f) => f && f === fps[0]), "ключі збігаються");

await cs[1].peer.say("Привіт усім!"); await sleep(500);
for (const c of cs) console.log(c.name, JSON.stringify(c.log.chat));
console.assert(cs[0].log.chat.some((m) => m.text === "Привіт усім!" && m.from === "Bob"));

await post("/leave", { token: cs[3].token }); await sleep(1500);
const fps2 = cs.slice(0, 3).map((c) => c.log.keys.at(-1));
console.log("після виходу Dave:", fps2);
console.assert(fps2.every((f) => f === fps2[0]) && fps2[0] !== fps[0], "новий ключ");
await cs[0].peer.say("ще працює"); await sleep(500);
console.assert(cs[2].log.chat.some((m) => m.text === "ще працює"));
const sv = await (await fetch(base + "/server-view")).json();
console.log("сервер бачить:", JSON.stringify(sv[0]).slice(0, 140));
console.log("OK"); process.exit(0);
