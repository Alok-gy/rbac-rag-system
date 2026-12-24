import { PanelRight, ShieldCheck, LogOut, BarChart3, MessageSquare, FolderLock, UploadCloud } from 'lucide-react'
import { getRoleStyle } from '../lib/rbacTheme'

export default function TopNavBar({
  user,
  health,
  inspectorOpen,
  onToggleInspector,
  onOpenUploadModal,
  onLogout,
  activeView,
  onChangeView,
}) {
  const roleKey = user?.role || 'employee'
  const roleStyle = getRoleStyle(roleKey)
  const isAdmin = roleKey === 'admin'

  return (
    <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center justify-between border-b border-zinc-800/90 bg-[#09090B]/95 px-3 backdrop-blur-md sm:px-4">
      {/* Left: Brand */}
      <div className="flex items-center gap-2.5">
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
                : 'Auth active • Index/key setup pending'}
            </div>
          </div>
        </div>
      </div>

      {/* Right: Admin Analytics Toggle + Verified Identity + Sign Out */}
      <div className="flex items-center gap-2 sm:gap-3">
        {isAdmin ? (
          <div className="flex items-center rounded-lg border border-zinc-800 bg-[#18181B] p-0.5">
            <button
              onClick={() => onChangeView('chat')}
              className={`flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium transition-colors ${
                activeView === 'chat'
                  ? 'bg-indigo-600 text-white'
                  : 'text-zinc-400 hover:text-zinc-200'
              }`}
            >
              <MessageSquare className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Chat</span>
            </button>
            <button
              onClick={() => onChangeView('documents')}
              className={`flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium transition-colors ${
                activeView === 'documents'
                  ? 'bg-indigo-600 text-white'
                  : 'text-zinc-400 hover:text-zinc-200'
              }`}
            >
              <FolderLock className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Documents</span>
            </button>
            <button
              onClick={() => onChangeView('analytics')}
              className={`flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium transition-colors ${
                activeView === 'analytics'
                  ? 'bg-indigo-600 text-white'
                  : 'text-zinc-400 hover:text-zinc-200'
              }`}
            >
              <BarChart3 className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Analytics</span>
            </button>
          </div>
        ) : (
          <button
            onClick={onOpenUploadModal}
            className="flex h-8 items-center gap-1.5 rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 text-xs font-medium text-zinc-300 transition-colors hover:border-indigo-500/40 hover:bg-indigo-500/10 hover:text-indigo-200"
            title="Upload a document for your role"
          >
            <UploadCloud className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Upload</span>
          </button>
        )}
        <div
          className={`hidden items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold tracking-wide md:flex ${roleStyle.badge}`}
        >
          <span className={`h-1.5 w-1.5 rounded-full ${roleStyle.dot}`} />
          <span>ROLE: {(user?.role_label || roleKey).toUpperCase()}</span>
          <span className="text-[10px] font-normal opacity-75">
            • {user?.clearance || 'Verified'}
          </span>
        </div>

        <div className="flex items-center gap-2 rounded-lg border border-zinc-800 bg-[#18181B] px-2.5 py-1.5">
          <div
            className={`flex h-6 w-6 items-center justify-center rounded-md border bg-gradient-to-br font-mono text-[11px] font-semibold ${roleStyle.avatar}`}
          >
            {user?.initials || 'US'}
          </div>
          <div className="hidden leading-none sm:block">
            <div className="text-xs font-medium text-zinc-100">
              {user?.full_name || user?.email}
            </div>
            <div className="mt-0.5 text-[10px] text-zinc-400">
              {user?.job_title || 'Authenticated'}
            </div>
          </div>
        </div>

        <button
          onClick={onLogout}
          className="flex h-8 items-center gap-1.5 rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 text-xs font-medium text-zinc-400 transition-colors hover:border-rose-500/40 hover:bg-rose-500/10 hover:text-rose-300"
          title="Sign Out (revokes server session)"
        >
          <LogOut className="h-3.5 w-3.5" />
          <span className="hidden lg:inline">Sign Out</span>
        </button>

        {activeView === 'chat' && (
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
        )}
      </div>
    </header>
  )
}
