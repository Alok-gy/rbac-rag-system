import { useState, useEffect, useCallback } from 'react'
import TopNavBar from './components/TopNavBar'
import GovernanceSidebar from './components/GovernanceSidebar'
import ChatWorkspace from './components/ChatWorkspace'
import AuditInspectorDrawer from './components/AuditInspectorDrawer'
import {
  fetchHealth,
  fetchRoles,
  fetchDocuments,
  sendChatQuery,
  fetchAuditLog,
} from './lib/api'

export default function App() {
  const [roles, setRoles] = useState([
    {
      key: 'employee',
      label: 'Employee',
      clearance: 'Standard',
      user_name: 'Alex Rivera',
      user_title: 'Software Engineer',
      initials: 'AR',
      permitted_chunks: 0,
      total_chunks: 0,
    },
  ])
  const [activeRole, setActiveRole] = useState('employee')
  const [health, setHealth] = useState(null)
  const [documentsData, setDocumentsData] = useState(null)
  const [loadingDocs, setLoadingDocs] = useState(true)
  const [auditEntries, setAuditEntries] = useState([])

  const [messages, setMessages] = useState([])
  const [sending, setSending] = useState(false)
  const [selectedMessageId, setSelectedMessageId] = useState(null)
  const [highlightedSourceId, setHighlightedSourceId] = useState(null)

  const [sidebarOpen, setSidebarOpen] = useState(() => window.innerWidth >= 1024)
  const [inspectorOpen, setInspectorOpen] = useState(() => window.innerWidth >= 1280)

  const [useLlmGuardrail, setUseLlmGuardrail] = useState(true)
  const [redactEmails, setRedactEmails] = useState(false)
  const [backendError, setBackendError] = useState(null)

  const refreshMetadata = useCallback(async (roleKey) => {
    try {
      const [h, r, d, a] = await Promise.all([
        fetchHealth(),
        fetchRoles(),
        fetchDocuments(roleKey),
        fetchAuditLog(roleKey),
      ])
      setHealth(h)
      setRoles(r.roles || [])
      setDocumentsData(d)
      setAuditEntries(a.entries || [])
      setBackendError(null)
    } catch (err) {
      setBackendError(err.message || 'Unable to connect to backend API (port 8000).')
    } finally {
      setLoadingDocs(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    ;(async () => {
      try {
        const [h, r, d, a] = await Promise.all([
          fetchHealth(),
          fetchRoles(),
          fetchDocuments(activeRole),
          fetchAuditLog(activeRole),
        ])
        if (!active) return
        setHealth(h)
        setRoles(r.roles || [])
        setDocumentsData(d)
        setAuditEntries(a.entries || [])
        setBackendError(null)
      } catch (err) {
        if (!active) return
        setBackendError(err.message || 'Unable to connect to backend API (port 8000).')
      } finally {
        if (active) setLoadingDocs(false)
      }
    })()
    return () => {
      active = false
    }
  }, [activeRole])

  const handleSend = useCallback(
    async (query) => {
      const userMsg = {
        id: `u-${Date.now()}`,
        sender: 'user',
        role: activeRole,
        content: query,
      }
      setMessages((prev) => [...prev, userMsg])
      setSending(true)
      setHighlightedSourceId(null)

      try {
        const res = await sendChatQuery({
          query,
          role: activeRole,
          topK: 5,
          useLlmGuardrail,
          redactEmails,
        })
        const assistantMsg = {
          id: `a-${Date.now()}`,
          sender: 'assistant',
          ...res,
        }
        setMessages((prev) => [...prev, assistantMsg])
        setSelectedMessageId(assistantMsg.id)
        const a = await fetchAuditLog(activeRole).catch(() => null)
        if (a?.entries) setAuditEntries(a.entries)
      } catch (err) {
        const errMsg = {
          id: `e-${Date.now()}`,
          sender: 'assistant',
          status: 'ERROR',
          role: activeRole,
          answer: `Request failed: ${err.message}`,
          retrieved_chunks: [],
          verified_sources: [],
          audit: null,
        }
        setMessages((prev) => [...prev, errMsg])
      } finally {
        setSending(false)
      }
    },
    [activeRole, useLlmGuardrail, redactEmails]
  )

  const selectedMessage =
    messages.find((m) => m.id === selectedMessageId && m.sender === 'assistant') ||
    [...messages].reverse().find((m) => m.sender === 'assistant') ||
    null

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-[#09090B] text-zinc-100">
      <TopNavBar
        roles={roles}
        activeRole={activeRole}
        onRoleChange={(r) => setActiveRole(r)}
        health={health}
        sidebarOpen={sidebarOpen}
        onToggleSidebar={() => setSidebarOpen((v) => !v)}
        inspectorOpen={inspectorOpen}
        onToggleInspector={() => setInspectorOpen((v) => !v)}
      />

      {backendError && (
        <div className="border-b border-rose-500/30 bg-rose-950/40 px-4 py-1.5 text-center text-xs text-rose-200">
          Backend API unreachable: {backendError} — Ensure <code>uvicorn api:app --port 8000</code> is running.
        </div>
      )}

      <div className="relative flex min-h-0 flex-1 overflow-hidden">
        <GovernanceSidebar
          open={sidebarOpen}
          activeRole={activeRole}
          documentsData={documentsData}
          loadingDocs={loadingDocs}
          apiKeyConfigured={Boolean(health?.api_key_configured)}
          onUploaded={() => refreshMetadata(activeRole)}
        />

        <ChatWorkspace
          messages={messages}
          loading={sending}
          activeRole={activeRole}
          onSend={handleSend}
          onClear={() => {
            setMessages([])
            setSelectedMessageId(null)
            setHighlightedSourceId(null)
          }}
          selectedMessageId={selectedMessage?.id}
          onSelectMessage={(msg) => setSelectedMessageId(msg.id)}
          onCitationClick={(msg, sourceId) => {
            setSelectedMessageId(msg.id)
            setHighlightedSourceId(sourceId)
            setInspectorOpen(true)
          }}
          useLlmGuardrail={useLlmGuardrail}
          onToggleLlmGuardrail={setUseLlmGuardrail}
          redactEmails={redactEmails}
          onToggleRedactEmails={setRedactEmails}
        />

        <AuditInspectorDrawer
          open={inspectorOpen}
          onClose={() => setInspectorOpen(false)}
          selectedMessage={selectedMessage}
          auditEntries={auditEntries}
          highlightedSourceId={highlightedSourceId}
        />
      </div>
    </div>
  )
}
