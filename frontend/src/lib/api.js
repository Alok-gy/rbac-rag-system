const API_BASE = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')
const TOKEN_KEY = 'novatech_session_token'

export function getStoredToken() {
  try {
    return window.sessionStorage.getItem(TOKEN_KEY) || ''
  } catch {
    return ''
  }
}

export function setStoredToken(token) {
  try {
    if (token) {
      window.sessionStorage.setItem(TOKEN_KEY, token)
    } else {
      window.sessionStorage.removeItem(TOKEN_KEY)
    }
  } catch {
    // ignore storage errors
  }
}

function authHeaders(extra = {}) {
  const token = getStoredToken()
  return token ? { ...extra, Authorization: `Bearer ${token}` } : { ...extra }
}

async function parseJsonOrThrow(res) {
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    const err = new Error(data.error || `Request failed (${res.status})`)
    err.status = res.status
    throw err
  }
  return data
}

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/health`, {
    credentials: 'include',
    headers: authHeaders(),
  })
  return parseJsonOrThrow(res)
}

export async function fetchDemoAccounts() {
  const res = await fetch(`${API_BASE}/auth/demo-accounts`, { credentials: 'include' })
  return parseJsonOrThrow(res)
}

export async function loginUser({ email, password }) {
  const res = await fetch(`${API_BASE}/auth/login`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  })
  const data = await parseJsonOrThrow(res)
  if (data.token) setStoredToken(data.token)
  return data
}

export async function registerUser({ email, password, fullName, jobTitle }) {
  const res = await fetch(`${API_BASE}/auth/register`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password, full_name: fullName, job_title: jobTitle }),
  })
  const data = await parseJsonOrThrow(res)
  if (data.token) setStoredToken(data.token)
  return data
}

export async function requestPasswordReset(email) {
  const res = await fetch(`${API_BASE}/auth/forgot-password`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email }),
  })
  return parseJsonOrThrow(res)
}

export async function confirmPasswordReset({ token, newPassword }) {
  const res = await fetch(`${API_BASE}/auth/reset-password`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ token, new_password: newPassword }),
  })
  return parseJsonOrThrow(res)
}

export async function googleSignIn(credential) {
  const res = await fetch(`${API_BASE}/auth/google`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ credential }),
  })
  const data = await parseJsonOrThrow(res)
  if (data.token) setStoredToken(data.token)
  return data
}

export async function logoutUser() {
  try {
    await fetch(`${API_BASE}/auth/logout`, {
      method: 'POST',
      credentials: 'include',
      headers: authHeaders(),
    })
  } finally {
    setStoredToken('')
  }
}

export async function fetchMe() {
  const res = await fetch(`${API_BASE}/auth/me`, {
    credentials: 'include',
    headers: authHeaders(),
  })
  return parseJsonOrThrow(res)
}

export async function fetchRoles() {
  const res = await fetch(`${API_BASE}/roles`, {
    credentials: 'include',
    headers: authHeaders(),
  })
  return parseJsonOrThrow(res)
}

export async function fetchDocuments() {
  const res = await fetch(`${API_BASE}/documents`, {
    credentials: 'include',
    headers: authHeaders(),
  })
  return parseJsonOrThrow(res)
}

export async function uploadDocument(file, role) {
  const form = new FormData()
  form.append('file', file)
  form.append('role', role)
  const res = await fetch(`${API_BASE}/documents/upload`, {
    method: 'POST',
    credentials: 'include',
    headers: authHeaders(),
    body: form,
  })
  return parseJsonOrThrow(res)
}

export async function sendChatQuery({ query, topK, useLlmGuardrail, redactEmails, mode = 'hybrid' }) {
  const res = await fetch(`${API_BASE}/chat`, {
    method: 'POST',
    credentials: 'include',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({
      query,
      top_k: topK,
      use_llm_guardrail: useLlmGuardrail,
      redact_emails: redactEmails,
      mode,
    }),
  })
  return parseJsonOrThrow(res)
}

export async function updateDocumentRole(filename, role) {
  const res = await fetch(`${API_BASE}/documents/manage/role`, {
    method: 'POST',
    credentials: 'include',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ filename, role }),
  })
  return parseJsonOrThrow(res)
}

export async function reindexDocument({ filename, all = false }) {
  const res = await fetch(`${API_BASE}/documents/manage/reindex`, {
    method: 'POST',
    credentials: 'include',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(all ? { all: true } : { filename }),
  })
  return parseJsonOrThrow(res)
}

export async function deleteDocument(filename) {
  const res = await fetch(`${API_BASE}/documents/manage/delete`, {
    method: 'POST',
    credentials: 'include',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ filename }),
  })
  return parseJsonOrThrow(res)
}

export async function reviewDocumentApproval(filename, action) {
  const res = await fetch(`${API_BASE}/documents/manage/approve`, {
    method: 'POST',
    credentials: 'include',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ filename, action }),
  })
  return parseJsonOrThrow(res)
}

export async function fetchAuditLog(limit = 100) {
  const res = await fetch(`${API_BASE}/audit?limit=${encodeURIComponent(limit)}`, {
    credentials: 'include',
    headers: authHeaders(),
  })
  return parseJsonOrThrow(res)
}

export async function fetchAuditAnalytics() {
  const res = await fetch(`${API_BASE}/audit/analytics`, {
    credentials: 'include',
    headers: authHeaders(),
  })
  return parseJsonOrThrow(res)
}
