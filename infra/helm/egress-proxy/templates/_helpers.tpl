{- define "egress-proxy.fullname" -}}
{- printf "%s-%s" .Release.Name "egress-proxy" | trunc 63 | trimSuffix "-" -}}
{- end -}}

{- define "egress-proxy.labels" -}}
app.kubernetes.io/name: egress-proxy
app.kubernetes.io/instance: {{ .Release.Name }}
{- end -}}
