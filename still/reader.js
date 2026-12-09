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
            image: item.image || previous?.image,
            tags: [...new Set((item.tags || []).filter(t => typeof t === "string").map(t=>t.trim().slice(0,72)).filter(Boolean))].slice(0,16),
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
    const address = feedAddress(f);
    const direct = !f.cookies && state.proxy === DEFAULT_PROXY && directAddresses.has(address);
    const url = state.proxy && !f.cookies && !direct ? state.proxy.replace("{url}", encodeURIComponent(address)) : address;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 14000);
    try {
        const response = await fetch(url, {
            credentials: f.cookies ? "include" : "omit",
            signal: controller.signal,
            cache: "no-store",
        });
        if (!response.ok) {
            const reason = {401:"Publisher requires a login",403:"Publisher denied access",404:"Feed address missing",410:"Feed retired",413:"Feed exceeds the proxy size limit",429:"Publisher rate limit",502:"Publisher or proxy could not deliver this feed"};
            const upstream = response.status === 502 && state.proxy && !direct
                ? /^Upstream HTTP (\d{3})$/.exec((await response.text()).trim()) : null;
            const status = upstream ? Number(upstream[1]) : response.status;
            throw Error((reason[status] || "Request failed") + " (HTTP " + status + ")");
        }
        const xml = await response.text();
        if (/^\s*(?:<!doctype html|<html[\s>])/i.test(xml)) throw Error("This address returned a web page. Enter a feed address.");
        const { parseDocument } = await import("./formats.js");
        const parsed = parseDocument(xml, address);
        if (!state.feeds.includes(f) || feedAddress(f) !== address) return 0;
        if (!f.customName && parsed.title) f.name = String(parsed.title);
        f.lastError = parsed.items.length ? "" : "Publisher returned an empty feed.";
        f.latestStory = Math.max(0, ...parsed.items.map(item => Date.parse(item.date) || 0));
        f.updated = Date.now();
        mergeStories(f, parsed);
        return parsed.items.length || -1;
    } catch (e) {
        if (!state.feeds.includes(f) || feedAddress(f) !== address) return 0;
        f.lastError = e.name === "AbortError" ? "Timed out" : String(e.message || e);
        if (e.name === "TypeError")
            f.lastError += state.proxy && !direct && !f.cookies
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
    const allowed = category ? new Set(state.feeds.filter(f => sourceFolders(f).includes(category)).map(f => f.url)) : null;
    return state.articles
        .filter(
            (a) =>
                (!allowed || allowed.has(a.feed)) && (!activeTag || a.tags?.includes(activeTag)) &&
                (!feedSelection || a.feed === feedSelection) &&
                (view !== "unread" || !a.read) &&
                (view !== "saved" || a.saved) &&
                (view !== "liked" || a.score > 0) &&
                (!q || (a.title + " " + a.summary + " " + (a.tags || []).join(" ") + " " + (names.get(a.feed) || "")).toLowerCase().includes(q)),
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

let category = "", activeTag = "", editing = null;
const sourceByAddress = new Map(directory.map(s => [s.url, s]));
const topicNames = [...new Set(directory.map(s => s.category))];
const shortTopic = name => ({
    "Space & Astronomy":"Space", "Science & Environment":"Science", "Programming, Data & DevOps":"Engineering",
    "AI — Research & Tools":"AI", "Tech & Cybersecurity":"Technology", "Apple & iOS":"Apple"
})[name] || name;

function feedAddress(f) {
    return f.address || (!f.cookies && repairedAddresses.get(f.url)) || f.url;
}
function sourceFolders(f) {
    if (f.folders?.length) return f.folders;
    return [sourceByAddress.get(feedAddress(f))?.category || "Uncategorized"];
}
function directoryTopicFor(f) {
    return sourceFolders(f).find(c => topicNames.includes(c)) || sourceByAddress.get(feedAddress(f))?.category || "";
}
function renderTopics() {
    const topics = state.feeds.length ? [...new Set(state.feeds.flatMap(sourceFolders))] : topicNames;
    $("#topics").innerHTML = ["",...topics].map(c =>
        `<button data-category="${esc(c)}" aria-pressed="${category === c}">${esc(c ? shortTopic(c) : "All topics")}</button>`
    ).join("") + (activeTag ? `<button class="tag-active" data-clear-tag aria-label="Clear tag ${esc(activeTag)}">#${esc(activeTag)} ×</button>` : "");
    $("#categoryNames").innerHTML = [...new Set([...topics,...topicNames])].map(c => `<option value="${esc(c)}"></option>`).join("");
}
function publicationCard(s) {
    const followed = state.feeds.some(f => feedAddress(f) === s.url);
    return `<div class="publication"><div><small>${esc(shortTopic(s.category))}</small><h3>${esc(s.name)}</h3><p>${esc(s.description)}</p></div><button class="follow" data-follow="${esc(s.url)}" aria-label="${followed ? "Following" : "Follow"} ${esc(s.name)}" ${followed ? "disabled" : ""}>${followed ? "Following" : "+ Follow"}</button></div>`;
}
function renderDirectory(topic, preferred = "") {
    $("#directoryTopic").innerHTML = ["",...topicNames].map(c => `<option value="${esc(c)}">${esc(c || "All categories")}</option>`).join("");
    $("#directoryTopic").value = topicNames.includes(topic) ? topic : "";
    const group = directory.filter(s => !$("#directoryTopic").value || s.category === $("#directoryTopic").value);
    group.sort((a,b) => Number(b.name === preferred) - Number(a.name === preferred));
    $("#directoryList").innerHTML = group.map(publicationCard).join("");
}
function recommendations() {
    const available = directory.filter(s => (!category || s.category === category) && !state.feeds.some(f => feedAddress(f) === s.url));
    $("#recommendations").innerHTML = `<div class="sectionhead"><h2>Sources to follow</h2><button data-open="discover">Browse all</button></div><div class="pubgrid">${available.slice(0,3).map(publicationCard).join("") || "<p>Browse all categories for more publications.</p>"}</div>`;
}
function quietFeed(f) {
    return f.latestStory > 0 && Date.now() - f.latestStory > 180 * 86400000;
}
function renderManager() {
    const q = $("#manageFilter").value.trim().toLowerCase();
    const matches = state.feeds.filter(f => (!$("#problems").checked || f.lastError || quietFeed(f)) &&
        (f.name+" "+feedAddress(f)+" "+sourceFolders(f).join(" ")).toLowerCase().includes(q));
    $("#manageList").innerHTML = matches.map(f => `<section class="source-entry">
        <button class="source-title" data-feed="${esc(f.url)}">${esc(f.name)}</button>
        <small>${esc(sourceFolders(f).join(" / "))} · ${f.local ? "Imported file" : esc(feedAddress(f))}</small>
        ${f.lastError ? `<p class="source-error">${esc(f.lastError)}</p>` : quietFeed(f) ? `<p>Latest dated story: ${esc(date(f.latestStory))}.</p>` : ""}
        <div class="source-tools">${f.local ? "" : `<button data-edit="${esc(f.url)}">Edit</button><button data-retry="${esc(f.url)}">Retry</button>`}${f.lastError || quietFeed(f) ? `<button data-alternatives="${esc(f.url)}">Find alternatives</button>` : ""}<button data-remove="${esc(f.url)}">Remove</button></div></section>`).join("") || "<p>No matching sources.</p>";
}
function pickCard(p, i) {
    return `<article class="pick ${i === 0 && p.image ? "cover" : "brief"}">${p.image ? `<img src="${esc(p.image)}" srcset="cassiopeia-small.webp 480w, cassiopeia.webp 745w" sizes="(max-width:645px) 100vw, 52vw" alt="Cassiopeia A in infrared light" width="745" height="680">` : ""}
        <div class="pick-copy"><div class="byline">${esc(p.source.name)}</div>
        <h2><a href="${esc(p.link)}" target="_blank" rel="noopener noreferrer">${esc(p.title)}</a></h2>
        <div class="pick-meta"><span>${esc(p.tag)}</span><time datetime="${p.date}">${date(Date.parse(p.date+"T12:00:00"))}</time></div>
        </div></article>`;
}
function renderPicks() {
    const q = $("#search").value.toLowerCase().trim();
    const picks = coverPicks.filter(p => (!category || p.source.category === category) &&
        (!q || [p.title, p.tag, p.source.name].join(" ").toLowerCase().includes(q)));
    return picks.length ? `<section aria-label="Selected stories" class="spread">${picks.map(pickCard).join("")}</section>${picks.some(p=>p.image) ? `<details class="credits"><summary>Cover photo credits</summary>${esc(coverCredit)}</details>` : ""}`
        : '<p class="no-stories">Follow a source below to start reading this topic.</p>';
}

function storyRow(a, name, position) {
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
    const picture = a.image ? `<img class="story-photo" src="${esc(a.image)}" alt="" loading="${position < 1 ? "eager" : "lazy"}" decoding="async" referrerpolicy="no-referrer">` : "";
    const tags = (a.tags || []).slice(0,3).map(t => `<button class="story-tag" data-tag="${esc(t)}">#${esc(t)}</button>`).join("");
    return `<article class="article ${position === 0 ? "lead" : ""} ${picture ? "illustrated" : ""}">${picture}<div class="story-copy"><div class="meta">${a.read ? "" : '<span class="unreadpin" title="Unread"></span>'}<span>${esc(name)}</span> · <time datetime="${new Date(a.timestamp).toISOString()}">${relative(a.timestamp)}</time></div><h2>${title}</h2>${a.summary ? `<p>${esc(a.summary)}</p>` : ""}<div class="story-tags">${tags}</div><div class="actions">${actions}</div></div></article>`;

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
    const sample = !state.feeds.length && view === "all";
    $("#heading").textContent = feedSelection ? names.get(feedSelection) : category ? shortTopic(category) :
        ({all:"Front page", unread:"Unread", liked:"Liked stories", saved:"Saved stories"})[view];
    $("#subtitle").textContent = sample ? "Editor’s picks" : `${list.length} ${list.length === 1 ? "story" : "stories"}`;
    renderTopics();
    $(".tabs").hidden = sample;
    const rows = list.slice(0, visibleCount).map((a,i) => storyRow(a, names.get(a.feed) || "Feed", i));
    $("#articles").innerHTML = sample ? renderPicks() : rows.length ?
        `<div class="spread">${rows.slice(0,3).join("")}</div>${rows.length > 3 ? '<div class="sectionhead"><h2>More stories</h2></div><div class="story-grid">'+rows.slice(3).join("")+'</div>' : ""}`
        : '<div class="no-stories"><h2>No stories in this view.</h2><p>Try another topic, refresh your feeds, or discover a new source.</p></div>';
    $("#more").hidden = list.length <= visibleCount;
    recommendations();

}
function show(name) {
    const el = $("#" + name + "Dialog");
    if (name === "manage") {
        renderManager();
        $("#proxy").value = state.proxy || "";
    }
    if (name === "discover") renderDirectory(category);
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
        .map(f => ({...f, url:feedAddress(f)}))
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
    const seen = new Set(state.feeds.map(feedAddress));
    let added = 0,
        skipped = 0;
    for (const f of payload.feeds) {
        const original = safeURL(f?.url);
        const url = (!f?.cookies && repairedAddresses.get(original)) || original;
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
            category = activeTag = "";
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
    if (b.hasAttribute("data-category")) {
        category = b.dataset.category; activeTag = ""; feedSelection = null; visibleCount = 40; render();
    }
    if (b.dataset.tag || b.hasAttribute("data-clear-tag")) {
        activeTag = b.dataset.tag === activeTag ? "" : b.dataset.tag || ""; visibleCount = 40; render();
    }
    if (b.dataset.follow) {
        const source = sourceByAddress.get(b.dataset.follow);
        if (!source || state.feeds.some(f => feedAddress(f) === source.url)) return;
        const feed = {url:source.url,name:source.name,customName:true,folders:[source.category]};
        state.feeds.push(feed); await save(); render();
        if ($("#discoverDialog").open) renderDirectory($("#directoryTopic").value);
        refresh([feed]);
    }
    if (b.dataset.edit) {
        editing = state.feeds.find(f=>f.url === b.dataset.edit);
        $("#editUrl").value = feedAddress(editing);
        $("#editFolder").value = editing.folders?.at(-1) || "";
        $("#manageDialog").close(); show("edit");
    }
    if (b.dataset.retry) refresh(state.feeds.filter(f=>f.url === b.dataset.retry));
    if (b.dataset.alternatives) {
        const f = state.feeds.find(f=>f.url === b.dataset.alternatives);
        const preferred = suggestedAlternatives.get(feedAddress(f)) || suggestedAlternatives.get(f.url);
        const topic = directory.find(s => s.name === preferred)?.category || directoryTopicFor(f);
        $("#manageDialog").close(); show("discover"); renderDirectory(topic, preferred);
    }
    if (b.dataset.open) {
        if (b.dataset.open === "add" && $("#manageDialog").open) $("#manageDialog").close();
        show(b.dataset.open);
    }
    if (b.hasAttribute("data-close")) b.closest("dialog").close();
    if (b.dataset.view) {
        category = activeTag = "";
        visibleCount = 40;
        view = b.dataset.view;
        feedSelection = null;
        render();
    }
    if (b.dataset.feed) {
        category = activeTag = "";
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
    const original = safeURL($("#feedUrl").value.trim());
    const url = (!$("#feedCookies").checked && repairedAddresses.get(original)) || original;
    if (!url) return toast("Enter a valid HTTPS or HTTP URL");
    if (state.feeds.some((f) => feedAddress(f) === url)) return toast("Feed already in your library");
    const n = $("#feedName").value.trim();
    const feed = {
        url,
        name: n || new URL(url).hostname,
        customName: !!n,
        folders: $("#addFolder").value.trim() ? [$("#addFolder").value.trim()] : [],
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
$("#articles").addEventListener("error", e => {
    if (e.target.matches?.(".story-photo")) {
        e.target.closest(".article")?.classList.remove("illustrated");
        e.target.remove();
    }
}, true);
$("#directoryTopic").addEventListener("change", e=>renderDirectory(e.target.value));
$("#problems").addEventListener("change",renderManager);
$("#editForm").addEventListener("submit",async e=>{
    e.preventDefault();
    if (!editing || !state.feeds.includes(editing)) return;
    const address = safeURL($("#editUrl").value.trim());
    if (!address) return toast("Enter an HTTP or HTTPS feed address");
    const feed = editing, before = feedAddress(feed);
    if (state.feeds.some(f=>f !== feed && feedAddress(f) === address)) return toast("That feed is already in your library");
    if (feed.cookies && new URL(address).origin !== new URL(before).origin) feed.cookies = false;
    feed.address = address;
    const name = $("#editFolder").value.trim();
    if (name !== (feed.folders?.at(-1) || "")) feed.folders = name ? [name] : [];
    await save(); $("#editDialog").close(); category = activeTag = ""; render(); show("manage");
    if (address !== before || feed.lastError) refresh([feed]);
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
                exportOPML(state.feeds.filter((f) => !f.local).map(f=>({...f,url:feedAddress(f)}))),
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
    category = activeTag = ""; render(); toast("Local library erased");
});
init();
