{- define "render-worker.fullname" -}}
{- printf "%s-%s" .Release.Name "render-worker" | trunc 63 | trimSuffix "-" -}}
{- end -}}

{- define "render-worker.labels" -}}
app.kubernetes.io/name: render-worker
app.kubernetes.io/instance: {{ .Release.Name }}
{- end -}}
