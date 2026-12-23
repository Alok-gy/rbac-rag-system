import {
  ChevronDown,
  PanelLeft,
  PanelRight,
  ShieldCheck,
  ShieldAlert,
  Sparkles,
  Check,
} from 'lucide-react'
import { useState, useRef, useEffect } from 'react'
import { getRoleStyle } from '../lib/rbacTheme'

export default function TopNavBar({
  roles,
  activeRole,
  onRoleChange,
  health,
  sidebarOpen,
  onToggleSidebar,
  inspectorOpen,
  onToggleInspector,
}) {
  const [menuOpen, setMenuOpen] = useState(false)
  const menuRef = useRef(null)

  const currentProfile = roles.find((r) => r.key === activeRole) || {
    key: activeRole,
    label: activeRole.toUpperCase(),
    clearance: 'Standard',
    user_name: 'Alex Rivera',
    user_title: 'Software Engineer',
    initials: 'AR',
    permitted_chunks: 0,
    total_chunks: 0,
  }
  const roleStyle = getRoleStyle(currentProfile.key)

  useEffect(() => {
    function handleOutside(e) {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setMenuOpen(false)
      }
    }
    document.addEventListener('mousedown', handleOutside)
    return () => document.removeEventListener('mousedown', handleOutside)
  }, [])

  return (
    <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center justify-between border-b border-zinc-800/90 bg-[#09090B]/95 px-3 backdrop-blur-md sm:px-4">
      {/* Left: Brand & Sidebar Toggle */}
      <div className="flex items-center gap-2.5">
        <button
          onClick={onToggleSidebar}
          className={`flex h-8 w-8 items-center justify-center rounded-lg border transition-colors ${
            sidebarOpen
              ? 'border-zinc-700 bg-zinc-800/80 text-zinc-100'
              : 'border-zinc-800 bg-zinc-900 text-zinc-400 hover:border-zinc-700 hover:text-zinc-200'
          }`}
          title="Toggle Document Governance Sidebar"
          aria-label="Toggle Document Governance Sidebar"
        >
          <PanelLeft className="h-4 w-4" />
        </button>

        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-indigo-500/40 bg-indigo-500/15 text-indigo-400 shadow-inner">
            <ShieldCheck className="h-4.5 w-4.5" />
          </div>
          <div className="hidden leading-tight sm:block">
            <div className="flex items-center gap-1.5 text-sm font-semibold tracking-tight text-zinc-100">
              NovaTech Sentinel
              <span className="rounded border border-zinc-800 bg-zinc-900 px-1.5 py-0.5 font-mono text-[10px] font-medium text-zinc-400">
                RBAC-RAG
              </span>
            </div>
            <div className="flex items-center gap-1.5 text-[11px] text-zinc-500">
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  health?.api_key_configured && health?.chroma_indexed
                    ? 'bg-emerald-400'
                    : 'bg-amber-400'
                }`}
              />
              {health?.api_key_configured && health?.chroma_indexed
                ? `Live • ${health.total_chunks} chunks indexed`
                : health?.api_key_configured
                  ? 'API ready • Index pending'
                  : 'Guardrails live • Set GEMINI_API_KEY'}
            </div>
          </div>
        </div>
      </div>

      {/* Center/Right: Identity + Unmistakable Active RBAC Badge + Role Switcher */}
      <div className="flex items-center gap-2 sm:gap-3">
        {/* Active RBAC Role Badge */}
        <div
          className={`hidden items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold tracking-wide md:flex ${roleStyle.badge}`}
        >
          <span className={`h-1.5 w-1.5 rounded-full ${roleStyle.dot}`} />
          <span>ROLE: {currentProfile.label.toUpperCase()}</span>
          <span className="text-[10px] font-normal opacity-75">
            • {currentProfile.clearance}
          </span>
        </div>

        {/* Role Switcher Dropdown */}
        <div className="relative" ref={menuRef}>
          <button
            onClick={() => setMenuOpen((o) => !o)}
            className="flex items-center gap-2 rounded-lg border border-zinc-800 bg-[#18181B] px-2.5 py-1.5 text-left transition-colors hover:border-zinc-700 hover:bg-zinc-800/80"
          >
            <div
              className={`flex h-6 w-6 items-center justify-center rounded-md border bg-gradient-to-br font-mono text-[11px] font-semibold ${roleStyle.avatar}`}
            >
              {currentProfile.initials}
            </div>
            <div className="hidden leading-none sm:block">
              <div className="text-xs font-medium text-zinc-100">
                {currentProfile.user_name}
              </div>
              <div className="mt-0.5 text-[10px] text-zinc-400">
                {currentProfile.user_title}
              </div>
            </div>
            <ChevronDown
              className={`h-3.5 w-3.5 text-zinc-400 transition-transform ${
                menuOpen ? 'rotate-180' : ''
              }`}
            />
          </button>

          {menuOpen && (
            <div className="absolute right-0 mt-2 w-72 overflow-hidden rounded-xl border border-zinc-800 bg-[#18181B] shadow-2xl shadow-black/60">
              <div className="border-b border-zinc-800 px-3 py-2">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
                  <Sparkles className="h-3 w-3 text-indigo-400" />
                  Demo Role Switcher
                </div>
                <p className="mt-0.5 text-[11px] text-zinc-500">
                  Switch identity to preview RBAC vector filtering live.
                </p>
              </div>
              <div className="p-1.5">
                {roles.map((r) => {
                  const st = getRoleStyle(r.key)
                  const selected = r.key === activeRole
                  return (
                    <button
                      key={r.key}
                      onClick={() => {
                        onRoleChange(r.key)
                        setMenuOpen(false)
                      }}
                      className={`flex w-full items-start gap-2.5 rounded-lg p-2 text-left transition-colors ${
                        selected
                          ? 'bg-zinc-800/90 ring-1 ring-indigo-500/40'
                          : 'hover:bg-zinc-800/50'
                      }`}
                    >
                      <div
                        className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-md border bg-gradient-to-br font-mono text-[11px] font-semibold ${st.avatar}`}
                      >
                        {r.initials}
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-zinc-100">
                            {r.user_name}
                          </span>
                          <span
                            className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${st.pill}`}
                          >
                            {r.label}
                          </span>
                        </div>
                        <div className="mt-0.5 truncate text-[11px] text-zinc-400">
                          {r.clearance} • {r.permitted_chunks}/{r.total_chunks} chunks
                        </div>
                      </div>
                      {selected && (
                        <Check className="mt-1 h-3.5 w-3.5 shrink-0 text-indigo-400" />
                      )}
                    </button>
                  )
                })}
              </div>
              {health?.langsmith_tracing === false && (
                <div className="flex items-center gap-1.5 border-t border-zinc-800 bg-zinc-950/50 px-3 py-1.5 text-[10px] text-zinc-500">
                  <ShieldAlert className="h-3 w-3 text-zinc-500" />
                  Demo switcher only — use SSO/JWT in production
                </div>
              )}
            </div>
          )}
        </div>

        {/* Right Inspector Toggle */}
        <button
          onClick={onToggleInspector}
          className={`flex h-8 items-center gap-1.5 rounded-lg border px-2.5 text-xs font-medium transition-colors ${
            inspectorOpen
              ? 'border-indigo-500/40 bg-indigo-500/15 text-indigo-300'
              : 'border-zinc-800 bg-zinc-900 text-zinc-400 hover:border-zinc-700 hover:text-zinc-200'
          }`}
          title="Toggle RBAC Audit & Retrieval Inspector"
        >
          <PanelRight className="h-4 w-4" />
          <span className="hidden lg:inline">Inspector</span>
        </button>
      </div>
    </header>
  )
}
