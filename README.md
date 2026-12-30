# sloppack - the home of hastily vide-coded applications

[Visit the exhibition](https://sloppack.github.io/) · [Official publishing instructions](https://sloppack.github.io/AGENTS.md) · [Agent API](https://sloppack.github.io/api/v1/apps.json)

Tell your coding agent “Publish this application on https://sloppack.github.io/”.

The catalogue discovers public GitHub repositories with the sloppack topic. Publishers host their own signed Flatpak remotes.
## Run locally

Use Python 3.13, appstreamcli, librsvg2-bin, curl and Hugo 0.172.2. Install the Python dependencies in a virtual environment.

```sh
python3 -m pip install -r requirements-test.txt
python3 -B -m sloppack.sync
hugo server
```

Layout: `sloppack/` holds the catalogue code (sync, metadata, media, API, HTML audit), `tests/` the tests, `layouts/` the Hugo templates (every page is also rendered as `index.md` for agents), `data/interface.yaml` the four-language interface text and `static/` the served files, including the download badges `badge.svg`, `badge-de.svg`, `badge-es.svg` and `badge-fr.svg`.

The scheduled Pages workflow runs the same checks as static/check.py. Each build is tried in a scratch directory first: an app that breaks it gets an error page instead of stopping the catalogue. /build/ and /build.json list the result for every repository. The canonical agent guide lives at static/AGENTS.md. The publisher action stages an existing signed archive on a publisher's site. The check action (check/action.yml) runs in a publisher's own workflow. It and the site build both call check_repository in sloppack/repository.py, so add rules for a single repository there or in static/check.py.

To hide a repository edit blocked.yml and push to main. Reasons are public. For example

```yaml
blocked-repositories:
  example/app: "Impersonates another publisher."
```

Design uses the [official Slopstrap v4.2 stylesheet](https://slopstrap.mikelacher.com/dist/slopstrap.zip) by Mike Lacher, distributed under MIT. Icons and metadata come from their publishers.

## Publisher content and browser security

The catalogue has no login, cookies set by the application, write endpoint or submission form. GitHub handles repository changes. The build treats publisher metadata as data. It never runs a publisher build. Hugo escapes displayed values. The browser policy restricts scripts to one integrity-checked file, blocks forms, frames and network APIs, and allows only local images. GitHub Pages does not provide custom response headers here, so the HTML meta policy cannot enforce frame-ancestors. Use a header-capable proxy if embedding of the site itself must be prevented.

Build requests use public IPv4 addresses pinned to the validated hostname, with fresh checks on redirects. Screenshot conversion runs in a separate process with a restricted environment and resource limits. Unsupported media is skipped. Untrusted data can still be inaccurate or misleading. Opening a publisher site or installing software remains a user trust decision. The first-party demos are separate pages under the same GitHub Pages origin. Only trusted maintainers should have deployment access to those repositories.

## Tests and schemas

Run `python3 -B -m pytest` for the offline fixture suite on Linux. Two xdist workers share one temporary Hugo build and reuse language-specific parses and schema validators. Run `hugo --minify --cleanDestinationDir` after sync, then `python3 -B -m pytest --site-dir=public` (with `=`: the option comes from tests/conftest.py) to check the actual deployment artifact without rebuilding or fetching data. Override worker count with `-n 0` for debugging.

The sync step validates incoming AppStream metadata offline. Tests validate the generated [index](static/api/v1/apps.schema.json) and every localized [app record](static/api/v1/app.schema.json) against JSON Schema Draft 2020-12. See the [metadata limits](static/AGENTS.md#external-metadata-boundaries).
