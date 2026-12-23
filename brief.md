# Project Brief: CFO Invoice Payment Risk & Exception Management (Agentic AI MVP)

## What It Is
A Snowflake-native agentic AI app for the Office of the CFO. It watches Accounts Payable (AP), finds risky invoices, explains why they are risky, recommends what to do, and writes a daily executive briefing.

**Agentic flow:** Monitor → Detect → Explain → Recommend → Summarize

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

### Streamlit App (`CFO_AGENTIC_DM.AGENTS.CFO_RISK_APP`)
Runs in Snowflake on the container runtime (Python 3.11, `SYSTEM_COMPUTE_POOL_CPU`, warehouse `COMPUTE_WH`). All pages read live data from the semantic layer (`SEMANTIC.INVOICE_RISK_SV`, via a `SEMANTIC_VIEW()` query returning one row per invoice), cached for 5 minutes. The sidebar has two groups of pages:

**Executive**
- **Board briefing (default page):** headline showing the high-risk share of open exposure, plus an **AI insights** panel (top risk driver, the vendor with the most high-risk exposure, invoices due within 3 days, approval delays).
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
streamlit/                CFO app (deployed with snowflake.yml)
README.md / GUIDE.md / SKILL.md  Overview, build guide, risk rules
```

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
