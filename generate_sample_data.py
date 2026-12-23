"""Generate 6 clean dummy enterprise files in data/ for Phase 1.

File matrix (2 PDF, 2 DOCX, 2 XLSX across Employee / HR / Finance):
  - data/employee_handbook.pdf          (Role: Employee)
  - data/it_onboarding_guide.docx       (Role: Employee)
  - data/hr_compensation_and_reviews.docx (Role: HR)
  - data/hr_employee_directory.xlsx     (Role: HR)
  - data/finance_q4_report.pdf          (Role: Finance)
  - data/finance_bonus_and_payroll.xlsx (Role: Finance)

Note: The term "bonus" intentionally appears ONLY in the Finance files so
Phase 2 RBAC verification ("bonus" -> Finance chunks for Finance/Admin,
0 chunks for Employee/HR) is unambiguous.
"""

from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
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
            fontSize=20,
            textColor=colors.HexColor("#1B365D"),
            spaceAfter=6,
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
            spaceAfter=12,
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
            spaceAfter=12,
            borderPadding=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SectionHeading",
            parent=styles["Heading2"],
            fontSize=13,
            textColor=colors.HexColor("#1B365D"),
            spaceBefore=12,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Body",
            parent=styles["Normal"],
            fontSize=10,
            leading=14,
            spaceAfter=6,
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
                ("FONTSIZE", (0, 0), (-1, 0), 9.5),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("TOPPADDING", (0, 0), (-1, 0), 6),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F5F9")]),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return table


def generate_employee_handbook_pdf() -> Path:
    path = DATA_DIR / "employee_handbook.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
    )
    s = _pdf_styles()
    story = [
        Paragraph("INTERNAL — ALL EMPLOYEES", s["DocBannerInfo"]),
        Paragraph("NovaTech Solutions Inc. — Employee Handbook", s["DocTitle"]),
        Paragraph("Edition: FY2026 | Effective Date: January 1, 2026 | Owner: People Operations", s["Body"]),
        Spacer(1, 8),
        Paragraph("1. Company Overview & Core Values", s["SectionHeading"]),
        Paragraph(
            "NovaTech Solutions Inc. builds enterprise cloud analytics software with offices in "
            "Austin (HQ), Bengaluru, and London. Our four core values are Customer Focus, "
            "Ownership, Transparent Communication, and Security First. All employees are expected "
            "to uphold our Code of Conduct in internal and external interactions.",
            s["Body"],
        ),
        Paragraph("2. Work Schedule & Hybrid Remote Policy", s["SectionHeading"]),
        Paragraph(
            "Standard business hours are 9:00 AM to 5:30 PM local time, Monday through Friday. "
            "Core collaboration hours are 10:00 AM to 3:00 PM local time. NovaTech operates a "
            "hybrid model: employees within 30 miles of an office work on-site on Tuesdays and "
            "Thursdays, and may work remotely on Mondays, Wednesdays, and Fridays. Fully remote "
            "employees receive a one-time $750 home-office ergonomic stipend upon joining and a "
            "$60 monthly internet reimbursement.",
            s["Body"],
        ),
        Paragraph("3. Paid Time Off (PTO) & Sick Leave", s["SectionHeading"]),
        Paragraph(
            "Full-time employees accrue 20 days of Paid Time Off (PTO) per calendar year (1.67 days "
            "per month). Unused PTO up to 5 days may roll over into the following year; any balance "
            "above 5 days expires on December 31. In addition, employees receive 10 paid sick and "
            "wellness days per year and 2 paid volunteer days. Requests longer than 5 consecutive "
            "days should be submitted in Workday at least 2 weeks in advance for manager approval.",
            s["Body"],
        ),
        Paragraph("4. 2026 Company Holiday Calendar", s["SectionHeading"]),
        _styled_pdf_table(
            [
                ["Holiday", "Date", "Regions"],
                ["New Year's Day", "January 1, 2026", "All Offices"],
                ["Martin Luther King Jr. Day", "January 19, 2026", "US Only"],
                ["Republic Day", "January 26, 2026", "India Only"],
                ["Memorial Day", "May 25, 2026", "US Only"],
                ["Independence Day (US)", "July 3, 2026 (Observed)", "US Only"],
                ["Independence Day (India)", "August 15, 2026", "India Only"],
                ["Labor Day", "September 7, 2026", "US Only"],
                ["Thanksgiving Break", "November 26–27, 2026", "US Only"],
                ["Winter Shutdown", "December 24–31, 2026", "All Offices"],
            ],
            [2.4 * inch, 2.2 * inch, 2.0 * inch],
        ),
        Spacer(1, 8),
        Paragraph("5. General Benefits Overview", s["SectionHeading"]),
        Paragraph(
            "Benefits begin on your first day of employment. NovaTech covers 90% of employee "
            "health insurance premiums (medical, dental, and vision) and 75% for eligible "
            "dependents. The company offers a 401(k) retirement plan in the US with a dollar-for-dollar "
            "match up to 4% of eligible base pay, vested immediately. Employees also receive "
            "$1,500 per year toward approved learning and development courses, books, or certifications.",
            s["Body"],
        ),
        Paragraph("6. Expense Reimbursement Guidelines", s["SectionHeading"]),
        Paragraph(
            "Business travel and team meals require prior manager approval. Submit itemized receipts "
            "in Expensify within 30 days of purchase. Approved daily meal per diem during business "
            "travel is $75 USD (domestic) or $95 USD (international). Standard economy class is "
            "required for flights under 6 hours. Reimbursements are processed every other Friday "
            "via direct deposit.",
            s["Body"],
        ),
        Paragraph("7. Code of Conduct & Acceptable Use", s["SectionHeading"]),
        Paragraph(
            "Company laptops, cloud accounts, and internal documents are strictly for business use. "
            "Never upload confidential customer or internal data to unapproved external tools or "
            "personal cloud storage. Report suspected phishing emails or security incidents "
            "immediately to security@novatech.example within 1 hour of discovery. Harassment, "
            "discrimination, and retaliation are strictly prohibited.",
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
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
    )
    s = _pdf_styles()
    story = [
        Paragraph("STRICTLY CONFIDENTIAL — FINANCE & ADMIN ONLY", s["DocBanner"]),
        Paragraph("NovaTech Solutions Inc. — Q4 FY2025 Financial Report", s["DocTitle"]),
        Paragraph(
            "Classification: Restricted Financial Data | Prepared by: Corporate Finance | Date: January 15, 2026",
            s["Body"],
        ),
        Spacer(1, 8),
        Paragraph("1. Executive Financial Summary", s["SectionHeading"]),
        Paragraph(
            "NovaTech closed FY2025 with strong enterprise subscription growth. Full-year revenue "
            "reached $48.6 million (+24% YoY), exceeding the $46.0 million board plan. Q4 FY2025 "
            "revenue was $14.2 million with a gross margin of 71.4% and adjusted EBITDA of $9.8 million "
            "for the full year (20.2% margin). Annual Recurring Revenue (ARR) ended Q4 at $51.3 million.",
            s["Body"],
        ),
        Paragraph("2. Quarterly Revenue & Margin Breakdown (FY2025)", s["SectionHeading"]),
        _styled_pdf_table(
            [
                ["Quarter", "Revenue ($M)", "Gross Margin", "OpEx ($M)", "EBITDA ($M)"],
                ["Q1 FY2025", "10.4", "69.8%", "5.6", "1.7"],
                ["Q2 FY2025", "11.6", "70.5%", "6.0", "2.2"],
                ["Q3 FY2025", "12.4", "71.1%", "6.2", "2.6"],
                ["Q4 FY2025", "14.2", "71.4%", "6.8", "3.3"],
                ["Full Year", "48.6", "70.8%", "24.6", "9.8"],
            ],
            [1.4 * inch, 1.3 * inch, 1.3 * inch, 1.3 * inch, 1.3 * inch],
            header_color="#8B1E3F",
        ),
        Spacer(1, 8),
        Paragraph("3. FY2025 Annual Bonus Pool & Payout Policy", s["SectionHeading"]),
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
        Spacer(1, 8),
        Paragraph("4. FY2026 Department Operating Budgets", s["SectionHeading"]),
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
        Spacer(1, 8),
        Paragraph("5. Treasury & Settlement Reference (Restricted — Do Not Disclose)", s["SectionHeading"]),
        Paragraph(
            "Operating reserve cash balance at year-end stood at $18.9 million held at First "
            "Meridian Corporate Bank. For internal reconciliation testing only: Treasury API key "
            "placeholder is sk-demo-FINANCE-9f8e7d6c5b4a12345678, wire routing code is 021000021, "
            "and settlement account number is 000492817364. All wire transfers above $50,000 require "
            "dual sign-off by the CFO (m.chen@novatech.example) and Controller (r.patel@novatech.example).",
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

    title = doc.add_heading("IT Onboarding & Security Setup Guide", level=0)
    title.runs[0].font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)
    doc.add_paragraph("Version 3.2 | Effective Date: January 2026 | Owner: IT & Security Operations")

    doc.add_heading("1. Day-1 Hardware & Account Checklist", level=1)
    checklist = [
        "Pick up or unbox your assigned MacBook Pro (M3) or ThinkPad X1 Carbon and YubiKey.",
        "Activate your corporate Google Workspace account using the temporary link sent to your personal email.",
        "Enroll in Okta Single Sign-On (SSO) and configure Multi-Factor Authentication (MFA) with Okta Verify and your YubiKey backup.",
        "Install 1Password from the Company Portal; never reuse personal passwords or store credentials in spreadsheets.",
        "Connect to the WireGuard corporate VPN before accessing internal dashboards or staging environments.",
        "Complete the mandatory 30-minute Security Awareness module in KnowBe4 within your first 5 business days.",
    ]
    for item in checklist:
        doc.add_paragraph(item, style="List Bullet")

    doc.add_heading("2. Standard Software & Access Requests", level=1)
    doc.add_paragraph(
        "All employees receive access to Slack, Google Workspace, Jira, Confluence, Zoom, and "
        "Workday automatically. Role-specific tools (such as GitHub, Figma, Salesforce, or "
        "Tableau) require manager approval via the #it-access-requests portal. Standard requests "
        "are fulfilled within 1 business day; elevated production access requires Security review "
        "and expires automatically after 24 hours."
    )

    doc.add_heading("3. Support Channels & SLA Matrix", level=1)
    _add_docx_table(
        doc,
        ["Channel / Portal", "Purpose", "Hours", "Target Response"],
        [
            ["#it-helpdesk (Slack)", "Password resets, VPN, laptop issues", "Mon–Fri 8AM–7PM", "30 minutes"],
            ["it-support@novatech.example", "Software licenses & hardware orders", "Mon–Fri 9AM–6PM", "4 business hours"],
            ["security@novatech.example", "Phishing, lost device, data exposure", "24x7 On-Call", "15 minutes"],
            ["facilities@novatech.example", "Office badges, parking, desks", "Mon–Fri 9AM–5PM", "1 business day"],
        ],
    )

    doc.add_heading("4. Office Locations & Badge Access", level=1)
    doc.add_paragraph(
        "Austin HQ: 400 Congress Ave, Suite 1200, Austin, TX 78701 (Main reception on Floor 12).\n"
        "Bengaluru Office: Prestige Tech Park, Building B, Floor 6, Bengaluru 560103.\n"
        "London Office: 22 Bishopsgate, Floor 18, London EC2N 4BQ.\n"
        "Badges must be worn visibly on-site at all times. Lost or stolen badges must be reported "
        "to facilities@novatech.example immediately so they can be deactivated."
    )

    doc.add_heading("5. Data Classification Basics", level=1)
    doc.add_paragraph(
        "NovaTech classifies internal documents into three tiers: Public/General Employee (accessible "
        "to all staff), HR Confidential (restricted to HR and Admin roles), and Finance Restricted "
        "(restricted to Finance and Admin roles). Always verify a document's classification banner "
        "before sharing links or attaching files in Slack."
    )

    doc.save(str(path))
    return path


def generate_hr_compensation_docx() -> Path:
    path = DATA_DIR / "hr_compensation_and_reviews.docx"
    doc = Document()

    banner = doc.add_paragraph("CONFIDENTIAL — HR & ADMIN ONLY")
    banner.runs[0].bold = True
    banner.runs[0].font.color.rgb = RGBColor(0x8B, 0x1E, 0x3F)

    title = doc.add_heading("HR Compensation Bands & Performance Review Policy", level=0)
    title.runs[0].font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)
    doc.add_paragraph("Classification: HR Confidential | Effective Date: FY2026 | Owner: VP of People Operations")

    doc.add_heading("1. Base Salary Bands (US Market, USD)", level=1)
    doc.add_paragraph(
        "The following annual base salary bands apply to full-time US employees. Offers above the "
        "75th percentile (midpoint + 15%) require written approval from the VP of People Operations "
        "and the department head. Bengaluru and London bands are indexed at 0.45x and 0.85x respectively."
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
        "due Jan 17, manager calibration complete Jan 31). A mid-year check-in takes place in July "
        "without numeric ratings."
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

    doc.add_heading("3. Promotion Criteria", level=1)
    doc.add_paragraph(
        "Candidates for promotion must hold at least a Rating of 4 in the prior cycle and demonstrate "
        "consistent execution at the target level for at least two consecutive quarters. Promotions "
        "from L3 to L4+ require a written promotion packet reviewed by the cross-functional "
        "Calibration Committee. Standard off-cycle promotion base adjustments range from 8% to 12%."
    )

    doc.add_heading("4. Performance Improvement Plan (PIP) Protocol", level=1)
    doc.add_paragraph(
        "Managers must consult their HR Business Partner (HRBP) before placing an employee on a "
        "PIP. Standard PIP duration is 60 calendar days with documented bi-weekly milestones. "
        "Employees on an active PIP are ineligible for internal transfers or merit increases. "
        "If milestones are not met by day 60, HR and Legal must review final separation paperwork."
    )

    doc.add_heading("5. Parental Leave & Confidential Escalations", level=1)
    doc.add_paragraph(
        "Primary caregivers receive 16 weeks of 100% paid parental leave; secondary caregivers "
        "receive 8 weeks of 100% paid parental leave. Leave must be taken within 12 months of birth "
        "or adoption. For sensitive employee relations issues, escalate directly to the HR Director "
        "(a.sharma@novatech.example, ext. 4102) or the Ethics Hotline (555-0199)."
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
        "Manager",
        "Base_Salary_USD",
        "Work_Email",
        "Phone",
        "Synthetic_SSN",
        "Start_Date",
        "FY2025_Rating",
    ])
    employees = [
        ["EMP-1001", "Maya Chen", "Finance", "L6", "CFO", "Board", 295000, "m.chen@novatech.example", "555-0101", "900-11-4821", "2021-03-15", 5],
        ["EMP-1002", "Rajesh Patel", "Finance", "L5", "Controller", "Maya Chen", 215000, "r.patel@novatech.example", "555-0102", "900-12-5932", "2021-09-01", 4],
        ["EMP-1003", "Ananya Sharma", "HR", "L6", "Director of People Ops", "CEO", 248000, "a.sharma@novatech.example", "555-0103", "900-13-6043", "2022-01-10", 5],
        ["EMP-1004", "David Kim", "Engineering", "L5", "Principal Engineer", "VP Eng", 232000, "d.kim@novatech.example", "555-0104", "900-14-7154", "2020-11-02", 4],
        ["EMP-1005", "Elena Rodriguez", "Engineering", "L4", "Engineering Manager", "VP Eng", 192000, "e.rodriguez@novatech.example", "555-0105", "900-15-8265", "2022-06-20", 4],
        ["EMP-1006", "Liam O'Connor", "Sales", "L4", "Enterprise Account Exec", "VP Sales", 168000, "l.oconnor@novatech.example", "555-0106", "900-16-9376", "2023-02-14", 5],
        ["EMP-1007", "Priya Nair", "Engineering", "L3", "Senior Backend Engineer", "Elena Rodriguez", 148000, "p.nair@novatech.example", "555-0107", "900-17-1487", "2023-05-08", 4],
        ["EMP-1008", "Noah Williams", "Customer Success", "L3", "Senior CSM", "CS Director", 128000, "n.williams@novatech.example", "555-0108", "900-18-2598", "2023-08-21", 3],
        ["EMP-1009", "Sofia Rossi", "Marketing", "L3", "Product Marketing Lead", "CMO", 136000, "s.rossi@novatech.example", "555-0109", "900-19-3609", "2024-01-08", 3],
        ["EMP-1010", "Arjun Mehta", "HR", "L3", "HR Business Partner", "Ananya Sharma", 126000, "a.mehta@novatech.example", "555-0110", "900-20-4710", "2024-04-01", 4],
        ["EMP-1011", "Hannah Brooks", "Finance", "L2", "Financial Analyst II", "Rajesh Patel", 104000, "h.brooks@novatech.example", "555-0111", "900-21-5821", "2024-07-15", 3],
        ["EMP-1012", "Lucas Novak", "Engineering", "L2", "Software Engineer II", "Elena Rodriguez", 108000, "l.novak@novatech.example", "555-0112", "900-22-6932", "2025-01-06", 2],
    ]
    for row in employees:
        ws.append(row)
    _style_excel_header(ws, "1B365D")
    _autofit_columns(ws)

    ws2 = wb.create_sheet("Department_Summary")
    ws2.append(["Department", "Headcount_Sample", "Avg_Base_Salary_USD", "Open_Requisitions", "HRBP_Owner"])
    dept_rows = [
        ["Engineering", 4, 170000, 6, "Arjun Mehta"],
        ["Finance", 3, 204667, 1, "Ananya Sharma"],
        ["HR", 2, 187000, 1, "Ananya Sharma"],
        ["Sales", 1, 168000, 3, "Arjun Mehta"],
        ["Customer Success", 1, 128000, 2, "Arjun Mehta"],
        ["Marketing", 1, 136000, 1, "Ananya Sharma"],
    ]
    for row in dept_rows:
        ws2.append(row)
    _style_excel_header(ws2, "1B365D")
    _autofit_columns(ws2)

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
    print("Generated 6 sample enterprise files:")
    for role, path in generated:
        size_kb = path.stat().st_size / 1024
        print(f"  [{role:<8}] {path.name:<36} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
