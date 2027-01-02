// node --test .github/test-blog.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import worker from "../blog/published.mjs";

test("a missed build still publishes new articles while retaining the local site", async t => {
  const site = "https://blog.626733.xyz/";
  const gh = "https://ejoliet.github.io/blog/";
  const files = new Map(["index.html", "posts.json", "feed.xml", "categories/roman/index.html",
    "zarr-repair/index.html", "zarr-repair/code/README.md"].map(name =>
    [name.replace(/index.html$/, ""), readFileSync("blog/" + name, "utf8")]));
  const env = { ASSETS: { fetch(req) {
    return ["/", "/existing/"].includes(new URL(req.url).pathname)
      ? new Response("local") : new Response("missing", { status: 404 });
  }}};
  const read = (path, method="GET") => worker.fetch(new Request(site + path + "?q=private", {
    method, headers: {cookie: "test"}
  }), env);
  const seen = [];
  t.mock.method(globalThis, "fetch", async (url, options) => {
    seen.push([url, options]);
    const path = url.slice(gh.length);
    return files.has(path) ? new Response(files.get(path), {
      headers: { "content-type": path.endsWith("/") || !path ? "text/html" : "text/plain" }
    }) : new Response(null, {status:404});
  });
  assert.equal(await (await read("existing/")).text(), "local");
  assert.equal(seen.length, 0);
  for (const path of ["", "categories/roman/", "zarr-repair/"]) {
    assert.equal(await (await read(path)).text(), files.get(path).replaceAll(gh, site));
  }
  assert.equal((await read("zarr-repair")).headers.get("location"), site+"zarr-repair/");
  const code = "zarr-repair/code/README.md";
  assert.equal(await (await read(code)).text(), files.get(code));
  const feed = await (await read("feed.xml")).text();
  assert.ok(feed.includes("<link>"+site+"zarr-repair/</link>"));
  assert.ok(feed.includes('isPermaLink="true">'+gh+"zarr-repair/"));
  assert.equal((await read("posts.json", "HEAD")).body, null);
  assert.equal((await read("unlisted/")).status, 404);
  assert.equal((await read("zarr-repair/%2Ffile")).status, 404);
  assert.ok(seen.every(([url, opts]) => url.startsWith(gh) && !url.includes("?") &&
    !opts.headers && opts.redirect === "manual"));
  files.clear();
  assert.equal(await (await read("")).text(), "local");
});
