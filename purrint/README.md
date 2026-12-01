# Purrint Print Desk

Print Desk is a static website that manages Bluetooth printers through a paired laptop. GitHub Pages serves the interface, and the laptop runs your existing `purrint` executable and maintains its SQLite queue. Print contents travel between the phone and the helper through your chosen network route.

## Publish to GitHub Pages

Unzip the Pages bundle into your site's publishing directory. Keep `index.html`, `app.js`, `style.css`, the assets and `purrint-desk.pyz` together. For example, placing them in the `purrint/` folder of an existing user-site repository serves the app at `https://YOUR-ACCOUNT.github.io/purrint/`. For a new repository, extract at the root, commit the files, and select **Settings → Pages → Deploy from a branch → main → /(root)**. No build or GitHub secret is required. The helper can be downloaded from the page.

## Set up from a phone

1. Open the published page and tap **Connect helper**. On GitHub Pages the page fills in download and startup commands for its actual URL, including nested paths.
2. Connect to the printer laptop with your existing SSH client. Download the **updated helper** there using the displayed command. Stop any older running instance before switching modes. If an operating system Bluetooth permission prompt appears, approve it on the laptop.
3. For a temporary HTTPS route, install cloudflared on the laptop (on a Homebrew-equipped Mac, `brew install cloudflared`). Start the helper with the displayed command. Example:

   ```sh
   python3 ~/Downloads/purrint-desk.pyz --quick-tunnel --pages https://YOUR-ACCOUNT.github.io/purrint/
   ```

4. Open the one-time link printed in the SSH terminal, scan its QR code, or paste the full link under **Connect helper**. The link opens the Pages dashboard on the phone. It expires in five minutes. Running the command again while the helper is active produces a fresh link. Your paired browser remembers its session across reloads for up to 30 days. Use **Phone access** to unpair or revoke access.
5. Under **Printers**, scan, check status, rename the device, and choose a default. Send a test note from **Quick print**, then create a key in **Webhooks**. Its example request uses the helper endpoint. Jobs continue with the webpage closed while the laptop is awake and in Bluetooth range.

A Quick Tunnel uses an internet-accessible HTTPS endpoint. Cloudflare terminates TLS and relays requests, including print contents and bearer credentials. Keep pairing links and keys private. The endpoint changes each time the tunnel restarts. For long-running automation, choose a stable HTTPS route. Use a dedicated dashboard origin if you host third-party or untrusted scripts elsewhere on your Pages hostname. Browser origin permissions and storage are shared across paths on that hostname.

**Private HTTPS option.** Connect the phone and the laptop to the same Tailscale network. Run `tailscale serve --bg http://127.0.0.1:9123` on the laptop, then replace the example helper hostname with the HTTPS origin Serve reports:

```sh
python3 ~/Downloads/purrint-desk.pyz --remote-url https://LAPTOP.TAILNET.ts.net --pages https://YOUR-ACCOUNT.github.io/purrint/
```

Use the same origin with another trusted reverse proxy. A private endpoint accepts webhooks from senders that can reach it. For outside senders, the print-only listener described below can run separately from the private dashboard. Keep the helper running when leaving SSH; start it in a persistent terminal session such as tmux. On macOS an already-authorized Terminal session may be needed for Bluetooth permissions.

## Optional laptop-hosted dashboard

Download **purrint-desk.pyz** from **Helper setup**. Use the terminal where `purrint info` works. Requires macOS or Linux and Python 3.9 or later. Python includes zipapp support. The existing purrint executable can live in a different Python environment.

```sh
python3 ~/Downloads/purrint-desk.pyz --lan
```

A browser opens on a paired loopback URL. Allow Bluetooth access if the operating system prompts. The helper scans on startup and every two minutes. One discovered printer becomes the default automatically. Choose a default in **Printers** when multiple devices are discovered. Each saved printer is addressed by its Bluetooth address or macOS identifier. Renaming a device changes its dashboard label.

Open **Phone access → Create pairing code**, then scan with a phone on the same trusted Wi-Fi. Local-network mode uses plain HTTP. Use the HTTPS option below on shared networks. If the laptop has multiple interfaces, specify the Wi-Fi address explicitly with `--lan PRIVATE_IP`. Allow incoming traffic to the helper on the private network if prompted by the firewall. Guest Wi-Fi client isolation can prevent pairing.

Omit `--lan` for laptop-only use. Stop with Ctrl-C. Running the command a second time opens a fresh laptop session. Stop the current process before changing its options. To use an executable outside your PATH, supply `--purrint /absolute/path/to/purrint`.

## Remote access

For off-network phone access, connect both devices to Tailscale. On the laptop, run `tailscale serve --bg http://127.0.0.1:9123`. Restart the helper with `--remote-url` followed by the actual HTTPS origin printed by Serve. Pair from **Phone access**. The helper binds its dashboard to loopback. Serve forwards authorized tailnet traffic to it.

Pair links expire in five minutes after issuance and work once. Browser sessions last 30 days. **Phone access → Disconnect other browsers** revokes their sessions and unused pairing links. For unattended printing, the laptop must stay awake, within Bluetooth range, with the helper running. The browser may close. For a background terminal session on a machine with `tmux`, start the command in a tmux session and detach.

## Automated prints

In **Webhooks**, create a print-only key and store it in the sender's secret store. Use the displayed curl example. The endpoint accepts a JSON object with `text`, optional `kind` (`text` or `qr`), and an optional discovered `printer` address. Omit the printer to route to the selected default. HTTP 202 means accepted for the queue. Refresh Print queue to check the driver's result. Seven days of job history and idempotency records are kept when the helper is running.

Use a unique `Idempotency-Key` per event, and reuse it on retries. A duplicate returns the existing job. A changed payload with the same key returns HTTP 409. A maximum of 32 queued or active jobs, 60 webhook jobs per hour, 1,200 text characters / 40 lines, and 512 bytes per QR job apply. The sender must support the configured JSON and authorization header. HTTP 429 signals a limit.

For a sender outside your private network, enable `--webhook-port 9124` on the helper. This adds a loopback listener serving only `POST /api/webhook`. Route an HTTPS reverse proxy or tunnel to that port. With a Funnel-enabled Tailscale installation, use `tailscale funnel --bg --https=8443 http://127.0.0.1:9124`. Append `/api/webhook` to the reported HTTPS URL. On macOS check Tailscale's Funnel installation requirements. Port 9123 serves the admin dashboard.

The worker serializes all Bluetooth activity. “Sent” records a successful purrint command. A failed or interrupted transmission is marked “Check paper” because some output may already have printed. Check the roll before submitting another job. A queued job resumes after restart.

## Build and verify

```sh
python3 build.py
python3 tests/smoke.py
python3 tests/hosted.py
```

The build runs offline. `dist/` can be hosted on any static server. The download embeds the frontend, font, QR encoder, license notices, and the local helper. No additional helper dependencies are installed. Third-party software used here includes python-qrcode 8.2 (BSD) and DM Sans (SIL Open Font License).

The smoke test uses the purrint executable on PATH or a path passed as its first argument. It starts the archive in an isolated directory using purrint's MX06 simulator, prints text and a QR image, checks duplicate webhook delivery, pairs a second session, and restarts the process to verify interrupted-job handling. To try simulation manually, use `--simulate`. The simulator writes its most recent render to `~/.local/share/purrint-desk/simulator/last-simulation.png`. Live history stays under the separate `hardware/` directory.

[Upstream purrint CLI](https://raidenmaister.github.io/purrint/cli/) · [Tailscale Serve](https://tailscale.com/docs/reference/tailscale-cli/serve) · [Tailscale Funnel](https://tailscale.com/docs/reference/tailscale-cli/funnel)

[GitHub Pages publishing](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) · [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)
