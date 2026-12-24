import {
  FileSpreadsheet,
  FileText,
  FileCode2,
  UploadCloud,
  CheckCircle2,
  Clock,
  Loader2,
  AlertCircle,
  RefreshCw,
  Trash2,
  Search,
  Database,
  FolderLock,
  Layers,
} from 'lucide-react'
import { useState, useRef, useMemo } from 'react'
import { getRoleStyle } from '../lib/rbacTheme'
import {
  uploadDocument,
  updateDocumentRole,
  reindexDocument,
  deleteDocument,
  reviewDocumentApproval,
} from '../lib/api'

const ACCESS_OPTIONS = [
  { key: 'employee', label: 'Employee (Standard)' },
  { key: 'hr', label: 'HR (Confidential)' },
  { key: 'finance', label: 'Finance (Restricted)' },
  { key: 'admin', label: 'Admin (Full-Admin)' },
]

function FileIcon({ type }) {
  const t = (type || '').toUpperCase()
  if (t === 'XLSX') return <FileSpreadsheet className="h-4 w-4 shrink-0 text-emerald-400" />
  if (t === 'PDF') return <FileText className="h-4 w-4 shrink-0 text-rose-400" />
  if (t === 'MD' || t === 'TXT') return <FileCode2 className="h-4 w-4 shrink-0 text-indigo-400" />
  return <FileText className="h-4 w-4 shrink-0 text-sky-400" />
}

export default function DocumentsManagementView({
  documentsData,
  loadingDocs,
  apiKeyConfigured,
  onRefresh,
}) {
  const [selectedFile, setSelectedFile] = useState(null)
  const [uploadRole, setUploadRole] = useState('employee')
  const [dragActive, setDragActive] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [feedback, setFeedback] = useState(null)
  const [busyDoc, setBusyDoc] = useState('')
  const [confirmDelete, setConfirmDelete] = useState('')
  const [search, setSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState('ALL')
  const fileInputRef = useRef(null)

  const docs = useMemo(() => documentsData?.documents || [], [documentsData])
  const totalChunks = useMemo(
    () => docs.reduce((sum, d) => sum + (d.chunk_count || 0), 0),
    [docs]
  )
  const indexedCount = useMemo(
    () => docs.filter((d) => d.status === 'Indexed').length,
    [docs]
  )

  const filteredDocs = useMemo(() => {
    const q = search.trim().toLowerCase()
    return docs.filter((d) => {
      if (roleFilter !== 'ALL' && d.access_role !== roleFilter) return false
      if (q) {
        const hay = `${d.filename} ${d.file_type} ${d.access_level} ${d.clearance}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
  }, [docs, search, roleFilter])

  function handleFilePicked(file) {
    if (!file) return
    setSelectedFile(file)
    setFeedback(null)
  }

  function handleDrop(e) {
    e.preventDefault()
    setDragActive(false)
    const file = e.dataTransfer.files?.[0]
    if (file) handleFilePicked(file)
  }

  async function handleUpload() {
    if (!selectedFile) return
    setUploading(true)
    setFeedback(null)
    try {
      const res = await uploadDocument(selectedFile, uploadRole)
      if (res.approval_status === 'pending') {
        setFeedback({
          type: 'error',
          message: `Quarantined ${res.filename}: flagged by hidden-instruction scanner (${res.scan_risk}: ${(res.scan_findings || []).join(', ')}). Review & Approve in table to index.`,
        })
      } else {
        setFeedback({
          type: 'success',
          message: `Indexed ${res.filename} (${res.chunk_count} chunks) as ${res.access_level}.`,
        })
      }
      setSelectedFile(null)
      if (fileInputRef.current) fileInputRef.current.value = ''
      onRefresh?.()
    } catch (err) {
      setFeedback({ type: 'error', message: err.message })
    } finally {
      setUploading(false)
    }
  }

  async function handleRoleChange(filename, newRole) {
    setBusyDoc(filename)
    setFeedback(null)
    try {
      const res = await updateDocumentRole(filename, newRole)
      setFeedback({
        type: 'success',
        message: `Updated ${res.filename} → ${res.access_level} (${res.chunks_updated} chunks).`,
      })
      onRefresh?.()
    } catch (err) {
      setFeedback({ type: 'error', message: err.message })
    } finally {
      setBusyDoc('')
    }
  }

  async function handleReindex(filename, all = false) {
    setBusyDoc(all ? '__ALL__' : filename)
    setFeedback(null)
    try {
      const res = await reindexDocument({ filename, all })
      setFeedback({
        type: 'success',
        message: all
          ? `Re-indexed all documents (${res.total_chunks} total chunks).`
          : `Re-indexed ${res.filename} (${res.chunk_count} chunks).`,
      })
      onRefresh?.()
    } catch (err) {
      setFeedback({ type: 'error', message: err.message })
    } finally {
      setBusyDoc('')
    }
  }

  async function handleDelete(filename) {
    setBusyDoc(filename)
    setFeedback(null)
    setConfirmDelete('')
    try {
      const res = await deleteDocument(filename)
      setFeedback({
        type: 'success',
        message: `Deleted ${res.filename} (${res.chunks_deleted} chunks removed).`,
      })
      onRefresh?.()
    } catch (err) {
      setFeedback({ type: 'error', message: err.message })
    } finally {
      setBusyDoc('')
    }
  }

  async function handleApproval(filename, action) {
    setBusyDoc(filename)
    setFeedback(null)
    try {
      const res = await reviewDocumentApproval(filename, action)
      setFeedback({
        type: 'success',
        message:
          action === 'approve'
            ? `Approved & indexed ${res.filename} (${res.chunk_count} chunks).`
            : `Rejected ${res.filename} (kept unsearchable).`,
      })
      onRefresh?.()
    } catch (err) {
      setFeedback({ type: 'error', message: err.message })
    } finally {
      setBusyDoc('')
    }
  }

  return (
    <main className="flex-1 overflow-y-auto bg-[#09090B] p-4 sm:p-6">
      <div className="mx-auto max-w-6xl space-y-6">
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-lg font-semibold text-zinc-100">
              <FolderLock className="h-5 w-5 text-indigo-400" />
              Document Repository
              <span className="rounded border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 font-mono text-[10px] font-medium text-indigo-300">
                ADMIN ONLY
              </span>
            </div>
            <p className="mt-0.5 text-xs text-zinc-400">
              Upload, classify, re-index, and remove enterprise knowledge files. Hidden from non-admin users.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => onRefresh?.()}
              disabled={loadingDocs}
              className="flex items-center gap-1.5 rounded-lg border border-zinc-800 bg-[#18181B] px-3 py-1.5 text-xs font-medium text-zinc-300 transition-colors hover:border-zinc-700 hover:text-zinc-100 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loadingDocs ? 'animate-spin' : ''}`} />
              Refresh
            </button>
            <button
              onClick={() => handleReindex('', true)}
              disabled={busyDoc === '__ALL__' || !apiKeyConfigured}
              className="flex items-center gap-1.5 rounded-lg border border-indigo-500/40 bg-indigo-500/10 px-3 py-1.5 text-xs font-medium text-indigo-300 transition-colors hover:bg-indigo-500/20 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {busyDoc === '__ALL__' ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <RefreshCw className="h-3.5 w-3.5" />
              )}
              Re-index All
            </button>
          </div>
        </div>

        {/* Summary KPIs */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-zinc-800/90 bg-[#111114] p-4">
            <div className="flex items-center gap-2 text-xs text-zinc-400">
              <FileText className="h-3.5 w-3.5 text-indigo-400" />
              Total Documents
            </div>
            <div className="mt-1.5 font-mono text-2xl font-semibold text-zinc-100">
              {docs.length}
            </div>
          </div>
          <div className="rounded-xl border border-zinc-800/90 bg-[#111114] p-4">
            <div className="flex items-center gap-2 text-xs text-zinc-400">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
              Indexed &amp; Searchable
            </div>
            <div className="mt-1.5 font-mono text-2xl font-semibold text-zinc-100">
              {indexedCount}
              <span className="ml-1 text-xs font-normal text-zinc-500">/ {docs.length}</span>
            </div>
          </div>
          <div className="rounded-xl border border-zinc-800/90 bg-[#111114] p-4">
            <div className="flex items-center gap-2 text-xs text-zinc-400">
              <Layers className="h-3.5 w-3.5 text-sky-400" />
              Vector Chunks
            </div>
            <div className="mt-1.5 font-mono text-2xl font-semibold text-zinc-100">
              {totalChunks}
            </div>
          </div>
        </div>

        {/* Upload Card */}
        <section className="rounded-xl border border-zinc-800/90 bg-[#111114] p-4 sm:p-5">
          <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-zinc-300">
            <UploadCloud className="h-4 w-4 text-indigo-400" />
            Upload &amp; Classify Document
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div
              onDragOver={(e) => {
                e.preventDefault()
                setDragActive(true)
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className={`md:col-span-2 flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed px-4 py-6 text-center transition-all ${
                dragActive
                  ? 'border-indigo-400 bg-indigo-500/10'
                  : 'border-zinc-700/80 bg-[#18181B]/60 hover:border-zinc-600 hover:bg-[#18181B]'
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,.xlsx,.txt,.md"
                className="hidden"
                onChange={(e) => handleFilePicked(e.target.files?.[0])}
              />
              <UploadCloud className="h-6 w-6 text-indigo-400" />
              <div className="mt-1.5 text-sm font-medium text-zinc-200">
                {selectedFile ? selectedFile.name : 'Drop file here or click to browse'}
              </div>
              <div className="mt-0.5 text-[11px] text-zinc-500">
                PDF, DOCX, XLSX, TXT, MD • Max 10 MB • Magic-byte validated
              </div>
            </div>

            <div className="flex flex-col justify-between gap-3">
              <div>
                <label className="mb-1.5 block text-[11px] font-medium text-zinc-400">
                  Access Clearance Tag
                </label>
                <select
                  value={uploadRole}
                  onChange={(e) => setUploadRole(e.target.value)}
                  className="w-full rounded-lg border border-zinc-800 bg-[#18181B] px-3 py-2 text-xs text-zinc-200 outline-none focus:border-indigo-500/60"
                >
                  {ACCESS_OPTIONS.map((opt) => (
                    <option key={opt.key} value={opt.key}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>

              <button
                onClick={handleUpload}
                disabled={!selectedFile || uploading || !apiKeyConfigured}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-indigo-500 disabled:cursor-not-allowed disabled:bg-zinc-800 disabled:text-zinc-500"
              >
                {uploading ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Indexing...
                  </>
                ) : (
                  'Ingest & Tag Document'
                )}
              </button>

              {!apiKeyConfigured && (
                <p className="text-[11px] text-amber-400/90">
                  Set <code>GEMINI_API_KEY</code> in <code>.env</code> to index uploads.
                </p>
              )}
            </div>
          </div>

          {feedback && (
            <div
              className={`mt-3 flex items-center gap-2 rounded-lg border px-3 py-2 text-xs ${
                feedback.type === 'success'
                  ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                  : 'border-rose-500/30 bg-rose-500/10 text-rose-300'
              }`}
            >
              {feedback.type === 'success' ? (
                <CheckCircle2 className="h-4 w-4 shrink-0" />
              ) : (
                <AlertCircle className="h-4 w-4 shrink-0" />
              )}
              <span>{feedback.message}</span>
            </div>
          )}
        </section>

        {/* Repository Table */}
        <section className="rounded-xl border border-zinc-800/90 bg-[#111114]">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-800/80 px-4 py-3">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-zinc-300">
              <Database className="h-4 w-4 text-indigo-400" />
              Indexed Files ({filteredDocs.length})
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-500" />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search filename..."
                  className="w-48 rounded-lg border border-zinc-800 bg-[#18181B] py-1.5 pl-8 pr-3 text-xs text-zinc-200 placeholder-zinc-500 outline-none focus:border-indigo-500/60"
                />
              </div>

              <select
                value={roleFilter}
                onChange={(e) => setRoleFilter(e.target.value)}
                className="rounded-lg border border-zinc-800 bg-[#18181B] px-2.5 py-1.5 text-xs text-zinc-200 outline-none focus:border-indigo-500/60"
              >
                <option value="ALL">All Tiers</option>
                <option value="employee">Employee</option>
                <option value="hr">HR</option>
                <option value="finance">Finance</option>
                <option value="admin">Admin</option>
              </select>
            </div>
          </div>

          <div className="overflow-x-auto">
            {loadingDocs && docs.length === 0 ? (
              <div className="flex items-center justify-center gap-2 py-12 text-xs text-zinc-400">
                <Loader2 className="h-4 w-4 animate-spin" />
                Loading repository...
              </div>
            ) : filteredDocs.length === 0 ? (
              <div className="py-12 text-center text-xs text-zinc-500">
                No documents match your filter.
              </div>
            ) : (
              <table className="w-full text-left text-xs">
                <thead className="border-b border-zinc-800/80 bg-[#18181B]/50 text-[11px] uppercase tracking-wider text-zinc-500">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Document</th>
                    <th className="px-4 py-2.5 font-medium">Access Role</th>
                    <th className="px-4 py-2.5 font-medium">Status</th>
                    <th className="px-4 py-2.5 text-right font-medium">Chunks</th>
                    <th className="px-4 py-2.5 text-right font-medium">Size</th>
                    <th className="px-4 py-2.5 text-right font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-800/60">
                  {filteredDocs.map((doc) => {
                    const style = getRoleStyle(doc.access_role)
                    const isBusy = busyDoc === doc.filename
                    return (
                      <tr key={doc.filename} className="transition-colors hover:bg-zinc-900/50">
                        <td className="px-4 py-3">
                          <div className="flex items-center gap-2.5">
                            <FileIcon type={doc.file_type} />
                            <div>
                              <div className="font-medium text-zinc-100">{doc.filename}</div>
                              <div className="text-[10px] text-zinc-500">{doc.file_type}</div>
                            </div>
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          <select
                            value={doc.access_role}
                            disabled={isBusy}
                            onChange={(e) => handleRoleChange(doc.filename, e.target.value)}
                            className={`rounded-md border px-2 py-1 text-[11px] font-medium outline-none disabled:opacity-50 ${style.badge}`}
                            aria-label={`Change role for ${doc.filename}`}
                          >
                            {ACCESS_OPTIONS.map((opt) => (
                              <option
                                key={opt.key}
                                value={opt.key}
                                className="bg-zinc-900 text-zinc-200"
                              >
                                {opt.label}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td className="px-4 py-3">
                          <div className="flex flex-col gap-1">
                            {doc.status === 'Indexed' ? (
                              <span className="inline-flex w-fit items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-medium text-emerald-300">
                                <CheckCircle2 className="h-3 w-3" />
                                Indexed
                              </span>
                            ) : doc.status === 'Rejected' ? (
                              <span className="inline-flex w-fit items-center gap-1 rounded-full border border-rose-500/30 bg-rose-500/10 px-2 py-0.5 text-[10px] font-medium text-rose-300">
                                <AlertCircle className="h-3 w-3" />
                                Rejected
                              </span>
                            ) : (
                              <span className="inline-flex w-fit items-center gap-1 rounded-full border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[10px] font-medium text-amber-300">
                                <Clock className="h-3 w-3" />
                                {doc.status}
                              </span>
                            )}
                            {doc.scan_findings?.length > 0 && (
                              <span
                                title={doc.scan_findings.join(', ')}
                                className="inline-flex w-fit items-center gap-1 rounded border border-rose-500/40 bg-rose-500/10 px-1.5 py-0.5 text-[10px] text-rose-300"
                              >
                                <AlertCircle className="h-2.5 w-2.5" />
                                {doc.scan_risk} risk: {doc.scan_findings.length} flag(s)
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-zinc-300">
                          {doc.chunk_count}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-zinc-400">
                          {doc.size_kb} KB
                        </td>
                        <td className="px-4 py-3 text-right">
                          <div className="inline-flex items-center gap-1.5">
                            {doc.approval_status === 'pending' && (
                              <>
                                <button
                                  onClick={() => handleApproval(doc.filename, 'approve')}
                                  disabled={isBusy || !apiKeyConfigured}
                                  title="Approve & index document"
                                  className="rounded-md border border-emerald-500/40 bg-emerald-500/15 px-2 py-1 text-[10px] font-semibold text-emerald-200 hover:bg-emerald-500/25 disabled:opacity-40"
                                >
                                  Approve
                                </button>
                                <button
                                  onClick={() => handleApproval(doc.filename, 'reject')}
                                  disabled={isBusy}
                                  title="Reject document (keep unsearchable)"
                                  className="rounded-md border border-amber-500/40 bg-amber-500/15 px-2 py-1 text-[10px] font-semibold text-amber-200 hover:bg-amber-500/25 disabled:opacity-40"
                                >
                                  Reject
                                </button>
                              </>
                            )}
                            <button
                              onClick={() => handleReindex(doc.filename)}
                              disabled={isBusy || !apiKeyConfigured}
                              title="Re-index document"
                              className="rounded-md border border-zinc-800 bg-zinc-900 p-1.5 text-zinc-400 transition-colors hover:border-indigo-500/40 hover:text-indigo-300 disabled:opacity-40"
                            >
                              {isBusy ? (
                                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                              ) : (
                                <RefreshCw className="h-3.5 w-3.5" />
                              )}
                            </button>

                            {confirmDelete === doc.filename ? (
                              <div className="inline-flex items-center gap-1">
                                <button
                                  onClick={() => handleDelete(doc.filename)}
                                  disabled={isBusy}
                                  className="rounded-md border border-rose-500/50 bg-rose-500/20 px-2 py-1 text-[10px] font-semibold text-rose-200 hover:bg-rose-500/30"
                                >
                                  Confirm
                                </button>
                                <button
                                  onClick={() => setConfirmDelete('')}
                                  className="rounded-md border border-zinc-700 bg-zinc-800 px-1.5 py-1 text-[10px] text-zinc-300"
                                >
                                  Cancel
                                </button>
                              </div>
                            ) : (
                              <button
                                onClick={() => setConfirmDelete(doc.filename)}
                                disabled={isBusy}
                                title="Delete document"
                                className="rounded-md border border-zinc-800 bg-zinc-900 p-1.5 text-zinc-400 transition-colors hover:border-rose-500/40 hover:bg-rose-500/10 hover:text-rose-300 disabled:opacity-40"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            )}
          </div>
        </section>
      </div>
    </main>
  )
}
