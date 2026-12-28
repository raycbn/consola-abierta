// Catches defects the other validators miss: unclosed attributes, relative or
// one-way hreflang, articles missing from RSS, invalid XML, unsized images and real machine names.
const fs = require("fs");
const path = require("path");
const ROOT = __dirname;
const ORIGIN = "https://consolaabierta.com";
const failures = [];
const read = f => fs.readFileSync(path.join(ROOT, f), "utf8");
const urls = [...read("sitemap.xml").matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1]);
const fileFor = url => (url.slice(ORIGIN.length + 1) || "") + "index.html";
const alternates = html => [...html.matchAll(/<link\b[^>]*hreflang="([^"]+)"[^>]*href="([^"]+)"/g)].map(m => ({ lang: m[1], href: m[2] }));
const extra = ["es/aviso-legal/index.html", "en/legal-notice/index.html", "es/privacidad/index.html", "en/privacy/index.html"];
const pages = [...new Set([...urls.map(fileFor), ...extra])];

for (const file of pages) {
  const html = read(file);
  const self = ORIGIN + "/" + file.replace(/index\.html$/, "");
  for (const m of html.matchAll(/\s(?:href|src|class|id|alt)="([^"]*)"/g)) {
    if (/[<>]/.test(m[1])) failures.push(`${file}: unclosed attribute near ${m[1].slice(0, 60)}`);
  }
  for (const a of alternates(html)) {
    if (!a.href.startsWith(ORIGIN + "/")) { failures.push(`${file}: hreflang must be absolute: ${a.href}`); continue; }
    const target = path.join(ROOT, fileFor(a.href));
    if (!fs.existsSync(target)) failures.push(`${file}: hreflang target missing: ${a.href}`);
    else if (!alternates(fs.readFileSync(target, "utf8")).some(b => b.href === self)) failures.push(`${file}: hreflang not reciprocal: ${a.href}`);
  }
  for (const img of html.match(/<img\b[^>]*>/g) || []) {
    if (!/\bwidth="\d+"/.test(img) || !/\bheight="\d+"/.test(img)) failures.push(`${file}: image without dimensions`);
    if (!/\balt="/.test(img)) failures.push(`${file}: image without alt`);
  }
}

const articles = JSON.parse(read("search-index.json")).articles;
for (const [feed, lang] of [["feed.xml", "es"], ["en/feed.xml", "en"]]) {
  const xml = read(feed);
  for (const a of articles.filter(x => x.lang === lang)) {
    if (!xml.includes(`<link>${ORIGIN}${a.url}</link>`)) failures.push(`${feed}: missing ${a.url}`);
  }
}
for (const feed of ["feed.xml", "en/feed.xml", "sitemap.xml"]) {
  if (/&(?!amp;|lt;|gt;|quot;|apos;|#)/.test(read(feed))) failures.push(`${feed}: unescaped ampersand, invalid XML`);
}
for (const lab of fs.readdirSync(path.join(ROOT, "labs/llm-engineering"))) {
  const host = (read(`labs/llm-engineering/${lab}/reports/metrics.json`).match(/"host":\s*"([^"]*)"/) || [])[1];
  if (host && host !== "lab-workstation") failures.push(`${lab}: replace the machine name with lab-workstation before publishing`);
}
console.log(`Page quality audit: ${pages.length} pages, ${articles.length} articles.\nFailures: ${failures.length}`);
if (failures.length) { failures.forEach(f => console.error("- " + f)); process.exit(1); }
console.log("ALL PAGE QUALITY CHECKS PASSED");
