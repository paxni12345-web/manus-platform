{- define "mlops-worker.fullname" -}}
{- printf "%s-%s" .Release.Name "mlops-worker" | trunc 63 | trimSuffix "-" -}}
{- end -}}

{- define "mlops-worker.labels" -}}
app.kubernetes.io/name: mlops-worker
app.kubernetes.io/instance: {{ .Release.Name }}
{- end -}}
