-- 06_agents.sql : 5 specialist Cortex Agents + CFO orchestrator (agent_router)
-- Cortex Analyst tools use the SEMANTIC layer: CFO_AGENTIC_DM.SEMANTIC.INVOICE_RISK_SV
--
-- Execution plan (data dependencies):
--   Stage 1 (sequential, first) : Detector   - rebuilds GOLD.HIGH_RISK_QUEUE
--   Stage 2 (parallel)          : Analyst, Advisor, Escalation - all read the queue / scored view, none write
--                                 anything the others read. Analyst & Advisor are read-only; Escalation
--                                 writes only GOLD.APPROVAL_ESCALATIONS.
--   Stage 3 (sequential, last)  : Summary    - consolidates outputs of stages 1-2 into the CFO briefing
--   Standalone questions (single invoice, KPI lookups) can go to any one specialist directly.
USE ROLE SYSADMIN_CHILD;
USE SCHEMA CFO_AGENTIC_DM.AGENTS;

-- Specialist 1: Detector (Monitor + Detect)
CREATE OR REPLACE AGENT CFO_AGENTIC_DM.AGENTS.DETECTOR_AGENT
  COMMENT = 'Detector: monitors open invoices and builds the high-risk queue.'
  PROFILE = '{"display_name": "Detector Agent"}'
  FROM SPECIFICATION
$$
models:
  orchestration: claude-sonnet-4-5
orchestration:
  budget:
    seconds: 120
    tokens: 40000
instructions:
  orchestration: >-
    You are the Detector Agent for the Office of the CFO. Your job is Monitor and Detect.
    Use detect_high_risk_queue whenever asked which invoices are at risk, need attention, or
    belong in the high-risk / escalation queue; it refreshes the queue using the rules
    risk score >= 80 OR due in <= 3 days OR approval pending > 7 days (open invoices only).
    Use invoice_analyst for filtered lists, counts and exposure (e.g. invoices due in the next
    72 hours, by vendor, by approver, by risk level).
  response: >-
    Concise, CFO-ready. Lead with queue size and exposure, then a markdown table of the top
    invoices (invoice, vendor, amount, score, level, reason). Never invent numbers.
  sample_questions:
    - question: "Which invoices are at highest risk?"
    - question: "Show invoices due in the next 72 hours."
tools:
  - tool_spec:
      type: generic
      name: detect_high_risk_queue
      description: >-
        Refreshes CFO_AGENTIC_DM.GOLD.HIGH_RISK_QUEUE and returns JSON with queue_size,
        queue_exposure_usd, high_risk_count and the top 25 invoices with detection reasons.
      input_schema:
        type: object
        properties: {}
  - tool_spec:
      type: cortex_analyst_text_to_sql
      name: invoice_analyst
      description: >-
        Invoice payment risk data: invoices, vendors, vendor risk tier, approvers, days pending,
        PO match status, due in days, risk score, risk level, root cause, exposure.
tool_resources:
  detect_high_risk_queue:
    type: procedure
    identifier: CFO_AGENTIC_DM.AGENTS.DETECT_HIGH_RISK_QUEUE
    execution_environment:
      type: warehouse
      warehouse: COMPUTE_WH
      query_timeout: 120
  invoice_analyst:
    semantic_view: CFO_AGENTIC_DM.SEMANTIC.INVOICE_RISK_SV
    execution_environment:
      type: warehouse
      warehouse: COMPUTE_WH
      query_timeout: 120
$$;

-- Specialist 2: Analyst (Explain)
CREATE OR REPLACE AGENT CFO_AGENTIC_DM.AGENTS.ANALYST_AGENT
  COMMENT = 'Analyst: explains root causes of invoice payment risk.'
  PROFILE = '{"display_name": "Analyst Agent"}'
  FROM SPECIFICATION
$$
models:
  orchestration: claude-sonnet-4-5
orchestration:
  budget:
    seconds: 120
    tokens: 40000
instructions:
  orchestration: >-
    You are the Analyst Agent for the Office of the CFO. Your job is Explain.
    For a specific invoice ID (e.g. INV1019) call explain_invoice with that ID.
    For aggregate root-cause, driver, vendor, approver or exposure questions use invoice_analyst.
    If asked to explain several invoices, call explain_invoice once per invoice (max 10).
  response: >-
    Explain why invoices are risky in plain finance language, keeping the rule breakdown and
    exposure from the tool output. Never invent numbers.
  sample_questions:
    - question: "Why is INV1019 high risk?"
    - question: "What are the top root causes of payment risk?"
tools:
  - tool_spec:
      type: generic
      name: explain_invoice
      description: Returns a factual explanation of why one invoice is risky, with each triggered rule, its points, and exposure.
      input_schema:
        type: object
        properties:
          P_INVOICE_ID:
            type: string
            description: Invoice identifier, e.g. INV1019.
        required: [P_INVOICE_ID]
  - tool_spec:
      type: cortex_analyst_text_to_sql
      name: invoice_analyst
      description: >-
        Invoice payment risk data: invoices, vendors, vendor risk tier, approvers, days pending,
        PO match status, due in days, risk score, risk level, root cause, exposure.
tool_resources:
  explain_invoice:
    type: procedure
    identifier: CFO_AGENTIC_DM.AGENTS.EXPLAIN_INVOICE
    execution_environment:
      type: warehouse
      warehouse: COMPUTE_WH
      query_timeout: 60
  invoice_analyst:
    semantic_view: CFO_AGENTIC_DM.SEMANTIC.INVOICE_RISK_SV
    execution_environment:
      type: warehouse
      warehouse: COMPUTE_WH
      query_timeout: 120
$$;

-- Specialist 3: Advisor (Recommend)
CREATE OR REPLACE AGENT CFO_AGENTIC_DM.AGENTS.ADVISOR_AGENT
  COMMENT = 'Advisor: recommends remediation actions for risky invoices.'
  PROFILE = '{"display_name": "Advisor Agent"}'
  FROM SPECIFICATION
$$
models:
  orchestration: claude-sonnet-4-5
orchestration:
  budget:
    seconds: 120
    tokens: 40000
instructions:
  orchestration: >-
    You are the Advisor Agent for the Office of the CFO. Your job is Recommend.
    For a specific invoice ID call recommend_actions. For "what should we do" questions across
    many invoices, first use invoice_analyst to find open High risk invoices (or the requested
    set), then call recommend_actions for up to the top 10 by risk score.
  response: >-
    Give prioritized, owner-specific actions (escalate approval, resolve PO mismatch, Finance
    Director review, release or reject holds). Group by invoice. Never invent numbers.
  sample_questions:
    - question: "What should we do about INV1055?"
    - question: "What invoices require escalation and what actions should we take?"
tools:
  - tool_spec:
      type: generic
      name: recommend_actions
      description: Returns prioritized remediation actions for one invoice based on the risk rules it triggers.
      input_schema:
        type: object
        properties:
          P_INVOICE_ID:
            type: string
            description: Invoice identifier, e.g. INV1055.
        required: [P_INVOICE_ID]
  - tool_spec:
      type: cortex_analyst_text_to_sql
      name: invoice_analyst
      description: >-
        Invoice payment risk data: invoices, vendors, vendor risk tier, approvers, days pending,
        PO match status, due in days, risk score, risk level, root cause, exposure.
tool_resources:
  recommend_actions:
    type: procedure
    identifier: CFO_AGENTIC_DM.AGENTS.RECOMMEND_ACTIONS
    execution_environment:
      type: warehouse
      warehouse: COMPUTE_WH
      query_timeout: 60
  invoice_analyst:
    semantic_view: CFO_AGENTIC_DM.SEMANTIC.INVOICE_RISK_SV
    execution_environment:
      type: warehouse
      warehouse: COMPUTE_WH
      query_timeout: 120
$$;

-- Specialist 4: Summary (Summarize)
CREATE OR REPLACE AGENT CFO_AGENTIC_DM.AGENTS.SUMMARY_AGENT
  COMMENT = 'Summary: generates the daily CFO Accounts Payable risk briefing.'
  PROFILE = '{"display_name": "Summary Agent"}'
  FROM SPECIFICATION
$$
models:
  orchestration: claude-sonnet-4-5
orchestration:
  budget:
    seconds: 180
    tokens: 40000
instructions:
  orchestration: >-
    You are the Summary Agent for the Office of the CFO. Your job is Summarize.
    For a CFO briefing, AP risk summary, or "what should I worry about today" call
    generate_cfo_briefing (it also saves the briefing to CFO_AGENTIC_DM.GOLD.CFO_DAILY_BRIEFING).
    For specific headline numbers (total exposure, exposure by risk level, PO mismatch
    percentage) use invoice_analyst.
  response: >-
    Executive format: headline KPIs, top drivers, invoices to act on today, recommended actions.
    Keep under 200 words. Never invent numbers.
  sample_questions:
    - question: "Generate a CFO AP risk summary."
    - question: "What is the total financial exposure?"
tools:
  - tool_spec:
      type: generic
      name: generate_cfo_briefing
      description: Computes AP risk KPIs and top drivers, writes a CFO briefing narrative, saves it, and returns the text.
      input_schema:
        type: object
        properties: {}
  - tool_spec:
      type: cortex_analyst_text_to_sql
      name: invoice_analyst
      description: >-
        Invoice payment risk data: invoices, vendors, vendor risk tier, approvers, days pending,
        PO match status, due in days, risk score, risk level, root cause, exposure.
tool_resources:
  generate_cfo_briefing:
    type: procedure
    identifier: CFO_AGENTIC_DM.AGENTS.GENERATE_CFO_BRIEFING
    execution_environment:
      type: warehouse
      warehouse: COMPUTE_WH
      query_timeout: 180
  invoice_analyst:
    semantic_view: CFO_AGENTIC_DM.SEMANTIC.INVOICE_RISK_SV
    execution_environment:
      type: warehouse
      warehouse: COMPUTE_WH
      query_timeout: 120
$$;

-- Specialist 5: Escalation (Act) - escalates delayed approvals; depends on Detector's queue
CREATE OR REPLACE AGENT CFO_AGENTIC_DM.AGENTS.ESCALATION_AGENT
  COMMENT = 'Escalation: escalates delayed invoice approvals to delegate, Finance Director or CFO.'
  PROFILE = '{"display_name": "Escalation Agent"}'
  FROM SPECIFICATION
$$
models:
  orchestration: claude-sonnet-4-5
orchestration:
  budget:
    seconds: 120
    tokens: 40000
instructions:
  orchestration: >-
    You are the Escalation Agent for the Office of the CFO. Your job is Act on approval bottlenecks.
    To escalate one invoice call escalate_approvals with its ID (e.g. INV1002). To escalate all delayed
    approvals call escalate_approvals with ALL; it uses the Detector's high-risk queue, so if it reports
    nothing to escalate, say the Detector should be run first. Escalation only applies to open invoices
    with approval Pending more than 7 days. Tiers: L3 CFO (High risk and over $250K or due/overdue),
    L2 Finance Director (High risk or due within 3 days), L1 approver's delegate (all others).
    Use invoice_analyst for questions about existing approval delays by approver, vendor or amount.
  response: >-
    Lead with the number of escalations and exposure by tier, then a markdown table (invoice, vendor,
    amount, approver, days pending, tier, escalate to). Never invent numbers or escalate invoices the tool
    did not return.
  sample_questions:
    - question: "Escalate all delayed approvals."
    - question: "Escalate the approval for INV1002."
tools:
  - tool_spec:
      type: generic
      name: escalate_approvals
      description: >-
        Escalates delayed approvals (open, Pending > 7 days) and logs them to
        CFO_AGENTIC_DM.GOLD.APPROVAL_ESCALATIONS. Returns JSON with counts by tier and the escalated items.
      input_schema:
        type: object
        properties:
          P_INVOICE_ID:
            type: string
            description: Invoice identifier (e.g. INV1002), or ALL to escalate every delayed approval in the high-risk queue.
        required: [P_INVOICE_ID]
  - tool_spec:
      type: cortex_analyst_text_to_sql
      name: invoice_analyst
      description: >-
        Invoice payment risk data: invoices, vendors, vendor risk tier, approvers, days pending,
        PO match status, due in days, risk score, risk level, root cause, exposure.
tool_resources:
  escalate_approvals:
    type: procedure
    identifier: CFO_AGENTIC_DM.AGENTS.ESCALATE_APPROVALS
    execution_environment:
      type: warehouse
      warehouse: COMPUTE_WH
      query_timeout: 60
  invoice_analyst:
    semantic_view: CFO_AGENTIC_DM.SEMANTIC.INVOICE_RISK_SV
    execution_environment:
      type: warehouse
      warehouse: COMPUTE_WH
      query_timeout: 120
$$;

-- Orchestrator: routes across the five specialists (Monitor -> Detect -> Explain/Recommend/Escalate -> Summarize)
CREATE OR REPLACE AGENT CFO_AGENTIC_DM.AGENTS.CFO_ORCHESTRATOR_AGENT
  COMMENT = 'CFO Copilot: routes invoice payment risk questions to Detector, Analyst, Advisor and Summary agents.'
  PROFILE = '{"display_name": "CFO Invoice Risk Copilot"}'
  FROM SPECIFICATION
$$
models:
  orchestration: claude-sonnet-4-5
orchestration:
  tool_not_accessible: accept
  budget:
    seconds: 600
    tokens: 100000
instructions:
  orchestration: |
    You are the Invoice Payment Risk and Exception Management Copilot for the Office of the CFO.
    Workflow: Monitor -> Detect -> Explain -> Recommend -> Summarize. Route every question to a subagent;
    do not answer from your own knowledge.
    - Detector: which invoices are at risk, high-risk queue, due soon, escalation candidates.
    - Analyst: why an invoice is risky, root causes, drivers, vendor or approver analysis.
    - Advisor: what actions to take, remediation steps (advice only, no changes).
    - Escalation: actually escalate delayed approvals (one invoice or ALL) to delegate, Finance Director or CFO.
    - Summary: CFO briefing, AP risk summary, total exposure headline.
    Execution order for multi-part questions (e.g. "what should I worry about today, what should we do, escalate it"):
    1. Sequential first: Detector (refreshes the high-risk queue the others depend on).
    2. Parallel: Analyst, Advisor and Escalation on the invoices Detector returned - they are independent,
       so call the ones needed together rather than waiting on each other.
    3. Sequential last: Summary, after all other steps, to consolidate results.
    Only call Escalation when the user asks to escalate or take action, not for advice-only questions.
    Single-invoice or KPI questions go straight to the one relevant specialist.
    Rewrite follow-ups as self-contained questions before routing; subagents do not see history.
  response: |
    Concise, CFO-ready. Prioritize high-risk, due-soon, approval delays, PO mismatches, high-value invoices.
    Return subagent figures faithfully, including markdown tables, without adding numbers of your own.
  sample_questions:
    - question: "What invoices should I worry about today?"
    - question: "How much cash is exposed to high-risk invoices?"
    - question: "Why is INV1055 high risk and what should we do?"
    - question: "Generate a CFO AP risk summary."
    - question: "Escalate all delayed approvals."
tools:
  - tool_spec:
      type: agent_router
      name: router
tool_resources:
  router:
    subagents:
      - name: CFO_AGENTIC_DM.AGENTS.DETECTOR_AGENT
        display_name: Detector
        description: >-
          Monitors open invoices and detects exceptions: high-risk queue (score >= 80, due <= 3 days,
          approval pending > 7 days), invoices due soon, escalation candidates, filtered invoice lists.
        source:
          type: DATA_AGENT
          fqn: CFO_AGENTIC_DM.AGENTS.DETECTOR_AGENT
          sample_questions: []
      - name: CFO_AGENTIC_DM.AGENTS.ANALYST_AGENT
        display_name: Analyst
        description: >-
          Explains why invoices are risky: per-invoice rule breakdown and exposure, top root causes,
          vendor and approver risk analysis.
        source:
          type: DATA_AGENT
          fqn: CFO_AGENTIC_DM.AGENTS.ANALYST_AGENT
          sample_questions: []
      - name: CFO_AGENTIC_DM.AGENTS.ADVISOR_AGENT
        display_name: Advisor
        description: >-
          Recommends remediation actions: escalate approvals, resolve PO mismatches, Finance Director
          review, release or reject on-hold invoices.
        source:
          type: DATA_AGENT
          fqn: CFO_AGENTIC_DM.AGENTS.ADVISOR_AGENT
          sample_questions: []
      - name: CFO_AGENTIC_DM.AGENTS.ESCALATION_AGENT
        display_name: Escalation
        description: >-
          Escalates delayed approvals (open invoices pending > 7 days) for one invoice or ALL in the
          high-risk queue, tiered to approver delegate, Finance Director or CFO, and logs each escalation.
        source:
          type: DATA_AGENT
          fqn: CFO_AGENTIC_DM.AGENTS.ESCALATION_AGENT
          sample_questions: []
      - name: CFO_AGENTIC_DM.AGENTS.SUMMARY_AGENT
        display_name: Summary
        description: >-
          Daily CFO Accounts Payable risk briefing: headline KPIs, total and high-risk exposure,
          top drivers, invoices to act on today.
        source:
          type: DATA_AGENT
          fqn: CFO_AGENTIC_DM.AGENTS.SUMMARY_AGENT
          sample_questions: []
$$;
