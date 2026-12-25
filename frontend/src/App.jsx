import { useState, useEffect, useCallback } from 'react'
import TopNavBar from './components/TopNavBar'
import DocumentsManagementView from './components/DocumentsManagementView'
import UploadDocumentModal from './components/UploadDocumentModal'
import ChatWorkspace from './components/ChatWorkspace'
import AuditInspectorDrawer from './components/AuditInspectorDrawer'
import LoginScreen from './components/LoginScreen'
import SecurityAnalyticsView from './components/SecurityAnalyticsView'
import {
  fetchHealth,
  fetchMe,
  fetchDocuments,
  sendChatQuery,
  fetchAuditLog,
  logoutUser,
  setStoredToken,
} from './lib/api'

export default function App() {
  const [authChecking, setAuthChecking] = useState(true)
  const [user, setUser] = useState(null)
  const [health, setHealth] = useState(null)
  const [documentsData, setDocumentsData] = useState(null)
  const [loadingDocs, setLoadingDocs] = useState(true)
  const [auditEntries, setAuditEntries] = useState([])

  const [messages, setMessages] = useState([])
  const [sending, setSending] = useState(false)
  const [selectedMessageId, setSelectedMessageId] = useState(null)
  const [highlightedSourceId, setHighlightedSourceId] = useState(null)

  const [inspectorOpen, setInspectorOpen] = useState(() => window.innerWidth >= 1280)
  const [uploadModalOpen, setUploadModalOpen] = useState(false)
  const [activeView, setActiveView] = useState('chat')

  const [useLlmGuardrail, setUseLlmGuardrail] = useState(true)
  const [redactEmails, setRedactEmails] = useState(false)
  const [searchMode, setSearchMode] = useState('hybrid')
  const [backendError, setBackendError] = useState(null)

  const activeRole = user?.role || 'employee'

  const checkBackend = useCallback(async () => {
    try {
      const h = await fetchHealth()
      setHealth(h)
      setBackendError(null)
      try {
        const me = await fetchMe()
        setUser(me.user)
      } catch {
        setStoredToken('')
        setUser(null)
      }
    } catch {
      setBackendError('Unable to reach the server right now. It may be starting up—please retry.')
    } finally {
      setAuthChecking(false)
    }
  }, [])

  // Check health and existing server-side session on mount.
  useEffect(() => {
    let active = true
    ;(async () => {
      try {
        const h = await fetchHealth()
        if (!active) return
        setHealth(h)
        setBackendError(null)
        try {
          const me = await fetchMe()
          if (!active) return
          setUser(me.user)
        } catch {
          if (active) {
            setStoredToken('')
            setUser(null)
          }
        }
      } catch {
        if (!active) return
        setBackendError('Unable to reach the server right now. It may be starting up—please retry.')
      } finally {
        if (active) setAuthChecking(false)
      }
    })()
    return () => {
      active = false
    }
  }, [])

  const refreshMetadata = useCallback(async () => {
    setLoadingDocs(true)
    try {
      const tasks = [fetchHealth(), fetchAuditLog()]
      if (user?.role === 'admin') {
        tasks.push(fetchDocuments())
      }
      const [h, a, d] = await Promise.all(tasks)
      setHealth(h)
      setAuditEntries(a.entries || [])
      if (d) setDocumentsData(d)
      setBackendError(null)
    } catch (err) {
      if (err.status === 401) {
        setStoredToken('')
        setUser(null)
        return
      }
      setBackendError(err.message || 'Unable to connect to backend API.')
    } finally {
      setLoadingDocs(false)
    }
  }, [user])

  useEffect(() => {
    if (!user) return
    let active = true
    ;(async () => {
      try {
        const tasks = [fetchHealth(), fetchAuditLog()]
        if (user.role === 'admin') {
          tasks.push(fetchDocuments())
        }
        const [h, a, d] = await Promise.all(tasks)
        if (!active) return
        setHealth(h)
        setAuditEntries(a.entries || [])
        if (d) setDocumentsData(d)
        setBackendError(null)
      } catch (err) {
        if (!active) return
        if (err.status === 401) {
          setStoredToken('')
          setUser(null)
          return
        }
        setBackendError(err.message || 'Unable to connect to backend API.')
      } finally {
        if (active) setLoadingDocs(false)
      }
    })()
    return () => {
      active = false
    }
  }, [user])

  const handleAuthenticated = useCallback((authenticatedUser) => {
    setUser(authenticatedUser)
    setActiveView('chat')
    setMessages([])
    setSelectedMessageId(null)
    setHighlightedSourceId(null)
    setLoadingDocs(true)
  }, [])

  const handleLogout = useCallback(async () => {
    await logoutUser()
    setUser(null)
    setActiveView('chat')
    setMessages([])
    setDocumentsData(null)
    setAuditEntries([])
    setSelectedMessageId(null)
    setHighlightedSourceId(null)
  }, [])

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
          topK: 5,
          useLlmGuardrail,
          redactEmails,
          mode: searchMode,
        })
        const assistantMsg = {
          id: `a-${Date.now()}`,
          sender: 'assistant',
          ...res,
        }
        setMessages((prev) => [...prev, assistantMsg])
        setSelectedMessageId(assistantMsg.id)
        const a = await fetchAuditLog().catch(() => null)
        if (a?.entries) setAuditEntries(a.entries)
      } catch (err) {
        if (err.status === 401) {
          setStoredToken('')
          setUser(null)
          return
        }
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
    [activeRole, useLlmGuardrail, redactEmails, searchMode]
  )

  if (authChecking) {
    return (
      <div className="flex h-screen items-center justify-center bg-[#09090B] text-sm text-zinc-400">
        Verifying session...
      </div>
    )
  }

  if (!user) {
    return (
      <>
        {backendError && (
          <div className="flex items-center justify-center gap-3 border-b border-rose-500/30 bg-rose-950/40 px-4 py-2 text-xs text-rose-200">
            <span>{backendError}</span>
            <button
              type="button"
              onClick={checkBackend}
              className="rounded border border-rose-400/40 bg-rose-500/20 px-2 py-0.5 text-[11px] font-medium text-rose-100 transition-colors hover:bg-rose-500/30"
            >
              Retry
            </button>
          </div>
        )}
        <LoginScreen
          onAuthenticated={handleAuthenticated}
          demoMode={Boolean(health?.demo_mode)}
          googleClientId={health?.google_client_id || ''}
        />
      </>
    )
  }

  const selectedMessage =
    messages.find((m) => m.id === selectedMessageId && m.sender === 'assistant') ||
    [...messages].reverse().find((m) => m.sender === 'assistant') ||
    null

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-[#09090B] text-zinc-100">
      <TopNavBar
        user={user}
        health={health}
        inspectorOpen={inspectorOpen}
        onToggleInspector={() => setInspectorOpen((v) => !v)}
        onOpenUploadModal={() => setUploadModalOpen(true)}
        onLogout={handleLogout}
        activeView={activeView}
        onChangeView={setActiveView}
      />

      {backendError && (
        <div className="flex items-center justify-center gap-3 border-b border-rose-500/30 bg-rose-950/40 px-4 py-2 text-xs text-rose-200">
          <span>{backendError}</span>
          <button
            type="button"
            onClick={refreshMetadata}
            className="rounded border border-rose-400/40 bg-rose-500/20 px-2 py-0.5 text-[11px] font-medium text-rose-100 transition-colors hover:bg-rose-500/30"
          >
            Retry
          </button>
        </div>
      )}

      <div className="relative flex min-h-0 flex-1 overflow-hidden">
        {activeView === 'documents' && activeRole === 'admin' ? (
          <DocumentsManagementView
            documentsData={documentsData}
            loadingDocs={loadingDocs}
            apiKeyConfigured={Boolean(health?.api_key_configured)}
            onRefresh={refreshMetadata}
          />
        ) : activeView === 'analytics' && activeRole === 'admin' ? (
          <SecurityAnalyticsView />
        ) : (
          <>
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
              searchMode={searchMode}
              onChangeSearchMode={setSearchMode}
            />

            <AuditInspectorDrawer
              open={inspectorOpen}
              onClose={() => setInspectorOpen(false)}
              selectedMessage={selectedMessage}
              auditEntries={auditEntries}
              highlightedSourceId={highlightedSourceId}
            />
          </>
        )}
      </div>

      {activeRole !== 'admin' && (
        <UploadDocumentModal
          open={uploadModalOpen}
          onClose={() => setUploadModalOpen(false)}
          activeRole={activeRole}
          apiKeyConfigured={Boolean(health?.api_key_configured)}
          onUploaded={refreshMetadata}
        />
      )}
    </div>
  )
}
