import { UploadCloud, X, CheckCircle2, AlertCircle, Loader2, Shield } from 'lucide-react'
import { useState, useRef } from 'react'
import { uploadDocument } from '../lib/api'

const ACCESS_OPTIONS = [
  { key: 'employee', label: 'Employee (Standard)' },
  { key: 'hr', label: 'HR (Confidential)' },
  { key: 'finance', label: 'Finance (Restricted)' },
]

export default function UploadDocumentModal({
  open,
  onClose,
  activeRole,
  apiKeyConfigured,
  onUploaded,
}) {
  const [selectedFile, setSelectedFile] = useState(null)
  const [uploadRole, setUploadRole] = useState(activeRole === 'employee' ? 'employee' : activeRole)
  const [dragActive, setDragActive] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [feedback, setFeedback] = useState(null)
  const fileInputRef = useRef(null)

  if (!open) return null

  const permittedOptions = ACCESS_OPTIONS.filter(
    (opt) => opt.key === 'employee' || opt.key === activeRole
  )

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
      const isPending = res.approval_status === 'pending'
      const scanWarn =
        res.scan_findings?.length > 0
          ? ` Flagged by scanner (${res.scan_risk}): ${res.scan_findings.join(', ')}.`
          : ''
      setFeedback({
        type: isPending ? 'warning' : 'success',
        message: isPending
          ? `Submitted ${res.filename} (${res.access_level}) — Pending Admin Approval. It stays unsearchable until approved.${scanWarn}`
          : `Uploaded & indexed ${res.filename} (${res.chunk_count} chunks) as ${res.access_level}.`,
      })
      setSelectedFile(null)
      if (fileInputRef.current) fileInputRef.current.value = ''
      onUploaded?.()
    } catch (err) {
      setFeedback({ type: 'error', message: err.message })
    } finally {
      setUploading(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-2xl border border-zinc-800 bg-[#111114] p-5 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-zinc-800/80 pb-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-zinc-100">
            <Shield className="h-4 w-4 text-indigo-400" />
            Upload Document
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-zinc-400 transition-colors hover:bg-zinc-800 hover:text-zinc-200"
            aria-label="Close upload dialog"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <p className="mt-3 text-[11px] leading-relaxed text-zinc-400">
          Submit a document tagged for <span className="font-medium text-zinc-200">Employee</span>
          {activeRole !== 'employee' ? (
            <>
              {' '}or <span className="font-medium text-zinc-200">{activeRole.toUpperCase()}</span>
            </>
          ) : null}
          . All non-admin uploads are scanned for hidden instructions and stay{' '}
          <span className="font-medium text-amber-300">unsearchable until an Admin approves them</span>.
        </p>

        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragActive(true)
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
          className={`mt-4 cursor-pointer rounded-xl border border-dashed px-4 py-6 text-center transition-all ${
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
          <UploadCloud className="mx-auto h-6 w-6 text-indigo-400" />
          <div className="mt-1.5 text-xs font-medium text-zinc-200">
            {selectedFile ? selectedFile.name : 'Drop file or click to upload'}
          </div>
          <div className="mt-0.5 text-[10px] text-zinc-500">
            PDF, DOCX, XLSX, TXT, MD (max 10 MB)
          </div>
        </div>

        <div className="mt-3 space-y-2.5">
          <div>
            <label className="mb-1 block text-[11px] font-medium text-zinc-400">
              Classification Tag
            </label>
            <select
              value={uploadRole}
              onChange={(e) => setUploadRole(e.target.value)}
              className="w-full rounded-lg border border-zinc-800 bg-[#18181B] px-3 py-2 text-xs text-zinc-200 outline-none focus:border-indigo-500/60"
            >
              {permittedOptions.map((opt) => (
                <option key={opt.key} value={opt.key}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <button
            onClick={handleUpload}
            disabled={!selectedFile || uploading || !apiKeyConfigured}
            className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white transition-colors hover:bg-indigo-500 disabled:cursor-not-allowed disabled:bg-zinc-800 disabled:text-zinc-500"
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

          {feedback && (
            <div
              className={`flex items-start gap-2 rounded-lg border px-2.5 py-2 text-[11px] ${
                feedback.type === 'success'
                  ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                  : feedback.type === 'warning'
                    ? 'border-amber-500/30 bg-amber-500/10 text-amber-200'
                    : 'border-rose-500/30 bg-rose-500/10 text-rose-300'
              }`}
            >
              {feedback.type === 'success' ? (
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              ) : (
                <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              )}
              <span>{feedback.message}</span>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
