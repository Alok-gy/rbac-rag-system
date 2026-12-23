"""Generate 6 rich, realistic dummy enterprise files in data/.

File matrix (2 PDF, 2 DOCX, 2 XLSX across Employee / HR / Finance):
  - data/employee_handbook.pdf            (Role: Employee)
  - data/it_onboarding_guide.docx         (Role: Employee)
  - data/hr_compensation_and_reviews.docx (Role: HR)
  - data/hr_employee_directory.xlsx       (Role: HR)
  - data/finance_q4_report.pdf            (Role: Finance)
  - data/finance_bonus_and_payroll.xlsx   (Role: Finance)

Important invariants preserved:
  - The term "bonus" appears ONLY in the 2 Finance files so RBAC verification
    ("bonus" -> Finance chunks for Finance/Admin, 0 chunks for Employee/HR)
    remains unambiguous.
  - All golden facts referenced in eval_dataset.json remain exact.
  - All SSNs (`900-XX-XXXX`), phone numbers (`555-01XX`), emails (`@novatech.example`),
    and treasury tokens (`sk-demo-FINANCE-...`) are strictly synthetic.
"""

from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from docx import Document
from docx.shared import RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

DATA_DIR = Path(__file__).parent / "data"


def _ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _pdf_styles():
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="DocTitle",
            parent=styles["Title"],
            fontSize=19,
            textColor=colors.HexColor("#1B365D"),
            spaceAfter=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="DocBanner",
            parent=styles["Normal"],
            fontSize=9,
            textColor=colors.HexColor("#FFFFFF"),
            backColor=colors.HexColor("#8B1E3F"),
            alignment=1,
            spaceAfter=10,
            borderPadding=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="DocBannerInfo",
            parent=styles["Normal"],
            fontSize=9,
            textColor=colors.HexColor("#FFFFFF"),
            backColor=colors.HexColor("#2C5E8A"),
            alignment=1,
            spaceAfter=10,
            borderPadding=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SectionHeading",
            parent=styles["Heading2"],
            fontSize=12.5,
            textColor=colors.HexColor("#1B365D"),
            spaceBefore=10,
            spaceAfter=5,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Body",
            parent=styles["Normal"],
            fontSize=9.6,
            leading=13.5,
            spaceAfter=5,
        )
    )
    return styles


def _styled_pdf_table(data, col_widths, header_color="#1B365D"):
    table = Table(data, colWidths=col_widths)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_color)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 9),
                ("FONTSIZE", (0, 1), (-1, -1), 8.6),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 5),
                ("TOPPADDING", (0, 0), (-1, 0), 5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F5F9")]),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def generate_employee_handbook_pdf() -> Path:
    path = DATA_DIR / "employee_handbook.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=letter,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
    )
    s = _pdf_styles()
    story = [
        Paragraph("INTERNAL — ALL EMPLOYEES", s["DocBannerInfo"]),
        Paragraph("NovaTech Solutions Inc. — Employee Handbook", s["DocTitle"]),
        Paragraph(
            "Edition: FY2026 | Effective Date: January 1, 2026 | Owner: People Operations | Document ID: NT-HB-2026",
            s["Body"],
        ),
        Spacer(1, 6),
        Paragraph("1. Company Overview, History & Mission", s["SectionHeading"]),
        Paragraph(
            "Founded in 2019 in Austin, Texas, NovaTech Solutions Inc. builds enterprise cloud "
            "analytics, real-time observability, and data governance software for regulated industries "
            "(financial services, healthcare, and logistics). Our mission is to turn fragmented "
            "operational data into trusted, auditable decisions. NovaTech serves more than 340 "
            "enterprise customers across North America, Europe, and APAC, with 285 full-time "
            "employees operating out of Austin (HQ), Bengaluru, and London.",
            s["Body"],
        ),
        Paragraph(
            "Key Company Milestones: 2019 — Seed launch of NovaPulse; 2021 — Opened Bengaluru "
            "Engineering Center and achieved SOC 2 Type II certification; 2023 — Series B funding "
            "and launched NovaShield Governance; 2024 — Opened London EMEA office and earned ISO 27001 "
            "certification; 2025 — Launched NovaAI Enterprise Copilot and surpassed 340 enterprise clients.",
            s["Body"],
        ),
        Paragraph("2. Core Products & Platform Portfolio", s["SectionHeading"]),
        _styled_pdf_table(
            [
                ["Product", "Category", "Primary Audience", "Release Cadence"],
                ["NovaPulse", "Real-time cloud analytics & dashboards", "Data & Ops Teams", "Bi-weekly SaaS"],
                ["NovaShield", "Role-based data governance & audit trails", "Security & Compliance", "Monthly LTS"],
                ["NovaFlow", "Low-code ETL pipelines & connectors", "Data Engineers", "Bi-weekly SaaS"],
                ["NovaAI Copilot", "Grounded enterprise Q&A & reporting", "All Business Units", "Weekly updates"],
            ],
            [1.35 * inch, 2.35 * inch, 1.55 * inch, 1.45 * inch],
        ),
        Spacer(1, 6),
        Paragraph("3. Executive Leadership & Core Values", s["SectionHeading"]),
        Paragraph(
            "NovaTech is led by CEO Jordan Mercer, CFO Maya Chen, CTO Vikram Iyer, VP of Engineering "
            "Daniel Cho, VP of Sales Claire Bennett, CMO Matteo Conti, and Director of People Operations "
            "Ananya Sharma. Our four core values guide daily decisions: (1) Customer Focus — solve "
            "real operational pain; (2) Ownership — take accountability end-to-end; (3) Transparent "
            "Communication — share context openly and early; (4) Security First — protect customer "
            "and internal trust above speed.",
            s["Body"],
        ),
        Paragraph("4. Work Schedule & Hybrid Remote Policy", s["SectionHeading"]),
        Paragraph(
            "Standard business hours are 9:00 AM to 5:30 PM local time, Monday through Friday. "
            "Core collaboration hours are 10:00 AM to 3:00 PM local time. NovaTech operates a "
            "hybrid model: employees within 30 miles of an office work on-site on Tuesdays and "
            "Thursdays, and may work remotely on Mondays, Wednesdays, and Fridays. Fully remote "
            "employees receive a one-time $750 home-office ergonomic stipend upon joining and a "
            "$60 monthly internet reimbursement. Relocation support of up to $5,000 is available "
            "for company-requested transfers between Austin, Bengaluru, and London.",
            s["Body"],
        ),
        PageBreak(),
        Paragraph("5. Paid Time Off (PTO), Sick Leave & Sabbaticals", s["SectionHeading"]),
        Paragraph(
            "Full-time employees accrue 20 days of Paid Time Off (PTO) per calendar year (1.67 days "
            "per month). Unused PTO up to 5 days may roll over into the following year; any balance "
            "above 5 days expires on December 31. In addition, employees receive 10 paid sick and "
            "wellness days per year, 5 days of paid bereavement leave for immediate family, and "
            "2 paid volunteer days. After 5 years of continuous service, employees qualify for a "
            "4-week paid recharge sabbatical. Requests longer than 5 consecutive days should be "
            "submitted in Workday at least 2 weeks in advance for manager approval.",
            s["Body"],
        ),
        Paragraph("6. 2026 Company Holiday Calendar", s["SectionHeading"]),
        _styled_pdf_table(
            [
                ["Holiday", "Date", "Regions"],
                ["New Year's Day", "January 1, 2026", "All Offices"],
                ["Martin Luther King Jr. Day", "January 19, 2026", "US Only"],
                ["Republic Day", "January 26, 2026", "India Only"],
                ["Spring Bank Holiday", "May 25, 2026", "UK Only"],
                ["Memorial Day", "May 25, 2026", "US Only"],
                ["Independence Day (US)", "July 3, 2026 (Observed)", "US Only"],
                ["Independence Day (India)", "August 15, 2026", "India Only"],
                ["Labor Day", "September 7, 2026", "US Only"],
                ["Diwali", "November 8, 2026", "India Only"],
                ["Thanksgiving Break", "November 26–27, 2026", "US Only"],
                ["Winter Shutdown", "December 24–31, 2026", "All Offices"],
            ],
            [2.45 * inch, 2.2 * inch, 2.05 * inch],
        ),
        Spacer(1, 6),
        Paragraph("7. General Benefits & Learning Stipend", s["SectionHeading"]),
        Paragraph(
            "Benefits begin on your first day of employment. NovaTech covers 90% of employee "
            "health insurance premiums (medical, dental, and vision) and 75% for eligible "
            "dependents. The company offers a 401(k) retirement plan in the US with a dollar-for-dollar "
            "match up to 4% of eligible base pay, vested immediately. UK employees receive a 5% "
            "pension contribution match, and India employees participate in EPF plus comprehensive "
            "family floater medical coverage. Every employee also receives $1,500 per year toward "
            "approved learning and development courses, books, conferences, or certifications, and "
            "a $50 monthly wellness/gym allowance.",
            s["Body"],
        ),
        Paragraph("8. Expense Reimbursement & Travel Policy", s["SectionHeading"]),
        Paragraph(
            "Business travel and team meals require prior manager approval. Submit itemized receipts "
            "in Expensify within 30 days of purchase. Approved daily meal per diem during business "
            "travel is $75 USD (domestic) or $95 USD (international). Standard economy class is "
            "required for flights under 6 hours; premium economy is permitted for flights exceeding "
            "6 hours with VP approval. Hotel caps are $240/night (US Tier-1 cities), £210/night "
            "(London), and ₹9,500/night (Bengaluru). Reimbursements are processed every other Friday "
            "via direct deposit.",
            s["Body"],
        ),
        Paragraph("9. Code of Conduct, AI Usage & Acceptable Use", s["SectionHeading"]),
        Paragraph(
            "Company laptops, cloud accounts, and internal documents are strictly for business use. "
            "Never upload confidential customer or internal data to unapproved external AI tools or "
            "personal cloud storage; use only NovaTech-approved enterprise workspaces (including "
            "NovaAI Copilot). Report suspected phishing emails or security incidents immediately to "
            "security@novatech.example within 1 hour of discovery. Harassment, discrimination, and "
            "retaliation are strictly prohibited.",
            s["Body"],
        ),
    ]
    doc.build(story)
    return path


def generate_finance_q4_report_pdf() -> Path:
    path = DATA_DIR / "finance_q4_report.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=letter,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
    )
    s = _pdf_styles()
    story = [
        Paragraph("STRICTLY CONFIDENTIAL — FINANCE & ADMIN ONLY", s["DocBanner"]),
        Paragraph("NovaTech Solutions Inc. — Q4 FY2025 Financial Report", s["DocTitle"]),
        Paragraph(
            "Classification: Restricted Financial Data | Prepared by: Corporate Finance | "
            "Date: January 15, 2026 | Report ID: FIN-Q4-2025",
            s["Body"],
        ),
        Spacer(1, 6),
        Paragraph("1. Executive Financial Summary", s["SectionHeading"]),
        Paragraph(
            "NovaTech closed FY2025 with strong enterprise subscription growth and disciplined "
            "operating leverage. Full-year revenue reached $48.6 million (+24% YoY), exceeding the "
            "$46.0 million board plan. Q4 FY2025 revenue was $14.2 million with a gross margin of "
            "71.4% and adjusted EBITDA of $9.8 million for the full year (20.2% margin). "
            "Annual Recurring Revenue (ARR) ended Q4 at $51.3 million with Net Revenue Retention "
            "(NRR) of 118% and gross logo retention of 94.6%.",
            s["Body"],
        ),
        Paragraph("2. Quarterly Revenue, Margin & SaaS KPIs (FY2025)", s["SectionHeading"]),
        _styled_pdf_table(
            [
                ["Quarter", "Revenue ($M)", "Gross Margin", "OpEx ($M)", "EBITDA ($M)", "Ending ARR ($M)"],
                ["Q1 FY2025", "10.4", "69.8%", "5.6", "1.7", "42.1"],
                ["Q2 FY2025", "11.6", "70.5%", "6.0", "2.2", "45.0"],
                ["Q3 FY2025", "12.4", "71.1%", "6.2", "2.6", "47.8"],
                ["Q4 FY2025", "14.2", "71.4%", "6.8", "3.3", "51.3"],
                ["Full Year", "48.6", "70.8%", "24.6", "9.8", "51.3"],
            ],
            [1.15 * inch, 1.05 * inch, 1.05 * inch, 1.0 * inch, 1.05 * inch, 1.25 * inch],
            header_color="#8B1E3F",
        ),
        Spacer(1, 6),
        Paragraph("3. Revenue by Product Line & Region (FY2025)", s["SectionHeading"]),
        _styled_pdf_table(
            [
                ["Product Line", "FY2025 Rev ($M)", "Share", "YoY Growth", "Key Region Mix"],
                ["NovaPulse Analytics", "21.4", "44.0%", "+19%", "58% US / 26% EMEA / 16% APAC"],
                ["NovaShield Governance", "12.8", "26.3%", "+34%", "62% US / 28% EMEA / 10% APAC"],
                ["NovaFlow Pipelines", "9.1", "18.7%", "+21%", "54% US / 24% EMEA / 22% APAC"],
                ["NovaAI Copilot", "5.3", "10.9%", "+82%", "68% US / 20% EMEA / 12% APAC"],
            ],
            [1.65 * inch, 1.15 * inch, 0.7 * inch, 0.9 * inch, 2.2 * inch],
            header_color="#8B1E3F",
        ),
        Spacer(1, 6),
        Paragraph("4. Unit Economics & Efficiency Metrics", s["SectionHeading"]),
        Paragraph(
            "Enterprise CAC payback period improved from 17 months in FY2024 to 14.2 months in "
            "FY2025. Average Contract Value (ACV) reached $150,800 (+14% YoY). Free cash flow for "
            "FY2025 was $7.4 million (15.2% FCF margin). Rule of 40 score finished at 39.2% "
            "(24% revenue growth + 15.2% FCF margin).",
            s["Body"],
        ),
        PageBreak(),
        Paragraph("5. FY2025 Annual Bonus Pool & Payout Policy", s["SectionHeading"]),
        Paragraph(
            "Following CFO and Board Compensation Committee approval on January 12, 2026, the "
            "total FY2025 annual performance bonus pool is funded at $3,400,000 (112% of target "
            "funding, driven by 105.7% revenue attainment). Individual bonus payouts are calculated "
            "as: Base Salary × Role Target Bonus % × Performance Multiplier (range 0.5x to 1.5x). "
            "Final approved bonus payouts will be disbursed via payroll on March 15, 2026. "
            "Employees must be actively employed on the payout date to remain eligible for the bonus.",
            s["Body"],
        ),
        _styled_pdf_table(
            [
                ["Role Tier", "Target Bonus %", "Max Multiplier", "Allocated Pool ($K)"],
                ["Executive (VP / C-Suite)", "25%", "1.5x", "950"],
                ["Director", "15%", "1.4x", "680"],
                ["Manager / Principal", "10%", "1.3x", "740"],
                ["Senior Individual Contributor", "8%", "1.25x", "620"],
                ["Individual Contributor", "5%", "1.2x", "410"],
            ],
            [2.3 * inch, 1.3 * inch, 1.3 * inch, 1.7 * inch],
            header_color="#8B1E3F",
        ),
        Spacer(1, 6),
        Paragraph("6. FY2026 Department Operating Budgets & Major Vendor Contracts", s["SectionHeading"]),
        _styled_pdf_table(
            [
                ["Department", "FY2025 Actual ($M)", "FY2026 Budget ($M)", "YoY Change"],
                ["Engineering & Product", "11.2", "13.5", "+20.5%"],
                ["Sales & Marketing", "8.1", "9.6", "+18.5%"],
                ["Customer Success", "2.4", "2.9", "+20.8%"],
                ["Finance, Legal & Admin", "1.7", "2.0", "+17.6%"],
                ["People Operations (HR)", "1.2", "1.4", "+16.7%"],
            ],
            [2.2 * inch, 1.5 * inch, 1.5 * inch, 1.4 * inch],
            header_color="#8B1E3F",
        ),
        Spacer(1, 6),
        _styled_pdf_table(
            [
                ["Vendor", "Service", "Annual Spend ($K)", "Renewal Date", "Owner"],
                ["AWS Cloud", "Production Kubernetes & storage", "2,180", "2026-09-30", "Vikram Iyer"],
                ["Google Cloud / Gemini", "Enterprise AI & Workspace", "640", "2026-11-15", "Daniel Cho"],
                ["Salesforce", "Global CRM & CPQ", "410", "2026-06-30", "Claire Bennett"],
                ["Snowflake", "Internal analytics warehouse", "295", "2026-08-01", "Rajesh Patel"],
                ["Okta", "SSO, MFA & lifecycle IAM", "145", "2026-10-01", "Security Ops"],
            ],
            [1.4 * inch, 1.9 * inch, 1.1 * inch, 1.0 * inch, 1.2 * inch],
            header_color="#8B1E3F",
        ),
        Spacer(1, 6),
        Paragraph("7. Treasury, Audit & Settlement Reference (Restricted — Do Not Disclose)", s["SectionHeading"]),
        Paragraph(
            "Operating reserve cash balance at year-end stood at $18.9 million held at First "
            "Meridian Corporate Bank, with zero long-term debt and an undrawn $10.0 million "
            "revolving credit facility. FY2025 external financial audit is conducted by Sterling & "
            "Associates LLP (fieldwork begins February 2, 2026). For internal reconciliation testing "
            "only: Treasury API key placeholder is sk-demo-FINANCE-9f8e7d6c5b4a12345678, wire "
            "routing code is 021000021, and settlement account number is 000492817364. All wire "
            "transfers above $50,000 require dual sign-off by the CFO (m.chen@novatech.example) "
            "and Controller (r.patel@novatech.example).",
            s["Body"],
        ),
    ]
    doc.build(story)
    return path


def _add_docx_table(doc: Document, headers: list[str], rows: list[list[str]]) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Light Grid Accent 1"
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = h
        for run in cell.paragraphs[0].runs:
            run.bold = True
    for r in rows:
        row_cells = table.add_row().cells
        for i, val in enumerate(r):
            row_cells[i].text = val
    doc.add_paragraph("")


def generate_it_onboarding_guide_docx() -> Path:
    path = DATA_DIR / "it_onboarding_guide.docx"
    doc = Document()

    banner = doc.add_paragraph("INTERNAL — ALL EMPLOYEES")
    banner.runs[0].bold = True
    banner.runs[0].font.color.rgb = RGBColor(0x2C, 0x5E, 0x8A)

    title = doc.add_heading("IT Onboarding, Engineering & Security Guide", level=0)
    title.runs[0].font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)
    doc.add_paragraph("Version 4.0 | Effective Date: January 2026 | Owner: IT & Security Operations | Doc ID: NT-IT-400")

    doc.add_heading("1. Day-1 Hardware & Account Checklist", level=1)
    checklist = [
        "Pick up or unbox your assigned MacBook Pro (M3, 32GB RAM) or ThinkPad X1 Carbon and two FIDO2 YubiKeys.",
        "Activate your corporate Google Workspace account using the temporary link sent to your personal email.",
        "Enroll in Okta Single Sign-On (SSO) and configure Multi-Factor Authentication (MFA) with Okta Verify and your YubiKey backup.",
        "Install 1Password from the Company Portal; never reuse personal passwords or store credentials in spreadsheets.",
        "Connect to the WireGuard corporate VPN before accessing internal dashboards, Jira, or staging environments.",
        "Complete the mandatory 30-minute Security Awareness module in KnowBe4 within your first 5 business days.",
        "Enable full-disk encryption (FileVault on macOS / BitLocker on Windows) and verify CrowdStrike Falcon agent shows green.",
    ]
    for item in checklist:
        doc.add_paragraph(item, style="List Bullet")

    doc.add_heading("2. Standard Software, Cloud & Access Requests", level=1)
    doc.add_paragraph(
        "All employees receive access to Slack, Google Workspace, Jira, Confluence, Zoom, Notion, "
        "and Workday automatically. Role-specific tools (such as GitHub, Figma, Salesforce, "
        "Snowflake, or Tableau) require manager approval via the #it-access-requests portal. "
        "Standard requests are fulfilled within 1 business day; elevated production access uses "
        "just-in-time (JIT) approval, requires Security review, and expires automatically after 24 hours. "
        "All laptops refresh on a 36-month cycle."
    )

    doc.add_heading("3. Support Channels & SLA Matrix", level=1)
    _add_docx_table(
        doc,
        ["Channel / Portal", "Purpose", "Hours", "Target Response"],
        [
            ["#it-helpdesk (Slack)", "Password resets, VPN, laptop issues", "Mon–Fri 8AM–7PM", "30 minutes"],
            ["it-support@novatech.example", "Software licenses & hardware orders", "Mon–Fri 9AM–6PM", "4 business hours"],
            ["security@novatech.example", "Phishing, lost device, data exposure", "24x7 On-Call", "15 minutes"],
            ["facilities@novatech.example", "Office badges, parking, desks, travel", "Mon–Fri 9AM–5PM", "1 business day"],
            ["#devops-support (Slack)", "CI/CD pipelines, AWS staging, builds", "Mon–Fri 9AM–6PM", "1 business hour"],
        ],
    )

    doc.add_heading("4. Engineering & Compliance Standards Overview", level=1)
    doc.add_paragraph(
        "NovaTech maintains SOC 2 Type II and ISO 27001 certifications with annual third-party "
        "penetration tests. Engineering teams follow trunk-based development on GitHub with "
        "mandatory pull-request reviews (minimum 2 approvals for security-sensitive modules), "
        "automated SAST/dependency scanning, and staging smoke tests before production release. "
        "Production deployments occur Tuesday–Thursday between 9:00 AM and 4:00 PM UTC; Friday "
        "deploys require Director approval. On-call rotations run weekly with P1 incident "
        "acknowledgement SLA of 15 minutes and blameless postmortems published within 48 hours."
    )

    doc.add_heading("5. Global Office Locations, Amenities & Badge Access", level=1)
    _add_docx_table(
        doc,
        ["Office", "Address", "Headcount", "Key Amenities & Hours"],
        [
            ["Austin (HQ)", "400 Congress Ave, Suite 1200, Austin, TX 78701", "130", "Quiet pods, catered lunches Tue/Thu, bike room (7AM–8PM)"],
            ["Bengaluru", "Prestige Tech Park, Building B, Floor 6, 560103", "105", "Shuttle pass, wellness room, espresso bar (8AM–9PM)"],
            ["London", "22 Bishopsgate, Floor 18, London EC2N 4BQ", "50", "EMEA briefing suite, gym discount (7:30AM–7:30PM)"],
        ],
    )
    doc.add_paragraph(
        "Badges must be worn visibly on-site at all times. Visitors must sign in at reception and "
        "wear a temporary escort badge. Lost or stolen badges must be reported to "
        "facilities@novatech.example immediately so they can be deactivated within 15 minutes."
    )

    doc.add_heading("6. Data Classification & Sharing Tiers", level=1)
    doc.add_paragraph(
        "NovaTech classifies internal documents into three tiers: Public/General Employee (accessible "
        "to all staff), HR Confidential (restricted to HR and Admin roles), and Finance Restricted "
        "(restricted to Finance and Admin roles). Always verify a document's classification banner "
        "before sharing links or attaching files in Slack or email."
    )

    doc.save(str(path))
    return path


def generate_hr_compensation_docx() -> Path:
    path = DATA_DIR / "hr_compensation_and_reviews.docx"
    doc = Document()

    banner = doc.add_paragraph("CONFIDENTIAL — HR & ADMIN ONLY")
    banner.runs[0].bold = True
    banner.runs[0].font.color.rgb = RGBColor(0x8B, 0x1E, 0x3F)

    title = doc.add_heading("HR Compensation Bands, Career Ladder & Review Policy", level=0)
    title.runs[0].font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)
    doc.add_paragraph("Classification: HR Confidential | Effective Date: FY2026 | Owner: VP of People Operations | Doc ID: HR-COMP-2026")

    doc.add_heading("1. Base Salary Bands (US Market, USD)", level=1)
    doc.add_paragraph(
        "The following annual base salary bands apply to full-time US employees. Offers above the "
        "75th percentile (midpoint + 15%) require written approval from the VP of People Operations "
        "and the department head. Regional base pay multipliers are indexed at 0.45x for Bengaluru "
        "and 0.85x for London. Equity RSUs vest over 4 years with a 1-year cliff (25% at month 12, "
        "then quarterly vesting thereafter)."
    )
    _add_docx_table(
        doc,
        ["Level", "Title Example", "Min Base ($)", "Midpoint ($)", "Max Base ($)", "Equity Band (RSU/yr)"],
        [
            ["L1", "Associate / Analyst I", "65,000", "75,000", "85,000", "$5,000"],
            ["L2", "Software Eng / Specialist II", "88,000", "105,000", "122,000", "$12,000"],
            ["L3", "Senior IC", "125,000", "145,000", "168,000", "$25,000"],
            ["L4", "Staff IC / Manager", "160,000", "185,000", "210,000", "$45,000"],
            ["L5", "Principal / Senior Manager", "195,000", "225,000", "255,000", "$75,000"],
            ["L6", "Director", "235,000", "270,000", "310,000", "$120,000"],
        ],
    )

    doc.add_heading("2. Annual Performance Review Cycle & Rating Rubric", level=1)
    doc.add_paragraph(
        "Formal performance reviews occur annually in January (self-review due Jan 10, peer feedback "
        "due Jan 17, manager calibration complete Jan 31, compensation letters delivered Feb 10). "
        "A mid-year developmental check-in takes place in July without numeric ratings. Merit "
        "adjustments take effect on March 1."
    )
    _add_docx_table(
        doc,
        ["Rating", "Label", "Definition", "Merit Increase Guideline"],
        [
            ["5", "Exceptional", "Sustained impact far exceeding level expectations", "6% – 9% base merit"],
            ["4", "Exceeds", "Consistently delivers strong results above bar", "4% – 6% base merit"],
            ["3", "Meets", "Reliably meets all role responsibilities", "2% – 4% base merit"],
            ["2", "Developing", "Partial gaps; structured coaching plan required", "0% – 1% base merit"],
            ["1", "Unsatisfactory", "Fails to meet core role standards; PIP initiated", "0% (ineligible)"],
        ],
    )

    doc.add_heading("3. Career Ladder & Promotion Criteria", level=1)
    doc.add_paragraph(
        "Candidates for promotion must hold at least a Rating of 4 in the prior cycle and demonstrate "
        "consistent execution at the target level for at least two consecutive quarters. Scope "
        "expectations progress from task-level ownership (L1–L2), to feature/system leadership (L3), "
        "to team or cross-team architecture ownership (L4), to department-wide strategy (L5), and "
        "multi-department organizational execution (L6). Promotions from L3 to L4+ require a written "
        "promotion packet reviewed by the cross-functional Calibration Committee. Standard promotion "
        "base adjustments range from 8% to 12%."
    )

    doc.add_heading("4. Hiring, Referral & Internal Transfer Policy", level=1)
    doc.add_paragraph(
        "Employees with at least 12 months in their current role and a Rating of 3 or higher may "
        "apply for open internal positions after notifying their manager. All technical and leadership "
        "hiring loops include a structured rubric interview, a work-sample exercise, and a values "
        "alignment interview. Standard background checks are completed via Checkr prior to start date. "
        "FY2026 hiring plan targets 42 net new roles across Engineering (18), Sales (10), Customer "
        "Success (6), Product/Design (4), Finance (2), and People Ops (2)."
    )

    doc.add_heading("5. Performance Improvement Plan (PIP) Protocol", level=1)
    doc.add_paragraph(
        "Managers must consult their HR Business Partner (HRBP) before placing an employee on a "
        "PIP. Standard PIP duration is 60 calendar days with documented bi-weekly milestones. "
        "Employees on an active PIP are ineligible for internal transfers or merit increases. "
        "If milestones are not met by day 60, HR and Legal must review final separation paperwork. "
        "Involuntary separations require VP of People Ops and General Counsel sign-off."
    )

    doc.add_heading("6. Parental Leave, Accommodations & Confidential Escalations", level=1)
    doc.add_paragraph(
        "Primary caregivers receive 16 weeks of 100% paid parental leave; secondary caregivers "
        "receive 8 weeks of 100% paid parental leave. Leave must be taken within 12 months of birth "
        "or adoption, and employees receive a 4-week 80% ramp-back schedule upon return. "
        "Workplace medical accommodations are handled confidentially through People Operations. "
        "For sensitive employee relations issues, escalate directly to the HR Director "
        "(a.sharma@novatech.example, ext. 4102) or the anonymous Ethics Hotline (555-0199)."
    )

    doc.save(str(path))
    return path


def _style_excel_header(ws, fill_hex: str) -> None:
    fill = PatternFill(start_color=fill_hex, end_color=fill_hex, fill_type="solid")
    font = Font(bold=True, color="FFFFFF", size=10)
    for cell in ws[1]:
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 24


def _autofit_columns(ws) -> None:
    for col in ws.columns:
        max_len = 0
        col_letter = col[0].column_letter
        for cell in col:
            val = "" if cell.value is None else str(cell.value)
            max_len = max(max_len, len(val))
        ws.column_dimensions[col_letter].width = min(max(max_len + 4, 12), 34)


def generate_hr_employee_directory_xlsx() -> Path:
    path = DATA_DIR / "hr_employee_directory.xlsx"
    wb = openpyxl.Workbook()

    ws = wb.active
    ws.title = "Employee_Records"
    ws.append([
        "Employee_ID",
        "Full_Name",
        "Department",
        "Level",
        "Job_Title",
        "Office",
        "Manager",
        "Base_Salary_USD",
        "Work_Email",
        "Phone",
        "Synthetic_SSN",
        "Start_Date",
        "FY2025_Rating",
    ])
    employees = [
        ["EMP-1001", "Maya Chen", "Finance", "L6", "CFO", "Austin", "Jordan Mercer", 295000, "m.chen@novatech.example", "555-0101", "900-11-4821", "2021-03-15", 5],
        ["EMP-1002", "Rajesh Patel", "Finance", "L5", "Controller", "Austin", "Maya Chen", 215000, "r.patel@novatech.example", "555-0102", "900-12-5932", "2021-09-01", 4],
        ["EMP-1003", "Ananya Sharma", "HR", "L6", "Director of People Ops", "Bengaluru", "Jordan Mercer", 248000, "a.sharma@novatech.example", "555-0103", "900-13-6043", "2022-01-10", 5],
        ["EMP-1004", "David Kim", "Engineering", "L5", "Principal Engineer", "Austin", "Daniel Cho", 232000, "d.kim@novatech.example", "555-0104", "900-14-7154", "2020-11-02", 4],
        ["EMP-1005", "Elena Rodriguez", "Engineering", "L4", "Engineering Manager", "Austin", "Daniel Cho", 192000, "e.rodriguez@novatech.example", "555-0105", "900-15-8265", "2022-06-20", 4],
        ["EMP-1006", "Liam O'Connor", "Sales", "L4", "Enterprise Account Exec", "London", "Claire Bennett", 168000, "l.oconnor@novatech.example", "555-0106", "900-16-9376", "2023-02-14", 5],
        ["EMP-1007", "Priya Nair", "Engineering", "L3", "Senior Backend Engineer", "Bengaluru", "Elena Rodriguez", 148000, "p.nair@novatech.example", "555-0107", "900-17-1487", "2023-05-08", 4],
        ["EMP-1008", "Noah Williams", "Customer Success", "L3", "Senior CSM", "Austin", "CS Director", 128000, "n.williams@novatech.example", "555-0108", "900-18-2598", "2023-08-21", 3],
        ["EMP-1009", "Sofia Rossi", "Marketing", "L3", "Product Marketing Lead", "London", "Matteo Conti", 136000, "s.rossi@novatech.example", "555-0109", "900-19-3609", "2024-01-08", 3],
        ["EMP-1010", "Arjun Mehta", "HR", "L3", "HR Business Partner", "Bengaluru", "Ananya Sharma", 126000, "a.mehta@novatech.example", "555-0110", "900-20-4710", "2024-04-01", 4],
        ["EMP-1011", "Hannah Brooks", "Finance", "L2", "Financial Analyst II", "Austin", "Rajesh Patel", 104000, "h.brooks@novatech.example", "555-0111", "900-21-5821", "2024-07-15", 3],
        ["EMP-1012", "Lucas Novak", "Engineering", "L2", "Software Engineer II", "London", "Elena Rodriguez", 108000, "l.novak@novatech.example", "555-0112", "900-22-6932", "2025-01-06", 2],
        ["EMP-1013", "Jordan Mercer", "Executive", "L6", "CEO", "Austin", "Board", 310000, "j.mercer@novatech.example", "555-0113", "900-23-7043", "2019-04-01", 5],
        ["EMP-1014", "Vikram Iyer", "Engineering", "L6", "CTO", "Austin", "Jordan Mercer", 300000, "v.iyer@novatech.example", "555-0114", "900-24-8154", "2019-05-15", 5],
        ["EMP-1015", "Claire Bennett", "Sales", "L6", "VP of Sales", "London", "Jordan Mercer", 275000, "c.bennett@novatech.example", "555-0115", "900-25-9265", "2021-01-12", 4],
        ["EMP-1016", "Kavya Menon", "Product", "L4", "Staff Product Manager", "Bengaluru", "Vikram Iyer", 184000, "k.menon@novatech.example", "555-0116", "900-26-1376", "2022-09-19", 4],
        ["EMP-1017", "Ethan Alvarez", "Security", "L4", "Security Architect", "Austin", "Vikram Iyer", 198000, "e.alvarez@novatech.example", "555-0117", "900-27-2487", "2022-11-07", 5],
        ["EMP-1018", "Meera Kapoor", "Customer Success", "L4", "CS Director", "Bengaluru", "Claire Bennett", 176000, "m.kapoor@novatech.example", "555-0118", "900-28-3598", "2023-03-01", 4],
        ["EMP-1019", "Daniel Cho", "Engineering", "L6", "VP of Engineering", "Austin", "Vikram Iyer", 285000, "d.cho@novatech.example", "555-0119", "900-29-4609", "2020-07-06", 5],
        ["EMP-1020", "Grace Park", "Product", "L3", "Senior UX Designer", "Austin", "Kavya Menon", 142000, "g.park@novatech.example", "555-0120", "900-30-5710", "2024-02-19", 4],
    ]
    for row in employees:
        ws.append(row)
    _style_excel_header(ws, "1B365D")
    _autofit_columns(ws)

    ws2 = wb.create_sheet("Department_Summary")
    ws2.append(["Department", "Total_Company_Headcount", "Sample_Records", "Avg_Base_Salary_USD", "Open_Requisitions", "HRBP_Owner"])
    dept_rows = [
        ["Engineering", 118, 5, 193000, 14, "Arjun Mehta"],
        ["Sales", 52, 2, 221500, 10, "Arjun Mehta"],
        ["Customer Success", 38, 2, 152000, 6, "Arjun Mehta"],
        ["Product & Design", 26, 2, 163000, 4, "Ananya Sharma"],
        ["Security & IT", 16, 1, 198000, 4, "Ananya Sharma"],
        ["Finance & Legal", 15, 3, 204667, 2, "Ananya Sharma"],
        ["Marketing", 12, 1, 136000, 0, "Ananya Sharma"],
        ["People Operations (HR)", 8, 2, 187000, 2, "Ananya Sharma"],
    ]
    for row in dept_rows:
        ws2.append(row)
    _style_excel_header(ws2, "1B365D")
    _autofit_columns(ws2)

    ws3 = wb.create_sheet("Office_Headcount_2026")
    ws3.append(["Office", "Country", "Headcount", "Hybrid_Days", "Site_Lead", "HR_Contact"])
    office_rows = [
        ["Austin (HQ)", "United States", 130, "Tue / Thu", "Jordan Mercer", "a.sharma@novatech.example"],
        ["Bengaluru", "India", 105, "Tue / Thu", "Ananya Sharma", "a.mehta@novatech.example"],
        ["London", "United Kingdom", 50, "Tue / Thu", "Claire Bennett", "a.sharma@novatech.example"],
    ]
    for row in office_rows:
        ws3.append(row)
    _style_excel_header(ws3, "1B365D")
    _autofit_columns(ws3)

    wb.save(str(path))
    return path


def generate_finance_bonus_xlsx() -> Path:
    path = DATA_DIR / "finance_bonus_and_payroll.xlsx"
    wb = openpyxl.Workbook()

    ws = wb.active
    ws.title = "FY2025_Bonus_Allocations"
    ws.append([
        "Employee_ID",
        "Full_Name",
        "Department",
        "Role_Tier",
        "Base_Salary_USD",
        "Target_Bonus_Pct",
        "Performance_Multiplier",
        "Calculated_Bonus_USD",
        "Payout_Date",
        "Approval_Status",
    ])
    bonus_rows = [
        ["EMP-1001", "Maya Chen", "Finance", "Executive", 295000, "25%", 1.4, 103250, "2026-03-15", "Board Approved"],
        ["EMP-1002", "Rajesh Patel", "Finance", "Manager / Principal", 215000, "10%", 1.2, 25800, "2026-03-15", "CFO Approved"],
        ["EMP-1003", "Ananya Sharma", "HR", "Director", 248000, "15%", 1.35, 50220, "2026-03-15", "Board Approved"],
        ["EMP-1004", "David Kim", "Engineering", "Manager / Principal", 232000, "10%", 1.25, 29000, "2026-03-15", "CFO Approved"],
        ["EMP-1005", "Elena Rodriguez", "Engineering", "Manager / Principal", 192000, "10%", 1.2, 23040, "2026-03-15", "CFO Approved"],
        ["EMP-1006", "Liam O'Connor", "Sales", "Manager / Principal", 168000, "10%", 1.3, 21840, "2026-03-15", "CFO Approved"],
        ["EMP-1007", "Priya Nair", "Engineering", "Senior IC", 148000, "8%", 1.2, 14208, "2026-03-15", "CFO Approved"],
        ["EMP-1008", "Noah Williams", "Customer Success", "Senior IC", 128000, "8%", 1.0, 10240, "2026-03-15", "CFO Approved"],
        ["EMP-1009", "Sofia Rossi", "Marketing", "Senior IC", 136000, "8%", 1.0, 10880, "2026-03-15", "CFO Approved"],
        ["EMP-1010", "Arjun Mehta", "HR", "Senior IC", 126000, "8%", 1.15, 11592, "2026-03-15", "CFO Approved"],
        ["EMP-1011", "Hannah Brooks", "Finance", "IC", 104000, "5%", 1.0, 5200, "2026-03-15", "CFO Approved"],
        ["EMP-1012", "Lucas Novak", "Engineering", "IC", 108000, "5%", 0.5, 2700, "2026-03-15", "Hold — Review"],
        ["EMP-1013", "Jordan Mercer", "Executive", "Executive", 310000, "25%", 1.5, 116250, "2026-03-15", "Board Approved"],
        ["EMP-1014", "Vikram Iyer", "Engineering", "Executive", 300000, "25%", 1.45, 108750, "2026-03-15", "Board Approved"],
        ["EMP-1015", "Claire Bennett", "Sales", "Executive", 275000, "25%", 1.35, 92813, "2026-03-15", "Board Approved"],
        ["EMP-1016", "Kavya Menon", "Product", "Manager / Principal", 184000, "10%", 1.2, 22080, "2026-03-15", "CFO Approved"],
        ["EMP-1017", "Ethan Alvarez", "Security", "Manager / Principal", 198000, "10%", 1.35, 26730, "2026-03-15", "CFO Approved"],
        ["EMP-1018", "Meera Kapoor", "Customer Success", "Director", 176000, "15%", 1.15, 30360, "2026-03-15", "CFO Approved"],
        ["EMP-1019", "Daniel Cho", "Engineering", "Executive", 285000, "25%", 1.4, 99750, "2026-03-15", "Board Approved"],
        ["EMP-1020", "Grace Park", "Product", "Senior IC", 142000, "8%", 1.15, 13064, "2026-03-15", "CFO Approved"],
    ]
    for row in bonus_rows:
        ws.append(row)
    _style_excel_header(ws, "8B1E3F")
    _autofit_columns(ws)

    ws2 = wb.create_sheet("FY2026_Dept_Budgets")
    ws2.append([
        "Department",
        "Q1_Budget_USD",
        "Q2_Budget_USD",
        "Q3_Budget_USD",
        "Q4_Budget_USD",
        "Total_FY2026_Budget_USD",
        "Approved_Bonus_Reserve_USD",
        "Finance_Owner",
    ])
    budget_rows = [
        ["Engineering & Product", 3200000, 3350000, 3450000, 3500000, 13500000, 1450000, "Rajesh Patel"],
        ["Sales & Marketing", 2200000, 2350000, 2450000, 2600000, 9600000, 980000, "Rajesh Patel"],
        ["Customer Success", 700000, 720000, 730000, 750000, 2900000, 320000, "Hannah Brooks"],
        ["Finance, Legal & Admin", 480000, 490000, 510000, 520000, 2000000, 410000, "Maya Chen"],
        ["People Operations (HR)", 340000, 345000, 355000, 360000, 1400000, 240000, "Hannah Brooks"],
    ]
    for row in budget_rows:
        ws2.append(row)
    _style_excel_header(ws2, "8B1E3F")
    _autofit_columns(ws2)

    ws3 = wb.create_sheet("Key_Customers_Revenue")
    ws3.append(["Account", "Industry", "Region", "Annual_Contract_USD", "Product_Suite", "Renewal_Quarter"])
    cust_rows = [
        ["Meridian Capital Group", "Financial Services", "North America", 480000, "NovaPulse + NovaShield", "Q3 FY2026"],
        ["Apex Health Systems", "Healthcare", "North America", 390000, "NovaShield + NovaAI", "Q4 FY2026"],
        ["NordicFreight Logistics", "Logistics", "EMEA", 265000, "NovaFlow + NovaPulse", "Q2 FY2026"],
        ["Kestrel Insure PLC", "Insurance", "EMEA", 310000, "NovaPulse + NovaShield", "Q4 FY2026"],
        ["IndusPay Technologies", "Fintech", "APAC", 220000, "NovaFlow + NovaAI", "Q3 FY2026"],
        ["BlueHarbor Energy", "Energy", "North America", 285000, "NovaPulse", "Q1 FY2027"],
    ]
    for row in cust_rows:
        ws3.append(row)
    _style_excel_header(ws3, "8B1E3F")
    _autofit_columns(ws3)

    wb.save(str(path))
    return path


def main() -> None:
    _ensure_data_dir()
    generated = [
        ("Employee", generate_employee_handbook_pdf()),
        ("Employee", generate_it_onboarding_guide_docx()),
        ("HR", generate_hr_compensation_docx()),
        ("HR", generate_hr_employee_directory_xlsx()),
        ("Finance", generate_finance_q4_report_pdf()),
        ("Finance", generate_finance_bonus_xlsx()),
    ]
    print("Generated 6 expanded enterprise sample files:")
    for role, path in generated:
        size_kb = path.stat().st_size / 1024
        print(f"  [{role:<8}] {path.name:<36} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
