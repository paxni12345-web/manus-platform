{- define "admin.fullname" -}}
{- printf "%s-%s" .Release.Name "admin" | trunc 63 | trimSuffix "-" -}}
{- end -}}

{- define "admin.labels" -}}
app.kubernetes.io/name: admin
app.kubernetes.io/instance: {{ .Release.Name }}
{- end -}}
