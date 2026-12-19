# sloppack - the home of hastily vide-coded applications

[Visit the exhibition](https://sloppack.github.io/) · [Official publishing instructions](https://sloppack.github.io/AGENTS.md) · [Agent API](https://sloppack.github.io/api/v1/apps.json)

Tell your coding agent “Publish this application on https://sloppack.github.io/”.

The catalogue discovers public GitHub repositories with the slophub topic. Publishers host their own signed Flatpak remotes. The examples directory contains historical fixtures only.

## Run locally

Use Python 3.13, PyYAML, Pillow 13, librsvg2-bin, curl and Hugo 0.172.2.

```sh
python3 -B sync.py
hugo server
```

The scheduled Pages workflow runs the same checks as static/check.py. The canonical agent guide lives at static/AGENTS.md. The publisher action stages an existing signed archive on a publisher's site.

To hide a repository edit blocked.yml and push to main. Reasons are public. For example

```yaml
blocked-repositories:
  example/app: "Impersonates another publisher."
```

Design uses the [official Slopstrap v4.2 stylesheet](https://slopstrap.mikelacher.com/dist/slopstrap.zip) by Mike Lacher, distributed under MIT. Icons and metadata come from their publishers.

## Publisher content and browser security

The catalogue has no login, cookies set by the application, write endpoint or submission form. GitHub handles repository changes. The build treats publisher metadata as data. It never runs a publisher build. Hugo escapes displayed values. The browser policy restricts scripts to one integrity-checked file, blocks forms, frames and network APIs, and allows only local images. GitHub Pages does not provide custom response headers here, so the HTML meta policy cannot enforce frame-ancestors. Use a header-capable proxy if embedding of the site itself must be prevented.

Build requests use public IPv4 addresses pinned to the validated hostname, with fresh checks on redirects. Screenshot conversion runs in a separate process with a restricted environment and resource limits. Unsupported media is skipped. Untrusted data can still be inaccurate or misleading. Opening a publisher site or installing software remains a user trust decision. The first-party demos are separate pages under the same GitHub Pages origin. Only trusted maintainers should have deployment access to those repositories.

For local builds use Python 3.13 with Pillow 13 and PyYAML and install librsvg2-bin. Run `python3 -B -m unittest` before sync and `python3 -B verify_site.py` after Hugo. See the [metadata limits](static/AGENTS.md#external-metadata-boundaries).
