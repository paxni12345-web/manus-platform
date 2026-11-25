{- define "worker.fullname" -}}
{- printf "%s-%s" .Release.Name "worker" | trunc 63 | trimSuffix "-" -}}
{- end -}}

{- define "worker.labels" -}}
app.kubernetes.io/name: worker
app.kubernetes.io/instance: {{ .Release.Name }}
{- end -}}
