import {
  Activity,
  ShieldBan,
  Lock,
  KeyRound,
  Clock,
  RefreshCw,
  Download,
  Search,
  AlertTriangle,
  UploadCloud,
  UserX,
  BarChart3,
} from 'lucide-react'
import { useState, useEffect, useCallback, useMemo } from 'react'
import { fetchAuditAnalytics, fetchAuditLog } from '../lib/api'
import { getRoleStyle, getStatusStyle } from '../lib/rbacTheme'

function csvEscape(val) {
  let s = String(val ?? '')
  // Neutralize spreadsheet formula injection (=, +, -, @).
  if (/^[=+\-@\t\r]/.test(s)) s = `'${s}`
  return `"${s.replaceAll('"', '""')}"`
}

export default function SecurityAnalyticsView() {
  const [analytics, setAnalytics] = useState(null)
  const [events, setEvents] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [statusFilter, setStatusFilter] = useState('ALL')
  const [roleFilter, setRoleFilter] = useState('ALL')
  const [search, setSearch] = useState('')

  const loadData = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [an, ev] = await Promise.all([fetchAuditAnalytics(), fetchAuditLog(200)])
      setAnalytics(an)
      setEvents(ev.entries || [])
    } catch (err) {
      setError(err.message || 'Failed to load security analytics.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    ;(async () => {
      try {
        const [an, ev] = await Promise.all([fetchAuditAnalytics(), fetchAuditLog(200)])
        if (!active) return
        setAnalytics(an)
        setEvents(ev.entries || [])
        setError('')
      } catch (err) {
        if (!active) return
        setError(err.message || 'Failed to load security analytics.')
      } finally {
        if (active) setLoading(false)
      }
    })()
    return () => {
      active = false
    }
  }, [])

  const filteredEvents = useMemo(() => {
    const q = search.trim().toLowerCase()
    return events.filter((ev) => {
      if (statusFilter !== 'ALL' && ev.status !== statusFilter) return false
      if (roleFilter !== 'ALL' && ev.role !== roleFilter) return false
      if (q) {
        const hay = `${ev.query} ${ev.user_email} ${ev.triggered_rule || ''}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
  }, [events, statusFilter, roleFilter, search])

  function handleExportCsv() {
    const headers = [
      'id',
      'timestamp',
      'user_email',
      'role',
      'event_type',
      'status',
      'query',
      'latency_ms',
      'retrieved_count',
      'filtered_out_count',
      'redaction_count',
      'triggered_rule',
    ]
    const lines = [headers.join(',')]
    for (const ev of filteredEvents) {
      lines.push(headers.map((h) => csvEscape(ev[h])).join(','))
    }
    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `novatech_audit_${new Date().toISOString().slice(0, 10)}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  const s = analytics?.summary || {}
  const maxRoleTotal = Math.max(1, ...(analytics?.by_role || []).map((r) => r.total))
  const maxDaily = Math.max(1, ...(analytics?.daily_activity || []).map((d) => d.queries))

  return (
    <main className="flex-1 overflow-y-auto bg-[#09090B] px-4 py-6 sm:px-6">
      <div className="mx-auto max-w-6xl space-y-6">
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-indigo-400">
              <BarChart3 className="h-4 w-4" />
              Admin Security Governance
            </div>
            <h1 className="mt-1 text-xl font-semibold tracking-tight text-zinc-100">
              Audit Log &amp; Security Analytics
            </h1>
            <p className="mt-0.5 text-xs text-zinc-500">
              Persistent SQLite telemetry — secrets &amp; SSNs are redacted before storage.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={loadData}
              className="flex items-center gap-1.5 rounded-lg border border-zinc-800 bg-[#18181B] px-3 py-1.5 text-xs font-medium text-zinc-300 transition-colors hover:border-zinc-700 hover:text-zinc-100"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
            <button
              onClick={handleExportCsv}
              disabled={filteredEvents.length === 0}
              className="flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-indigo-500 disabled:bg-zinc-800 disabled:text-zinc-500"
            >
              <Download className="h-3.5 w-3.5" />
              Export CSV
            </button>
          </div>
        </div>

        {error && (
          <div className="flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-950/20 px-4 py-3 text-xs text-rose-300">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            {error}
          </div>
        )}

        {/* KPI Cards */}
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
          {[
            {
              label: 'Total Queries',
              value: s.total_queries ?? 0,
              icon: Activity,
              accent: 'text-indigo-400',
              sub: `${s.allowed_count ?? 0} allowed`,
            },
            {
              label: 'Guardrail Blocked',
              value: s.guardrail_blocked_count ?? 0,
              icon: ShieldBan,
              accent: 'text-rose-400',
              sub: 'Prompt injections',
            },
            {
              label: 'RBAC Denied',
              value: s.no_permitted_data_count ?? 0,
              icon: Lock,
              accent: 'text-amber-400',
              sub: `${s.protection_rate_pct ?? 0}% total blocked`,
            },
            {
              label: 'Secrets Redacted',
              value: s.total_redactions ?? 0,
              icon: KeyRound,
              accent: 'text-violet-400',
              sub: 'Output PII/keys',
            },
            {
              label: 'Avg Latency',
              value: `${(s.avg_latency_ms ?? 0).toFixed(0)}ms`,
              icon: Clock,
              accent: 'text-emerald-400',
              sub: `${s.uploads_count ?? 0} uploads · ${s.auth_failures_count ?? 0} failed logins`,
            },
          ].map((kpi) => {
            const Icon = kpi.icon
            return (
              <div
                key={kpi.label}
                className="rounded-2xl border border-zinc-800 bg-[#141417] p-4"
              >
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-medium text-zinc-400">{kpi.label}</span>
                  <Icon className={`h-4 w-4 ${kpi.accent}`} />
                </div>
                {loading && !analytics ? (
                  <div className="skeleton-shimmer mt-2 h-7 w-16 rounded" />
                ) : (
                  <div className="mt-2 font-mono text-2xl font-semibold text-zinc-100">
                    {kpi.value}
                  </div>
                )}
                <div className="mt-1 text-[10px] text-zinc-500">{kpi.sub}</div>
              </div>
            )
          })}
        </div>

        {/* Charts Row */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          {/* Queries by Role (Stacked Bar) */}
          <div className="rounded-2xl border border-zinc-800 bg-[#141417] p-4 lg:col-span-2">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-300">
                Query Activity by Role
              </h2>
              <div className="flex items-center gap-3 text-[10px] text-zinc-400">
                <span className="flex items-center gap-1">
                  <span className="h-2 w-2 rounded-full bg-emerald-500" /> Allowed
                </span>
                <span className="flex items-center gap-1">
                  <span className="h-2 w-2 rounded-full bg-amber-500" /> RBAC Denied
                </span>
                <span className="flex items-center gap-1">
                  <span className="h-2 w-2 rounded-full bg-rose-500" /> Guardrail Blocked
                </span>
              </div>
            </div>
            {(analytics?.by_role || []).length === 0 ? (
              <div className="py-8 text-center text-xs text-zinc-500">
                No query telemetry logged yet.
              </div>
            ) : (
              <div className="space-y-3">
                {analytics.by_role.map((row) => {
                  const rs = getRoleStyle(row.role)
                  const widthPct = Math.max(4, Math.round((row.total / maxRoleTotal) * 100))
                  const aPct = row.total ? (row.allowed / row.total) * 100 : 0
                  const nPct = row.total ? (row.no_data / row.total) * 100 : 0
                  const bPct = row.total ? (row.blocked / row.total) * 100 : 0
                  return (
                    <div key={row.role}>
                      <div className="mb-1 flex items-center justify-between text-xs">
                        <span className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${rs.pill}`}>
                          {row.role.toUpperCase()}
                        </span>
                        <span className="font-mono text-[11px] text-zinc-400">
                          {row.total} total ({row.allowed} ok / {row.no_data} rbac / {row.blocked} blocked)
                        </span>
                      </div>
                      <div className="h-2.5 w-full overflow-hidden rounded-full bg-zinc-800">
                        <div className="flex h-full overflow-hidden rounded-full" style={{ width: `${widthPct}%` }}>
                          <div className="bg-emerald-500" style={{ width: `${aPct}%` }} />
                          <div className="bg-amber-500" style={{ width: `${nPct}%` }} />
                          <div className="bg-rose-500" style={{ width: `${bPct}%` }} />
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}

            {/* 7-Day Activity Spark Bars */}
            <div className="mt-5 border-t border-zinc-800/80 pt-4">
              <div className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
                7-Day Query Volume (UTC)
              </div>
              <div className="flex h-20 items-end gap-2">
                {(analytics?.daily_activity || []).map((d) => {
                  const pct = d.queries > 0 ? Math.max(12, Math.round((d.queries / maxDaily) * 100)) : 4
                  return (
                    <div key={d.date} className="flex flex-1 flex-col items-center gap-1">
                      <span className="font-mono text-[9px] text-zinc-500">
                        {d.queries > 0 ? d.queries : ''}
                      </span>
                      <div
                        className={`w-full rounded-t-md transition-all ${
                          d.queries > 0 ? 'bg-indigo-500/80' : 'bg-zinc-800/70'
                        }`}
                        style={{ height: `${pct}%` }}
                        title={`${d.date}: ${d.queries} queries`}
                      />
                      <span className="font-mono text-[9px] text-zinc-500">
                        {d.date.slice(5)}
                      </span>
                    </div>
                  )
                })}
              </div>
            </div>
          </div>

          {/* Top Triggered Rules & Security Counters */}
          <div className="space-y-4">
            <div className="rounded-2xl border border-zinc-800 bg-[#141417] p-4">
              <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-zinc-300">
                Top Triggered Rules
              </h2>
              {(analytics?.top_rules || []).length === 0 ? (
                <div className="py-4 text-center text-xs text-zinc-500">
                  No blocks or rule triggers yet.
                </div>
              ) : (
                <div className="space-y-2">
                  {analytics.top_rules.map((r) => (
                    <div
                      key={r.rule}
                      className="flex items-center justify-between rounded-lg border border-zinc-800/80 bg-[#18181B] px-2.5 py-1.5"
                    >
                      <code className="truncate font-mono text-[11px] text-rose-300">
                        {r.rule}
                      </code>
                      <span className="ml-2 shrink-0 rounded bg-zinc-800 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-zinc-200">
                        {r.count}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              <div className="rounded-xl border border-zinc-800 bg-[#141417] p-3">
                <div className="flex items-center gap-1.5 text-[10px] text-zinc-500">
                  <UploadCloud className="h-3.5 w-3.5 text-emerald-400" /> Uploads
                </div>
                <div className="mt-1 font-mono text-lg font-semibold text-zinc-100">
                  {s.uploads_count ?? 0}
                </div>
              </div>
              <div className="rounded-xl border border-zinc-800 bg-[#141417] p-3">
                <div className="flex items-center gap-1.5 text-[10px] text-zinc-500">
                  <UserX className="h-3.5 w-3.5 text-rose-400" /> Failed Logins
                </div>
                <div className="mt-1 font-mono text-lg font-semibold text-zinc-100">
                  {s.auth_failures_count ?? 0}
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Filterable Audit Log Table */}
        <div className="overflow-hidden rounded-2xl border border-zinc-800 bg-[#141417]">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800/80 px-4 py-3">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-300">
              Persistent Audit Events ({filteredEvents.length})
            </h2>
            <div className="flex flex-wrap items-center gap-2">
              <div className="flex items-center gap-1.5 rounded-lg border border-zinc-800 bg-[#09090B] px-2.5 py-1">
                <Search className="h-3.5 w-3.5 text-zinc-500" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search user, query, rule..."
                  className="w-40 bg-transparent text-xs text-zinc-200 placeholder-zinc-600 outline-none"
                />
              </div>
              <select
                value={roleFilter}
                onChange={(e) => setRoleFilter(e.target.value)}
                className="rounded-lg border border-zinc-800 bg-[#09090B] px-2 py-1 text-xs text-zinc-300 outline-none"
              >
                <option value="ALL">All Roles</option>
                <option value="employee">Employee</option>
                <option value="hr">HR</option>
                <option value="finance">Finance</option>
                <option value="admin">Admin</option>
                <option value="anonymous">Anonymous</option>
              </select>
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="rounded-lg border border-zinc-800 bg-[#09090B] px-2 py-1 text-xs text-zinc-300 outline-none"
              >
                <option value="ALL">All Statuses</option>
                <option value="ALLOWED">ALLOWED</option>
                <option value="GUARDRAIL BLOCKED">GUARDRAIL BLOCKED</option>
                <option value="NO PERMITTED DATA">NO PERMITTED DATA</option>
                <option value="SUCCESS">SUCCESS</option>
                <option value="DENIED">DENIED</option>
              </select>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-zinc-800 bg-[#09090B]/60 text-[10px] uppercase tracking-wider text-zinc-500">
                <tr>
                  <th className="px-4 py-2.5">Timestamp (UTC)</th>
                  <th className="px-3 py-2.5">User</th>
                  <th className="px-3 py-2.5">Role</th>
                  <th className="px-3 py-2.5">Event</th>
                  <th className="px-3 py-2.5">Status</th>
                  <th className="px-3 py-2.5">Sanitized Detail</th>
                  <th className="px-3 py-2.5 text-right">Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/60">
                {filteredEvents.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="px-4 py-8 text-center text-zinc-500">
                      No matching audit events.
                    </td>
                  </tr>
                ) : (
                  filteredEvents.slice(0, 100).map((ev) => {
                    const st = getStatusStyle(ev.status)
                    const rs = getRoleStyle(ev.role)
                    return (
                      <tr key={ev.id} className="hover:bg-zinc-900/50">
                        <td className="whitespace-nowrap px-4 py-2 font-mono text-[10px] text-zinc-400">
                          {ev.timestamp.replace('T', ' ').slice(0, 19)}
                        </td>
                        <td className="whitespace-nowrap px-3 py-2 text-[11px] text-zinc-300">
                          {ev.user_email || '—'}
                        </td>
                        <td className="whitespace-nowrap px-3 py-2">
                          <span className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${rs.pill}`}>
                            {ev.role.toUpperCase()}
                          </span>
                        </td>
                        <td className="whitespace-nowrap px-3 py-2 font-mono text-[10px] text-zinc-400">
                          {ev.event_type}
                        </td>
                        <td className="whitespace-nowrap px-3 py-2">
                          <span className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${st.badge}`}>
                            {ev.status}
                          </span>
                        </td>
                        <td className="max-w-xs truncate px-3 py-2 text-[11px] text-zinc-300" title={ev.query}>
                          {ev.query}
                          {ev.triggered_rule && (
                            <code className="ml-1.5 rounded bg-rose-500/10 px-1 py-0.5 font-mono text-[9px] text-rose-300">
                              {ev.triggered_rule}
                            </code>
                          )}
                        </td>
                        <td className="whitespace-nowrap px-3 py-2 text-right font-mono text-[10px] text-zinc-400">
                          {ev.latency_ms > 0 ? `${ev.latency_ms.toFixed(0)}ms` : '—'}
                        </td>
                      </tr>
                    )
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </main>
  )
}
