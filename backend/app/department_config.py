"""
Vendored copy of DEPARTMENT_CONFIG and CORPORATIONS from the main project's
corporations.py - same reason as corporations_data.py's vendoring (backend/
is deployed as a standalone container with no access to the parent Tkinter
project's files). Drives the Head Office upload form: which document types
(and optional sub-categories) a department can file under.

Keep in sync with ../../corporations.py manually - see that module's own
note about this being a known, accepted tradeoff until this becomes a
shared package.

Note: CORPORATIONS here uses full legal entity names (e.g. "MAXI-WEALTH
PAWNSHOP INC."), NOT the short names used elsewhere in this backend
(corporations_data.py's group1/2/3 sets, e.g. "MAXI-WEALTH") - this is a
genuinely different field on the Tkinter side, used for Head Office's
legal/compliance document filing rather than branch operations.
"""

CORPORATIONS = [
    "NONE",
    "ALEXITE JEWELRY PAWNSHOP INC.",
    "GOLDSTAR ATLANTIC PAWNSHOP INC.",
    "GOOD QUALITY ASSURANCE PAWNSHOP INC.",
    "HOMENEEDS PAWNSHOP INC.",
    "INTER WORLD GEM PAWNSHOP INC.",
    "KRISTAL CLEAR DIAMOND & GOLD PAWNSHOP INC.",
    "MONEYMAX PAWNSHOP INC.",
    "MULTIGAINED PAWNSHOP INC.",
    "PRIMARY MAX PAWNSHOP INC.",
    "PRINCESS CUT JEWELRY AND PAWNSHOP INC.",
    "SAFELOCK PAWNSHOP INC.",
    "SUREPLEDGE PAWNSHOP INC.",
    "UNIWORLD-ASIA PAWNSHOP INC.",
    "YELLOW ENDURANCE PAWNSHOP INC.",
    "ATLANTIC STARGEM PAWNSHOP INC.",
    "GALLIUM GRANITE PAWNSHOP INC.",
    "GOLD BARS PAWNSHOP INC.",
    "GREEN AMBER JEWELRY AND PAWNSHOP INC.",
    "KING-ASIA GROUP PAWNSHOP INC.",
    "KRYPTON KNIGHT PAWNSHOP INC.",
    "MAXI-WEALTH PAWNSHOP INC.",
    "METROGOLD STAR PAWNSHOP INC.",
    "NORTH-WESTERN PACIFIC PAWNSHOP INC.",
    "PACIFIC METROSTAR PAWNSHOP INC.",
    "PUREGOLD KARAT PAWNSHOP INC.",
    "SAN SEBASTIAN SILVER PAWNSHOP INC.",
    "WORLDCREST PAWNSHOP INC.",
    "WORLDGEM PAWNSHOP INC.",
    "ASIAPHIL STAR PAWNSHOP INC.",
    "MAJOREVIM PAWNSHOP INC.",
    "MEGAWORLD DOMESTIC PAWNSHOP INC.",
    "NORTHERN SUNSTAR PAWNSHOP INC.",
    "SAINT BARBARA PRIME PAWNSHOP INC.",
    "SAN RAMON PLATINUM PAWNSHOP INC.",
    "SILVERSTAR JEWELRY PAWNSHOP INC.",
    "GLOBAL RELIANCE MANAGEMENT & HOLDINGS CORP.",
    "EUROPACIFIC MANAGEMENT & HOLDINGS CORP.",
]

DEPARTMENT_CONFIG = {
    "Accounting Department": {
        "icon": "\U0001f9ee",
        "transactions": [
            "BIR 2000 (DST)",
            "BIR 1601C (Compensation)",
            "BIR 0619E (Expanded rent)",
            "Auction Sales Book",
            "ADS for auction",
            "BIR 2551Q (GRT) Rem/Auction/MC",
            "BIR 1601 EQ /Alphalist Data Entry (1601EQ)",
            "BIR 1702Q (Income Tax)",
            "QVVR",
            "Gross Income for Business Permit",
            "BIR 1604C",
            "BIR 1604E/Alphalist Data Entry (1604E)",
            "BIR 2316 (emp ITR)",
            "BIR 1702RT (ITR/FS)",
            "SEC",
            "BSP",
            "BIR",
            "2550Q (Global)",
            "Books of Account",
        ],
        "sub_categories": {
            "Books of Account": ["Journal", "Ledger", "Cash Receipt", "Cash Disbursement"],
        },
    },
    "HR Department": {
        "icon": "\U0001f465",
        "transactions": [
            "Memos",
            "DOLE Notifications / Resolutions",
            "Training Certificates",
            "Last Pay",
            "Training Materials",
            "Organizational Chart",
            "Company Policies",
            "Personal action Notice",
            "NDA",
            "201 FILE",
            "Resignation",
            "Termination",
            "Disciplinary Action / IR",
        ],
        "sub_categories": {},
    },
    "Cash Management A/P Department": {
        "icon": "\U0001f4b0",
        "transactions": [
            "RENTAL",
            "UTILITIES",
            "BIR PAYMENTS",
            "STATUTORY BENEFITS",
            "PALAWAN",
            "PALAWAN PAY",
            "GCASH",
            "INSURANCE",
            "ADS-SUBASTA",
            "SECURITY AGENCY",
            "PEST CONTROL",
            "CONSTRUCTIONS",
            "REPAIRS AND MAINTENANCE",
            "OFFICE SUPPLIES/EQUIPMENT",
            "PROFESSIONAL FEE",
            "PROPERTY TAX AND ASSO DUES",
            "BUSINESS PERMITS",
            "ADVANCES FROM OFFICERS",
            "LAST SALARIES",
            "CASH ADVANCES",
            "LIQUIDATIONS",
            "TRANSPORTATION AND TRAVE",
        ],
        "sub_categories": {
            "UTILITIES": ["ELECTRIC", "WATER", "INTERNET", "GLOBE POSTPAID"],
            "BIR PAYMENTS": ["DST", "EXPANDED", "GRT", "MCIT", "VAT DECLARATION", "ITR"],
            "STATUTORY BENEFITS": ["SSS", "PHILHEALTH", "PAG-IBIG"],
            "INSURANCE": [
                "Sunlife", "Cocolife", "Philcare - HMO", "BDO - house insurance;",
                "Verdana", "BDO - insurance;", "Honda",
            ],
            "ADS-SUBASTA": ["MALAYA", "BALITA"],
            "SECURITY AGENCY": ["Sforce(Guard)", "Itawes(Guard)", "El Tigre(Guard Banyan)"],
            "PEST CONTROL": [
                "Homegurad", "Entom (pest control verdana)", "Pest away (pest control banyan)",
            ],
        },
    },
    "Liaison-Compliance Department": {
        "icon": "\U0001f91d",
        "transactions": [
            "GIS",
            "SEC",
            "COR",
            "BSP",
            "AMLC Certificate",
            "PERMITS",
            "STB",
            "MTPP",
            "Palawan Contract",
            "Compliance Memorandums",
            "Electronic copy of CTR and STR submitted to AMLC",
        ],
        "sub_categories": {},
    },
    "Operation Department": {
        "icon": "\U0001f527",
        "transactions": [
            "LEASE AGREEMENT",
            "GOLD RATE",
            "SECREATARY CERTIFICATE",
            "DIAMON RATE",
            "MC RATE",
            "BRANCH MEMO",
            "DAILY CASH COUNT",
            "INTER DEPARTMENT MEETING",
        ],
        "sub_categories": {},
    },
    "MC Department": {
        "icon": "\U0001f3ed",
        "transactions": [
            "MONTHLY REPORT",
            "MC Trading report with SI from Jayhana",
            "USD",
        ],
        "sub_categories": {},
    },
    "IT Department": {
        "icon": "\U0001f4bb",
        "transactions": [
            "System Manual",
            "System Memo",
            "System Updates",
            "Accounts",
        ],
        "sub_categories": {},
    },
    "Audit Department": {
        "icon": "\U0001f4bb",
        "transactions": [
            "External Audit",
            "Internal Audit",
        ],
        "sub_categories": {
            "External Audit": [
                "IR", "Audit Findings", "Branch Cash Count", "Audit Appraisal-Jewelry",
                "Audit Appraisal-Silver", "Incedent Report", "Rematado Masterlist",
                "Checklist", "Inventory", "Audit Appraisal-Storage", "Sales Audit Findings",
            ],
            "Internal Audit": [
                "Action Plan", "Audit Report", "GAP Analysis", "Turnover of Records",
                "O.A./Fake for Salary Deduction", "Incident Report Penalty/Incentives",
                "Vault Combination Report/Incentives",
            ],
        },
    },
    "Purchasing Department": {
        "icon": "\U0001f4bb",
        "transactions": ["Purchase Order", "Inventory"],
        "sub_categories": {},
    },
    "Executive": {
        "icon": "\U0001f4bb",
        "transactions": [
            "BOD Meetings", "Board Resolutions", "MOA", "SLA",
            "Agreements", "Stock Certificate", "Deed of sale with DST",
        ],
        "sub_categories": {},
    },
    "Cash Management A/R Department": {
        "icon": "\U0001f4bb",
        "transactions": ["Daily Bank Statement"],
        "sub_categories": {
            "Daily Bank Statement": ["BDO", "BPI", "UNION BANK"],
        },
    },
    "BDD Department": {
        "icon": "\U0001f4bb",
        "transactions": [
            "Gcash - Sales Invoice",
            "Sunlife Insurance - Monthly Billing",
            "Other Services Income - Monthly Income",
        ],
        "sub_categories": {},
    },
    "Payroll Department": {
        "icon": "\U0001f4bb",
        "transactions": [
            "SSS", "PAG-IBIG", "PHILHEALTH", "DTR DATABASE", "COR SSS", "PAG-IBIG SSF",
        ],
        "sub_categories": {},
    },
}
