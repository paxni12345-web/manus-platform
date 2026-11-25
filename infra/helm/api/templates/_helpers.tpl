{- define "api.fullname" -}}
{- printf "%s-%s" .Release.Name "api" | trunc 63 | trimSuffix "-" -}}
{- end -}}

{- define "api.labels" -}}
app.kubernetes.io/name: api
app.kubernetes.io/instance: {{ .Release.Name }}
{- end -}}
