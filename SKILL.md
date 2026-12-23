# Invoice Payment Risk & Exception Management Agent

## Skill Metadata

| Property | Value |
|-----------|---------|
| Skill Name | Invoice Payment Risk Agent |
| Domain | Office of the CFO |
| Category | Agentic Data Management |
| Version | 1.1 |
| Platform | Snowflake Cortex / CoCo |
| Agent Type | Business Operations Agent |
| Status | MVP |

## Purpose
The Invoice Payment Risk Agent helps Finance proactively identify invoice payment risks, explain root causes, recommend actions, and generate executive summaries.

## Data Sources
CSV files loaded unchanged into `CFO_AGENTIC_DM.BRONZE`:
- ENHANCED_INVOICE_MASTER.csv
- ENHANCED_APPROVAL_WORKFLOW.csv
- ENHANCED_PO_MATCH_STATUS.csv
- ENHANCED_PAYMENT_SCHEDULE.csv
- ENHANCED_VENDOR_MASTER.csv
- AGENT_RISK_OUTPUT.csv

## Data Layers (Medallion)
| Layer | Objects | Role |
|---|---|---|
| BRONZE | `ENHANCED_*`, `AGENT_RISK_OUTPUT` | Raw data as landed |
| SILVER | `INVOICE`, `VENDOR`, `APPROVAL`, `PO_MATCH`, `PAYMENT_SCHEDULE`, `BASELINE_RISK` | Cleaning and renaming |
| GOLD | `FACT_INVOICE`, `FACT_INVOICE_RISK`, `DIM_VENDOR`, `DIM_APPROVER`, `DIM_DATE` | Facts and dimensions; risk rules applied in `FACT_INVOICE_RISK` |
| SEMANTIC | `INVOICE_RISK_SV` | Semantic view queried by the agent, Cortex Analyst and Streamlit app |

## Agent Responsibilities
- Monitor open invoices
- Detect approval delays
- Detect PO mismatches
- Identify high-value invoices
- Calculate payment exposure
- Recommend corrective actions
- Generate CFO briefings

## Risk Rules
Applied live in `CFO_AGENTIC_DM.GOLD.FACT_INVOICE_RISK`:
- Days_Pending > 7 = +30
- Due_In_Days <= 3 = +25
- Amount_USD > 250000 = +20
- Match_Status = Mismatch = +40
- Status = On Hold = +30

## Risk Classification
- Low: 0-39
- Medium: 40-79
- High: 80+

## Supported Questions
- Which invoices are at highest risk?
- What invoices require escalation?
- What is the total financial exposure?
- What are the top root causes?
- Generate a CFO AP risk summary.

## Workflow
Monitor -> Detect -> Explain -> Recommend -> Summarize
