import {
  FileSpreadsheet,
  FileText,
  FileCode2,
  Lock,
  UploadCloud,
  CheckCircle2,
  Clock,
  Eye,
  EyeOff,
  Loader2,
  AlertCircle,
  Shield,
} from 'lucide-react'
import { useState, useRef } from 'react'
import { getRoleStyle } from '../lib/rbacTheme'
import { uploadDocument } from '../lib/api'

const ACCESS_OPTIONS = [
  { key: 'employee', label: 'Employee (Standard)' },
  { key: 'hr', label: 'HR (Confidential)' },
  { key: 'finance', label: 'Finance (Restricted)' },
  { key: 'admin', label: 'Admin (Full-Admin)' },
]

function FileIcon({ type }) {
  const t = (type || '').toUpperCase()
  if (t === 'XLSX') return <FileSpreadsheet className="h-4 w-4 text-emerald-400" />
  if (t === 'PDF') return <FileText className="h-4 w-4 text-rose-400" />
  if (t === 'MD' || t === 'TXT') return <FileCode2 className="h-4 w-4 text-indigo-400" />
  return <FileText className="h-4 w-4 text-sky-400" />
}

export default function GovernanceSidebar({
  open,
  activeRole,
  documentsData,
  loadingDocs,
  onUploaded,
  apiKeyConfigured,
}) {
  const [selectedFile, setSelectedFile] = useState(null)
  const [uploadRole, setUploadRole] = useState('employee')
  const [dragActive, setDragActive] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [uploadFeedback, setUploadFeedback] = useState(null)
  const [hideRestricted, setHideRestricted] = useState(false)
  const fileInputRef = useRef(null)

  if (!open) return null

  const docs = documentsData?.documents || []
  const visibleDocs = hideRestricted ? docs.filter((d) => d.accessible) : docs

  function handleFilePicked(file) {
    if (!file) return
    setSelectedFile(file)
    setUploadFeedback(null)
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
    setUploadFeedback(null)
    try {
      const res = await uploadDocument(selectedFile, uploadRole)
      setUploadFeedback({
        type: 'success',
        message: `Indexed ${res.filename} (${res.chunk_count} chunks) as ${res.access_level}.`,
      })
      setSelectedFile(null)
      if (fileInputRef.current) fileInputRef.current.value = ''
      onUploaded?.()
    } catch (err) {
      setUploadFeedback({
        type: 'error',
        message: err.message,
      })
    } finally {
      setUploading(false)
    }
  }

  return (
    <aside className="absolute inset-y-0 left-0 z-20 flex h-full w-80 max-w-[85vw] shrink-0 flex-col border-r border-zinc-800/90 bg-[#111114] shadow-2xl shadow-black/70 lg:static lg:shadow-none">
      {/* Header */}
      <div className="border-b border-zinc-800/80 px-4 py-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-zinc-300">
            <Shield className="h-3.5 w-3.5 text-indigo-400" />
            Document Governance
          </div>
          <span className="rounded bg-zinc-800 px-1.5 py-0.5 font-mono text-[10px] text-zinc-400">
            {documentsData?.accessible_count ?? 0}/{documentsData?.total_documents ?? 0} open
          </span>
        </div>
        <p className="mt-1 text-[11px] text-zinc-500">
          Dynamic clearance enforcement for role{' '}
          <span className="font-mono font-medium text-zinc-300">
            {activeRole.toUpperCase()}
          </span>
          .
        </p>
      </div>

      {/* Upload Dropzone */}
      <div className="border-b border-zinc-800/80 p-3.5">
        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragActive(true)
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
          className={`cursor-pointer rounded-xl border border-dashed p-3.5 text-center transition-all ${
            dragActive
              ? 'border-indigo-400 bg-indigo-500/10'
              : 'border-zinc-700/80 bg-[#18181B]/70 hover:border-zinc-600 hover:bg-[#18181B]'
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.docx,.xlsx,.txt,.md"
            className="hidden"
            onChange={(e) => handleFilePicked(e.target.files?.[0])}
          />
          <UploadCloud className="mx-auto h-5 w-5 text-indigo-400" />
          <div className="mt-1.5 text-xs font-medium text-zinc-200">
            {selectedFile ? selectedFile.name : 'Drop file or click to upload'}
          </div>
          <div className="mt-0.5 text-[10px] text-zinc-500">
            PDF, DOCX, XLSX, TXT, MD
          </div>
        </div>

        <div className="mt-2.5 flex flex-col gap-2">
          <label className="text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
            Required Clearance Level
          </label>
          <select
            value={uploadRole}
            onChange={(e) => setUploadRole(e.target.value)}
            className="w-full rounded-lg border border-zinc-800 bg-[#18181B] px-2.5 py-1.5 text-xs text-zinc-200 outline-none focus:border-indigo-500/60"
          >
            {ACCESS_OPTIONS.map((opt) => (
              <option key={opt.key} value={opt.key}>
                {opt.label}
              </option>
            ))}
          </select>

          <button
            onClick={handleUpload}
            disabled={!selectedFile || uploading}
            className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-indigo-500 disabled:cursor-not-allowed disabled:bg-zinc-800 disabled:text-zinc-500"
          >
            {uploading ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                Indexing into ChromaDB...
              </>
            ) : (
              'Ingest & Tag Document'
            )}
          </button>

          {!apiKeyConfigured && (
            <p className="text-[10px] text-amber-400/90">
              Set <code>GEMINI_API_KEY</code> in <code>.env</code> to index uploads.
            </p>
          )}

          {uploadFeedback && (
            <div
              className={`flex items-start gap-1.5 rounded-lg border px-2.5 py-1.5 text-[11px] ${
                uploadFeedback.type === 'success'
                  ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                  : 'border-rose-500/30 bg-rose-500/10 text-rose-300'
              }`}
            >
              {uploadFeedback.type === 'success' ? (
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              ) : (
                <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              )}
              <span>{uploadFeedback.message}</span>
            </div>
          )}
        </div>
      </div>

      {/* Document List Header */}
      <div className="flex items-center justify-between px-4 py-2.5">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
          Knowledge Base
        </span>
        <button
          onClick={() => setHideRestricted((v) => !v)}
          className="flex items-center gap-1 rounded border border-zinc-800 bg-zinc-900 px-2 py-0.5 text-[10px] font-medium text-zinc-400 transition-colors hover:border-zinc-700 hover:text-zinc-200"
        >
          {hideRestricted ? (
            <>
              <Eye className="h-3 w-3" /> Show Locked
            </>
          ) : (
            <>
              <EyeOff className="h-3 w-3" /> Hide Locked
            </>
          )}
        </button>
      </div>

      {/* Document Cards */}
      <div className="flex-1 space-y-2 overflow-y-auto px-3 pb-4">
        {loadingDocs ? (
          Array.from({ length: 4 }).map((_, i) => (
            <div
              key={i}
              className="skeleton-shimmer h-16 rounded-xl border border-zinc-800"
            />
          ))
        ) : visibleDocs.length === 0 ? (
          <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4 text-center text-xs text-zinc-500">
            No documents visible for this filter.
          </div>
        ) : (
          visibleDocs.map((doc) => {
            const rStyle = getRoleStyle(doc.access_role)
            const locked = !doc.accessible
            return (
              <div
                key={doc.filename}
                className={`group rounded-xl border p-2.5 transition-all ${
                  locked
                    ? 'border-zinc-800/60 bg-zinc-950/60 opacity-65'
                    : 'border-zinc-800 bg-[#18181B] hover:border-zinc-700'
                }`}
              >
                <div className="flex items-start gap-2.5">
                  <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-zinc-800 bg-zinc-900">
                    {locked ? (
                      <Lock className="h-3.5 w-3.5 text-rose-400" />
                    ) : (
                      <FileIcon type={doc.file_type} />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div
                      className="truncate text-xs font-medium text-zinc-200"
                      title={doc.filename}
                    >
                      {doc.filename}
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-1.5">
                      <span
                        className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${rStyle.pill}`}
                      >
                        {doc.access_level}
                      </span>
                      <span className="font-mono text-[10px] text-zinc-500">
                        {doc.size_kb} KB
                      </span>
                      {locked ? (
                        <span className="rounded border border-rose-500/25 bg-rose-500/10 px-1.5 py-0.5 text-[10px] font-medium text-rose-300">
                          Locked
                        </span>
                      ) : doc.status === 'Indexed' ? (
                        <span className="flex items-center gap-1 text-[10px] text-emerald-400">
                          <CheckCircle2 className="h-2.5 w-2.5" />
                          {doc.chunk_count} chunks
                        </span>
                      ) : (
                        <span className="flex items-center gap-1 text-[10px] text-amber-400">
                          <Clock className="h-2.5 w-2.5" />
                          Pending
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            )
          })
        )}
      </div>
    </aside>
  )
}
