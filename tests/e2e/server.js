// The site as in production: web/ at /app/ and the data files one level up. Node's own modules only, this machine only.
import { createReadStream } from "node:fs";
import { realpath, stat } from "node:fs/promises";
import { createServer } from "node:http";
import { extname, join, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { files } from "./data.js";

const port = Number(process.env.PORT);
const web = await realpath(fileURLToPath(new URL("../../web", import.meta.url)));
const types = {
  ".css": "text/css",
  ".html": "text/html",
  ".js": "text/javascript",
  ".png": "image/png",
  ".svg": "image/svg+xml",
  ".ttf": "font/ttf",
  ".txt": "text/plain",
  ".webmanifest": "application/manifest+json",
  ".webp": "image/webp",
};

/** The real path of a file inside web/, or null. Links and ".." are resolved first, so nothing outside can match. */
async function webFile(path) {
  try {
    const file = await realpath(join(web, path.endsWith("/") ? path + "index.html" : path));
    return file.startsWith(web + sep) && (await stat(file)).isFile() ? file : null;
  } catch {
    return null;
  }
}

createServer(async (request, response) => {
  const send = (status, type, body) => {
    response.writeHead(status, { "Content-Type": type, "Cache-Control": "no-store" });
    response.end(body);
  };
  if (request.method !== "GET" && request.method !== "HEAD") return send(405, "text/plain", "Not allowed");
  let path;
  try {
    path = decodeURIComponent(request.url.split("?")[0]);
  } catch {
    return send(400, "text/plain", "Bad request");
  }
  if (Object.hasOwn(files, path)) return send(200, "application/json", JSON.stringify(files[path]));
  const file = path.startsWith("/app/") ? await webFile(path.slice("/app".length)) : null;
  if (!file) return send(404, "text/plain", "Not found");
  response.writeHead(200, { "Content-Type": types[extname(file)] ?? "application/octet-stream", "Cache-Control": "no-store" });
  createReadStream(file).on("error", () => response.destroy()).pipe(response);
}).listen(port, "127.0.0.1");
