-- 07_operations.sql : daily agent pipeline as a task graph (07:00 America/New_York)
--   DAILY_CFO_RISK_BRIEFING (Detector)  ->  DAILY_APPROVAL_ESCALATION (Escalation)  ->  DAILY_CFO_SUMMARY (Summary)
-- Analyst/Advisor are read-only and on-demand, so they are not scheduled. Add further parallel
-- children of the root task here; they run concurrently and Summary should list them in AFTER.
USE ROLE SYSADMIN_CHILD;

-- Suspend existing graph before replacing (root must be suspended to modify children)
ALTER TASK IF EXISTS CFO_AGENTIC_DM.AGENTS.DAILY_CFO_RISK_BRIEFING SUSPEND;

CREATE OR REPLACE TASK CFO_AGENTIC_DM.AGENTS.DAILY_CFO_RISK_BRIEFING
  WAREHOUSE = COMPUTE_WH
  SCHEDULE = 'USING CRON 0 7 * * * America/New_York'
  COMMENT = 'Root (sequential, first): refresh high-risk queue (Detector)'
AS
  CALL CFO_AGENTIC_DM.AGENTS.DETECT_HIGH_RISK_QUEUE();

CREATE OR REPLACE TASK CFO_AGENTIC_DM.AGENTS.DAILY_APPROVAL_ESCALATION
  WAREHOUSE = COMPUTE_WH
  COMMENT = 'Child (parallel stage): escalate delayed approvals from the high-risk queue (Escalation)'
  AFTER CFO_AGENTIC_DM.AGENTS.DAILY_CFO_RISK_BRIEFING
AS
  CALL CFO_AGENTIC_DM.AGENTS.ESCALATE_APPROVALS('ALL');

CREATE OR REPLACE TASK CFO_AGENTIC_DM.AGENTS.DAILY_CFO_SUMMARY
  WAREHOUSE = COMPUTE_WH
  COMMENT = 'Final (sequential, last): generate CFO briefing (Summary)'
  AFTER CFO_AGENTIC_DM.AGENTS.DAILY_APPROVAL_ESCALATION
AS
  CALL CFO_AGENTIC_DM.AGENTS.GENERATE_CFO_BRIEFING();

-- Resume children first, then root
ALTER TASK CFO_AGENTIC_DM.AGENTS.DAILY_CFO_SUMMARY RESUME;
ALTER TASK CFO_AGENTIC_DM.AGENTS.DAILY_APPROVAL_ESCALATION RESUME;
ALTER TASK CFO_AGENTIC_DM.AGENTS.DAILY_CFO_RISK_BRIEFING RESUME;

-- Semantic view CFO_AGENTIC_DM.SEMANTIC.INVOICE_RISK_SV is created in 04_semantic.sql
-- from semantic/invoice_risk_sv.yaml.
