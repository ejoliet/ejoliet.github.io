"use strict";
const $ = (s) => document.querySelector(s),
    $$ = (s) => [...document.querySelectorAll(s)];
const DB = "still-rss-v1";
const DEFAULT_PROXY = "https://proxy-github-io.ejoliet.workers.dev/?url={url}";
let db,
    state = { feeds: [], articles: [], proxy: DEFAULT_PROXY },
    view = "all",
    sort = "latest",
    busy = false,
    feedSelection = null;
function toast(s) {
    const e = $("#toast");
    e.textContent = s;
    (document.querySelector("dialog[open]") || document.body).append(e);
    e.hidden = false;
    clearTimeout(toast.timer);
    toast.timer = setTimeout(() => (e.hidden = true), 3800);
}
function message(s, error = false) {
    $("#status").textContent = s;
    $("#status").classList.toggle("error", error);
}
function openDB() {
    return new Promise((res, rej) => {
        const r = indexedDB.open(DB, 1);
        r.onupgradeneeded = () => r.result.createObjectStore("data");
        r.onsuccess = () => res(r.result);
        r.onerror = () => rej(r.error);
    });
}
function dbGet(k) {
    return new Promise((res, rej) => {
        const r = db.transaction("data").objectStore("data").get(k);
        r.onsuccess = () => res(r.result);
        r.onerror = () => rej(r.error);
    });
}
function dbSet(k, v) {
    return new Promise((res, rej) => {
        const t = db.transaction("data", "readwrite");
        t.objectStore("data").put(v, k);
        t.oncomplete = res;
        t.onerror = () => rej(t.error);
    });
}
async function save() {
    await dbSet("library", state);
}
const esc = (s) =>
    String(s ?? "").replace(
        /[&<>"']/g,
        (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
    );
function safeURL(s) {
    try {
        const u = new URL(s);
        return /^https?:$/.test(u.protocol) && !u.username && !u.password ? u.href : null;
    } catch {
        return null;
    }
}
function text(html) {
    const template = document.createElement("template");
    template.innerHTML = html || "";
    return template.content.textContent.replace(/\s+/g, " ").trim();
}
function date(ts) {
    return new Date(ts).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}
function relative(ts) {
    const d = Date.now() - ts;
    if (d < 3600000) return Math.max(1, Math.round(d / 60000)) + "m ago";
    if (d < 86400000) return Math.round(d / 3600000) + "h ago";
    return date(ts);
}
function id(s) {
    let h = 2166136261;
    for (const c of s) {
        h ^= c.charCodeAt(0);
        h = Math.imul(h, 16777619);
    }
    return (h >>> 0).toString(36);
}
function mergeStories(source, parsed, imported = false) {
    const entries = new Map(state.articles.map((a) => [a.id, a]));
    for (const item of imported ? parsed.items : parsed.items.slice(0, 150)) {
        const title = String(item.title || "Untitled");
        const link = item.link || safeURL(source.url);
        const key = id(source.url + "|" + (item.guid || (link || "") + title));
        const previous = entries.get(key);
        entries.set(key, {
            id: key,
            feed: source.url,
            title,
            link,
            summary: String(item.summary || "").slice(0, 500),
            timestamp: Date.parse(item.date) || previous?.timestamp || Date.now(),
            read: previous?.read || false,
            saved: previous?.saved || false,
            score: previous?.score || 0,
            imported: imported || previous?.imported || false,
        });
    }
    const sorted = [...entries.values()].sort((a, b) => b.timestamp - a.timestamp);
    let cached = 0;
    state.articles = sorted.filter((a) => a.imported || a.saved || a.score || ++cached <= 2500);
}
function proxyTemplate(value) {
    const raw = String(value || "").trim();
    if (!raw) return "";
    const u = safeURL(raw);
    if (!u) return null;
    if (raw.includes("{url}")) return raw;
    const parsed = new URL(u);
    parsed.searchParams.set("url", "{url}");
    return parsed.href.replace("%7Burl%7D", "{url}");
}
async function fetchFeed(f) {
    const url = state.proxy && !f.cookies ? state.proxy.replace("{url}", encodeURIComponent(f.url)) : f.url;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 14000);
    try {
        const response = await fetch(url, {
            credentials: f.cookies ? "include" : "omit",
            signal: controller.signal,
            cache: "no-store",
        });
        if (!response.ok)
            throw Error("HTTP " + response.status + " " + (await response.text()).slice(0, 80).trim());
        const xml = await response.text();
        const { parseDocument } = await import("./formats.js");
        const parsed = parseDocument(xml, f.url);
        if (!state.feeds.includes(f)) return 0;
        if (!f.customName && parsed.title) f.name = String(parsed.title);
        f.lastError = "";
        f.updated = Date.now();
        mergeStories(f, parsed);
        return parsed.items.length;
    } catch (e) {
        f.lastError = e.name === "AbortError" ? "Timed out" : String(e.message || e);
        if (e.name === "TypeError")
            f.lastError += state.proxy
                ? " (blocked: proxy must allow origin " + location.origin + ")"
                : " (CORS: set a proxy under Manage feeds)";
        return -1;
    } finally {
        clearTimeout(timeout);
    }
}
const pendingRefresh = new Set();
async function refresh(feeds = state.feeds) {
    for (const f of feeds) if (!f.local) pendingRefresh.add(f);
    if (busy || !pendingRefresh.size) return;
    busy = true;
    $("#refresh").disabled = true;
    message("Refreshing feeds…");
    let paintTimer,
        ok = 0,
        failed = 0;
    async function worker() {
        while (pendingRefresh.size) {
            const [feed] = pendingRefresh;
            pendingRefresh.delete(feed);
            if (!state.feeds.includes(feed)) continue;
            const result = await fetchFeed(feed);
            if (!paintTimer)
                paintTimer = setTimeout(() => {
                    paintTimer = null;
                    render();
                }, 250);
            if (result < 0) failed++;
            else ok++;
        }
    }
    try {
        await Promise.all(Array.from({ length: Math.min(4, pendingRefresh.size) }, worker));
        await save();
        message(
            `${ok} updated${failed ? ", " + failed + " unavailable. See Sources for details." : "."}`,
            failed > 0,
        );
    } catch {
        message("Could not save this refresh on your device.", true);
    } finally {
        clearTimeout(paintTimer);
        busy = false;
        render();
        if (pendingRefresh.size) refresh([]);
    }
}
function filtered(names = new Map(state.feeds.map((f) => [f.url, f.name]))) {
    const q = $("#search").value.toLowerCase().trim();
    return state.articles
        .filter(
            (a) =>
                (!feedSelection || a.feed === feedSelection) &&
                (view !== "unread" || !a.read) &&
                (view !== "saved" || a.saved) &&
                (view !== "liked" || a.score > 0) &&
                (!q || (a.title + " " + a.summary + " " + (names.get(a.feed) || "")).toLowerCase().includes(q)),
        )
        .sort((a, b) => (sort === "latest" ? b.timestamp - a.timestamp : a.timestamp - b.timestamp));
}
let visibleCount = 40;
const icons = {
    book: '<path d="M3 5q5-2 9 1 4-3 9-1v14q-5-2-9 1-4-3-9-1zM12 6v14"/>',
    unread: '<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2" fill="currentColor"/>',
    save: '<path d="M6 3h12v18l-6-4-6 4z"/>',
    like: '<path d="M7 20H3V10h4m0 10h10q2 0 2.5-2l1.4-6q.4-2-2-2h-5l1-4q.5-3-2-3l-6 8z"/>',
    dislike:
        '<g transform="rotate(180 12 12)"><path d="M7 20H3V10h4m0 10h10q2 0 2.5-2l1.4-6q.4-2-2-2h-5l1-4q.5-3-2-3l-6 8z"/></g>',
    transfer: '<path d="M7 3v13m-4-4 4 4 4-4m6 9V8m-4 4 4-4 4 4"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    refresh: '<path d="M20 10a8 8 0 1 0-1 7m1-14v7h-7"/>',
    search: '<circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/>',
    sources:
        '<path d="M4 5h16M4 12h16M4 19h16"/><circle cx="8" cy="5" r="2" fill="currentColor"/><circle cx="15" cy="12" r="2" fill="currentColor"/>',
    read: '<path d="m4 12 5 5 11-11"/>',
};
function icon(name) {
    return `<svg class="ico" aria-hidden="true" viewBox="0 0 24 24"><use href="#icon-${name}"/></svg>`;
}
const sprite = Object.entries(icons)
    .map(
        ([name, paths]) =>
            `<symbol id="icon-${name}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">${paths}</symbol>`,
    )
    .join("");
document.body.insertAdjacentHTML(
    "afterbegin",
    `<svg aria-hidden="true" width="0" height="0" style="position:absolute">${sprite}</svg>`,
);
$$("[data-icon]").forEach((el) => (el.outerHTML = icon(el.dataset.icon)));

function renderManager() {
    const q = $("#manageFilter").value.trim().toLowerCase();
    const matches = state.feeds.filter((f) => (f.name + " " + f.url).toLowerCase().includes(q));
    $("#manageList").innerHTML =
        matches
            .map(
                (f) =>
                    `<div class="manageitem"><div><button data-feed="${esc(f.url)}">${esc(f.name)}</button><small>${esc(f.lastError || (f.local ? "Imported file" : f.url))}</small></div><button data-remove="${esc(f.url)}" aria-label="Remove ${esc(f.name)}">Remove</button></div>`,
            )
            .join("") || `<p>${q ? "No matching feeds." : "No feeds yet."}</p>`;
}

function storyRow(a, name) {
    const actions = [
        [`data-toggle-save="${a.id}"`, "save", a.saved ? "Unsave" : "Save for later", a.saved],
        [`data-toggle-read="${a.id}"`, a.read ? "unread" : "read", a.read ? "Mark unread" : "Mark read", false],
        [`data-vote="1" data-id="${a.id}"`, "like", "Like", a.score > 0],
        [`data-vote="-1" data-id="${a.id}"`, "dislike", "Dislike", a.score < 0],
        [`data-find="${a.id}"`, "search", "Find elsewhere", false],
    ]
        .map(
            ([attrs, glyph, label, active]) =>
                `<button ${attrs} class="${active ? "voted" : ""}" aria-label="${label}" title="${label}">${icon(glyph)}</button>`,
        )
        .join("");
    const title = a.link
        ? `<a href="${esc(a.link)}" target="_blank" rel="noopener noreferrer" data-read="${a.id}">${esc(a.title)}</a>`
        : esc(a.title);
    return `<article class="article"><div><div class="meta">${a.read ? "" : '<span class="unreadpin" title="Unread"></span>'}<span>${esc(name)}</span> · <time datetime="${new Date(a.timestamp).toISOString()}">${relative(a.timestamp)}</time></div><h2>${title}</h2>${a.summary ? `<p>${esc(a.summary)}</p>` : ""}</div><div class="actions">${actions}</div></article>`;
}

function render() {
    const names = new Map(state.feeds.map((f) => [f.url, f.name]));
    const counts = { all: state.articles.length, unread: 0, liked: 0, saved: 0 };
    const byFeed = new Map();
    for (const a of state.articles) {
        if (!a.read) {
            counts.unread++;
            byFeed.set(a.feed, (byFeed.get(a.feed) || 0) + 1);
        }
        if (a.saved) counts.saved++;
        if (a.score > 0) counts.liked++;
    }
    for (const b of $$("[data-view], [data-tab]")) {
        const active = b.dataset.tab ? sort === b.dataset.tab : view === b.dataset.view && !feedSelection;
        b.classList.toggle("active", active);
        b.setAttribute("aria-pressed", active);
        if (b.dataset.view) $("#" + b.dataset.view + "Count").textContent = counts[b.dataset.view] || "";
    }
    $("#refresh").disabled = busy || !state.feeds.some((f) => !f.local);
    $("#feedlist").innerHTML =
        state.feeds
            .map(
                (f) =>
                    `<button class="feedbutton ${feedSelection === f.url ? "active" : ""}" data-feed="${esc(f.url)}"><span>${esc(f.name)}</span><span class="count">${byFeed.get(f.url) || ""}</span></button>`,
            )
            .join("") || '<button class="feedbutton" data-open="add">Add your first feed</button>';
    if ($("#manageDialog").open) renderManager();
    const list = filtered(names);
    $("#heading").textContent = feedSelection
        ? names.get(feedSelection)
        : { all: "The daily read.", unread: "To be read.", saved: "Worth keeping.", liked: "More like this." }[
              view
          ];
    $("#subtitle").textContent = state.feeds.length
        ? `${list.length} ${list.length === 1 ? "story" : "stories"} · ${feedSelection ? "Selected source" : state.feeds.length + (state.feeds.length === 1 ? " source" : " sources")}`
        : "Your library stays on this device.";
    const firstRun = !state.feeds.length;
    $("#articles").innerHTML =
        list
            .slice(0, visibleCount)
            .map((a) => storyRow(a, names.get(a.feed) || "Feed"))
            .join("") ||
        `<div class="empty"><img class="plate" src="plate.svg" width="360" height="210" alt=""><div><h2>${firstRun ? "Start your reading list." : "A quiet moment."}</h2><p>${firstRun ? "Follow a publication you love, or bring your subscriptions from another reader." : "No stories match this view. Try another source or search."}</p>${firstRun ? '<div class="buttonrow"><button class="primary" data-open="add">Add a feed</button><button class="textbtn" data-open="share">Import a file</button></div>' : ""}</div></div>`;
    $("#more").hidden = list.length <= visibleCount;
}
function show(name) {
    const el = $("#" + name + "Dialog");
    if (name === "manage") {
        renderManager();
        $("#proxy").value = state.proxy || "";
    }
    el.showModal();
    if (name === "add") $("#feedUrl").focus();
}
async function mutate(action, key, value) {
    const a = state.articles.find((x) => x.id === key);
    if (!a) return;
    if (action === "read") a.read = true;
    if (action === "toggle-read") a.read = !a.read;
    if (action === "toggle-save") a.saved = !a.saved;
    if (action === "vote") {
        a.score = a.score === value ? 0 : value;
        if (a.score < 0) a.read = true;
    }
    await save();
    render();
}
const STOP = new Set(
    "a an the and or of to in on for with by from at as is are was were be been this that these those it its into over after before about new says said how why what when who will can could would should has have had not no more than their they them his her you your our we us".split(
        " ",
    ),
);
function keyTerms(a) {
    const freq = {};
    for (const w of (a.title + " " + a.title + " " + a.summary)
        .toLowerCase()
        .match(/[a-z0-9][a-z0-9'-]{2,}/g) || [])
        if (!STOP.has(w)) freq[w] = (freq[w] || 0) + 1;
    return Object.keys(freq)
        .sort((x, y) => freq[y] - freq[x])
        .slice(0, 5);
}
async function copy(label, textValue) {
    try {
        await navigator.clipboard.writeText(textValue);
        toast(label + " copied to clipboard");
    } catch {
        prompt(label, textValue);
    }
}
function findPrompt(a) {
    const terms = keyTerms(a).join(" ");
    const feedName = state.feeds.find((f) => f.url === a.feed)?.name || "Feed";
    return `Find recent news coverage of: "${a.title}"
Source: ${feedName}, ${date(a.timestamp)}
Key terms: ${terms}
Return other outlets' articles and RSS feeds covering this story.

Google News RSS for these terms (paste into Add feed):
https://news.google.com/rss/search?q=${encodeURIComponent(terms)}`;
}
function tastePrompt() {
    const list = (sign) =>
        state.articles
            .filter((a) => (sign > 0 ? a.score > 0 : a.score < 0))
            .slice(0, 20)
            .map((a) => "- " + a.title)
            .join("\n") || "- (none yet)";
    return `I read news via RSS. Based on my likes and dislikes below, suggest 10 RSS feeds and 5 search queries (for news.google.com/rss/search?q=...) that match my taste.

Liked:
${list(1)}

Disliked:
${list(-1)}`;
}
function download(name, data, type = "application/json") {
    const blob = new Blob([data], { type }),
        url = URL.createObjectURL(blob),
        a = document.createElement("a");
    a.href = url;
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
}
const bytes = (a) => Array.from(a),
    encode = (s) => new TextEncoder().encode(s),
    decode = (b) => new TextDecoder().decode(b);
async function keyFrom(pass, salt) {
    const source = await crypto.subtle.importKey("raw", encode(pass), "PBKDF2", false, ["deriveKey"]);
    return crypto.subtle.deriveKey(
        { name: "PBKDF2", salt, iterations: 250000, hash: "SHA-256" },
        source,
        { name: "AES-GCM", length: 256 },
        false,
        ["encrypt", "decrypt"],
    );
}
async function exportData(encrypted) {
    const feeds = state.feeds
        .filter((f) => !f.local)
        .map(({ url, name, cookies, customName, folders }) => ({
            folders,
            url,
            name,
            cookies: !!cookies,
            customName: !!customName,
        }));
    const value = { type: "still-feeds", version: 1, feeds };
    if (!encrypted) {
        download("still-feeds.json", JSON.stringify(value, null, 2));
        return;
    }
    const pass = $("#passphrase").value;
    if (pass.length < 12) {
        toast("Use a passphrase of at least 12 characters");
        return;
    }
    if (!crypto.subtle) {
        toast("Encryption needs HTTPS or localhost");
        return;
    }
    const salt = crypto.getRandomValues(new Uint8Array(16)),
        iv = crypto.getRandomValues(new Uint8Array(12)),
        key = await keyFrom(pass, salt);
    const cipher = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, key, encode(JSON.stringify(value)));
    download(
        "still-feeds.encrypted.json",
        JSON.stringify({
            type: "still-encrypted",
            version: 1,
            salt: bytes(salt),
            iv: bytes(iv),
            data: bytes(new Uint8Array(cipher)),
        }),
    );
    toast("Encrypted export created");
}
async function importSubscriptions(payload) {
    if (payload.type === "still-encrypted") {
        const pass = $("#passphrase").value;
        $("#encryption").open = true;
        if (!pass) throw Error("Enter the passphrase, then choose the file again.");
        const key = await keyFrom(pass, new Uint8Array(payload.salt));
        const plain = await crypto.subtle.decrypt(
            { name: "AES-GCM", iv: new Uint8Array(payload.iv) },
            key,
            new Uint8Array(payload.data),
        );
        payload = JSON.parse(decode(plain));
    }
    if (payload.type !== "still-feeds" || !Array.isArray(payload.feeds))
        throw Error("Unknown subscription format.");
    const seen = new Set(state.feeds.map((f) => f.url));
    let added = 0,
        skipped = 0;
    for (const f of payload.feeds) {
        const url = safeURL(f?.url);
        if (!url || seen.has(url)) {
            skipped++;
            continue;
        }
        seen.add(url);
        state.feeds.push({
            url,
            name: String(f.name || new URL(url).hostname).slice(0, 120),
            cookies: f.cookies === true,
            customName: !!f.customName,
            folders: Array.isArray(f.folders) ? f.folders.filter((v) => typeof v === "string") : [],
        });
        added++;
    }
    return `${added} added · ${skipped} skipped. Refresh to fetch stories.`;
}
async function doImport(file) {
    if (!file) return;
    try {
        const raw = (await file.text()).trim();
        const { xmlDocument, parseOPML, parseDocument } = await import("./formats.js");
        const data = raw.startsWith("<") ? xmlDocument(raw) : JSON.parse(raw);
        const subscriptions =
            data?.documentElement?.localName === "opml"
                ? parseOPML(data)
                : ["still-feeds", "still-encrypted"].includes(data?.type)
                  ? data
                  : null;
        let result;
        if (subscriptions) result = await importSubscriptions(subscriptions);
        else {
            const parsed = parseDocument(data);
            const source = parsed.self || "urn:still:file:" + id(file.name + "|" + (parsed.title || ""));
            let feed = state.feeds.find((f) => f.url === source);
            if (!feed) {
                feed = {
                    url: source,
                    name: String(parsed.title || file.name),
                    local: !parsed.self,
                    cookies: false,
                };
                state.feeds.push(feed);
            }
            mergeStories(feed, parsed, true);
            feedSelection = source;
            view = "all";
            $("#search").value = "";
            visibleCount = 40;
            result = `${state.articles.filter((a) => a.feed === source).length} stories in this source.`;
        }
        await save();
        $("#shareDialog").close();
        render();
        message(result);
    } catch (e) {
        toast(
            e.name === "OperationError"
                ? "Could not decrypt the file. Check the passphrase."
                : "Import failed: " + e.message,
        );
    }
}
async function init() {
    try {
        db = await openDB();
        const stored = await dbGet("library");
        if (stored) state = { ...state, ...stored };
        if (!("proxy" in (stored || {}))) state.proxy = DEFAULT_PROXY;
        if (state.proxy) {
            const normalized = proxyTemplate(state.proxy);
            if (normalized !== null && normalized !== state.proxy) {
                state.proxy = normalized;
                await save();
            }
        }
    } catch (e) {
        message("Local storage unavailable. Use HTTPS or localhost and enable browser storage.", true);
        $$("button").forEach((b) => (b.disabled = true));
        return;
    }
    $("#today").textContent = new Date().toLocaleDateString(undefined, {
        weekday: "long",
        month: "long",
        day: "numeric",
    });
    render();
    refresh(state.feeds.filter((f) => !f.updated || Date.now() - f.updated > 15 * 60_000));
}
document.addEventListener("click", async (e) => {
    const b = e.target.closest("button,a[data-read]");
    if (!b) return;
    if (b.dataset.open) {
        if (b.dataset.open === "add" && $("#manageDialog").open) $("#manageDialog").close();
        show(b.dataset.open);
    }
    if (b.hasAttribute("data-close")) b.closest("dialog").close();
    if (b.dataset.view) {
        visibleCount = 40;
        view = b.dataset.view;
        feedSelection = null;
        render();
    }
    if (b.dataset.feed) {
        if ($("#manageDialog").open) $("#manageDialog").close();
        visibleCount = 40;
        feedSelection = b.dataset.feed;
        view = "all";
        render();
    }
    if (b.dataset.tab) {
        visibleCount = 40;
        sort = b.dataset.tab;
        render();
    }
    if (b.dataset.read) await mutate("read", b.dataset.read);
    if (b.dataset.toggleSave) await mutate("toggle-save", b.dataset.toggleSave);
    if (b.dataset.toggleRead) await mutate("toggle-read", b.dataset.toggleRead);
    if (b.dataset.vote) await mutate("vote", b.dataset.id, Number(b.dataset.vote));
    if (b.dataset.find) {
        const a = state.articles.find((x) => x.id === b.dataset.find);
        if (a) copy("Search prompt", findPrompt(a));
    }
    if (b.dataset.remove) {
        if (confirm("Remove this source and its cached articles?")) {
            state.feeds = state.feeds.filter((f) => f.url !== b.dataset.remove);
            state.articles = state.articles.filter((a) => a.feed !== b.dataset.remove);
            if (feedSelection === b.dataset.remove) feedSelection = null;
            await save();
            render();
        }
    }
});
$("#addForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const url = safeURL($("#feedUrl").value.trim());
    if (!url) return toast("Enter a valid HTTPS or HTTP URL");
    if (state.feeds.some((f) => f.url === url)) return toast("Feed already in your library");
    const n = $("#feedName").value.trim();
    const feed = {
        url,
        name: n || new URL(url).hostname,
        customName: !!n,
        cookies: $("#feedCookies").checked,
        lastError: "",
    };
    state.feeds.push(feed);
    await save();
    $("#addDialog").close();
    $("#addForm").reset();
    render();
    refresh([feed]);
});
$("#search").addEventListener("input", () => {
    visibleCount = 40;
    render();
});
$("#more").addEventListener("click", () => {
    visibleCount += 40;
    render();
});
$("#manageFilter").addEventListener("input", renderManager);
$("#refresh").addEventListener("click", () => refresh());
$("#manageRefresh").addEventListener("click", () => {
    $("#manageDialog").close();
    refresh();
});
$("#saveProxy").addEventListener("click", async () => {
    const raw = $("#proxy").value.trim();
    const p = proxyTemplate(raw);
    if (p === null) return toast("Enter a valid HTTP(S) proxy URL");
    state.proxy = p;
    await save();
    render();
    toast(p ? "Proxy saved. Refreshing public feeds…" : "Proxy disabled");
    if (p && state.feeds.some((f) => !f.cookies)) refresh();
});
$("#exportFormat").addEventListener("change", (e) => {
    if (e.target.value === "encrypted") $("#encryption").open = true;
});
$("#exportFile").addEventListener("click", async () => {
    const format = $("#exportFormat").value;
    try {
        const { exportOPML, exportStories } = await import("./formats.js");
        if (format === "opml")
            download(
                "still-subscriptions.opml",
                exportOPML(state.feeds.filter((f) => !f.local)),
                "text/x-opml",
            );
        else if (format === "json" || format === "encrypted") await exportData(format === "encrypted");
        else exportStories(format, $("#heading").textContent, filtered());
    } catch (e) {
        toast("Export failed: " + e.message);
    }
});
$("#tastePrompt").addEventListener("click", () => copy("Taste prompt", tastePrompt()));
$("#importButton").addEventListener("click", () => $("#importFile").click());
$("#importFile").addEventListener("change", (e) => {
    doImport(e.target.files?.[0]);
    e.target.value = "";
});
$("#clearAll").addEventListener("click", async () => {
    if (!confirm("Erase all feeds, cached articles, and settings from this browser?")) return;
    state = { feeds: [], articles: [], proxy: DEFAULT_PROXY };
    await save();
    feedSelection = null;
    view = "all";
    render();
    $("#shareDialog").close();
    toast("Local library erased");
});
init();
