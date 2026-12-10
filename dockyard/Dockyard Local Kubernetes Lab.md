---
type: note
created: 2026-12-04
updated: 2026-12-04
status: active
tags: [dockyard, kubernetes, self-hosting, firefly]
---

# Dockyard Local Kubernetes Lab

Use [Dockyard on GitHub Pages](https://ejoliet.github.io/dockyard/) to export two Kubernetes bundles, deploy them to a disposable local cluster, and verify each over HTTP. Start with **Static Web Server** for a small download and a visible success check. Then run **Caltech-IPAC Firefly** to try the same workflow with a larger Java application.

## 1. Start a local cluster

On macOS, start Docker Desktop. This lab uses Docker, `kind`, `kubectl`, `unzip`, and `curl`. If you already have these, go straight to the next block. To add just the missing Kubernetes tools with Homebrew, run `brew install kind kubectl`.

Use Terminal 1 for the cluster commands. The dedicated kubeconfig keeps the lab separate from your active cloud context.

```bash
DOCKYARD_LAB="$(mktemp -d "${TMPDIR:-/tmp}/dockyard-lab.XXXXXX")"
DOCKYARD_KUBECONFIG="$DOCKYARD_LAB/kubeconfig"

docker --context desktop-linux info --format '{{.ServerVersion}}'
DOCKER_CONTEXT=desktop-linux KIND_EXPERIMENTAL_PROVIDER=docker \
  kind create cluster --name dockyard-lab --kubeconfig "$DOCKYARD_KUBECONFIG" --wait 120s

k() { kubectl --kubeconfig "$DOCKYARD_KUBECONFIG" --context kind-dockyard-lab "$@"; }
k get nodes
```

Expected: `dockyard-lab-control-plane` shows `Ready`. The cluster and both apps run on your machine. The first run needs internet access for the node and application images, and Dockyard's link inspection needs GitHub access.

## 2. Export the two bundles

For each project, paste its link into Dockyard, select **Inspect project**, then choose **Kubernetes**. In **Deployment settings**, choose **Container image** if shown and use these values. Leave the workload namespace as `default` and environment names empty. Click **Download ZIP**.

| Setting         | Static Web Server                                                             | Caltech-IPAC Firefly                                         |
| --------------- | ----------------------------------------------------------------------------- | ------------------------------------------------------------ |
| Project link    | [Awesome Selfhosted entry](https://awesome-selfhosted.net/#static-web-server) | [GitHub repository](https://github.com/Caltech-IPAC/firefly) |
| App name        | `static-web-server`                                                           | `firefly`                                                    |
| Container image | `ghcr.io/static-web-server/static-web-server:2.44.3`                          | `ipac/firefly:2026.4.2`                                      |
| Container port  | `80`                                                                          | `8080`                                                       |
| ZIP name        | `static-web-server-kubernetes.zip`                                            | `firefly-kubernetes.zip`                                     |
| What to open    | <http://127.0.0.1:8081/>                                                      | <http://127.0.0.1:8090/firefly/>                             |

Type the Static Web Server image and port if inspection leaves them blank. Firefly inspection detects `ipac/firefly:latest` on port `8080`. Replace the tag with the release above to reproduce the lab. The Static Web Server image publishes Linux amd64 and arm64 variants. The pinned Firefly Docker Hub image publishes Linux amd64 only. Run Firefly on an amd64 node for this Kubernetes lab. Check your node with `k get nodes -L kubernetes.io/arch`. On an arm64 node, start with Static Web Server and use an amd64 environment for the Firefly step. [Static Web Server Docker image](https://static-web-server.net/v2/features/docker/) · [Firefly release](https://github.com/Caltech-IPAC/firefly/releases/tag/release-2026.4.2) · [Firefly image platforms](https://hub.docker.com/r/ipac/firefly/tags)

Each ZIP contains `manifests/deployment.yaml` and `manifests/service.yaml`. The Deployment runs one replica. The Service gives it an internal TCP endpoint, which `kubectl port-forward` makes available to your browser on loopback.

## 3. Deploy and verify Static Web Server

In Terminal 1, assuming your browser saved the ZIPs in Downloads:

```bash
unzip -q "$HOME/Downloads/static-web-server-kubernetes.zip" -d "$DOCKYARD_LAB/static"
k apply -f "$DOCKYARD_LAB/static/manifests"
k rollout status deployment/static-web-server --timeout=120s
k get deployment/static-web-server service/static-web-server
k port-forward --address 127.0.0.1 service/static-web-server 8081:80
```

Keep the last command running. In Terminal 2, use:

```bash
curl -fsS http://127.0.0.1:8081/ | grep -F '<title>Static Web Server</title>'
```

The command prints the page title. Open <http://127.0.0.1:8081/> to see the shipped welcome page. This checks that the image started, the Service selected its Pod, and the server actually answered HTTP. Press **Ctrl+C** in Terminal 1 when you finish with that forward.

## 4. Deploy and verify Firefly

Use Terminal 1 again. Firefly's first launch may take longer for the image pull and Java startup. Its upstream Docker quickstart allows 4 GB for the app, so leave additional memory for the Kubernetes node. On an amd64 machine, 8 GB assigned to Docker Desktop is a reasonable starting point for this two-app lab.

```bash
unzip -q "$HOME/Downloads/firefly-kubernetes.zip" -d "$DOCKYARD_LAB/firefly"
k apply -f "$DOCKYARD_LAB/firefly/manifests"
k rollout status deployment/firefly --timeout=300s
k get deployment/firefly service/firefly
k port-forward --address 127.0.0.1 service/firefly 8090:8080
```

In Terminal 2:

```bash
curl -fsSL --retry 15 --retry-all-errors --retry-delay 3 --max-time 10 \
  -o /dev/null -w 'Firefly HTTP %{http_code}\n' http://127.0.0.1:8090/firefly/
```

Expected: `Firefly HTTP 200`. Open <http://127.0.0.1:8090/firefly/> and wait for the Firefly interface to render. The generated Deployment has no app readiness probe, so `rollout status` can succeed while Tomcat is still starting. The HTTP check verifies the route separately. [Firefly quickstart](https://github.com/Caltech-IPAC/firefly/blob/dev/README.md#quick-start)

## 5. Diagnose or clean up

Stop the active port-forward with **Ctrl+C** before running more commands in Terminal 1.

```bash
k get pods -o wide
k get events --sort-by=.lastTimestamp
k describe pods -l app.kubernetes.io/name=firefly
k logs deployment/firefly --tail=80
```

- **`ImagePullBackOff`**: check the events for a tag, registry, or platform problem. The pinned Firefly image needs an amd64 node.
- **`OOMKilled`** or repeated Firefly restarts: inspect the Pod events and logs, then check Docker Desktop's memory allocation.
- **`address already in use`**: change only the left number in the forward, such as `8091:8080`, and use the new URL in your browser.
- **`404` on Firefly's root**: use `/firefly/` and allow time for Tomcat to deploy the app.

When done, delete the disposable cluster from Terminal 1. This removes both workloads and their Services.

```bash
DOCKER_CONTEXT=desktop-linux KIND_EXPERIMENTAL_PROVIDER=docker \
  kind delete cluster --name dockyard-lab --kubeconfig "$DOCKYARD_KUBECONFIG"
```

On December 4, 2026, both ZIPs exported from Dockyard rolled out on a local amd64 kind cluster. Static Web Server served the expected page title, and Firefly returned HTTP 200 with the title `Firefly`.

## Optional browser-runtime experiment

**Static Web Server is the candidate.** It has an arm64 image, one small HTTP process, and no required secrets or volumes for its welcome page. **tabc** runs the image in Chromium via WebAssembly. Install the matching macOS binary from the release page. Run this in one terminal and check the response from another. The `SERVER_HOST` setting makes the server bind to IPv4 inside the guest. Its default IPv6 bind failed in the tested runtime. [Static Web Server command-line settings](https://static-web-server.net/v2/configuration/command-line-arguments/#command-line-arguments)

```bash
tabc run -e SERVER_HOST=0.0.0.0 -p 8123:80 \
  ghcr.io/static-web-server/static-web-server:2.44.3
```

```bash
curl -fsS http://127.0.0.1:8123/ | grep -F '<title>Static Web Server</title>'
```

The IPv4 command served the expected page title through tabc v1.2.0 on macOS. Press **Ctrl+C** in the tabc terminal to stop it.

[tabc documentation](https://github.com/fzakaria/tabc#use) · [tabc releases](https://github.com/fzakaria/tabc/releases)

### Run the same deployment on a Tabernetes browser worker

Verified on December 4, 2026, with Docker Desktop on an Intel Mac, kind Kubernetes v1.37.0, and Chromium with tabc v1.2.0. The patched Dockyard Deployment reached `1/1 Running` on a browser node reporting `tabc://1.2.0` and `linux/arm64`. Its Kubernetes Service returned HTTP 200 with `<title>Static Web Server</title>`. Closing the only worker tab removed its node, and the endpoint returned HTTP 502. [Tabernetes runtime and workload rules](https://github.com/fzakaria/tabernetes/tree/cada77f59c699a97254c080e430f5787c60bb881#run-a-pod-in-a-tab)

This uses a new disposable kind cluster, the Static Web Server ZIP from step 2, and Chrome or Chromium. Install missing command-line tools with `brew install go kind kubectl`. Start Docker Desktop first. Use the following blocks in the same terminal. The test needs an amd64 Linux Docker engine for the agent and node; the browser guest uses the multi-architecture image's arm64 variant. Download or move the original Static Web Server ZIP to `~/Downloads` before starting.

#### 1. Prepare the agent

These commands build the pinned Tabernetes revision and fetch its browser assets and the tabc release. The k3s image supplies only the CNI bridge binary. Its container is created, copied from, and removed without starting k3s.

```bash
TAB_LAB="$(mktemp -d "${TMPDIR:-/tmp}/dockyard-tabs.XXXXXX")"
STATIC_ZIP="$HOME/Downloads/static-web-server-kubernetes.zip"
TAB_CLUSTER=dockyard-tab-lab
TAB_NODE="$TAB_CLUSTER-control-plane"
export DOCKER_CONTEXT=desktop-linux KIND_EXPERIMENTAL_PROVIDER=docker
(
  set -e
  cd "$TAB_LAB"
  mkdir -p bin share/unkernel/_chunks share/xterm static
  unzip -q "$STATIC_ZIP" -d static
  git init -q upstream
  git -C upstream fetch -q --depth 1 https://github.com/fzakaria/tabernetes.git \
    cada77f59c699a97254c080e430f5787c60bb881
  git -C upstream checkout -q --detach FETCH_HEAD
  (cd upstream && CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build \
    -trimpath -o ../bin/tabernetes ./cmd/tabernetes)

  base=https://github.com/fzakaria/tabc/releases/download/v1.2.0
  curl -fsSLO "$base/tabc-linux-amd64.tar.gz"
  printf '%s\n' '66506d7f56706a17ab3aa90ee2f9f603cd72641ff38342a570f534c9aa2f11c4  tabc-linux-amd64.tar.gz' |
    shasum -a 256 -c
  tar -xzf tabc-linux-amd64.tar.gz
  cp tabc-linux-amd64/tabc bin/

  npm=https://registry.npmjs.org
  curl -fsSL "$npm/unkernel/-/unkernel-0.2.0-261128-df6d726.tgz" -o unkernel.tgz
  curl -fsSL "$npm/@xterm/xterm/-/xterm-5.5.0.tgz" -o xterm.tgz
  curl -fsSL "$npm/@xterm/addon-fit/-/addon-fit-0.10.0.tgz" -o fit.tgz
  shasum -a 256 -c <<'SUMS'
0ebeec77c56961336cf2714de33e24566aaf940d55ea3b19fa4b08f642c16dfd  unkernel.tgz
bd954fa721872170188cc5d7e83e88db3c83c9a18a4e8d24c2783d26491f59d2  xterm.tgz
917ac44972453d5eed52edc1e50260c76398ce48cf2290c2e60671102bba0b33  fit.tgz
SUMS
  for file in web.mjs _chunks/core.mjs unkernel.wasm; do
    tar -xOf unkernel.tgz "package/dist/$file" >"share/unkernel/$file"
  done
  tar -xOf xterm.tgz package/lib/xterm.js >share/xterm/xterm.js
  tar -xOf xterm.tgz package/css/xterm.css >share/xterm/xterm.css
  tar -xOf fit.tgz package/lib/addon-fit.js >share/xterm/addon-fit.js

  cni_image=rancher/k3s@sha256:5e0707cfd1239b358ef73f3254bc3eadc027dd30cd5ec6ca41e29e47652a1b8c
  docker pull --platform linux/amd64 "$cni_image"
  seed=$(docker create --platform linux/amd64 "$cni_image")
  trap 'docker rm "$seed" >/dev/null' EXIT
  docker cp "$seed":/bin/cni bin/bridge
)
```

#### 2. Start the disposable cluster and join in Chrome

The Tabernetes web port and the cluster API are bound to loopback. Kubernetes commands select the lab's kubeconfig explicitly. The two system DaemonSets stay on the amd64 Linux node to leave the browser's single pod slot free. Keep the join tab open throughout the check.

```bash
cat >"$TAB_LAB/kind.yaml" <<'YAML'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
    extraPortMappings:
      - containerPort: 18082
        hostPort: 18082
        listenAddress: 127.0.0.1
YAML

cat >"$TAB_LAB/tabs.json" <<'JSON'
{
  "cniVersion": "1.0.0",
  "name": "dockyard-tabs",
  "type": "bridge",
  "bridge": "dockyard-tabs0",
  "isGateway": true,
  "ipMasq": false,
  "hairpinMode": true,
  "ipam": {
    "type": "host-local",
    "subnet": "10.245.0.0/24",
    "routes": [{"dst": "0.0.0.0/0"}]
  }
}
JSON

kt() { kubectl --kubeconfig "$TAB_LAB/kubeconfig" --context "kind-$TAB_CLUSTER" "$@"; }

(
  set -e
  kind create cluster --name "$TAB_CLUSTER" --kubeconfig "$TAB_LAB/kubeconfig" \
    --config "$TAB_LAB/kind.yaml" --image kindest/node:v1.37.0 --wait 120s

  for ds in kube-proxy kindnet; do
    kt -n kube-system patch daemonset "$ds" --type merge \
      -p '{"spec":{"template":{"spec":{"nodeSelector":{"kubernetes.io/arch":"amd64"}}}}}'
    kt -n kube-system rollout status "daemonset/$ds" --timeout=90s
  done
  kt apply -f "$TAB_LAB/upstream/deploy/manifests/runtimeclass.yaml"

  docker exec "$TAB_NODE" mkdir -p /opt/dockyard-tabs/bin /opt/dockyard-tabs/share /opt/dockyard-tabs/cni
  docker cp "$TAB_LAB/bin/tabernetes" "$TAB_NODE":/opt/dockyard-tabs/bin/tabernetes
  docker cp "$TAB_LAB/bin/tabc" "$TAB_NODE":/opt/dockyard-tabs/bin/tabc
  docker cp "$TAB_LAB/bin/bridge" "$TAB_NODE":/opt/dockyard-tabs/cni/bridge
  docker cp "$TAB_LAB/tabs.json" "$TAB_NODE":/opt/dockyard-tabs/tabs.json
  docker cp "$TAB_LAB/share/." "$TAB_NODE":/opt/dockyard-tabs/share/
  docker exec "$TAB_NODE" cp /opt/cni/bin/host-local /opt/dockyard-tabs/cni/host-local

  # These rules act inside the disposable kind node.
  for chain in FORWARD INPUT; do
    docker exec "$TAB_NODE" iptables -I "$chain" 1 -s 10.245.0.0/24 \
      -m conntrack --ctstate NEW -j REJECT
  done

  docker exec -d "$TAB_NODE" sh -c '
    exec /opt/dockyard-tabs/bin/tabernetes \
      --kubeconfig /etc/kubernetes/admin.conf \
      --listen :18082 --public-url http://127.0.0.1:18082 \
      --tabc /opt/dockyard-tabs/bin/tabc --share /opt/dockyard-tabs/share \
      --cni-config /opt/dockyard-tabs/tabs.json --cni-plugins /opt/dockyard-tabs/cni \
      --state /opt/dockyard-tabs/state --max-nodes 1 --busy-above 0 \
      --reserve-memory 128Mi --expose static=default/static-web-server:80 \
      >/opt/dockyard-tabs/agent.log 2>&1'
  curl -fsS --retry 8 --retry-all-errors --retry-delay 1 --max-time 5 \
    http://127.0.0.1:18082/join -o /dev/null
)
```

Open <http://127.0.0.1:18082/join> directly in Chrome or Chromium. The page joins automatically. Wait for the browser node to show `Ready` and runtime `tabc://1.2.0`.

```bash
kt wait --for=create node -l tabernetes.dev/tab=true --timeout=45s
kt wait --for=condition=Ready node -l tabernetes.dev/tab=true --timeout=45s
kt get nodes -l tabernetes.dev/tab=true -o wide
```

#### 3. Deploy, verify, and clean up

Apply a Kustomize patch to the downloaded Deployment. It picks the browser RuntimeClass, binds the app to IPv4 inside the guest, and checks HTTP readiness. The original ZIP and its Service stay intact.

```bash
cat >"$TAB_LAB/static/patch.yaml" <<'YAML'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: static-web-server
  namespace: default
spec:
  template:
    spec:
      runtimeClassName: tab
      containers:
        - name: static-web-server
          env:
            - name: SERVER_HOST
              value: 0.0.0.0
          readinessProbe:
            httpGet:
              path: /
              port: 80
YAML

cat >"$TAB_LAB/static/kustomization.yaml" <<'YAML'
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - manifests/deployment.yaml
  - manifests/service.yaml
patches:
  - path: patch.yaml
YAML

kt apply -k "$TAB_LAB/static"
kt rollout status deployment/static-web-server --timeout=180s
kt get pods -l app.kubernetes.io/name=static-web-server -o wide
curl -fsS -o "$TAB_LAB/response.html" -w 'Static Web Server HTTP %{http_code}\n' \
  http://127.0.0.1:18082/apps/static/
grep -F '<title>Static Web Server</title>' "$TAB_LAB/response.html"
```

The pod should be `1/1 Running` on the browser node. The localhost URL goes through Tabernetes to the Kubernetes Service, and Tabernetes returns the HTML body as plain text. For the browser-lifecycle check, close the join tab, then run `kt get nodes -l tabernetes.dev/tab=true` and `curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:18082/apps/static/`. The node disappears and the HTTP status becomes 502. If the pod stays pending, check that the join tab is still open, then run `kt describe pods -l app.kubernetes.io/name=static-web-server` and `docker exec "$TAB_NODE" tail -n 40 /opt/dockyard-tabs/agent.log`.

```bash
kind delete cluster --name "$TAB_CLUSTER" --kubeconfig "$TAB_LAB/kubeconfig"
```

This local setup skips kubelet TLS for the Tabernetes agent, so use the agent log above for troubleshooting. The test covers Static Web Server. The Firefly image pinned in the earlier lab requires amd64.

## References

- [Dockyard source](https://github.com/ejoliet/ejoliet.github.io/blob/master/dockyard/index.html)
- [kind quickstart](https://kind.sigs.k8s.io/docs/user/quick-start/)
- [kubectl port-forward](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/)
