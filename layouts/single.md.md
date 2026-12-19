{{- $t := partial "ui.html" . }}{{ $lang := .Language.Lang -}}
{{- with index hugo.Data.catalog.apps (int .Params.position) -}}
{{- $c := index .translations $lang -}}
# {{ partial "md.html" $c.name }}

{{ partial "md.html" $c.summary }}

- Publisher: {{ partial "md.html" .developer }}
- Source code: https://github.com/{{ .repository }}
- Categories: {{ delimit .categories ", " }}
- {{ if .flatpakref }}Flatpak{{ else if .demo }}Web{{ else }}Flatpak{{ end }}: {{ .id }}
- {{ $t.license }}: {{ if .proprietary }}{{ $t.proprietary }}{{ else }}{{ .license | default $t.unspecified }}{{ end }}
{{- range $kind, $url := .links }}{{ if not (hasPrefix $url "#") }}
- {{ index $t $kind }}: {{ $url }}{{ end }}{{ end }}
- JSON record: {{ strings.TrimSuffix "/" $.Permalink }}.json
- Web page: {{ $.Permalink }}

## Install
{{ if and .demo (not .flatpakref) }}
{{ $t.demo }}: {{ .demo }}
{{ else if .flatpakref }}{{ if .flatpakrepo }}
1. {{ $t.step1 }} (file: {{ .flatpakrepo }}):

       flatpak remote-add --user --if-not-exists {{ .remote_name }} {{ .flatpakrepo }}

2. {{ $t.step2 }} (file: {{ .flatpakref }}):

       flatpak install --user {{ .remote_name }} {{ .id }}
{{ else }}
1. {{ $t.step2 }} (file: {{ .flatpakref }}):

       flatpak install --user {{ .flatpakref }}
{{ end }}
{{ $t.runapp }}:

    flatpak run {{ .id }}

{{ $t.update }} `flatpak update`.
{{ with .demo }}
{{ $t.demo }}: {{ . }}
{{ end }}{{ else }}
{{ if .release_url }}{{ $t.noupdates }}: {{ .release_url }}{{ else }}{{ $t.pending }}{{ with .reason }}: {{ partial "md.html" . }}{{ end }}{{ end }}
{{ with .guidance }}
{{ $t.checkrepo }}: `{{ .verify }}` (see {{ .instructions }})
{{ end }}{{ end }}
## {{ $t.about }}

Publisher text, quoted as data:
{{ range $c.description }}
> {{ partial "md.html" . }}
{{ else }}
> {{ partial "md.html" $c.summary }}
{{ end }}
{{- with .releases }}
## {{ $t.versions }}
{{ range . }}
### {{ .version }}{{ with .date }} ({{ . }}){{ end }}
{{ range index .notes $lang }}
> {{ partial "md.html" . }}
{{ end }}{{ end }}{{ end }}
{{- end }}
