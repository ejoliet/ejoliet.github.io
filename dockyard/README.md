# Dockyard

Dockyard turns a public GitHub repository or an Awesome Selfhosted project permalink into a deployment bundle. It runs in the browser with static HTML, CSS, and JavaScript. Repository inspection needs internet access to GitHub. The bundled example and manual image workflow work offline. For a portable copy, open [Dockyard.html](../outputs/Dockyard.html) directly in a browser.

## Run locally

From this directory, run:

```sh
python3 -m http.server 8765 --bind 127.0.0.1
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). You can also serve this directory from any static web host. No build, backend, API token, or model download is required.

## Generate a deployment bundle

1. Inspect a public repository such as `https://github.com/traefik/whoami`, or paste an Awesome Selfhosted project's heading permalink such as `https://awesome-selfhosted.net/#stirling-pdf`.
2. Select Docker Compose, Coolify, Kubernetes, or Argo CD. Open **Deployment settings** to change the source file, image, ports, environment names, or namespace. Argo CD also needs the Git repository and revision that will hold the manifests.
3. Review the YAML and the deployment steps. Download the ZIP to retain the file layout. It includes deployment instructions and, when configured, a template with environment variable names.

| Target | Bundle |
| --- | --- |
| Docker Compose | An upstream Compose file or a generated `compose.yaml` that pulls an image or builds from a detected Dockerfile. |
| Coolify | An upstream Compose file with Git-based Application settings, or a generated Compose file and instructions for the appropriate Coolify resource. |
| Kubernetes | A single workload Deployment with an optional internal Service. |
| Argo CD | Kubernetes manifests and an Application targeting the GitOps repository you specify. |

## Scope of inspection

Dockyard reads selected public repository files at a specific commit. It looks for existing Compose files, Dockerfiles, container image examples in documentation, and environment variable names. You can choose a different detected file or enter deployment details manually. Private GitHub repositories and catalog entries hosted outside GitHub can use manual image entry when an image is available.

A preserved Compose file may depend on other files in the repository, an official release archive, or application-specific setup. The download includes the selected Compose file and instructions for obtaining its dependencies. Kubernetes and Argo CD need a published image and generate a single workload. Add companion services, storage, networking, and health checks as the project requires. These files can be reviewed before applying them to your infrastructure.

Dockyard uses GitHub's public API and may hit its rate limit on shared networks. It reads catalog entries from the [Awesome Selfhosted data repository](https://github.com/awesome-selfhosted/awesome-selfhosted-data). 
It runs no project code and performs no deployment.
