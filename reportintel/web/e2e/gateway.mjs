// Does for the browser test what Caddy does in production: /api goes to the backend, everything else to the web server.
import http from "node:http";
import net from "node:net";

const port = (url) => (url.startsWith("/api/") ? 8800 : 3100);
http.createServer((req, res) => {
  const up = http.request({ host: "127.0.0.1", port: port(req.url), path: req.url, method: req.method, headers: { ...req.headers, "x-forwarded-for": req.socket.remoteAddress } }, (r) => { res.writeHead(r.statusCode, r.headers); r.pipe(res); });
  up.on("error", () => { if (!res.headersSent) res.writeHead(502); res.end(); });
  req.pipe(up);
}).on("upgrade", (req, socket, head) => {
  const up = net.connect(port(req.url), "127.0.0.1", () => {
    up.write(`${req.method} ${req.url} HTTP/1.1\r\n${Object.entries(req.headers).map(([k, v]) => `${k}: ${v}`).join("\r\n")}\r\n\r\n`);
    up.write(head); up.pipe(socket); socket.pipe(up);
  });
  up.on("error", () => socket.destroy()); socket.on("error", () => up.destroy());
}).listen(8810);
