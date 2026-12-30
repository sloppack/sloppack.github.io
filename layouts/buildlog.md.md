# Build log
{{ with hugo.Data.build }}
Last build: {{ .checked }}{{ with .run }} ({{ . }}){{ end }}

JSON: https://sloppack.github.io/build.json
{{ range .repositories }}
- {{ .result }}: [{{ .repository }}]({{ .page }}index.md){{ with .reason }} – {{ partial "md.html" . }}{{ end }}
{{- end }}
{{ end }}