# Invoice Payment Risk & Exception Management Agent

## Skill Metadata

| Property | Value |
|-----------|---------|
| Skill Name | Invoice Payment Risk Agent |
| Domain | Office of the CFO |
| Category | Agentic Data Management |
| Version | 1.0 |
| Platform | Snowflake Cortex / CoCo |
| Agent Type | Business Operations Agent |
| Status | MVP |

## Purpose
The Invoice Payment Risk Agent helps Finance proactively identify invoice payment risks, explain root causes, recommend actions, and generate executive summaries.

## Data Sources
- .\\Data Sources\\ENHANCED_INVOICE_MASTER.csv
- .\\Data Sources\\ENHANCED_APPROVAL_WORKFLOW.csv
- .\\Data Sources\\ENHANCED_PO_MATCH_STATUS.csv
- .\\Data Sources\\ENHANCED_PAYMENT_SCHEDULE.csv
- .\\Data Sources\\ENHANCED_VENDOR_MASTER.csv
- .\\Data Sources\\AGENT_RISK_OUTPUT.csv

## Agent Responsibilities
- Monitor open invoices
- Detect approval delays
- Detect PO mismatches
- Identify high-value invoices
- Calculate payment exposure
- Recommend corrective actions
- Generate CFO briefings

## Risk Rules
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
