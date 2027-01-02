// Read only the public blog. No visitor headers, cookies or query strings go upstream.
const origin = "https://ejoliet.github.io/blog/";
const site = "https://blog.626733.xyz/";

async function published(path) {
  const res = await fetch(origin + path, {
    redirect: "manual", signal: AbortSignal.timeout(5000),
    cf: { cacheEverything: true, cacheTtlByStatus: { "200": 120, "300-599": 0 } }
  });
  if (res.status !== 200) throw new Error("Publication unavailable");
  return res;
}

export default {
  async fetch(request, env) {
    const path = new URL(request.url).pathname.slice(1);
    const local = () => env.ASSETS.fetch(request);
    if (!["GET", "HEAD"].includes(request.method) ||
        !/^[a-zA-Z0-9_./-]*$/.test(path) || path.includes("//") ||
        path.split("/").some(part => part.startsWith("."))) return local();

    const catalog = ["", "posts.json", "feed.xml"].includes(path) ||
      /^categories\/[a-z0-9-]+\/$/.test(path);
    const asset = catalog ? null : await local();
    if (asset && asset.status !== 404) return asset;

    try {
      // Only new, indexed posts may fill a gap in the static deployment.
      if (!catalog) {
        const slug = path.split("/")[0];
        if (!/^[a-z0-9-]+$/.test(slug)) return asset;
        const posts = await (await published("posts.json")).json();
        if (!posts.some(post => post.slug === slug)) return asset;
        if (path === slug) return Response.redirect(site + slug + "/", 301);
      }
      const remote = await published(path);
      const type = remote.headers.get("content-type") || "application/octet-stream";
      const headers = {
        "content-type": type, "cache-control": "public, max-age=60",
        "x-content-type-options": "nosniff", "x-blog-source": "github-pages",
        "access-control-allow-origin": "*"
      };
      let body = remote.body;
      if (path === "feed.xml") {
        const xml = await remote.text();
        if (!xml.includes("<rss ") || !xml.includes("</rss>")) throw new Error("Invalid RSS");
        body = xml.split("\n").map(line =>
          line.includes("<guid ") ? line : line.replaceAll(origin, site)).join("\n");
      } else if (path === "posts.json") {
        body = await remote.text();
        if (!Array.isArray(JSON.parse(body))) throw new Error("Invalid catalog");
      } else if (type.includes("text/html") && !path.includes("/code/")) {
        const html = await remote.text();
        if (!html.includes(origin)) throw new Error("Unexpected page");
        body = html.replaceAll(origin, site);
      }
      return new Response(request.method === "HEAD" ? null : body, { headers });
    } catch {
      return asset || local();
    }
  }
};
