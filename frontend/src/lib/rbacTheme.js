export const ROLE_STYLES = {
  employee: {
    badge: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30',
    dot: 'bg-emerald-400',
    pill: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/25',
    avatar: 'from-emerald-500/30 to-teal-500/20 text-emerald-200 border-emerald-500/30',
    label: 'Employee',
  },
  hr: {
    badge: 'bg-amber-500/10 text-amber-300 border-amber-500/30',
    dot: 'bg-amber-400',
    pill: 'bg-amber-500/15 text-amber-300 border-amber-500/25',
    avatar: 'from-amber-500/30 to-orange-500/20 text-amber-200 border-amber-500/30',
    label: 'HR',
  },
  finance: {
    badge: 'bg-sky-500/10 text-sky-300 border-sky-500/30',
    dot: 'bg-sky-400',
    pill: 'bg-sky-500/15 text-sky-300 border-sky-500/25',
    avatar: 'from-sky-500/30 to-indigo-500/20 text-sky-200 border-sky-500/30',
    label: 'Finance',
  },
  admin: {
    badge: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/35',
    dot: 'bg-indigo-400',
    pill: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
    avatar: 'from-indigo-500/30 to-violet-500/25 text-indigo-200 border-indigo-500/35',
    label: 'Admin',
  },
}

export function getRoleStyle(roleKey) {
  return ROLE_STYLES[(roleKey || 'employee').toLowerCase()] || ROLE_STYLES.employee
}

export const STATUS_STYLES = {
  ALLOWED: {
    badge: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30',
    card: 'border-zinc-800 bg-[#141417]',
    dot: 'bg-emerald-400',
  },
  'GUARDRAIL BLOCKED': {
    badge: 'bg-rose-500/10 text-rose-300 border-rose-500/30',
    card: 'border-rose-500/35 bg-rose-950/20',
    dot: 'bg-rose-400',
  },
  'NO PERMITTED DATA': {
    badge: 'bg-amber-500/10 text-amber-300 border-amber-500/30',
    card: 'border-amber-500/35 bg-amber-950/15',
    dot: 'bg-amber-400',
  },
  'SETUP REQUIRED': {
    badge: 'bg-indigo-500/10 text-indigo-300 border-indigo-500/30',
    card: 'border-indigo-500/30 bg-indigo-950/20',
    dot: 'bg-indigo-400',
  },
  SUCCESS: {
    badge: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30',
    card: 'border-zinc-800 bg-[#141417]',
    dot: 'bg-emerald-400',
  },
  DENIED: {
    badge: 'bg-rose-500/10 text-rose-300 border-rose-500/30',
    card: 'border-rose-500/35 bg-rose-950/20',
    dot: 'bg-rose-400',
  },
  PENDING_APPROVAL: {
    badge: 'bg-amber-500/10 text-amber-300 border-amber-500/30',
    card: 'border-amber-500/35 bg-amber-950/15',
    dot: 'bg-amber-400',
  },
  ERROR: {
    badge: 'bg-rose-500/10 text-rose-300 border-rose-500/30',
    card: 'border-rose-500/35 bg-rose-950/20',
    dot: 'bg-rose-400',
  },
}

export function getStatusStyle(status) {
  return STATUS_STYLES[status] || STATUS_STYLES.ALLOWED
}
