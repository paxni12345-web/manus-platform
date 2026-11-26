{- define "voice-worker.fullname" -}}
{- printf "%s-%s" .Release.Name "voice-worker" | trunc 63 | trimSuffix "-" -}}
{- end -}}

{- define "voice-worker.labels" -}}
app.kubernetes.io/name: voice-worker
app.kubernetes.io/instance: {{ .Release.Name }}
{- end -}}
