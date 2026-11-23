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

Monitor → Detect → Explain → Recommend → Summarize

---

## 2. Solution Architecture

```text
CSV Files
    |
    ▼
Snowflake Tables
    |
    ▼
Business View
    |
    ▼
Semantic Model
    |
    ▼
Cortex Analyst
    |
    ▼
Invoice Risk Agent
    |
    ▼
CFO Copilot Interface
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

## 7. Create Cortex Agent

### Agent Name

```text
Invoice Payment Risk Agent
```

### System Prompt

```text
You are an Invoice Payment Risk and Exception Management Agent supporting the Office of the CFO.

Responsibilities:
1. Monitor invoice risk.
2. Identify exceptions.
3. Explain root causes.
4. Quantify exposure.
5. Recommend actions.
6. Generate executive summaries.

Prioritize:
- High-risk invoices
- Due-soon invoices
- Approval delays
- PO mismatches
- High-value invoices

Provide concise CFO-ready responses.
```

---

## 8. Agent Tools

### Tool 1: Invoice Lookup

```sql
SELECT *
FROM GOLD.INVOICE_RISK_VW;
```

### Tool 2: Exposure Analysis

```sql
SELECT
RISK_LEVEL,
SUM(AMOUNT_USD) AS EXPOSURE
FROM GOLD.INVOICE_RISK_VW
GROUP BY 1;
```

### Tool 3: Root Cause Analysis

```sql
SELECT
ROOT_CAUSE,
COUNT(*) AS TOTAL
FROM GOLD.INVOICE_RISK_VW
GROUP BY 1;
```

---

## 9. Agentic Workflow

### Detector Agent

Rules:

- Risk Score > 80
- Due In Days <= 3
- Days Pending > 7

Output:

High Risk Queue

### Analyst Agent

Explain why invoices are risky.

Example:

```text
Invoice INV1005 is high risk because:
- Approval delayed 15 days
- PO mismatch
- Due today
Exposure: $325,000
```

### Advisor Agent

Generate remediation actions.

Examples:

- Escalate approval
- Resolve PO mismatch
- Finance director review

### Summary Agent

Daily CFO briefing.

Example:

```text
High Risk Invoices: 12
Total Exposure: $2.8M
Top Drivers:
1. Approval Delays
2. PO Mismatches
3. High-Value Invoices
```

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
