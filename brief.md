# Project Brief: CFO Invoice Payment Risk & Exception Management (Agentic AI MVP)

## What It Is
A Snowflake-native agentic AI app for the Office of the CFO. It watches Accounts Payable (AP), finds risky invoices, explains why they are risky, recommends what to do, escalates stuck approvals, and writes a daily executive briefing.

**Agentic flow:** Monitor → Detect → Explain → Recommend → Act (Escalate) → Summarize

## Use Case

### The Problem
AP and finance teams spend a lot of time:
- Reviewing invoices by hand to find exceptions
- Chasing approvals that are stuck
- Investigating mismatches between purchase orders (POs) and invoices
- Building CFO status reports by hand, often after issues have already hurt cash or vendor relationships

### The Solution
Specialist AI agents in Snowflake check invoices against business rules and answer CFO questions in plain English using governed data. Examples:
- *"What invoices should I worry about today?"*
- *"How much cash is exposed to high-risk invoices?"*
- *"Why is INV1019 high risk and what should we do?"*
- *"Which vendors contribute the most payment risk?"*

### Who Uses It
| Persona | Value |
|---|---|
| CFO / Finance Director | Daily briefing, exposure KPIs, escalation list |
| AP Manager | Prioritized exception queue, root causes, next actions |
| Approvers | Proactive follow-up on delayed approvals |

## Risk Scoring Rules
Scores are recalculated live in `GOLD.FACT_INVOICE_RISK` (exposed to tools via `GOLD.INVOICE_RISK_SCORED_VW` and to the app/agents via `SEMANTIC.INVOICE_RISK_SV`):

| Rule | Condition | Points |
|---|---|---|
| Approval Delay | Days pending > 7 | +30 |
| Payment Due Soon | Due in ≤ 3 days | +25 |
| High Value | Amount > $250,000 | +20 |
| PO Mismatch | Match status = Mismatch | +40 |
| On Hold | Status = On Hold | +30 |

**Risk level:** High ≥ 80, Medium ≥ 40, Low < 40.
**Actions:** High → escalate to the Finance Director immediately. Medium → review within 48 hours. Low → monitor.

**High-risk queue:** open invoices where score ≥ 80, OR due in ≤ 3 days, OR pending approval > 7 days.

## Agents and Flow
Six Cortex Agents in `CFO_AGENTIC_DM.AGENTS`: a CFO orchestrator and five specialists. Each specialist calls its own stored procedure (exact figures) and Cortex Analyst over `SEMANTIC.INVOICE_RISK_SV`.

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

| Agent | Step | What it does | Tool | Output |
|---|---|---|---|---|
| `CFO_ORCHESTRATOR_AGENT` | Route | Routes each copilot question to the right specialist(s) | `agent_router` | Answer in the app |
| `DETECTOR_AGENT` | 1 · sequential first | Builds the high-risk queue | `DETECT_HIGH_RISK_QUEUE()` | `GOLD.HIGH_RISK_QUEUE` |
| `ANALYST_AGENT` | 2 · parallel | Rule-by-rule explanation of an invoice's risk | `EXPLAIN_INVOICE(id)` | Read-only |
| `ADVISOR_AGENT` | 2 · parallel | Remediation steps per triggered rule (advice only) | `RECOMMEND_ACTIONS(id)` | Read-only |
| `ESCALATION_AGENT` | 2 · parallel | Escalates delayed approvals: L1 delegate, L2 Finance Director, L3 CFO | `ESCALATE_APPROVALS(id or 'ALL')` | `GOLD.APPROVAL_ESCALATIONS` |
| `SUMMARY_AGENT` | 3 · sequential last | Daily CFO briefing (exact KPIs + AI narrative) | `GENERATE_CFO_BRIEFING()` | `GOLD.CFO_DAILY_BRIEFING` |

**Daily schedule (deployed, 07:00 America/New_York):** `DAILY_CFO_RISK_BRIEFING` (Detector) → `DAILY_APPROVAL_ESCALATION` (Escalation) → `DAILY_CFO_SUMMARY` (Summary). Analyst and Advisor run on demand.

## Architecture (Medallion)
```text
CSV files ──► BRONZE (raw, as landed + load metadata)
                 │
                 ▼
              SILVER (cleaned, standardized, renamed; one row per key)
                 │
                 ▼
              GOLD   (DIM_VENDOR, DIM_APPROVER, DIM_DATE, FACT_INVOICE, FACT_INVOICE_RISK)
                 │
                 ▼
              SEMANTIC (INVOICE_RISK_SV) ──► Cortex Analyst ──► Streamlit CFO App
                 │
   Stored-procedure tools ──► 5 Specialist Agents ──► CFO Orchestrator Agent
                 │
   Daily Task graph (7:00 AM ET) ──► GOLD agent output tables
```

| Layer | Purpose | Rules |
|---|---|---|
| BRONZE | Raw source data exactly as in the CSVs | No transformation; adds `_SOURCE_FILE`, `_LOADED_AT` |
| SILVER | Clean and rename | Trim text, upper-case keys, dedupe by key (latest load wins), drop `ENHANCED_` prefix |
| GOLD | Business model | Star schema: dimensions + invoice fact + rule-based risk fact; agent output tables |
| SEMANTIC | Consumption | Semantic view feeding the Streamlit app, Cortex Analyst and agents |

### Snowflake Objects (`CFO_AGENTIC_DM`)
| Layer | Object | Purpose |
|---|---|---|
| BRONZE | `ENHANCED_INVOICE_MASTER`, `ENHANCED_APPROVAL_WORKFLOW`, `ENHANCED_PO_MATCH_STATUS`, `ENHANCED_PAYMENT_SCHEDULE`, `ENHANCED_VENDOR_MASTER`, `AGENT_RISK_OUTPUT`, `SRC_STAGE`, `CSV_FF` | Source data loaded from CSVs |
| SILVER | `INVOICE`, `VENDOR`, `APPROVAL`, `PO_MATCH`, `PAYMENT_SCHEDULE`, `BASELINE_RISK` | Cleaned, renamed entities |
| GOLD | `DIM_VENDOR`, `DIM_APPROVER`, `DIM_DATE` | Dimensions |
| GOLD | `FACT_INVOICE` | One row per invoice: approvals, PO match, payment schedule, measures |
| GOLD | `FACT_INVOICE_RISK` | Live rule-based scoring, flags, root cause, action, due bucket |
| GOLD | `INVOICE_RISK_VW`, `INVOICE_RISK_SCORED_VW` | Flattened fact + vendor views used by the tool procedures |
| GOLD | `HIGH_RISK_QUEUE`, `CFO_DAILY_BRIEFING`, `APPROVAL_ESCALATIONS` | Agent output tables |
| SEMANTIC | `INVOICE_RISK_SV` | Semantic view (INVOICES fact + VENDORS dimension) for the app, Cortex Analyst and agents |
| AGENTS | `DETECT_HIGH_RISK_QUEUE()` | Detector tool: rebuilds the risk queue |
| AGENTS | `EXPLAIN_INVOICE(id)` | Analyst tool: explains one invoice's risk using exact figures |
| AGENTS | `RECOMMEND_ACTIONS(id)` | Advisor tool: returns remediation steps |
| AGENTS | `GENERATE_CFO_BRIEFING()` | Summary tool: writes the daily briefing |
| AGENTS | `ESCALATE_APPROVALS(id)` | Escalation tool: escalates delayed approvals |
| AGENTS | `DETECTOR_AGENT`, `ANALYST_AGENT`, `ADVISOR_AGENT`, `ESCALATION_AGENT`, `SUMMARY_AGENT` | Specialist Cortex Agents |
| AGENTS | `CFO_ORCHESTRATOR_AGENT` | Routes each question to the right specialist |
| AGENTS | `DAILY_CFO_RISK_BRIEFING` → `DAILY_APPROVAL_ESCALATION` → `DAILY_CFO_SUMMARY` (task graph) | Runs Detector, Escalation and Summary daily at 07:00 America/New_York |
| AGENTS | `CFO_RISK_APP` (Streamlit) | CFO user interface |
| BOOTCAMP | `BOOTCAMP_CFO_USE_CASE` (Streamlit) | Bootcamp CFO app: CFO overview with per-agent tabs |

### Streamlit App (`CFO_AGENTIC_DM.AGENTS.CFO_RISK_APP`)
Runs in Snowflake on the container runtime (Python 3.11, `SYSTEM_COMPUTE_POOL_CPU`, warehouse `COMPUTE_WH`). All pages read live data from the semantic layer (`SEMANTIC.INVOICE_RISK_SV`, via a `SEMANTIC_VIEW()` query returning one row per invoice), cached for 5 minutes. The sidebar has two groups of pages:

**Executive**
- **Board briefing (default page):** tabs for **Overview** plus one per agent (**Orchestrator, Detector, Analyst, Advisor, Escalation, Summary**). The Overview tab holds the original briefing:
  - Headline showing the high-risk share of open exposure, plus an **AI insights** panel (top risk driver, the vendor with the most high-risk exposure, invoices due within 3 days, approval delays)
  - KPI tiles: Total Open Exposure, High Risk Exposure, Due Within 3 Days, Approval Bottlenecks
  - Charts and tables: exposure by risk level, risk drivers with exposure bars, the "escalate these first" list of high-risk invoices, and high-risk exposure by vendor
- **Risk command center:** filters for vendor, risk level (pills, default High and Medium), vendor risk tier, approver, and an open-only toggle.
  - AI insights panel: the riskiest invoice in the current view and the approver causing the biggest bottleneck
  - KPI tiles: Invoices, Exposure, Average Risk Score
  - Tables: the full invoice list (with root cause and recommended action) and approval delays by approver

**Intelligence**
- **AI copilot:** chat interface over `CFO_ORCHESTRATOR_AGENT`, called through `SNOWFLAKE.CORTEX.DATA_AGENT_RUN`, with the full conversation history sent on each call.
  - The orchestrator routes each question to the Detector, Analyst, Advisor, Escalation or Summary agent
  - Includes sample-prompt buttons and a "Clear chat" button
  - An **"Agents used"** expander shows which specialist agents handled each answer and the question each one was given

### Bootcamp App (`CFO_AGENTIC_DM.BOOTCAMP.BOOTCAMP_CFO_USE_CASE`)
The **CFO overview** page has one tab per agent showing its role, tool and latest result:

| Tab | Shows | Action button |
|---|---|---|
| Overview | Open exposure KPIs, exposure by risk level, risk drivers, top 10 invoices | – |
| Agent flow | Flow diagram (as above), stage table, last assistant routing | – |
| Detector | High-risk queue size, exposure, last run, flagged invoices with reasons | Run Detector now (rebuilds queue) |
| Analyst | Rule-by-rule explanation for a chosen invoice; root causes | Explain (read-only) |
| Advisor | Remediation steps for a chosen invoice; actions by exposure | Recommend actions (read-only) |
| Escalation | Escalations by tier (L1/L2/L3) and escalated invoices | Escalate all delayed approvals (writes log) |
| Summary | Latest briefing KPIs, narrative, top drivers, history | Generate briefing now (AI call, writes row) |

Other pages: Invoice explorer, Vendors & approvers, CFO assistant (orchestrator chat), Agent efficiency.

## Repository Layout
```text
*.csv                     Source sample data
sql/01_bronze.sql         Database, schemas, BRONZE stage/tables and CSV load
sql/02_silver.sql         SILVER cleaned/renamed views
sql/03_gold.sql           GOLD dimensions, facts, risk scoring, consumption views
sql/04_semantic.sql       SEMANTIC view creation (from semantic/invoice_risk_sv.yaml)
sql/05_tools.sql          Agent tool procedures and output tables
sql/06_agents.sql         Specialist and orchestrator agents
sql/07_operations.sql     Scheduled daily task graph
semantic/invoice_risk_sv.yaml   Semantic view definition
streamlit/                CFO_RISK_APP (deployed with snowflake.yml)
bootcamp_cfo_use_case/    Bootcamp CFO app with per-agent tabs (deployed with snowflake.yml)
README.md / GUIDE.md / SKILL.md  Overview, build guide, risk rules
AGENTS.md                 Rules for AI coding agents (PR workflow)
.github/pull_request_template.md  PR checklist
```

## Change Management
Every change (data, SQL, semantic view, apps, docs) goes on a branch and is raised as a GitHub pull request against `main`. A human reviews, approves and merges; AI agents never approve or merge their own PRs (see `AGENTS.md`). Each PR states the Snowflake objects affected, deployment status and a result check.

## Success Metrics (MVP Targets)
| KPI | Target |
|---|---|
| Manual review effort | 80% reduction |
| Report preparation | Under 15 minutes |
| Payment visibility | Near real time |
| Exception detection | Automated |
| Approval follow-up | Proactive |

## Roadmap
- **Phase 2:** Cash flow forecasting, duplicate invoice detection, month-end close agent, vendor risk scoring
- **Phase 3:** Multi-agent finance control tower, autonomous escalation workflows, predictive working-capital optimization
