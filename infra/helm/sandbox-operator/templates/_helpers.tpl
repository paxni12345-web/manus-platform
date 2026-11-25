{- define "sandbox-operator.fullname" -}}
{- printf "%s-%s" .Release.Name "sandbox-operator" | trunc 63 | trimSuffix "-" -}}
{- end -}}

{- define "sandbox-operator.labels" -}}
app.kubernetes.io/name: sandbox-operator
app.kubernetes.io/instance: {{ .Release.Name }}
{- end -}}
