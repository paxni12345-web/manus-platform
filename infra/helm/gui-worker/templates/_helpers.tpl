{- define "gui-worker.fullname" -}}
{- printf "%s-%s" .Release.Name "gui-worker" | trunc 63 | trimSuffix "-" -}}
{- end -}}

{- define "gui-worker.labels" -}}
app.kubernetes.io/name: gui-worker
app.kubernetes.io/instance: {{ .Release.Name }}
{- end -}}
