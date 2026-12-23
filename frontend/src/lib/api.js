const API_BASE = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')

async function parseJsonOrThrow(res) {
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`)
  }
  return data
}

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/health`)
  return parseJsonOrThrow(res)
}

export async function fetchRoles() {
  const res = await fetch(`${API_BASE}/roles`)
  return parseJsonOrThrow(res)
}

export async function fetchDocuments(role) {
  const res = await fetch(`${API_BASE}/documents?role=${encodeURIComponent(role)}`)
  return parseJsonOrThrow(res)
}

export async function uploadDocument(file, role) {
  const form = new FormData()
  form.append('file', file)
  form.append('role', role)
  const res = await fetch(`${API_BASE}/documents/upload`, {
    method: 'POST',
    body: form,
  })
  return parseJsonOrThrow(res)
}

export async function sendChatQuery({ query, role, topK, useLlmGuardrail, redactEmails }) {
  const res = await fetch(`${API_BASE}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query,
      role,
      top_k: topK,
      use_llm_guardrail: useLlmGuardrail,
      redact_emails: redactEmails,
    }),
  })
  return parseJsonOrThrow(res)
}

export async function fetchAuditLog(role = 'employee') {
  const res = await fetch(`${API_BASE}/audit?role=${encodeURIComponent(role)}`)
  return parseJsonOrThrow(res)
}
