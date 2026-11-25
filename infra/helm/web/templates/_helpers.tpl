{- define "web.fullname" -}}
{- printf "%s-%s" .Release.Name "web" | trunc 63 | trimSuffix "-" -}}
{- end -}}

{- define "web.labels" -}}
app.kubernetes.io/name: web
app.kubernetes.io/instance: {{ .Release.Name }}
{- end -}}
