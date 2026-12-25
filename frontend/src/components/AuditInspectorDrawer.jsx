import {
  Activity,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  MinusCircle,
  Filter,
  Lock,
  Clock,
  X,
} from 'lucide-react'
import { getRoleStyle, getStatusStyle } from '../lib/rbacTheme'

function StageIcon({ status }) {
  if (status === 'passed') return <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
  if (status === 'blocked') return <XCircle className="h-3.5 w-3.5 text-rose-400" />
  if (status === 'warn') return <AlertTriangle className="h-3.5 w-3.5 text-amber-400" />
  return <MinusCircle className="h-3.5 w-3.5 text-zinc-600" />
}

export default function AuditInspectorDrawer({
  open,
  onClose,
  selectedMessage,
  auditEntries,
  highlightedSourceId,
}) {
  if (!open) return null

  const audit = selectedMessage?.audit
  const totalPool = audit?.total_chunks || 0
  const permittedPool = audit?.permitted_pool || 0
  const filteredPool = audit?.filtered_out_pool || 0
  const permittedPct = totalPool > 0 ? Math.round((permittedPool / totalPool) * 100) : 0
  const filteredByTier = Object.entries(audit?.filtered_by_tier || {})

  return (
    <aside className="absolute inset-y-0 right-0 z-20 flex h-full w-80 max-w-[88vw] shrink-0 flex-col border-l border-zinc-800/90 bg-[#111114] shadow-2xl shadow-black/70 xl:static xl:w-[340px] xl:shadow-none">
      {/* Drawer Header */}
      <div className="flex items-center justify-between border-b border-zinc-800/80 px-4 py-3">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-zinc-300">
          <Activity className="h-3.5 w-3.5 text-emerald-400" />
          Audit & Retrieval Inspector
        </div>
        <button
          onClick={onClose}
          className="rounded-md p-1 text-zinc-500 hover:bg-zinc-800 hover:text-zinc-200"
          aria-label="Close inspector"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="flex-1 space-y-5 overflow-y-auto p-4">
        {!audit ? (
          <div className="rounded-xl border border-dashed border-zinc-800 bg-zinc-950/40 p-5 text-center text-xs text-zinc-500">
            Send a query (or click any AI response card) to inspect the live RBAC vector filter,
            pipeline timings, and citation verification.
          </div>
        ) : (
          <>
            {/* Summary Latency */}
            <div className="grid grid-cols-2 gap-2">
              <div className="rounded-xl border border-zinc-800 bg-[#18181B] p-2.5">
                <div className="flex items-center gap-1 text-[10px] font-medium text-zinc-500">
                  <Clock className="h-3 w-3" /> Total Latency
                </div>
                <div className="mt-1 font-mono text-base font-semibold text-zinc-100">
                  {audit.total_latency_ms?.toFixed(0)} <span className="text-xs text-zinc-500">ms</span>
                </div>
              </div>
              <div className="rounded-xl border border-zinc-800 bg-[#18181B] p-2.5">
                <div className="text-[10px] font-medium text-zinc-500">Status</div>
                <div className="mt-1">
                  <span
                    className={`inline-block rounded border px-1.5 py-0.5 text-[10px] font-bold ${
                      getStatusStyle(selectedMessage.status).badge
                    }`}
                  >
                    {selectedMessage.status}
                  </span>
                </div>
              </div>
            </div>

            {/* ChromaDB RBAC Where Clause */}
            <div>
              <div className="mb-1.5 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
                <Filter className="h-3 w-3 text-indigo-400" />
                Enforced ChromaDB Filter
              </div>
              <pre className="rounded-lg border border-zinc-800 bg-[#09090B] p-2.5 font-mono text-[11px] text-emerald-300">
                {`where = ${JSON.stringify(audit.rbac_filter, null, 2)}`}
              </pre>
            </div>

            {/* Permitted vs Filtered Out Chunks Bar */}
            <div>
              <div className="mb-1.5 flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
                <span>Vector Pool Isolation</span>
                <span className="font-mono text-zinc-400">
                  {permittedPool} open / {filteredPool} blocked
                </span>
              </div>
              <div className="flex h-2 w-full overflow-hidden rounded-full bg-zinc-800">
                <div
                  className="bg-emerald-500 transition-all"
                  style={{ width: `${totalPool > 0 ? permittedPct : 100}%` }}
                />
                <div
                  className="bg-rose-500/80 transition-all"
                  style={{ width: `${totalPool > 0 ? 100 - permittedPct : 0}%` }}
                />
              </div>
              {filteredByTier.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {filteredByTier.map(([tier, cnt]) => (
                    <span
                      key={tier}
                      className="inline-flex items-center gap-1 rounded border border-rose-500/25 bg-rose-500/10 px-1.5 py-0.5 text-[10px] text-rose-300"
                    >
                      <Lock className="h-2.5 w-2.5" />
                      {tier}: {cnt} filtered
                    </span>
                  ))}
                </div>
              )}
              <p className="mt-1.5 text-[10px] text-zinc-500">
                Restricted chunk contents are never fetched or exposed to the LLM.
              </p>
            </div>

            {/* Pipeline Stage Timeline */}
            <div>
              <div className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
                RAG Pipeline Trace
              </div>
              <div className="space-y-1.5">
                {(audit.stages || []).map((st) => (
                  <div
                    key={st.name}
                    className="flex items-start justify-between gap-2 rounded-lg border border-zinc-800/80 bg-[#18181B] px-2.5 py-2"
                  >
                    <div className="flex items-start gap-2">
                      <div className="mt-0.5">
                        <StageIcon status={st.status} />
                      </div>
                      <div>
                        <div className="text-xs font-medium text-zinc-200">
                          {st.name}
                        </div>
                        <div className="text-[10px] text-zinc-500">{st.detail}</div>
                      </div>
                    </div>
                    <span className="shrink-0 font-mono text-[10px] text-zinc-400">
                      {st.latency_ms.toFixed(0)}ms
                    </span>
                  </div>
                ))}
              </div>
            </div>

            {/* Retrieved Chunk Similarity Scores */}
            {selectedMessage.retrieved_chunks?.length > 0 && (
              <div>
                <div className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
                  Retrieved Chunks ({selectedMessage.retrieved_chunks.length})
                </div>
                <div className="space-y-1.5">
                  {selectedMessage.retrieved_chunks.map((ch) => {
                    const isHit = highlightedSourceId === ch.source_id
                    const rStyle = getRoleStyle(ch.access_level?.toLowerCase())
                    return (
                      <div
                        key={ch.source_id}
                        className={`rounded-lg border p-2 ${
                          isHit
                            ? 'border-indigo-500/60 bg-indigo-500/10'
                            : 'border-zinc-800 bg-[#18181B]'
                        }`}
                      >
                        <div className="flex items-center justify-between text-[11px]">
                          <span className="truncate font-mono font-semibold text-indigo-300">
                            [{ch.source_id}] {ch.filename}
                          </span>
                          <span className="shrink-0 font-mono text-[10px] text-emerald-400">
                            {(ch.similarity * 100).toFixed(1)}%
                          </span>
                        </div>
                        <div className="mt-1 flex items-center justify-between gap-1 text-[10px] text-zinc-500">
                          <span className="truncate">{ch.section}</span>
                          <div className="flex shrink-0 items-center gap-1">
                            {ch.match_type && (
                              <span className="rounded border border-zinc-700 bg-zinc-900 px-1 font-mono text-[9px] uppercase text-indigo-300">
                                {ch.match_type}
                              </span>
                            )}
                            <span className={`rounded border px-1 ${rStyle.pill}`}>
                              {ch.access_level}
                            </span>
                          </div>
                        </div>
                      </div>
                    )
                  })}
                </div>
              </div>
            )}
          </>
        )}

        {/* Recent Session Audit Trail */}
        <div className="border-t border-zinc-800/80 pt-4">
          <div className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
            Session Audit Trail ({auditEntries.length})
          </div>
          {auditEntries.length === 0 ? (
            <div className="text-[11px] text-zinc-600">No logged events yet.</div>
          ) : (
            <div className="space-y-1.5">
              {auditEntries.slice(0, 8).map((ev, idx) => (
                <div
                  key={`${ev.timestamp}-${idx}`}
                  className="rounded-lg border border-zinc-800/70 bg-zinc-950/60 px-2.5 py-1.5 text-[10px]"
                >
                  <div className="flex items-center justify-between">
                    <span
                      className={`font-semibold ${
                        ev.status === 'ALLOWED' || ev.status === 'SUCCESS'
                          ? 'text-emerald-400'
                          : ev.status === 'GUARDRAIL BLOCKED' || ev.status === 'DENIED' || ev.status === 'ERROR'
                            ? 'text-rose-400'
                            : 'text-amber-400'
                      }`}
                    >
                      {ev.status}
                    </span>
                    <span className="font-mono text-zinc-500">
                      {ev.role.toUpperCase()} · {ev.latency_ms?.toFixed(0)}ms
                    </span>
                  </div>
                  <div className="mt-0.5 truncate text-zinc-400">{ev.query}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </aside>
  )
}
