// Достаёт встроенный код graph.html для tsc. Строки остаются на своих местах, поэтому номера в ошибках верны.
import {mkdirSync, readFileSync, writeFileSync} from "node:fs";

const html = readFileSync("engine/graph.html", "utf8");
const from = html.lastIndexOf("<script>") + "<script>".length, to = html.lastIndexOf("</script>");
if (from < 8 || to < from) throw new Error("в graph.html не найден встроенный <script>");
mkdirSync("build.noindex", {recursive: true});
writeFileSync("build.noindex/graph.js", html.slice(0, from).replace(/[^\n]/g, "") + html.slice(from, to));
