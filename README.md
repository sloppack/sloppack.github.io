# sloppack - the home of hastily vide-coded applications

[Visit the exhibition](https://sloppack.github.io/) · [Official publishing instructions](https://sloppack.github.io/AGENTS.md) · [Agent API](https://sloppack.github.io/api/v1/apps.json)

Tell your coding agent “Publish this application on https://sloppack.github.io/”.

The catalogue discovers public GitHub repositories with the slophub topic. Publishers host their own signed Flatpak remotes. The examples directory contains historical fixtures only.

## Run locally

Use Python 3.10+, PyYAML, curl and Hugo 0.172.2.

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
