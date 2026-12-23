# Agentic Data Management MVP

## Invoice Payment Risk & Exception Management Agent

### Overview
This MVP demonstrates how Agentic AI can help the Office of the CFO proactively identify invoice payment risks, explain root causes, recommend corrective actions, and generate executive-ready summaries.

## Business Problem
Finance teams spend significant time:
- Reviewing invoices manually
- Investigating approval delays
- Resolving PO mismatches
- Preparing CFO status reports

## Agentic AI Workflow

```text
Monitor → Detect → Explain → Recommend → Act (Escalate) → Summarize
```

## Agents

Six Cortex Agents in `CFO_AGENTIC_DM.AGENTS`: a CFO orchestrator that routes questions to five specialists.
Each specialist pairs a stored-procedure tool (exact figures) with Cortex Analyst over
`SEMANTIC.INVOICE_RISK_SV`.

| Agent | Step | What it does | Tool |
|---|---|---|---|
| `CFO_ORCHESTRATOR_AGENT` | Route | CFO Copilot behind the Streamlit AI copilot page; routes each question to the right specialist(s) | `agent_router` |
| `DETECTOR_AGENT` | Monitor + Detect | Builds the high-risk queue (score ≥ 80, due ≤ 3 days, or approval pending > 7 days) | `DETECT_HIGH_RISK_QUEUE()` |
| `ANALYST_AGENT` | Explain | Rule-by-rule explanation of why an invoice is risky, with exposure | `EXPLAIN_INVOICE(id)` |
| `ADVISOR_AGENT` | Recommend | Remediation steps per triggered rule (advice only) | `RECOMMEND_ACTIONS(id)` |
| `ESCALATION_AGENT` | Act | Escalates delayed approvals to delegate (L1), Finance Director (L2) or CFO (L3) | `ESCALATE_APPROVALS(id or 'ALL')` |
| `SUMMARY_AGENT` | Summarize | Daily CFO briefing: exact KPIs plus AI-written narrative | `GENERATE_CFO_BRIEFING()` |

### Execution order

| Stage | Mode | Agents |
|---|---|---|
| 1 | Sequential (first) | Detector – refreshes the queue the others use |
| 2 | Parallel | Analyst, Advisor, Escalation – independent of each other |
| 3 | Sequential (last) | Summary – consolidates everything |

The daily task graph (07:00 America/New_York) runs **Detector → Escalation → Summary** in sequence;
Analyst and Advisor run on demand from the copilot. See `GUIDE.md` sections 7–9 for full details.

## Solution Components

### Data Sources
- ENHANCED_INVOICE_MASTER.csv
- ENHANCED_APPROVAL_WORKFLOW.csv
- ENHANCED_PO_MATCH_STATUS.csv
- ENHANCED_PAYMENT_SCHEDULE.csv
- ENHANCED_VENDOR_MASTER.csv
- AGENT_RISK_OUTPUT.csv

### Snowflake Components
- Database: CFO_AGENTIC_DM (medallion architecture)
- BRONZE Schema – raw CSV data as landed, with load metadata
- SILVER Schema – cleaned and renamed entities (INVOICE, VENDOR, APPROVAL, PO_MATCH, PAYMENT_SCHEDULE, BASELINE_RISK)
- GOLD Schema – facts and dimensions (FACT_INVOICE, FACT_INVOICE_RISK, DIM_VENDOR, DIM_APPROVER, DIM_DATE) and agent output tables
- SEMANTIC Schema – semantic view INVOICE_RISK_SV feeding the Streamlit app, Cortex Analyst and agents
- AGENTS Schema – tool procedures, Cortex Agents, task graph, Streamlit app
- Cortex Analyst
- Cortex Agents (5 specialists + orchestrator, see **Agents** above)
- Streamlit App

```text
CSV ─► BRONZE ─► SILVER ─► GOLD (facts & dims) ─► SEMANTIC ─► Streamlit / Analyst / Agents
```

## Key Capabilities

### Monitor
Continuously track invoices, approvals, payment schedules, and PO matching status.

### Detect
Identify:
- Approval delays
- PO mismatches
- High-value invoices
- Due-soon invoices
- Duplicate invoice patterns

### Explain
Provide root-cause analysis for every high-risk invoice.

### Recommend
Generate remediation actions such as:
- Escalate approval
- Resolve PO discrepancy
- Review vendor invoice
- Finance manager intervention

### Summarize
Generate CFO-ready risk summaries.

## Sample CFO Questions

- How much cash is exposed to high-risk invoices?
- Which vendors contribute most to payment risk?
- Which invoices require executive escalation?
- What are the main causes of payment delays?
- Summarize Accounts Payable risk.

## Success Metrics

| KPI | Target |
|------|--------|
| Manual Review Effort | 80% Reduction |
| Report Preparation | Under 15 Minutes |
| Payment Visibility | Near Real-Time |
| Exception Detection | Automated |
| Approval Follow-Up | Proactive |

## Demo Story

Current State:
Finance teams manually review reports and react to issues.

Future State:
Agentic AI continuously monitors Accounts Payable operations, predicts risk, recommends actions, and supports CFO decision-making.

## Future Enhancements

Phase 2:
- Cash Flow Forecasting Agent
- Duplicate Invoice Detection Agent
- Vendor Risk Intelligence

Phase 3:
- Multi-Agent Finance Control Tower
- CFO Executive Copilot
- Autonomous Workflow Actions
