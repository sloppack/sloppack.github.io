{{- with index hugo.Data.build.rejected (int .Params.rejected) -}}
# {{ .repository }}

Not listed: {{ partial "md.html" .reason }}

Checked: {{ hugo.Data.build.checked }}
{{ with .guidance }}
- Fix: {{ partial "md.html" .agent_action }}{{ with .owner_action }}
- Publisher: {{ partial "md.html" . }}{{ end }}
- Verify: `{{ .verify }}`
- Instructions: {{ .instructions }}
{{ end }}
Build log: https://sloppack.github.io/build/index.md
{{ end }}