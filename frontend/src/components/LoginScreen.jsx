import {
  ShieldCheck,
  Lock,
  Mail,
  User,
  Briefcase,
  AlertCircle,
  CheckCircle2,
  Loader2,
  KeyRound,
  ArrowLeft,
} from 'lucide-react'
import { useState, useEffect, useRef } from 'react'
import {
  fetchDemoAccounts,
  loginUser,
  registerUser,
  requestPasswordReset,
  confirmPasswordReset,
  googleSignIn,
} from '../lib/api'
import { getRoleStyle } from '../lib/rbacTheme'

function GoogleIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-4 w-4 shrink-0" aria-hidden="true">
      <path
        fill="#EA4335"
        d="M12 10.2v3.9h5.5c-.2 1.2-1.4 3.6-5.5 3.6-3.3 0-6-2.7-6-6.1s2.7-6.1 6-6.1c1.9 0 3.1.8 3.8 1.5l2.6-2.5C16.7 3 14.6 2 12 2 6.5 2 2 6.5 2 12s4.5 10 10 10c5.8 0 9.6-4.1 9.6-9.8 0-.7-.1-1.2-.2-1.7H12z"
      />
      <path
        fill="#34A853"
        d="M3.2 7.3l3.2 2.4C7.3 7.4 9.5 5.9 12 5.9c1.9 0 3.1.8 3.8 1.5l2.6-2.5C16.7 3 14.6 2 12 2 8.1 2 4.8 4.2 3.2 7.3z"
      />
      <path
        fill="#FBBC05"
        d="M12 22c2.5 0 4.6-.8 6.2-2.3l-2.9-2.4c-.8.6-1.9 1-3.3 1-2.5 0-4.6-1.7-5.4-4l-3.3 2.5C4.9 19.9 8.2 22 12 22z"
      />
      <path
        fill="#4285F4"
        d="M21.6 12.2c0-.7-.1-1.2-.2-1.7H12v3.9h5.5c-.3 1.4-1.1 2.5-2.2 3.3l2.9 2.4c1.7-1.6 3.4-4.1 3.4-7.9z"
      />
    </svg>
  )
}

export default function LoginScreen({ onAuthenticated, demoMode, googleClientId = '' }) {
  const [mode, setMode] = useState('login') // 'login' | 'register' | 'forgot' | 'reset'
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [jobTitle, setJobTitle] = useState('')
  const [resetToken, setResetToken] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [googleHint, setGoogleHint] = useState(false)
  const [demoAccounts, setDemoAccounts] = useState([])
  const googleBtnRef = useRef(null)

  useEffect(() => {
    if (!demoMode) return
    let active = true
    fetchDemoAccounts()
      .then((res) => {
        if (active && res.accounts) setDemoAccounts(res.accounts)
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [demoMode])

  // Dynamically load official Google Identity Services when GOOGLE_CLIENT_ID is configured.
  useEffect(() => {
    if (!googleClientId || (mode !== 'login' && mode !== 'register')) return
    let cancelled = false

    function renderBtn() {
      if (cancelled || !window.google?.accounts?.id || !googleBtnRef.current) return
      window.google.accounts.id.initialize({
        client_id: googleClientId,
        callback: async (response) => {
          if (!response?.credential) return
          setError('')
          setSubmitting(true)
          try {
            const data = await googleSignIn(response.credential)
            onAuthenticated(data.user)
          } catch (err) {
            setError(err.message || 'Google Sign-In failed.')
          } finally {
            setSubmitting(false)
          }
        },
      })
      googleBtnRef.current.innerHTML = ''
      window.google.accounts.id.renderButton(googleBtnRef.current, {
        theme: 'filled_black',
        size: 'large',
        width: 340,
        text: mode === 'register' ? 'signup_with' : 'continue_with',
      })
    }

    if (window.google?.accounts?.id) {
      renderBtn()
    } else {
      const existing = document.querySelector('script[data-gis="true"]')
      if (existing) {
        existing.addEventListener('load', renderBtn)
      } else {
        const script = document.createElement('script')
        script.src = 'https://accounts.google.com/gsi/client'
        script.async = true
        script.defer = true
        script.dataset.gis = 'true'
        script.addEventListener('load', renderBtn)
        document.head.appendChild(script)
      }
    }

    return () => {
      cancelled = true
    }
  }, [googleClientId, mode, onAuthenticated])

  function switchMode(nextMode) {
    setMode(nextMode)
    setError('')
    setNotice('')
    setGoogleHint(false)
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setNotice('')
    setSubmitting(true)
    try {
      if (mode === 'login') {
        const data = await loginUser({ email, password })
        onAuthenticated(data.user)
      } else if (mode === 'register') {
        const data = await registerUser({ email, password, fullName, jobTitle })
        onAuthenticated(data.user)
      } else if (mode === 'forgot') {
        const data = await requestPasswordReset(email)
        setNotice(data.message || 'Reset token issued.')
        if (data.demo_reset_token) {
          setResetToken(data.demo_reset_token)
          setNotice(
            `${data.message} [DEMO MODE] Token pre-filled below so you can test the reset flow locally.`
          )
        }
        setMode('reset')
      } else if (mode === 'reset') {
        const data = await confirmPasswordReset({ token: resetToken, newPassword })
        setMode('login')
        setPassword('')
        setResetToken('')
        setNewPassword('')
        setNotice(data.message || 'Password updated. Please sign in.')
      }
    } catch (err) {
      setError(err.message || 'Request failed.')
    } finally {
      setSubmitting(false)
    }
  }

  const showAuthTabs = mode === 'login' || mode === 'register'

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#09090B] px-4 py-10 text-zinc-100">
      <div className="w-full max-w-md overflow-hidden rounded-2xl border border-zinc-800 bg-[#111114] shadow-2xl shadow-black/70">
        {/* Brand Header */}
        <div className="border-b border-zinc-800/80 px-6 py-5 text-center">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl border border-indigo-500/40 bg-indigo-500/15 text-indigo-400">
            <ShieldCheck className="h-5.5 w-5.5" />
          </div>
          <h1 className="text-lg font-semibold tracking-tight text-zinc-100">
            NovaTech Sentinel
          </h1>
          <p className="mt-1 text-xs text-zinc-400">
            RBAC-Secured Enterprise RAG • Server-Verified Sessions
          </p>
        </div>

        {/* Mode Tabs */}
        {showAuthTabs ? (
          <div className="grid grid-cols-2 border-b border-zinc-800/80 bg-[#09090B]/50 p-1">
            <button
              type="button"
              onClick={() => switchMode('login')}
              className={`rounded-lg py-2 text-xs font-semibold transition-colors ${
                mode === 'login'
                  ? 'bg-[#18181B] text-zinc-100 shadow-sm'
                  : 'text-zinc-500 hover:text-zinc-300'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => switchMode('register')}
              className={`rounded-lg py-2 text-xs font-semibold transition-colors ${
                mode === 'register'
                  ? 'bg-[#18181B] text-zinc-100 shadow-sm'
                  : 'text-zinc-500 hover:text-zinc-300'
              }`}
            >
              Create Account
            </button>
          </div>
        ) : (
          <div className="flex items-center justify-between border-b border-zinc-800/80 bg-[#09090B]/50 px-5 py-2.5">
            <button
              type="button"
              onClick={() => switchMode('login')}
              className="flex items-center gap-1.5 text-xs font-medium text-zinc-400 hover:text-zinc-200"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Sign In
            </button>
            <span className="font-mono text-[10px] uppercase tracking-wider text-indigo-400">
              {mode === 'forgot' ? 'Step 1 of 2' : 'Step 2 of 2'}
            </span>
          </div>
        )}

        {/* Form */}
        <form onSubmit={handleSubmit} className="space-y-3.5 px-6 py-5">
          {mode === 'register' && (
            <>
              <div>
                <label className="mb-1 block text-[11px] font-medium text-zinc-400">
                  Full Name
                </label>
                <div className="flex items-center gap-2 rounded-lg border border-zinc-800 bg-[#18181B] px-3 py-2 focus-within:border-indigo-500/60">
                  <User className="h-4 w-4 text-zinc-500" />
                  <input
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Jordan Taylor"
                    className="w-full bg-transparent text-sm text-zinc-100 placeholder-zinc-600 outline-none"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-[11px] font-medium text-zinc-400">
                  Job Title
                </label>
                <div className="flex items-center gap-2 rounded-lg border border-zinc-800 bg-[#18181B] px-3 py-2 focus-within:border-indigo-500/60">
                  <Briefcase className="h-4 w-4 text-zinc-500" />
                  <input
                    type="text"
                    value={jobTitle}
                    onChange={(e) => setJobTitle(e.target.value)}
                    placeholder="Software Engineer"
                    className="w-full bg-transparent text-sm text-zinc-100 placeholder-zinc-600 outline-none"
                  />
                </div>
              </div>
            </>
          )}

          {(mode === 'login' || mode === 'register' || mode === 'forgot') && (
            <div>
              <label className="mb-1 block text-[11px] font-medium text-zinc-400">
                Work Email
              </label>
              <div className="flex items-center gap-2 rounded-lg border border-zinc-800 bg-[#18181B] px-3 py-2 focus-within:border-indigo-500/60">
                <Mail className="h-4 w-4 text-zinc-500" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@novatech.example"
                  className="w-full bg-transparent text-sm text-zinc-100 placeholder-zinc-600 outline-none"
                />
              </div>
            </div>
          )}

          {(mode === 'login' || mode === 'register') && (
            <div>
              <div className="mb-1 flex items-center justify-between">
                <label className="text-[11px] font-medium text-zinc-400">
                  Password
                </label>
                {mode === 'login' && (
                  <button
                    type="button"
                    onClick={() => switchMode('forgot')}
                    className="text-[11px] font-medium text-indigo-400 hover:text-indigo-300"
                  >
                    Forgot password?
                  </button>
                )}
              </div>
              <div className="flex items-center gap-2 rounded-lg border border-zinc-800 bg-[#18181B] px-3 py-2 focus-within:border-indigo-500/60">
                <Lock className="h-4 w-4 text-zinc-500" />
                <input
                  type="password"
                  required
                  minLength={mode === 'register' ? 8 : 1}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={mode === 'register' ? 'Minimum 8 characters' : 'Enter password'}
                  className="w-full bg-transparent text-sm text-zinc-100 placeholder-zinc-600 outline-none"
                />
              </div>
            </div>
          )}

          {mode === 'forgot' && (
            <p className="text-[11px] leading-relaxed text-zinc-400">
              Enter your registered work email to generate a single-use password reset token (valid for 15 minutes).
            </p>
          )}

          {mode === 'reset' && (
            <>
              <div>
                <label className="mb-1 block text-[11px] font-medium text-zinc-400">
                  Reset Token
                </label>
                <div className="flex items-center gap-2 rounded-lg border border-zinc-800 bg-[#18181B] px-3 py-2 focus-within:border-indigo-500/60">
                  <KeyRound className="h-4 w-4 text-zinc-500" />
                  <input
                    type="text"
                    required
                    value={resetToken}
                    onChange={(e) => setResetToken(e.target.value)}
                    placeholder="Paste your 15-min reset token"
                    className="w-full bg-transparent font-mono text-xs text-zinc-100 placeholder-zinc-600 outline-none"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-[11px] font-medium text-zinc-400">
                  New Password
                </label>
                <div className="flex items-center gap-2 rounded-lg border border-zinc-800 bg-[#18181B] px-3 py-2 focus-within:border-indigo-500/60">
                  <Lock className="h-4 w-4 text-zinc-500" />
                  <input
                    type="password"
                    required
                    minLength={8}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="Minimum 8 characters"
                    className="w-full bg-transparent text-sm text-zinc-100 placeholder-zinc-600 outline-none"
                  />
                </div>
              </div>
            </>
          )}

          {mode === 'register' && (
            <p className="rounded-lg border border-emerald-500/20 bg-emerald-500/5 px-3 py-2 text-[11px] text-emerald-300/90">
              New accounts receive least-privilege <strong>Employee</strong> clearance. Role elevation requires an administrator.
            </p>
          )}

          {notice && (
            <div className="flex items-start gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{notice}</span>
            </div>
          )}

          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-indigo-500 disabled:opacity-60"
          >
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Processing...
              </>
            ) : mode === 'login' ? (
              'Sign In Securely'
            ) : mode === 'register' ? (
              'Create Employee Account'
            ) : mode === 'forgot' ? (
              'Send Reset Token'
            ) : (
              'Update Password & Revoke Sessions'
            )}
          </button>

          {/* Google Sign-In / Sign-Up Option */}
          {showAuthTabs && (
            <div className="pt-1">
              <div className="relative my-3 flex items-center justify-center">
                <div className="h-px w-full bg-zinc-800" />
                <span className="absolute bg-[#111114] px-2.5 text-[10px] font-medium uppercase tracking-wider text-zinc-500">
                  or
                </span>
              </div>

              {googleClientId ? (
                <div ref={googleBtnRef} className="flex justify-center" />
              ) : (
                <>
                  <button
                    type="button"
                    onClick={() => setGoogleHint((v) => !v)}
                    className="flex w-full items-center justify-center gap-2 rounded-lg border border-zinc-700 bg-[#18181B] py-2 text-xs font-medium text-zinc-200 transition-colors hover:border-zinc-500 hover:bg-zinc-800"
                  >
                    <GoogleIcon />
                    {mode === 'register' ? 'Sign up with Google' : 'Continue with Google'}
                  </button>
                  {googleHint && (
                    <div className="mt-2 rounded-lg border border-indigo-500/25 bg-indigo-500/10 px-3 py-2 text-[10px] leading-relaxed text-indigo-200">
                      To activate real Google OAuth, create an OAuth 2.0 Web Client ID in Google Cloud Console and set{' '}
                      <code>GOOGLE_CLIENT_ID</code> in <code>.env</code>, then restart <code>api.py</code>.
                      New Google accounts automatically start as <strong>Employee</strong>.
                    </div>
                  )}
                </>
              )}
            </div>
          )}
        </form>

        {/* Demo Account Quick-Fill (emails only — no passwords exposed) */}
        {mode === 'login' && demoMode && demoAccounts.length > 0 && (
          <div className="border-t border-zinc-800/80 bg-[#09090B]/40 px-6 py-4">
            <div className="mb-2 flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
              <span>Demo Accounts (Click to Fill Email)</span>
              <span className="font-mono text-zinc-500">DEMO_MODE=true</span>
            </div>
            <div className="grid grid-cols-2 gap-1.5">
              {demoAccounts.map((acc) => {
                const rs = getRoleStyle(acc.role)
                return (
                  <button
                    key={acc.email}
                    type="button"
                    onClick={() => {
                      setEmail(acc.email)
                      setError('')
                    }}
                    className="flex items-center gap-2 rounded-lg border border-zinc-800 bg-[#18181B] px-2.5 py-1.5 text-left transition-colors hover:border-zinc-600"
                  >
                    <span
                      className={`flex h-6 w-6 shrink-0 items-center justify-center rounded border bg-gradient-to-br font-mono text-[10px] font-semibold ${rs.avatar}`}
                    >
                      {acc.initials}
                    </span>
                    <div className="min-w-0">
                      <div className="truncate text-[11px] font-medium text-zinc-200">
                        {acc.role.toUpperCase()}
                      </div>
                      <div className="truncate text-[9px] text-zinc-500">
                        {acc.full_name}
                      </div>
                    </div>
                  </button>
                )
              })}
            </div>
            <p className="mt-2.5 text-center text-[10px] text-zinc-500">
              Default local password is set by <code>DEMO_USER_PASSWORD</code> in <code>.env</code> (default: <code>NovaTech@2026</code>).
            </p>
          </div>
        )}
      </div>
    </div>
  )
}
