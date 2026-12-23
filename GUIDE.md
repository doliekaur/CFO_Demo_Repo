# Agentic Data Management MVP
## Invoice Payment Risk & Exception Management Agent
### Snowflake CoCo / Cortex Agent Implementation Guide

## 1. Business Objective

Build an Agentic AI solution for the Office of the CFO that:

- Monitors invoice payment risk
- Detects exceptions automatically
- Explains root causes
- Recommends corrective actions
- Generates executive summaries

Agentic Flow:

Monitor → Detect → Explain → Recommend → Act (Escalate) → Summarize

---

## 2. Solution Architecture

```text
CSV Files
    |
    ▼
BRONZE (raw tables)  ─►  SILVER (clean/rename)  ─►  GOLD (facts & dimensions)
                                                         |
                                                         ▼
                                          SEMANTIC.INVOICE_RISK_SV (Cortex Analyst)
                                                         |
                     Stored-procedure tools ─────────────┤
                                                         ▼
        Detector · Analyst · Advisor · Escalation · Summary  (specialist agents)
                                                         |
                                                         ▼
                          CFO_ORCHESTRATOR_AGENT (agent_router)
                                                         |
                                                         ▼
                       Streamlit CFO App (AI copilot page) + daily task graph
```

---

## 3. Create Snowflake Environment

```sql
CREATE DATABASE CFO_AGENTIC_DM;

CREATE SCHEMA CFO_AGENTIC_DM.RAW;
CREATE SCHEMA CFO_AGENTIC_DM.GOLD;
CREATE SCHEMA CFO_AGENTIC_DM.AGENTS;
```

---

## 4. Load Source Data

Upload the following files into RAW schema:

- ENHANCED_INVOICE_MASTER.csv
- ENHANCED_APPROVAL_WORKFLOW.csv
- ENHANCED_PO_MATCH_STATUS.csv
- ENHANCED_PAYMENT_SCHEDULE.csv
- ENHANCED_VENDOR_MASTER.csv
- AGENT_RISK_OUTPUT.csv

Using Snowsight:

1. Data
2. Add Data
3. Upload Files
4. Auto-create tables

---

## 5. Create Business View

```sql
CREATE OR REPLACE VIEW GOLD.INVOICE_RISK_VW AS
SELECT
    I.INVOICE_ID,
    I.VENDOR_NAME,
    I.AMOUNT_USD,
    I.STATUS,
    A.APPROVER,
    A.DAYS_PENDING,
    P.MATCH_STATUS,
    PS.DUE_IN_DAYS,
    R.RISK_SCORE,
    R.RISK_LEVEL,
    R.ROOT_CAUSE,
    R.RECOMMENDED_ACTION
FROM RAW.ENHANCED_INVOICE_MASTER I
LEFT JOIN RAW.ENHANCED_APPROVAL_WORKFLOW A
ON I.INVOICE_ID = A.INVOICE_ID
LEFT JOIN RAW.ENHANCED_PO_MATCH_STATUS P
ON I.INVOICE_ID = P.INVOICE_ID
LEFT JOIN RAW.ENHANCED_PAYMENT_SCHEDULE PS
ON I.INVOICE_ID = PS.INVOICE_ID
LEFT JOIN RAW.AGENT_RISK_OUTPUT R
ON I.INVOICE_ID = R.INVOICE_ID;
```

---

## 6. Create Semantic Model

Source Object:

```text
GOLD.INVOICE_RISK_VW
```

Business Definitions:

### Invoice
Vendor invoice requiring review and payment.

### Risk Score
Calculated risk indicator representing payment risk.

### Root Cause
Primary reason the invoice is considered risky.

### Recommended Action
Suggested remediation activity.

---

## 7. Cortex Agents (`sql/06_agents.sql`)

The solution uses **6 Cortex Agents** in `CFO_AGENTIC_DM.AGENTS`: five specialists and one orchestrator.
All run on `claude-sonnet-4-5` with warehouse `COMPUTE_WH`. Every specialist has two tools: its own
stored procedure (exact, deterministic figures) and `invoice_analyst`, a Cortex Analyst tool over
`CFO_AGENTIC_DM.SEMANTIC.INVOICE_RISK_SV` for ad-hoc lists, counts and exposure.

| Agent | Display name | Workflow step | Procedure tool | Writes to |
|---|---|---|---|---|
| `CFO_ORCHESTRATOR_AGENT` | CFO Invoice Risk Copilot | Routing | `agent_router` over the 5 specialists | - |
| `DETECTOR_AGENT` | Detector Agent | Monitor + Detect | `DETECT_HIGH_RISK_QUEUE()` | `GOLD.HIGH_RISK_QUEUE` |
| `ANALYST_AGENT` | Analyst Agent | Explain | `EXPLAIN_INVOICE(P_INVOICE_ID)` | read-only |
| `ADVISOR_AGENT` | Advisor Agent | Recommend | `RECOMMEND_ACTIONS(P_INVOICE_ID)` | read-only |
| `ESCALATION_AGENT` | Escalation Agent | Act | `ESCALATE_APPROVALS(P_INVOICE_ID or 'ALL')` | `GOLD.APPROVAL_ESCALATIONS` |
| `SUMMARY_AGENT` | Summary Agent | Summarize | `GENERATE_CFO_BRIEFING()` | `GOLD.CFO_DAILY_BRIEFING` |

### Orchestrator: CFO Invoice Risk Copilot

Used by the Streamlit **AI copilot** page via `SNOWFLAKE.CORTEX.DATA_AGENT_RUN`. It never answers from its
own knowledge; it routes every question to a specialist:

- **Detector** – which invoices are at risk, high-risk queue, due soon, escalation candidates
- **Analyst** – why an invoice is risky, root causes, vendor or approver analysis
- **Advisor** – what actions to take (advice only, no changes)
- **Escalation** – actually escalate delayed approvals; only when the user asks to escalate or act
- **Summary** – CFO briefing, AP risk summary, exposure headline

Follow-up questions are rewritten as self-contained questions before routing, because specialists do not
see chat history. Budget: 600 seconds / 100,000 tokens (specialists: 120 seconds / 40,000 tokens).

---

## 8. Specialist Agents and Tools

### Detector Agent (Monitor + Detect)

Rebuilds the high-risk queue from `GOLD.INVOICE_RISK_SCORED_VW`. An open invoice enters the queue when:

- Risk Score >= 80, OR
- Due In Days <= 3, OR
- Days Pending > 7

Returns JSON: queue size, queue exposure, High-risk count and the top 25 invoices with detection reasons.
Sample questions: *"Which invoices are at highest risk?"*, *"Show invoices due in the next 72 hours."*

### Analyst Agent (Explain)

Explains one invoice's risk rule by rule, with the points each rule adds and exact figures. Example
(live output):

```text
Invoice INV1019 (ServiceNow, vendor tier High) is High risk (score 120, status On Hold) because:
- Approval delayed 10 days (approver Sarah Lee) [+30]
- High value invoice over $250,000 [+20]
- PO mismatch: invoice $349,281 vs PO PO5019 $325,655 (variance $23,626) [+40]
- Invoice is On Hold [+30]
Exposure: $349,281
```

Also answers root-cause, vendor and approver analysis through Cortex Analyst.

### Advisor Agent (Recommend)

Returns remediation steps for each triggered rule (advice only, changes nothing):

| Trigger | Recommended action |
|---|---|
| High risk | Escalate to Finance Director today |
| Approval delay | Chase approver; reassign to delegate if no response in 24h |
| PO mismatch | Confirm variance with procurement and vendor; request credit note or PO amendment |
| Due soon | Confirm payment run or negotiate extension |
| High value | Finance Director review before release |
| On Hold | Identify hold reason with AP; set release-or-reject date |

### Escalation Agent (Act)

Escalates delayed approvals (open invoice, approval Pending > 7 days) for one invoice, or for `ALL`
delayed approvals in the Detector's high-risk queue. Idempotent per invoice per day.

| Tier | Condition | Escalate to |
|---|---|---|
| L3 | High risk AND (amount > $250K OR due/overdue) | CFO |
| L2 | High risk OR due within 3 days | Finance Director |
| L1 | All other delayed approvals | Approver's delegate |

### Summary Agent (Summarize)

Builds the daily CFO briefing. KPIs are computed exactly in SQL (high-risk count and exposure, open
exposure, due within 3 days, approval bottlenecks, top drivers, top 5 invoices); only the narrative is
written by `AI_COMPLETE`, which is told not to invent numbers. Each run is stored in `GOLD.CFO_DAILY_BRIEFING`.

---

## 9. Agent Execution: Sequential vs Parallel

### Agent flow

Same flow as the **Agent flow** tab on the CFO overview page of the Streamlit app.

```mermaid
flowchart LR
    Q([CFO question]) --> O[Orchestrator<br/>CFO copilot]
    O --> D[1. Detector<br/>Monitor + Detect]
    D --> A[2. Analyst<br/>Explain]
    D --> V[2. Advisor<br/>Recommend]
    D --> E[2. Escalation<br/>Act]
    A --> S[3. Summary<br/>Summarize]
    V --> S
    E --> S
```

Plain-text version:

```text
                                         ┌─► 2. Analyst    (Explain)   ─┐
CFO question ─► Orchestrator ─► 1. Detector ─┼─► 2. Advisor    (Recommend) ─┼─► 3. Summary (Summarize)
               (CFO copilot)  (Monitor+Detect)└─► 2. Escalation (Act)       ─┘
                                 sequential          parallel                   sequential
```

Stage 1 runs first (sequential) · Stage 2 agents run in parallel · Stage 3 runs last (sequential).

| Specialist | Handles | Stage |
|---|---|---|
| Detector | Which invoices are at risk, high-risk queue, due soon | 1 · sequential first |
| Analyst | Why an invoice is risky, root causes | 2 · parallel |
| Advisor | What actions to take (advice only) | 2 · parallel |
| Escalation | Escalate delayed approvals (on request) | 2 · parallel |
| Summary | CFO briefing and exposure headline | 3 · sequential last |

### Dependency design

| Stage | Mode | Agents | Reason |
|---|---|---|---|
| 1 | Sequential, first | Detector | Rebuilds `HIGH_RISK_QUEUE`, which the others depend on |
| 2 | Parallel | Analyst, Advisor, Escalation | Independent: none writes anything the others read |
| 3 | Sequential, last | Summary | Consolidates the results of stages 1–2 |

### In the AI copilot (orchestrator)

For multi-part questions (e.g. *"What should I worry about today, what should we do, escalate it"*) the
orchestrator is instructed to call Detector first, then the needed Analyst / Advisor / Escalation agents
together, then Summary last. Single-invoice or KPI questions go straight to one specialist. The app's
**"Agents used"** expander shows which specialists actually handled each answer.

### Daily scheduled pipeline (`sql/07_operations.sql`, 07:00 America/New_York)

```text
DAILY_CFO_RISK_BRIEFING (Detector) ─► DAILY_APPROVAL_ESCALATION (Escalation) ─► DAILY_CFO_SUMMARY (Summary)
```

Deployed and running (all three tasks `started`). The scheduled graph is fully sequential: Escalation is the only task in the parallel stage.
Analyst and Advisor are read-only and on-demand, so they are not scheduled. To add parallel work, create
another child task `AFTER DAILY_CFO_RISK_BRIEFING` and add it to `DAILY_CFO_SUMMARY`'s `AFTER` list.

---

## 10. Recommended Cortex Analyst Questions

1. How much cash is exposed to high-risk invoices?
2. Which vendors contribute the most payment risk?
3. Which invoices need executive escalation?
4. What are the main causes of payment delays?
5. Summarize Accounts Payable risk.
6. Show invoices due in the next 72 hours.
7. Which cost centers have the most approval delays?
8. What percentage of invoices contain PO mismatches?

---

## 11. Streamlit Application

### CFO Dashboard

KPIs:

- Total Open Exposure
- High Risk Exposure
- Invoices Due Within 3 Days
- Approval Bottlenecks

### Risk Command Center

Filters:

- Vendor
- Risk Level
- Cost Center
- Approver

### AI Copilot Page

Sample Prompt:

```text
What invoices should I worry about today?
```

---

## 12. Demo Story

### Current State

Finance teams manually review reports, identify exceptions, and prepare executive summaries.

### Future State

An AI Agent continuously monitors Accounts Payable operations, detects exceptions, explains root causes, recommends actions, and prepares executive briefings.

### MVP Success Metrics

| KPI | Target |
|------|---------|
| Manual Review Effort | -80% |
| Report Preparation Time | <15 Minutes |
| Payment Visibility | Near Real Time |
| Approval Follow-up | Proactive |
| Exception Detection | Automated |

---

## 13. Future Enhancements

Phase 2:
- Cash Flow Forecasting Agent
- Duplicate Invoice Detection Agent
- Month-End Close Agent
- Vendor Risk Scoring

Phase 3:
- Multi-Agent Finance Control Tower
- Autonomous Escalation Workflows
- CFO Executive Copilot
- Predictive Working Capital Optimization
