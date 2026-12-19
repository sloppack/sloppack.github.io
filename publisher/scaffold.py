"""Emit a step for an existing GitHub Pages workflow."""
import argparse
import re

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("app_id")
parser.add_argument("--site", default="public")
args = parser.parse_args()
if not re.fullmatch(r"[\w.-]+", args.app_id) or not re.fullmatch(r"[\w./-]+", args.site):
    parser.error("Use a literal app ID and site path")
print(f"""- uses: sloppack/sloppack.github.io/publisher@fbdc8e329ca40e0d6048a309c8a52528420ee231
  with:
    site: '{args.site}'
    base-url: ${{{{ steps.pages.outputs.base_url }}}}
    app-id: '{args.app_id}'
    repo: repo
    key: public.gpg""")
