"""Stage one signed publisher remote alongside an existing built website."""
import base64
import hashlib
import re
import shutil
import sys
import subprocess
import tempfile
import os
from pathlib import Path
from urllib.parse import urlsplit

site, base, repo, key, app, listing = sys.argv[1:]
site, repo = Path(site).resolve(strict=True), Path(repo).resolve(strict=True)
url = urlsplit(base)
if url.scheme != "https" or not url.hostname or url.query or url.fragment or any(c.isspace() for c in base):
    sys.exit("Expected an HTTPS Pages base URL")
if not re.fullmatch(r'[A-Za-z_][\w-]*(?:\.[A-Za-z_][\w-]*){2,}', app, re.ASCII):
    sys.exit("Invalid app ID")
if site == repo or site in repo.parents or repo in site.parents:
    sys.exit("Keep repo and site separate")
if not (repo / "summary.sig").is_file() or not list((repo / "refs/heads/app" / app).glob("*/stable")):
    sys.exit("Expected signed summary and stable application ref")
with tempfile.TemporaryDirectory(dir=site.parent) as home:
    gpg = ["gpg", "--homedir", home, "--batch"]
    subprocess.run(gpg + ["--import"], input=Path(key).read_bytes(), check=True)
    public = subprocess.check_output(gpg + ["--export"])
    if not public or subprocess.check_output(gpg + ["--with-colons", "--list-keys"]).count(b"pub:") != 1:
        sys.exit("Expected one publisher key")
    env = dict(os.environ, HOME=home, XDG_DATA_HOME=home + "/data", XDG_CACHE_HOME=home + "/cache",
               XDG_CONFIG_HOME=home + "/config", FLATPAK_USER_DIR=home + "/flatpak")
    (Path(home) / "key.gpg").write_bytes(public)
    subprocess.run(["flatpak", "remote-add", "--user", "--gpg-import=" + home + "/key.gpg", "check", repo.as_uri()],
                   env=env, check=True)
    refs = subprocess.check_output(["flatpak", "remote-ls", "--user", "--columns=ref", "check"], env=env)
    for path in (repo / "refs/heads").glob("*/*/*/*"):
        ref = path.relative_to(repo / "refs/heads").as_posix()
        if not ref.startswith(("app/", "runtime/")):
            continue
        subprocess.run(["flatpak", "install", "--user", "--no-deploy", "--no-deps",
                        "--no-related", "--noninteractive", "check", ref], env=env, check=True)
if any(p.is_symlink() for p in repo.rglob("*")):
    sys.exit("Unexpected symlink in repository")
target = site / "flatpak"
target.mkdir()
shutil.copytree(repo, target / "repo", ignore=lambda path, names: ["tmp"] if Path(path) == repo else [])
remote = 'app-' + app.replace('.', '-').lower()
if len(remote) > 63:
    remote = remote[:48] + '-' + hashlib.sha256(app.encode()).hexdigest()[:12]
key_text = base64.b64encode(public).decode('ascii')
repo_url = base.rstrip('/') + '/flatpak/repo/'
(target / f"{remote}.flatpakrepo").write_text(f"""[Flatpak Repo]
Title={app}
Url={repo_url}
Homepage={base.rstrip('/')}/
GPGKey={key_text}
""")
(target / f"{app}.flatpakref").write_text(f"""[Flatpak Ref]
Name={app}
Branch=stable
Title={app}
Url={repo_url}
SuggestRemoteName={remote}
IsRuntime=false
RuntimeRepo=https://dl.flathub.org/repo/flathub.flatpakrepo
GPGKey={key_text}
""")

# A site without a page of its own (only the Flatpak files) sends visitors to the app's sloppack page.
if listing and not (site / "index.html").exists():
    if not re.fullmatch(r"https://sloppack\.github\.io/apps/[\w.-]+/[\w.-]+/", listing, re.ASCII):
        sys.exit("Unexpected listing URL")
    (site / "index.html").write_text(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{app}</title>
<meta http-equiv="refresh" content="0; url={listing}"><link rel="canonical" href="{listing}"></head>
<body><p><a href="{listing}">{app} on sloppack</a></p></body></html>
""")
