-- 06_operations.sql : daily Detector + Summary run (07:00 America/New_York)
USE ROLE SYSADMIN_CHILD;

CREATE OR REPLACE TASK CFO_AGENTIC_DM.AGENTS.DAILY_CFO_RISK_BRIEFING
  WAREHOUSE = COMPUTE_WH
  SCHEDULE = 'USING CRON 0 7 * * * America/New_York'
  COMMENT = 'Daily: refresh high-risk queue (Detector) then generate CFO briefing (Summary)'
AS
BEGIN
  CALL CFO_AGENTIC_DM.AGENTS.DETECT_HIGH_RISK_QUEUE();
  CALL CFO_AGENTIC_DM.AGENTS.GENERATE_CFO_BRIEFING();
END;

ALTER TASK CFO_AGENTIC_DM.AGENTS.DAILY_CFO_RISK_BRIEFING RESUME;

-- Semantic view is created from semantic/invoice_risk_sv.yaml with
-- CALL SYSTEM$CREATE_SEMANTIC_VIEW_FROM_YAML('CFO_AGENTIC_DM.GOLD', $$<yaml>$$, FALSE);
-- (ALTER does not support instructions; DROP SEMANTIC VIEW first to apply YAML changes.)
