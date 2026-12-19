# Slophub publisher experiment

Slophub is a prototype catalogue for publisher-hosted Flatpaks. The intended submission mechanism is the GitHub topic `slophub`. The two [test cases](examples/apps.json) are fixtures only. The second app has no confirmed public install URL yet.

## Existing GitHub Pages site

Keep one Pages deployment. Build the website first. On a Linux runner with Python 3, Flatpak and GnuPG installed, stage the signed archive repository into the generated site immediately before actions/upload-pages-artifact. Deploy that whole directory. The action reserves the flatpak/ subdirectory and fails on collisions.

Generate the workflow fragment from this checkout with

```sh
python3 publisher/scaffold.py io.github.example.MyApp --site website/public
```

Use actions/configure-pages with id `pages` before this step. Pin the publisher action to a reviewed commit before production use. Configure custom domains in Pages settings and enable HTTPS. Keep the publisher URL stable across releases.

Supply a signed OSTree archive at repo/ and one exported binary public key at public.gpg outside the website. Sign all exported app and runtime refs including extensions and run flatpak build-update-repo with signing enabled. Keep private keys out of the staging job. Use a separate signing job or your existing publisher build. The action does not need secrets.

The prototype tests pulls of local refs with a temporary Flatpak installation. It targets single-architecture publishers using the runner architecture. Allow disk space for a temporary pull and the staged copy. The generated reference is at flatpak/APP_ID.flatpakref under the Pages base URL.

Install from the publisher with

```sh
flatpak install --user https://example.org/flatpak/io.github.example.MyApp.flatpakref
flatpak update --user
```

The publisher controls updates. Verify the publisher and signing key before accepting a reference. There is no shared Slophub Flatpak remote.

## Existing native integrations

Publishers already serving signed references can keep their current paths and skip staging. Both examples already have Hugo integration. Do not publish a second copy of the same repository. For discovery, the proposed fallback is a root-level APP_ID.flatpakref at the publisher's Pages base URL.
