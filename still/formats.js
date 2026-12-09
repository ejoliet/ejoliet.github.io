// The same parser handles downloaded feeds and local article files.
const ATOM = "http://www.w3.org/2005/Atom";
const kids = (node, name) => Array.from(node?.children || []).filter((el) => el.localName === name);
const childText = (node, name) => kids(node, name)[0]?.textContent.trim() || "";

export function xmlDocument(raw) {
    // Some RSS generators concatenate namespace declarations on the root element.
    const xml = raw.replace(/^(\s*(?:<\?xml[^?]*\?>\s*)?<rss\b[^>]*>)/i,
        root => root.replace(/(["'])(?=xmlns(?::[\w.-]+)?=)/g, "$1 "));
    const doc = new DOMParser().parseFromString(xml, "application/xml");
    if (doc.getElementsByTagNameNS("*", "parsererror").length) throw Error("The XML is malformed.");
    return doc;
}

function articleURL(value, base) {
    if (!value) return null;
    try {
        return safeURL(new URL(value, base || undefined).href);
    } catch {
        return null;
    }
}

function photo(value, base) {
    const url = articleURL(value, base);
    return url?.startsWith("https://") ? url : undefined;
}
function articleMedia(node, base) {
    for (const el of node.getElementsByTagName("*")) {
        const kind = el.localName, type = el.getAttribute("type") || "";
        const isImage = kind === "thumbnail" || (kind === "content" && el.getAttribute("medium") === "image") || type.startsWith("image/");
        if (isImage) {
            const url = photo(el.getAttribute("url") || el.getAttribute("href"), base);
            if (url) return url;
        }
    }
    const html = childText(node, "encoded") || childText(node, "content") || childText(node, "description");
    if (html.includes("<img")) {
        const template = document.createElement("template");
        template.innerHTML = html;
        const img = [...template.content.querySelectorAll("img[src]")].find(el =>
            !["1","0"].includes(el.getAttribute("width")) && !["1","0"].includes(el.getAttribute("height")));
        return photo(img?.getAttribute("src"), base);
    }
}
export function parseDocument(raw, sourceURL) {
    const doc =
        typeof raw === "string" ? (raw.trimStart().startsWith("{") ? JSON.parse(raw) : xmlDocument(raw)) : raw;
    if (!(doc instanceof XMLDocument)) {
        if (!/^https:\/\/jsonfeed\.org\/version\/1(?:\.1)?$/.test(doc.version) || !Array.isArray(doc.items))
            throw Error("Choose a JSON Feed or a Still subscription file.");
        const self = articleURL(doc.feed_url, sourceURL);
        const items = (sourceURL ? doc.items.slice(0,150) : doc.items).map((item) => ({
            guid: item.id,
            tags: Array.isArray(item.tags) ? item.tags : [],
            image: photo(item.image || item.banner_image, sourceURL || self),
            title: item.title || item.content_text?.slice(0, 90),
            link: articleURL(item.url || item.external_url, sourceURL || self),
            summary: item.summary || item.content_text || text(item.content_html),
            date: item.date_published || item.date_modified,
        }));
        return { title: doc.title, self, items };
    }
    const root = doc.documentElement;
    const atom = root.localName === "feed" && root.namespaceURI === ATOM;
    const channel = atom ? root : kids(root, "channel")[0];
    if (!channel || (!atom && !["rss", "RDF"].includes(root.localName)))
        throw Error("Choose an OPML, RSS, Atom, JSON Feed or Still file.");
    const selfLink = kids(channel, "link").find((el) => el.getAttribute("rel") === "self");
    const baseFor = (el, base) => {
        const ancestors = [];
        for (; el; el = el.parentElement) ancestors.unshift(el);
        for (const node of ancestors) base = articleURL(node.getAttribute("xml:base"), base) || base;
        return base;
    };
    const self = articleURL(selfLink?.getAttribute("href"), baseFor(selfLink, sourceURL));
    const nodes = kids(atom || root.localName === "RDF" ? root : channel, atom ? "entry" : "item");
    const items = (sourceURL ? nodes.slice(0,150) : nodes).map(
        (node) => {
            const linkNode = kids(node, "link").find(
                (el) => !el.hasAttribute("rel") || el.getAttribute("rel") === "alternate",
            );
            const rawLink = atom ? linkNode?.getAttribute("href") : linkNode?.textContent.trim();
            return {
                guid: childText(node, "id") || childText(node, "guid"),
                title: childText(node, "title"),
                tags: [...kids(node, "category"), ...kids(node,"subject")].map(el => el.getAttribute("term") || el.textContent),
                image: articleMedia(node, baseFor(node, sourceURL || self) || rawLink),
                link: articleURL(rawLink, baseFor(linkNode, sourceURL || self)),
                summary: text(
                    childText(node, "summary") ||
                        childText(node, "description") ||
                        childText(node, "content") ||
                        childText(node, "encoded"),
                ),
                date:
                    childText(node, "pubDate") ||
                    childText(node, "published") ||
                    childText(node, "updated") ||
                    childText(node, "date"),
            };
        },
    );
    return { title: childText(channel, "title"), self, items };
}

export function parseOPML(doc) {
    const feeds = [];
    function visit(parent, folders) {
        for (const node of kids(parent, "outline")) {
            const name = node.getAttribute("title") || node.getAttribute("text") || "";
            const url = node.getAttribute("xmlUrl");
            if (url) feeds.push({ url, name, customName: !!name, folders });
            else visit(node, name ? [...folders, name] : folders);
        }
    }
    const body = kids(doc.documentElement, "body")[0];
    if (!body) throw Error("The OPML file has no subscription list.");
    visit(body, []);
    return { type: "still-feeds", feeds };
}

export function exportOPML(feeds) {
    const doc = xmlDocument(
        '<opml version="2.0"><head><title>Still subscriptions</title></head><body/></opml>',
    );
    const body = doc.querySelector("body");
    const folders = new Map();
    for (const feed of feeds) {
        let parent = body;
        const path = [];
        for (const folder of feed.folders || []) {
            path.push(folder);
            const key = JSON.stringify(path);
            if (!folders.has(key)) {
                const node = doc.createElement("outline");
                node.setAttribute("text", folder);
                parent.append(node);
                folders.set(key, node);
            }
            parent = folders.get(key);
        }
        const node = doc.createElement("outline");
        for (const [key, val] of Object.entries({
            type: "rss",
            text: feed.name,
            title: feed.name,
            xmlUrl: feed.url,
        }))
            node.setAttribute(key, val);
        parent.append(node);
    }
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(doc);
}

export function exportStories(format, title, articles) {
    const home = new URL("./", location.href).href;
    const feedID = "urn:still:view:" + id(home + "|" + title);
    const updated = new Date(
        articles.reduce((max, a) => Math.max(max, a.timestamp), 0) || Date.now(),
    ).toISOString();
    const entries = articles.map((a) => ({
        id: "urn:still:story:" + a.id,
        title: a.title,
        url: safeURL(a.link) || undefined,
        tags: a.tags?.length ? a.tags : undefined,
        image: a.image || undefined,
        content_text: a.summary || a.title,
        date_published: new Date(a.timestamp).toISOString(),
    }));
    if (format === "jsonfeed") {
        download(
            "still-stories.json",
            JSON.stringify(
                { version: "https://jsonfeed.org/version/1.1", title, home_page_url: home, items: entries },
                null,
                2,
            ),
            "application/feed+json",
        );
        return;
    }
    const atom = format === "atom";
    const body = entries
        .map((item) =>
            atom
                ? `<entry>${(item.tags || []).map(t => `<category term="${esc(t)}"/>`).join("")}<id>${item.id}</id><title>${esc(item.title)}</title><updated>${item.date_published}</updated>${item.url ? `<link href="${esc(item.url)}"/>` : ""}<content type="text">${esc(item.content_text)}</content></entry>`
                : `<item>${(item.tags || []).map(t => `<category>${esc(t)}</category>`).join("")}<guid isPermaLink="false">${item.id}</guid><title>${esc(item.title)}</title>${item.url ? `<link>${esc(item.url)}</link>` : ""}<pubDate>${new Date(item.date_published).toUTCString()}</pubDate><description>${esc(item.content_text)}</description></item>`,
        )
        .join("\n");
    const xml = atom
        ? `<feed xmlns="${ATOM}"><id>${feedID}</id><title>${esc(title)}</title><updated>${updated}</updated><author><name>Still</name></author>${body}</feed>`
        : `<rss version="2.0"><channel><title>${esc(title)}</title><link>${esc(home)}</link><description>Stories from Still</description>${body}</channel></rss>`;
    download(
        "still-stories." + format,
        '<?xml version="1.0" encoding="UTF-8"?>\n' + xml,
        atom ? "application/atom+xml" : "application/rss+xml",
    );
}
