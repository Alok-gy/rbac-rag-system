# NovaTech Security — Admin Incident Response Runbook

**Document ID:** `DOC-ADMIN-SEC-2026`
**Owner:** Chief Information Security Officer (CISO) / Security Admin
**Classification:** Admin Only (Top Restricted — NO Employee, HR, or Finance Access)
**Last Updated:** December 2026

---

## 1. Incident Severity Matrix & Escalation SLAs

| Severity | Definition | Initial Ack SLA | Containment Target | Required Escalation |
| --- | --- | ---: | ---: | --- |
| **SEV-1 (Critical)** | Confirmed RBAC data leak, admin account takeover, or production outage | 15 minutes | 1 hour | CFO, Legal Counsel, On-Call Admin |
| **SEV-2 (High)** | Repeated prompt-injection bypass, unauthorized API key exposure, or elevated 401/429 spike | 30 minutes | 4 hours | Security Admin, Platform Lead |
| **SEV-3 (Medium)** | Single failed upload validation, suspicious phishing report, or minor drift | 4 hours | 2 business days | IT Security Team |

## 2. Break-Glass Admin Access & Session Revocation

1. **Immediate Session Kill:** Execute `DELETE FROM sessions WHERE user_id = <target_id>` (or set `revoked = 1`) in `auth.db` to terminate all active browser cookies and bearer tokens instantaneously.
2. **Password Reset Enforcement:** Rotate the compromised user's credential via admin console; all prior sessions are revoked automatically on reset.
3. **Break-Glass Account (`breakglass-adm@novatech.example`):** Stored offline in hardware vault; usage triggers an immediate PagerDuty alert to the CFO and Security Admin and requires a post-incident ticket within 24 hours.

## 3. Credential Rotation & Key Management Schedule

- **LLM & Embedding API Keys (`GEMINI_API_KEY`):** Mandatory rotation every **90 days** (or within 15 minutes of suspected leak).
- **Session TTL Policy:** Standard sessions expire after 24 hours; Admin break-glass sessions expire after 2 hours.
- **Audit Log Retention:** `audit.db` is strictly append-only during incident investigations and retained for **7 years** for SOC 2 Type II and regulatory compliance.

## 4. Vector Store (ChromaDB) Breach Containment

If a document is accidentally uploaded with the wrong clearance tag (e.g., Finance data tagged as `employee`):
1. Immediately navigate to the **Admin Documents** page (`/api/documents/manage/role`) and re-tag the file to the correct tier (`finance` or `admin`), OR delete the file (`/api/documents/manage/delete`).
2. Verify zero stale chunks remain by querying ChromaDB metadata for the filename.
3. Review `audit.db` (`event_type = 'query'`) for any lower-privilege queries executed between upload time and remediation time.
4. Notify Legal within 72 hours if any regulated PII was exposed.
