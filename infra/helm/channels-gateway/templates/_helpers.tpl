{- define "channels-gateway.fullname" -}}
{- printf "%s-%s" .Release.Name "channels-gateway" | trunc 63 | trimSuffix "-" -}}
{- end -}}

{- define "channels-gateway.labels" -}}
app.kubernetes.io/name: channels-gateway
app.kubernetes.io/instance: {{ .Release.Name }}
{- end -}}
