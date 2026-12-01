"use strict";
const $ = (s, root = document) => root.querySelector(s);
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const paths = {
  layout:
    '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M9 3v18"/>',
  overview:
    '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  printer:
    '<path d="M7 8V3h10v5M7 17H4V9h16v8h-3"/><path d="M7 14h10v7H7zM16.5 11h.5"/>',
  queue:
    '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6M9 12h6M9 16h4"/>',
  hook: '<path d="M8.1 8.3a3.8 3.8 0 1 1 7.1-2.4M10.6 6.6l5.3 9.3M7.2 18a3.8 3.8 0 1 1-1.9-7.1M5.7 16.1l5-8.5M16.7 12.1a3.8 3.8 0 1 1-3.1 5.9H7"/>',
  phone:
    '<rect x="6.5" y="2.5" width="11" height="19" rx="2.4"/><path d="M10.5 5h3M11 18.5h2"/>',
  plug: '<path d="m8 3 3 3m3-3 3 3M7 9l7-7M5 11l8-8 5 5-8 8-5-5Zm2.5 3.5-2 2a3 3 0 0 0 0 4"/>',
  download: '<path d="M12 3v11m-4-4 4 4 4-4M4 15v5h16v-5"/>',
  chip: '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 3v3m6-3v3M9 18v3m6-3v3M3 9h3m-3 6h3m12-6h3m-3 6h3"/><rect x="9" y="9" width="6" height="6" rx=".7"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9.7 9c.6-2.5 4.7-2.4 4.8.2.1 1.8-2.5 2-2.5 4m0 3h.01"/>',
  scan: '<path d="M8 3H4a1 1 0 0 0-1 1v4m13-5h4a1 1 0 0 1 1 1v4M3 16v4a1 1 0 0 0 1 1h4m8 0h4a1 1 0 0 0 1-1v-4M3 12h18"/>',
  bt: '<path d="m7 7 10 10-5 4V3l5 4L7 17"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
  bolt: '<path d="m13.5 2-10 12h7l-.5 8 10-13h-7z"/>',
  text: '<path d="M4 6h16M4 11h12M4 16h16"/>',
  qr: '<path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h3v3h4v4h-3m-4 0v-3m7-4v1"/>',
  send: '<path d="m21 3-6.5 18-4-7.5L3 9.5 21 3ZM10.5 13.5 21 3"/>',
  note: '<path d="M6 3h9l4 4v14H6zM14 3v5h5M9 12h7m-7 4h5"/>',
  chevron: '<path d="m8 10 4 4 4-4"/>',
  right: '<path d="m10 6 6 6-6 6"/>',
  menu: '<path d="M3 6h18M3 12h18M3 18h18"/>',
  x: '<path d="m6 6 12 12m0-12L6 18"/>',
  copy: '<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 8V3H3v13h5"/>',
  key: '<circle cx="8" cy="9" r="4"/><path d="m11 12 8 8 3-3-2-2-2 1-1-3-2 1"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v.3"/>',
  activity: '<path d="M2 12h5l3-7 4 14 3-7h5"/>',
  shield:
    '<path d="m12 3 8 3v6c0 5-4 8-8 10-4-2-8-5-8-10V6l8-3Z"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',
};
function icon(name) {
  return (
    '<svg class="ic" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">' +
    (paths[name] || "") +
    "</svg>"
  );
}
document
  .querySelectorAll("[data-icon]")
  .forEach((el) => (el.innerHTML = icon(el.dataset.icon)));
const pages = {
  overview: ["Overview", "overview"],
  printers: ["Printers", "printer"],
  queue: ["Print queue", "queue"],
  webhooks: ["Webhooks", "hook"],
  phone: ["Phone access", "phone"],
};
const onboard = document.documentElement.dataset.helper === "yes";
const dashboardURL = new URL(location.href);
dashboardURL.hash = "";
dashboardURL.search = "";
const connectionKey = "purrint.connection.v2:" + dashboardURL.pathname;
const ticket = new URLSearchParams(location.hash.slice(1));
const hasTicket = ticket.has("pair") || ticket.has("bridge");
if (hasTicket) history.replaceState(null, "", dashboardURL.pathname);
let connection = null;
function httpsOrigin(value) {
  const url = new URL(value);
  if (url.protocol !== "https:" || url.username || url.password || url.search || url.hash || url.pathname !== "/") {
    throw Error("The helper needs a reachable HTTPS address.");
  }
  return url.origin;
}
if (!onboard) {
  try {
    const saved = JSON.parse(localStorage.getItem(connectionKey));
    if (typeof saved.session === "string" && /^[A-Za-z0-9_-]{43}$/.test(saved.session))
      connection = {base: httpsOrigin(saved.base), session: saved.session};
  } catch {}
}
let helper = onboard || !!connection;
let preview = false;
const seconds = () => Math.floor(Date.now() / 1000);
function demo() {
  const t = seconds(),
    p = {
      id: "sample-mx06",
      name: "MX06",
      alias: "",
      model: "MX06",
      protocol: "V5G",
      info: {
        Model: "MX06 (V5G)",
        Protocol: "V5G",
        Width: "384 dots",
        MTU: "248",
        Firmware: "1.0.11",
      },
      seen: 0,
      checked: 0,
    };
  return {
    printers: [p],
    default: p.id,
    jobs: [
      ["Desk test print", "text", 120],
      ["Wi-Fi QR code", "qr", 960],
      ["Shopping list", "text", 2700],
    ].map(([title, kind, age], i) => ({
      id: "sample-" + i,
      printer: p.id,
      printer_name: p.name,
      kind,
      title,
      origin: i === 1 ? "Webhook" : "Dashboard",
      created: t - age,
      status: "sent",
      error: "",
    })),
    scanned: 0,
    simulate: false,
  };
}
let data = helper ? { printers: [], jobs: [], default: "" } : demo(),
  auth = helper ? "loading" : "demo",
  page = "overview";
let kind = "text",
  target = "",
  drafts = { text: "", qr: "" },
  queueFilter = "all",
  scopeKey = "",
  pairing = null,
  detail = "",
  lastState = "",
  requestPending = false,
  sending = false,
  toastTimer,
  formKey = "",
  loadError = "";
const states = {
  queued: "Queued",
  sending: "Sending",
  sent: "Sent",
  uncertain: "Check paper",
  cancelled: "Cancelled",
};
const pageInfo = {
  overview: [
    "Print desk",
    "Your printers, print jobs, and quick actions in one place.",
  ],
  printers: [
    "Printers",
    "Discover nearby devices, choose a default, and check printer status.",
  ],
  queue: [
    "Print queue",
    "Track print requests from your dashboard and webhooks.",
  ],
  webhooks: ["Webhooks", "Send print jobs from scripts and automations."],
  phone: [
    "Phone access",
    "Pair a phone with the helper running beside your printer.",
  ],
};
function safeGet(k) {
  try {
    return localStorage.getItem(k);
  } catch {
    return null;
  }
}
function safeSet(k, v) {
  try {
    localStorage.setItem(k, v);
  } catch {}
}
if (!helper) {
  try {
    const saved = JSON.parse(safeGet("purrint.preview.v1"));
    if (
      saved &&
      saved.default === "sample-mx06" &&
      Array.isArray(saved.jobs) &&
      saved.printers?.length === 1
    )
      data = saved;
  } catch {}
}
function saveDemo() {
  if (!helper) safeSet("purrint.preview.v1", JSON.stringify(data));
}
function displayName(p) {
  return p?.alias || p?.name || "No printer";
}
function primary() {
  return data.printers.find((p) => p.id === data.default) || data.printers[0];
}
function age(stamp) {
  if (!stamp) return "Never";
  const n = Math.max(0, seconds() - stamp);
  if (n < 60) return "Just now";
  if (n < 3600) return Math.floor(n / 60) + " min ago";
  if (n < 86400) return Math.floor(n / 3600) + " hr ago";
  return new Date(stamp * 1000).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
  });
}
function timeOf(stamp) {
  return stamp ? new Date(stamp * 1000).toLocaleString() : "No reading yet";
}
function toast(message) {
  const n = $("#toast");
  n.textContent = message;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (n.textContent = ""), 4200);
}
function btn(action, title, symbol = "", style = "secondary", attrs = "") {
  return (
    '<button class="btn ' +
    style +
    '" data-action="' +
    action +
    '" ' +
    attrs +
    ">" +
    (symbol ? icon(symbol) : "") +
    esc(title) +
    "</button>"
  );
}
function linkBtn(action, label, symbol = "") {
  return (
    '<button class="text-btn" data-action="' +
    action +
    '">' +
    esc(label) +
    (symbol ? icon(symbol) : "") +
    "</button>"
  );
}
function boxTitle(label, symbol, neutral = false) {
  return (
    '<div class="card-title"><span class="icon-tile ' +
    (neutral ? "neutral" : "") +
    '">' +
    icon(symbol) +
    "</span><h2>" +
    esc(label) +
    "</h2></div>"
  );
}
function code(value) {
  return (
    '<div class="codebox"><pre>' +
    esc(value) +
    '</pre><button class="icon-btn" data-action="copy" aria-label="Copy to clipboard">' +
    icon("copy") +
    "</button></div>"
  );
}
function pill(status) {
  return (
    '<span class="tag ' +
    (Object.hasOwn(states, status) ? status : "neutral-tag") +
    '"><span class="dot"></span>' +
    esc(states[status] || status) +
    "</span>"
  );
}
function rowAttrs(p) {
  return 'data-id="' + esc(p.id) + '"';
}
function titlebar() {
  const [title, sub] = pageInfo[page],
    scan = ["overview", "printers"].includes(page);
  return (
    '<div class="page-head"><div><h1>' +
    title +
    '</h1><p class="subtitle">' +
    sub +
    "</p></div>" +
    (scan
      ? btn(
          "scan",
          data.activity === "Scanning" || data.scanPending
            ? "Scanning…"
            : "Scan printers",
          "scan",
          "secondary",
          data.activity === "Scanning" || data.scanPending ? "disabled" : "",
        )
      : "") +
    "</div>"
  );
}
function nav() {
  const sections = [
    ["Workspace", ["overview", "printers", "queue"]],
    ["Connections", ["webhooks", "phone"]],
  ];
  $("#nav").innerHTML = sections
    .map(
      ([label, items], i) =>
        '<div class="nav-caption ' +
        (i ? "group2" : "") +
        '">' +
        label +
        "</div>" +
        items
          .map(
            (id) =>
              '<button class="nav-item ' +
              (id === page ? "active" : "") +
              '" data-go="' +
              id +
              '" ' +
              (id === page ? 'aria-current="page"' : "") +
              ">" +
              icon(pages[id][1]) +
              pages[id][0] +
              (id === "printers" && (auth === "ready" || preview) && data.printers.length
                ? '<span class="count-tag">' + data.printers.length + "</span>"
                : "") +
              "</button>",
          )
          .join(""),
    )
    .join("");
  $("#crumb").textContent = pages[page][0];
  $("#mode").innerHTML =
    '<span class="mode ' +
    (auth === "ready" && !data.simulate ? "live" : "") +
    '"><span class="dot"></span>' +
    (!helper
      ? "Preview mode"
      : auth === "ready"
        ? data.simulate
          ? "Simulator"
          : "Helper connected"
        : auth === "loading"
          ? "Connecting"
          : auth === "offline"
            ? "Offline"
            : "Unpaired") +
    "</span>";
  $("#helper-blurb").textContent =
    auth === "ready"
      ? "Your laptop manages this print desk."
      : "Connect your Bluetooth printers to this desk.";
}
function hero() {
  const p = primary(),
    info = p?.info || {};
  const specs = [
    ["Protocol", p?.protocol || "—"],
    ["Print width", info.Width || "—"],
    ["Firmware", info.Firmware || "—"],
  ];
  const stateText =
    helper && p
      ? p.check_error
        ? "Status unavailable"
        : info.State
          ? "Last status: " + info.State + " · " + age(p.checked)
          : "Status pending"
      : "";
  const label = !helper
    ? "Printer profile"
    : data.default
      ? "Default printer"
      : p
        ? "Discovered printer"
        : "Printer discovery";
  return (
    '<section class="hero"><div class="hero-left"><div class="hero-tag">' +
    icon("bt") +
    label +
    "</div><h2>" +
    esc(p ? displayName(p) : "Find a printer") +
    '</h2><p class="hero-sub">' +
    (p
      ? "Bluetooth thermal printer" + (stateText ? " · " + esc(stateText) : "")
      : "Power on a nearby thermal printer.") +
    '</p><div class="hero-info">' +
    specs
      .map(
        ([s, v]) =>
          '<div class="spec"><span>' + s + "</span><b>" + esc(v) + "</b></div>",
      )
      .join("") +
    "</div>" +
    linkBtn("devices", p ? "Printer details" : "View printers", "right") +
    '</div><div class="hero-art"><img src="./printer.webp" alt="Illustration of a pocket printer with a pixel cat on its paper roll"></div></section>'
  );
}
function compose() {
  const max = kind === "qr" ? 512 : 1200,
    draft = drafts[kind];
  let list = data.printers
    .map(
      (p) =>
        '<option value="' +
        esc(p.id) +
        '" ' +
        (p.id === (target || data.default) ? "selected" : "") +
        ">" +
        esc(displayName(p)) +
        "</option>",
    )
    .join("");
  if (!list) list = '<option value="">No printer</option>';
  return (
    '<section class="card">' +
    boxTitle("Quick print", "bolt") +
    '<div class="tabs" aria-label="Print format">' +
    ["text", "qr"]
      .map(
        (k) =>
          '<button class="tab ' +
          (kind === k ? "selected" : "") +
          '" aria-pressed="' +
          (k === kind) +
          '" data-kind="' +
          k +
          '">' +
          icon(k) +
          (k === "text" ? "Text note" : "QR code") +
          "</button>",
      )
      .join("") +
    '</div><div class="entry"><textarea id="draft" rows="3" aria-label="' +
    (kind === "text" ? "Note to print" : "QR code content") +
    '" maxlength="' +
    max +
    '" placeholder="' +
    (kind === "text"
      ? "Type a note for your printer…"
      : "Enter a link or text to encode…") +
    '">' +
    esc(draft) +
    '</textarea><span class="count" id="count"></span></div><div class="controls"><div class="select-wrap">' +
    icon("printer") +
    '<select id="target" aria-label="Target printer">' +
    list +
    "</select>" +
    icon("chevron") +
    "</div>" +
    btn(
      "send",
      sending ? "Sending…" : "Send print",
      "send",
      "primary",
      !data.printers.length || sending ? "disabled" : "",
    ) +
    "</div></section>"
  );
}
function jobRow(job, full) {
  const sample = !helper,
    status = job.status;
  return (
    '<div class="job-row ' +
    (full ? "full-job" : "") +
    '"><div class="job-head"><div class="job-main"><span class="job-icon">' +
    icon(
      job.kind === "qr" ? "qr" : job.origin === "Webhook" ? "hook" : "note",
    ) +
    '</span><div class="job-text"><span class="job-name" title="' +
    esc(job.title) +
    '">' +
    esc(job.title) +
    '</span><span class="minor">' +
    esc(full ? job.printer_name : job.origin) +
    " <span>·</span> " +
    esc(age(job.created)) +
    "</span></div></div>" +
    pill(status) +
    "</div>" +
    (full
      ? '<div class="minor">' +
        esc(job.origin) +
        " · " +
        (sample ? "Preview job" : esc(job.id)) +
        "</div>" +
        (job.error
          ? '<div class="job-error">' + esc(job.error) + "</div>"
          : "") +
        (status === "queued"
          ? btn(
              "cancel",
              "Cancel job",
              "",
              "secondary",
              'data-id="' + esc(job.id) + '"',
            )
          : "")
      : "") +
    "</div>"
  );
}
function overview() {
  return (
    hero() +
    '<div class="dash-grid">' +
    compose() +
    '<section class="card"><div class="title-row">' +
    boxTitle("Recent jobs", "clock", true) +
    linkBtn("queue", "View queue", "right") +
    '</div><div class="job-list">' +
    (data.jobs.length
      ? data.jobs
          .slice(0, 3)
          .map((j) => jobRow(j, false))
          .join("")
      : '<p class="empty">Your first print job will appear here.</p>') +
    '</div></section></div><div class="overview-foot">' +
    icon(helper ? "shield" : "info") +
    (helper
      ? data.simulate
        ? "Simulator output is saved on the laptop."
        : "Print jobs are processed on your laptop."
      : 'Preview workspace with sample jobs. <button data-action="setup">Connect your printer</button>') +
    "</div>"
  );
}
function printers() {
  const cards = data.printers.map((p) => {
    const info = p.info || {},
      fresh = helper && p.seen && seconds() - p.seen < 180;
    const status = !helper
      ? "Reference profile"
      : p.check_error
        ? "Status unavailable"
        : fresh
          ? "Seen recently"
          : "Last seen " + age(p.seen);
    const readings = Object.entries(info).filter(
      ([k]) =>
        !["Name", "Address", "Model", "Protocol"].includes(k) &&
        !(
          p.check_error &&
          ["State", "Problems", "Battery", "Temperature"].includes(k)
        ),
    );
    return (
      '<section class="card page-card"><div class="title-row"><div class="card-title"><span class="icon-tile">' +
      icon("printer") +
      '</span><div><strong class="device-name">' +
      esc(displayName(p)) +
      '</strong><div class="minor">' +
      esc(p.model) +
      " · " +
      esc(p.protocol) +
      '</div></div></div><span class="tag ' +
      (fresh ? "good" : "neutral-tag") +
      '">' +
      esc(status) +
      '</span></div><dl class="details"><div><dt>Routing</dt><dd>' +
      (data.default === p.id ? "Default printer" : "Available") +
      "</dd></div>" +
      readings
        .map(
          ([k, v]) =>
            "<div><dt>" + esc(k) + "</dt><dd>" + esc(v) + "</dd></div>",
        )
        .join("") +
      "</dl>" +
      (helper
        ? '<p class="checkline">Address <span class="tiny">' +
          esc(p.id) +
          "</span> · Status checked " +
          esc(timeOf(p.checked)) +
          "</p>"
        : '<p class="checkline">MX06 profile from your supplied printer report.</p>') +
      (p.check_error
        ? '<div class="alert">' + esc(p.check_error) + "</div>"
        : "") +
      '<div class="controls left">' +
      btn("probe", "Check status", "activity", "secondary", rowAttrs(p)) +
      btn("rename", "Rename", "", "secondary", rowAttrs(p)) +
      (data.default !== p.id
        ? btn("default", "Set as default", "check", "secondary", rowAttrs(p))
        : "") +
      "</div></section>"
    );
  });
  return (
    '<div class="flow">' +
    (cards.join("") ||
      '<div class="card empty">No printers discovered. Switch the printer on, disconnect any phone printer app, and scan again.</div>') +
    '</div><p class="overview-foot">' +
    icon("bt") +
    (helper
      ? "Automatic discovery every two minutes. Last successful scan: " +
        esc(timeOf(data.scanned)) +
        "."
      : "Live discovery starts when the local helper is running.") +
    "</p>"
  );
}
function queuePage() {
  const filters = {
    all: "All jobs",
    queued: "Waiting",
    sent: "Sent",
    uncertain: "Needs attention",
  };
  const jobs = data.jobs.filter(
    (j) =>
      queueFilter === "all" ||
      j.status === queueFilter ||
      (queueFilter === "queued" && j.status === "sending"),
  );
  return (
    '<section class="card page-card"><div class="title-row">' +
    boxTitle("Job history", "queue") +
    '<span class="minor">' +
    data.jobs.length +
    ' recent</span></div><div class="tabs filters">' +
    Object.entries(filters)
      .map(
        ([k, v]) =>
          '<button class="tab ' +
          (queueFilter === k ? "selected" : "") +
          '" data-filter="' +
          k +
          '">' +
          v +
          "</button>",
      )
      .join("") +
    '</div><div class="job-list">' +
    (jobs.map((j) => jobRow(j, true)).join("") ||
      '<div class="empty">No jobs in this view.</div>') +
    "</div></section>"
  );
}
const runCmd = "python3 ~/Downloads/purrint-desk.pyz",
  serveCmd = "tailscale serve --bg http://127.0.0.1:9123";
function localSetupContent() {
  return (
    '<p class="modal-copy">Run the helper on the Mac or Linux laptop where <code>purrint info</code> already works.</p><div class="step"><h3>1. Download the helper</h3><p>One Python 3.9+ file with the dashboard included.</p><div class="controls left"><a class="btn primary" href="./purrint-desk.pyz" download="purrint-desk.pyz">' +
    icon("download") +
    'Download helper</a></div></div><div class="step"><h3>2. Start Print Desk</h3><p>Run in your terminal. Your paired dashboard opens automatically and scans for printers.</p>' +
    code(runCmd) +
    '</div><div class="step"><h3>3. Add your phone</h3><p>On trusted home Wi-Fi, start with the option below. In the laptop dashboard, open Phone access and scan the pairing code.</p>' +
    code(runCmd + " --lan") +
    "<p>Keep the laptop awake and within Bluetooth range. Stop the helper with Ctrl-C before changing options.</p></div>"
  );
}
function commandArg(value) {
  return "'" + value.replaceAll("'", "'\\''") + "'";
}
function setupContent() {
  if (onboard) return localSetupContent();
  const setupUrl = dashboardURL.protocol === "https:" ? dashboardURL.href : "https://YOUR-ACCOUNT.github.io/YOUR-PROJECT/";
  const pageArg = commandArg(setupUrl);
  const asset = new URL("./purrint-desk.pyz", dashboardURL);
  const directDownload = location.hostname.endsWith(".github.io")
    ? code("mkdir -p ~/Downloads && curl -fL " + commandArg(asset.href) + " -o ~/Downloads/purrint-desk.pyz") : "";
  return '<p class="modal-copy">Already started the helper? Open its one-time link on this phone or paste it below.</p>' +
    '<label class="field" for="pair-link">Pairing link</label><input id="pair-link" type="password" autocomplete="off" spellcheck="false" placeholder="Paste the full link from the helper">' +
    '<div class="controls left">' + btn("connect-link","Pair this device","plug","primary") + '</div>' +
    '<div class="step"><h3>First-time laptop setup</h3><p>On the computer where <code>purrint info</code> works, download the helper. You can also use an existing SSH session from your phone.</p>' +
    '<div class="controls left"><a class="btn secondary" href="./purrint-desk.pyz" download="purrint-desk.pyz">' + icon("download") + 'Download helper</a></div>' + directDownload +
    '</div><div class="step"><h3>Connect over HTTPS</h3><p>For a quick trial, install cloudflared on the laptop. On macOS with Homebrew:</p>' + code("brew install cloudflared") +
    '<p>This opens a temporary internet endpoint through Cloudflare. Keep the pairing link private. Stop any old helper with Ctrl-C, then run:</p>' + code(runCmd + " --quick-tunnel --pages " + pageArg) +
    '<p>Tap the printed link in your SSH terminal, or scan its QR code. This site remembers the paired session in this browser. The laptop must remain awake.</p></div>' +
    '<details><summary>Use a stable private HTTPS endpoint</summary><p>Use a trusted HTTPS reverse proxy to port 9123. For Tailscale, join both devices to your tailnet, run the first command, and replace the example origin in the second with the one Serve prints.</p>' +
    code(serveCmd) + code(runCmd + " --remote-url https://YOUR-LAPTOP.YOUR-TAILNET.ts.net --pages " + pageArg) + '</details>';
}
async function pairHosted(params) {
  const base = httpsOrigin(params.get("bridge"));
  const token = params.get("pair");
  if (!/^[A-Za-z0-9_-]{32}$/.test(token || "")) throw Error("Paste the complete one-time pairing link.");
  const result = await requestApi(base + "/api/session", {token}, null, null, true);
  if (!/^[A-Za-z0-9_-]{43}$/.test(result.session || "")) throw Error("The helper did not return a valid session. Download the updated helper.");
  connection = {base, session:result.session};
  safeSet(connectionKey, JSON.stringify(connection));
  helper = true;
  preview = false;
  target = ""; formKey = ""; scopeKey = ""; lastState = "";
  data = {printers:[], jobs:[], default:""};
  auth = "loading";
  go("overview", false);
  await refresh(true);
}
function disconnectHosted() {
  try {localStorage.removeItem(connectionKey)} catch {}
  connection = null; helper = false; preview = false; scopeKey = ""; target = ""; formKey = ""; lastState = ""; loadError = "";
  drafts = {text:"",qr:""}; data = demo(); auth = "demo"; go("overview");
}
function phonePage() {
  const link = helper && data.phone,
    usable = auth === "ready" && link;
  return (
    '<div class="flow narrow"><section class="card page-card">' +
    boxTitle("Pair a phone", "phone") +
    '<p class="section-note">Scan a single-use QR code from your phone camera. The link expires after five minutes.</p>' +
    (usable
      ? btn("pair", "Create pairing code", "qr", "primary")
      : '<div class="note">' +
        (helper
          ? "Phone access is off. Restart the helper using one of the options below."
          : "Pairing codes are created in the laptop dashboard after you start the helper.") +
        "</div>") +
    (connection ? '</section><section class="card page-card">' + boxTitle("Connected helper","plug") + '<p class="section-note">This dashboard sends requests to your paired laptop.</p>'+code(connection.base)+'</section>' :
    '</section><section class="card page-card"><h2 class="box-title">Connection options</h2><div class="step"><h3>On your home Wi-Fi</h3><p>Use a trusted network. This mode serves HTTP on your laptop’s private Wi-Fi address.</p>' +
    code(runCmd + " --lan") +
    '</div><div class="step"><h3>Away from home</h3><p>Connect your laptop and phone to the same Tailscale network. Run Serve on the laptop and use the HTTPS origin it reports.</p>' +
    code(serveCmd) +
    code(runCmd + " --remote-url https://YOUR-LAPTOP.YOUR-TAILNET.ts.net") +
    "</div></section>") +
    (helper
      ? '<section class="card page-card">' +
        boxTitle("Paired browsers", "shield") +
        '<p class="section-note">Remove access from a lost phone or shared browser. Your current browser stays paired when you disconnect the others.</p><div class="controls left">' +
        btn("disconnect", "Disconnect other browsers") +
        btn("logout", "Unpair this browser") +
        "</div></section>"
      : "") +
    "</div>"
  );
}
function webhooksPage() {
  const base = connection?.base || (helper ? location.origin : "http://127.0.0.1:9123");
  const sample =
    'curl -X POST "' +
    base +
    '/api/webhook" \\\n  -H "Authorization: Bearer $PURRINT_WEBHOOK_KEY" \\\n  -H "Content-Type: application/json" \\\n  -H "Idempotency-Key: packing-slip-1042" \\\n  -d \'{"kind":"text","text":"Order 1042 is ready"}\'';
  return (
    '<div class="flow narrow"><section class="card page-card">' +
    boxTitle("Print webhook", "hook") +
    '<p class="section-note">POST a message to the helper to queue a print. Choose a default in Printers, or include a discovered printer’s address in the <code>printer</code> field.</p>' +
    code(base + "/api/webhook") +
    '<p class="field-hint">Use a fresh idempotency key per event. Reuse it when retrying the same request.</p></section><section class="card page-card">' +
    boxTitle("Webhook key", "key") +
    '<p class="section-note">' +
    (helper
      ? data.webhook
        ? "A print-only key is active."
        : "Create a print-only key for your automation."
      : "Start the local helper to issue a print-only key.") +
    "</p>" +
    (scopeKey
      ? '<div class="note">Save this key now. Closing this view hides it.</div>' +
        code(scopeKey)
      : "") +
    '<div class="controls left">' +
    (helper
      ? btn(
          "key",
          data.webhook ? "Rotate key" : "Create key",
          "key",
          "primary",
        ) + (data.webhook ? btn("revoke", "Revoke key") : "")
      : btn("setup", "Get local helper", "download", "primary")) +
    '</div></section><section class="card page-card"><h2 class="box-title">Example request</h2>' +
    code(sample) +
    '<p>Set <code>PURRINT_WEBHOOK_KEY</code> in the sender’s environment. Use <code>"kind":"qr"</code> to print a QR code. Accepted jobs return an ID and appear in Print queue.</p><details class="top-space"><summary>Receive webhooks from an internet service</summary><p>Start the helper with a separate, print-only listener. Point an HTTPS tunnel at this second port. Configure the sender to send the bearer header and JSON shown above.</p>' +
    code(runCmd + " --webhook-port 9124") +
    code("tailscale funnel --bg --https=8443 http://127.0.0.1:9124") +
    "<p>Use the HTTPS URL reported by Funnel plus <code>/api/webhook</code>. Funnel requires an eligible Tailscale setup. Keep the admin dashboard on its private listener.</p></details></section></div>"
  );
}
function showModal(title, body) {
  $("#modal-body").innerHTML =
    '<div class="modal-top"><h2>' +
    esc(title) +
    '</h2><button class="icon-btn" data-action="close" aria-label="Close dialog">' +
    icon("x") +
    "</button></div>" +
    body;
  if (!$("#modal").open) $("#modal").showModal();
  $("#modal").scrollTop = 0;
}
function render() {
  const active = document.activeElement?.id,
    start = active === "draft" ? $("#draft")?.selectionStart : 0,
    end = active === "draft" ? $("#draft")?.selectionEnd : 0;
  nav();
  if (!helper && !preview) {
    $("#mode").innerHTML = '<span class="mode"><span class="dot"></span>Not connected</span>';
    $("#main").innerHTML = '<div class="page-head"><div><h1>Connect your printer</h1><p class="subtitle">Manage your laptop’s Bluetooth printers from this browser.</p></div></div>' +
      '<section class="hero"><div class="hero-left"><div class="hero-tag">'+icon("bt")+' Bluetooth thermal printer</div><h2>MX06</h2><p class="hero-sub">Pair with the helper on your printer laptop.</p><div class="controls left">'+btn("setup","Connect helper","plug","primary")+btn("preview","Try preview")+'</div></div><div class="hero-art"><img src="./printer.webp" alt="Pocket thermal printer illustration"></div></section>';
    if (page === "phone" || page === "webhooks" || page === "printers" || page === "queue") {
      $("#main").innerHTML += '<p class="note top-space">Connect your helper to open '+esc(pages[page][0])+'.</p>';
    }
    return;
  }
  if (helper && auth !== "ready") {
    $("#main").innerHTML =
      '<div class="page-head"><div><h1>Print desk</h1></div></div><div class="card locked">' +
      boxTitle(
        auth === "loading"
          ? "Connecting to helper"
          : auth === "offline"
            ? "Helper disconnected"
            : "Pair this browser",
        "plug",
      ) +
      '<p class="section-note">' +
      esc(
        loadError ||
          (auth === "loading"
            ? "Opening the local workspace…"
            : "On the laptop, run the helper again for a fresh dashboard link. On your phone, scan a new code from Phone access."),
      ) +
      "</p>" +
      (onboard ? code(runCmd) : btn("setup","Enter a fresh pairing link","plug","primary") + btn("forget","Forget this connection")) +
      "</div>";
    return;
  }
  $("#main").innerHTML =
    titlebar() +
    (helper && data.scanError
      ? '<div class="alert">Discovery: ' + esc(data.scanError) + "</div>"
      : "") +
    {
      overview,
      printers,
      queue: queuePage,
      webhooks: webhooksPage,
      phone: phonePage,
    }[page]();
  if ($("#draft")) {
    updateCount();
    if (active === "draft") {
      $("#draft").focus({ preventScroll: true });
      $("#draft").setSelectionRange(start, end);
    }
  }
}
function updateCount() {
  const n =
    kind === "qr"
      ? new TextEncoder().encode(drafts.qr).length
      : drafts.text.length;
  $("#count").textContent = n + " / " + (kind === "qr" ? "512 B" : "1,200");
}
function go(id, navigate = true) {
  if (!Object.hasOwn(pages, id)) id = "overview";
  if (id !== "webhooks") scopeKey = "";
  page = id;
  document.body.classList.remove("menu-open");
  $("#shade").hidden = true;
  if (navigate && location.hash !== "#" + id)
    history.pushState(null, "", "#" + id);
  render();
  window.scrollTo(0, 0);
}
async function api(path, body, idem) {
  return requestApi((connection ? connection.base + "/api/" : "./api/") + path, body, idem, connection?.session, !!connection);
}
async function requestApi(url, body, idem, session, hosted) {
  const opts = {cache:"no-store", redirect:"error", referrerPolicy:"no-referrer", credentials:hosted ? "omit" : "same-origin", headers:{}};

  if (body !== undefined) {
    opts.method = "POST";
    opts.headers = { "Content-Type": "application/json", "X-Print-Desk": "1" };
    opts.body = JSON.stringify(body);
  }
  if (idem) opts.headers["Idempotency-Key"] = idem;
  if (session) opts.headers.Authorization = "Bearer " + session;
  const controller = new AbortController();
  opts.signal = controller.signal;
  const timer = setTimeout(() => controller.abort(), 12000);
  let response;
  try {response = await fetch(url, opts);}
  catch {throw Error("Could not reach the helper. Check its HTTPS address, network connection and allowed Pages URL.");}
  finally {clearTimeout(timer);}
  const v = await response.json();
  if (!response.ok) {
    const error = Error(v.error || "Helper request failed.");
    error.status = response.status;
    throw error;
  }
  return v;
}
async function refresh(force = false) {
  if (!helper || requestPending) return;
  requestPending = true;
  try {
    const result = await api("state"),
      snapshot = JSON.stringify(result);
    if (force || lastState !== snapshot || auth !== "ready" || loadError) {
      data = result;
      auth = "ready";
      loadError = "";
      lastState = snapshot;
      render();
    }
  } catch (e) {
    auth = e.status === 401 || e.status === 403 ? "locked" : "offline";
    loadError =
      auth === "offline"
        ? "Waiting for the laptop helper. This page reconnects automatically."
        : e.message;
    scopeKey = "";
    if ($("#modal").open) $("#modal").close();
    render();
  } finally {
    requestPending = false;
  }
}
function jobKey() {
  const a = new Uint8Array(16);
  crypto.getRandomValues(a);
  return Array.from(a, (b) => b.toString(16).padStart(2, "0")).join("");
}
async function sendPrint() {
  if (sending) return;
  const text = drafts[kind];
  if (!text.trim()) {
    $("#draft").focus();
    return toast("Enter something to print.");
  }
  if (kind === "qr" && new TextEncoder().encode(text).length > 512)
    return toast("Use 512 bytes or fewer for a QR code.");
  if (text.split(/\r\n|\r|\n/).length > 40)
    return toast("Use 40 lines or fewer.");
  const printer = $("#target").value;
  if (!printer) return toast("Choose a printer.");
  sending = true;
  formKey ||= jobKey();
  render();
  try {
    if (helper) {
      await api("jobs", { kind, text, printer }, formKey);
      await refresh(true);
      toast("Print queued. Follow it in Print queue.");
    } else {
      data.jobs.unshift({
        id: formKey,
        title: text.slice(0, 80),
        kind,
        printer,
        printer_name: displayName(primary()),
        origin: "Dashboard",
        status: "sent",
        created: seconds(),
        error: "",
      });
      data.jobs = data.jobs.slice(0, 100);
      saveDemo();
      toast("Preview job added. No paper was printed.");
    }
    drafts[kind] = "";
    formKey = "";
  } finally {
    sending = false;
    render();
  }
}
async function act(action, el) {
  const id = el.dataset.id || "",
    p = data.printers.find((d) => d.id === id);
  if (action === "menu") {
    document.body.classList.add("menu-open");
    $("#shade").hidden = false;
    return;
  }
  if (action === "close") {
    return $("#modal").close();
  }
  if (action === "preview") {preview = true; return go("overview");}
  if (action === "forget") return disconnectHosted();
  if (action === "connect-link") {
    const value = $("#pair-link").value.trim();
    let url;
    try {url = new URL(value);} catch {throw Error("Paste the full link printed by the helper.");}
    if (url.origin !== dashboardURL.origin || url.pathname !== dashboardURL.pathname)
      throw Error("This pairing link was issued for another dashboard. Open the original link or restart the helper with this page’s URL.");
    await pairHosted(new URLSearchParams(url.hash.slice(1)));
    if ($("#modal").open) $("#modal").close();
    return;
  }
  if (action === "setup")
    return showModal(onboard ? "Local helper setup" : "Connect your helper", setupContent());
  if (action === "queue") return go("queue");
  if (action === "devices") return go("printers");
  if (action === "copy") {
    const text = el.parentElement.querySelector("pre").textContent;
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const ta = document.createElement("textarea");
      (el.closest("dialog") || document.body).append(ta);
      ta.value = text;
      ta.select();
      const ok = document.execCommand("copy");
      ta.remove();
      if (!ok) throw Error("Select the text and copy it manually.");
    }
    return toast("Copied to clipboard.");
  }
  if (action === "send") return sendPrint();
  if (action === "scan" || action === "probe") {
    if (!helper)
      return showModal(
        action === "scan" ? "Scan nearby printers" : "Check live status",
        '<p class="modal-copy">Bluetooth discovery and live status run on your laptop. Download the helper to connect your MX06.</p><div class="modal-actions">' +
          btn("setup", "Set up helper", "download", "primary") +
          "</div>",
      );
    await api("action", { action, id });
    toast(
      action === "scan" ? "Discovery requested." : "Status check requested.",
    );
    return refresh(true);
  }
  if (action === "rename") {
    detail = id;
    return showModal(
      "Rename printer",
      '<label class="field" for="alias">Display name</label><input type="text" id="alias" maxlength="64" value="' +
        esc(displayName(p)) +
        '"><p class="field-hint">Used in this workspace and the print queue.</p><div class="modal-actions">' +
        btn("save-name", "Save name", "", "primary") +
        "</div>",
    );
  }
  if (action === "save-name") {
    const value = $("#alias").value.trim();
    if (!value) return toast("Enter a name.");
    if (helper) await api("action", { action: "rename", id: detail, value });
    else {
      data.printers.find((d) => d.id === detail).alias = value;
      saveDemo();
    }
    $("#modal").close();
    await refresh(true);
    render();
    return toast("Printer name saved.");
  }
  if (action === "default" || action === "cancel") {
    if (helper) await api("action", { action, id });
    else if (action === "default") {
      data.default = id;
      saveDemo();
    }
    await refresh(true);
    render();
    return toast(
      action === "default" ? "Default printer saved." : "Queued job cancelled.",
    );
  }
  if (action === "disconnect" || action === "logout")
    return showModal(
      action === "disconnect"
        ? "Disconnect other browsers?"
        : "Unpair this browser?",
      '<p class="modal-copy">A new pairing link will be required to regain access.</p><div class="modal-actions">' +
        btn("confirm-" + action, "Disconnect", "shield", "primary") +
        btn("close", "Cancel") +
        "</div>",
    );
  if (action === "confirm-disconnect" || action === "confirm-logout") {
    await api(action === "confirm-disconnect" ? "disconnect" : "logout", {});
    $("#modal").close();
    if (action === "confirm-logout" && connection) {disconnectHosted();return toast("This browser is unpaired.");}
    await refresh(true);
    return toast("Access updated.");
  }
  if (action === "pair") {
    pairing = await api("pair", {});
    return showModal(
      "Scan to pair",
      '<p class="modal-copy">Open the camera on your phone. Anyone with this single-use link can administer your printers.</p><img class="qr-pair" src="' +
        esc(pairing.qr) +
        '" alt="Phone pairing QR code"><p class="field-hint">Expires at ' +
        esc(new Date(pairing.expires * 1000).toLocaleTimeString()) +
        ".</p>" +
        code(pairing.url),
    );
  }
  if ((action === "key" && data.webhook) || action === "revoke") {
    return showModal(
      action === "key" ? "Rotate webhook key?" : "Revoke webhook key?",
      '<p class="modal-copy">Automations using the current key will stop working immediately.</p><div class="modal-actions">' +
        btn(
          "confirm-" + action,
          action === "key" ? "Rotate key" : "Revoke key",
          "key",
          "primary",
        ) +
        btn("close", "Cancel") +
        "</div>",
    );
  }
  if (["key", "confirm-key", "confirm-revoke"].includes(action)) {
    const result = await api("action", {
      action: action === "confirm-revoke" ? "revoke" : "key",
    });
    scopeKey = result.token;
    if ($("#modal").open) $("#modal").close();
    await refresh(true);
    render();
    return toast(
      scopeKey ? "New webhook key created." : "Webhook key revoked.",
    );
  }
}
document.addEventListener("click", async (ev) => {
  const el = ev.target.closest(
    "[data-go],[data-action],[data-kind],[data-filter]",
  );
  if (!el) return;
  try {
    if (el.dataset.go) return go(el.dataset.go);
    if (el.dataset.kind) {
      kind = el.dataset.kind;
      formKey = "";
      return render();
    }
    if (el.dataset.filter) {
      queueFilter = el.dataset.filter;
      return render();
    }
    await act(el.dataset.action, el);
  } catch (e) {
    if ($("#modal").open) {
      let err = $(".dialog-error", $("#modal"));
      if (!err) {
        err = document.createElement("p");
        err.className = "alert dialog-error";
        err.setAttribute("role", "alert");
        $("#modal-body").append(err);
      }
      err.textContent = e.message;
    } else toast(e.message);
  }
});
document.addEventListener("input", (e) => {
  if (e.target.id === "draft") {
    drafts[kind] = e.target.value;
    formKey = "";
    updateCount();
  }
});
document.addEventListener("change", (e) => {
  if (e.target.id === "target") {
    target = e.target.value;
    formKey = "";
  }
});
$("#shade").onclick = () => {
  document.body.classList.remove("menu-open");
  $("#shade").hidden = true;
};
$("#modal").addEventListener("close", () => {
  pairing = null;
  $("#modal-body").replaceChildren();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && document.body.classList.contains("menu-open"))
    $("#shade").click();
});
window.addEventListener("popstate", () => go(location.hash.slice(1), false));
(async () => {
  go(location.hash.slice(1), false);
  if (hasTicket) {
    try {
      if (onboard) await api("session", {token:ticket.get("pair")});
      else await pairHosted(ticket);
    } catch(e) {
      if (onboard) {auth = "locked"; loadError = e.message; render();}
      else showModal("Pairing failed", '<p class="alert">'+esc(e.message)+'</p>'+setupContent());
    }
  }
  if (helper && auth !== "locked") await refresh(true);
  setInterval(() => {
    if (helper && !document.hidden && ["ready","offline"].includes(auth)) refresh();
  }, 2400);
})();
