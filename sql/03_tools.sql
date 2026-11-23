-- 03_tools.sql : specialist tools for Detector / Analyst / Advisor / Summary agents
USE ROLE SYSADMIN_CHILD;
USE SCHEMA CFO_AGENTIC_DM.AGENTS;

CREATE TABLE IF NOT EXISTS CFO_AGENTIC_DM.GOLD.HIGH_RISK_QUEUE (
  DETECTED_AT TIMESTAMP_LTZ, INVOICE_ID VARCHAR, VENDOR_NAME VARCHAR, AMOUNT_USD NUMBER(14,2),
  RISK_SCORE NUMBER, RISK_LEVEL VARCHAR, DAYS_PENDING NUMBER, DUE_IN_DAYS NUMBER,
  ROOT_CAUSE VARCHAR, APPROVER VARCHAR, DETECTION_REASON VARCHAR);

CREATE TABLE IF NOT EXISTS CFO_AGENTIC_DM.GOLD.CFO_DAILY_BRIEFING (
  BRIEFING_DATE DATE, GENERATED_AT TIMESTAMP_LTZ, HIGH_RISK_INVOICES NUMBER,
  HIGH_RISK_EXPOSURE_USD NUMBER(16,2), OPEN_EXPOSURE_USD NUMBER(16,2),
  DUE_3D_INVOICES NUMBER, APPROVAL_BOTTLENECKS NUMBER, TOP_DRIVERS VARCHAR, BRIEFING_TEXT VARCHAR);

-- Detector: rebuild the high-risk queue (open invoices with score >= 80 OR due <= 3 days OR pending > 7 days)
CREATE OR REPLACE PROCEDURE CFO_AGENTIC_DM.AGENTS.DETECT_HIGH_RISK_QUEUE()
RETURNS VARCHAR LANGUAGE SQL EXECUTE AS OWNER
AS $$
DECLARE
  result VARCHAR;
  q_size NUMBER;
  q_usd NUMBER;
  q_high NUMBER;
BEGIN
  DELETE FROM CFO_AGENTIC_DM.GOLD.HIGH_RISK_QUEUE;
  INSERT INTO CFO_AGENTIC_DM.GOLD.HIGH_RISK_QUEUE
  SELECT CURRENT_TIMESTAMP(), INVOICE_ID, VENDOR_NAME, AMOUNT_USD, RISK_SCORE, RISK_LEVEL, DAYS_PENDING, DUE_IN_DAYS, ROOT_CAUSE, APPROVER,
         ARRAY_TO_STRING(ARRAY_CONSTRUCT_COMPACT(
           IFF(RISK_SCORE >= 80, 'Risk score ' || RISK_SCORE, NULL),
           IFF(DUE_IN_DAYS <= 3, 'Due in ' || DUE_IN_DAYS || ' days', NULL),
           IFF(DAYS_PENDING > 7, 'Pending approval ' || DAYS_PENDING || ' days', NULL)), '; ')
  FROM CFO_AGENTIC_DM.GOLD.INVOICE_RISK_SCORED_VW
  WHERE IS_OPEN AND (RISK_SCORE >= 80 OR DUE_IN_DAYS <= 3 OR DAYS_PENDING > 7);
  SELECT COUNT(*), SUM(AMOUNT_USD), COUNT_IF(RISK_LEVEL = 'High') INTO :q_size, :q_usd, :q_high FROM CFO_AGENTIC_DM.GOLD.HIGH_RISK_QUEUE;
  SELECT TO_VARCHAR(OBJECT_CONSTRUCT('queue_size', :q_size, 'queue_exposure_usd', :q_usd, 'high_risk_count', :q_high,
           'note', 'Top 25 by risk score shown; full queue in CFO_AGENTIC_DM.GOLD.HIGH_RISK_QUEUE',
           'top_invoices', ARRAY_AGG(OBJECT_CONSTRUCT('invoice_id', INVOICE_ID, 'vendor', VENDOR_NAME, 'amount_usd', AMOUNT_USD,
               'risk_score', RISK_SCORE, 'risk_level', RISK_LEVEL, 'reason', DETECTION_REASON)) WITHIN GROUP (ORDER BY RISK_SCORE DESC, AMOUNT_USD DESC)))
    INTO :result
  FROM (SELECT * FROM CFO_AGENTIC_DM.GOLD.HIGH_RISK_QUEUE ORDER BY RISK_SCORE DESC, AMOUNT_USD DESC LIMIT 25);
  RETURN result;
END;
$$;

-- Analyst: explain why a single invoice is risky (deterministic, exact figures)
CREATE OR REPLACE PROCEDURE CFO_AGENTIC_DM.AGENTS.EXPLAIN_INVOICE(P_INVOICE_ID VARCHAR)
RETURNS VARCHAR LANGUAGE SQL EXECUTE AS OWNER
AS $$
DECLARE
  result VARCHAR;
BEGIN
  SELECT 'Invoice ' || INVOICE_ID || ' (' || VENDOR_NAME || ', vendor tier ' || COALESCE(VENDOR_RISK_TIER, 'n/a')
         || ') is ' || RISK_LEVEL || ' risk (score ' || RISK_SCORE || ', status ' || STATUS || ') because:\n'
         || COALESCE(NULLIF(ARRAY_TO_STRING(ARRAY_CONSTRUCT_COMPACT(
              IFF(FLAG_APPROVAL_DELAY, '- Approval delayed ' || DAYS_PENDING || ' days (approver ' || APPROVER || ') [+30]', NULL),
              IFF(FLAG_DUE_SOON, IFF(DUE_IN_DAYS <= 0, '- Due today or overdue', '- Due in ' || DUE_IN_DAYS || ' days') || ' [+25]', NULL),
              IFF(FLAG_HIGH_VALUE, '- High value invoice over $250,000 [+20]', NULL),
              IFF(FLAG_PO_MISMATCH, '- PO mismatch: invoice $' || TRIM(TO_VARCHAR(INVOICE_AMOUNT, '999,999,990')) || ' vs PO ' || PO_NUMBER
                  || ' $' || TRIM(TO_VARCHAR(PO_AMOUNT, '999,999,990')) || ' (variance $' || TRIM(TO_VARCHAR(PO_VARIANCE_USD, '999,999,990')) || ') [+40]', NULL),
              IFF(FLAG_ON_HOLD, '- Invoice is On Hold [+30]', NULL)), '\n'), ''), '- No risk rules triggered')
         || '\nExposure: $' || TRIM(TO_VARCHAR(AMOUNT_USD, '999,999,990')) || IFF(IS_OPEN, '', ' (already paid)')
    INTO :result
  FROM CFO_AGENTIC_DM.GOLD.INVOICE_RISK_SCORED_VW
  WHERE INVOICE_ID = UPPER(TRIM(:P_INVOICE_ID));
  RETURN COALESCE(result, 'Invoice ' || P_INVOICE_ID || ' not found.');
END;
$$;

-- Advisor: remediation actions per triggered rule
CREATE OR REPLACE PROCEDURE CFO_AGENTIC_DM.AGENTS.RECOMMEND_ACTIONS(P_INVOICE_ID VARCHAR)
RETURNS VARCHAR LANGUAGE SQL EXECUTE AS OWNER
AS $$
DECLARE
  result VARCHAR;
BEGIN
  SELECT 'Recommended actions for ' || INVOICE_ID || ' (' || RISK_LEVEL || ' risk, $' || TRIM(TO_VARCHAR(AMOUNT_USD, '999,999,990')) || '):\n'
         || IFF(NOT IS_OPEN, '- None: invoice already paid',
            COALESCE(NULLIF(ARRAY_TO_STRING(ARRAY_CONSTRUCT_COMPACT(
              IFF(RISK_LEVEL = 'High', '- PRIORITY: escalate to Finance Director today', NULL),
              IFF(FLAG_APPROVAL_DELAY, '- Escalate approval: chase ' || APPROVER || ' (pending ' || DAYS_PENDING || ' days); reassign to delegate if no response in 24h', NULL),
              IFF(FLAG_PO_MISMATCH, '- Resolve PO mismatch on ' || PO_NUMBER || ': confirm variance of $' || TRIM(TO_VARCHAR(PO_VARIANCE_USD, '999,999,990'))
                  || ' with procurement and ' || VENDOR_NAME || '; request credit note or PO amendment', NULL),
              IFF(FLAG_DUE_SOON, '- Payment due in ' || DUE_IN_DAYS || ' days: confirm payment run or negotiate extension to avoid late fees', NULL),
              IFF(FLAG_HIGH_VALUE, '- High value: Finance Director review before release', NULL),
              IFF(FLAG_ON_HOLD, '- On Hold: identify hold reason with AP and set a release-or-reject decision date', NULL)), '\n'), ''),
              '- Monitor: no corrective action required'))
    INTO :result
  FROM CFO_AGENTIC_DM.GOLD.INVOICE_RISK_SCORED_VW
  WHERE INVOICE_ID = UPPER(TRIM(:P_INVOICE_ID));
  RETURN COALESCE(result, 'Invoice ' || P_INVOICE_ID || ' not found.');
END;
$$;

-- Summary: daily CFO briefing (KPIs exact; narrative by AI_COMPLETE) persisted to GOLD.CFO_DAILY_BRIEFING
CREATE OR REPLACE PROCEDURE CFO_AGENTIC_DM.AGENTS.GENERATE_CFO_BRIEFING()
RETURNS VARCHAR LANGUAGE SQL EXECUTE AS OWNER
AS $$
DECLARE
  kpis VARIANT;
  narrative VARCHAR;
BEGIN
  SELECT k INTO :kpis FROM (
    WITH o AS (SELECT * FROM CFO_AGENTIC_DM.GOLD.INVOICE_RISK_SCORED_VW WHERE IS_OPEN),
    d AS (
      SELECT 'Approval Delays' AS driver, COUNT_IF(FLAG_APPROVAL_DELAY) AS n, SUM(IFF(FLAG_APPROVAL_DELAY, AMOUNT_USD, 0)) AS usd FROM o
      UNION ALL SELECT 'PO Mismatches', COUNT_IF(FLAG_PO_MISMATCH), SUM(IFF(FLAG_PO_MISMATCH, AMOUNT_USD, 0)) FROM o
      UNION ALL SELECT 'High-Value Invoices', COUNT_IF(FLAG_HIGH_VALUE), SUM(IFF(FLAG_HIGH_VALUE, AMOUNT_USD, 0)) FROM o
      UNION ALL SELECT 'Due Within 3 Days', COUNT_IF(FLAG_DUE_SOON), SUM(IFF(FLAG_DUE_SOON, AMOUNT_USD, 0)) FROM o
      UNION ALL SELECT 'Invoices On Hold', COUNT_IF(FLAG_ON_HOLD), SUM(IFF(FLAG_ON_HOLD, AMOUNT_USD, 0)) FROM o),
    t AS (SELECT * FROM o WHERE RISK_LEVEL = 'High' ORDER BY RISK_SCORE DESC, AMOUNT_USD DESC LIMIT 5)
    SELECT OBJECT_CONSTRUCT(
      'high_risk_invoices', (SELECT COUNT_IF(RISK_LEVEL = 'High') FROM o),
      'high_risk_exposure_usd', (SELECT SUM(IFF(RISK_LEVEL = 'High', AMOUNT_USD, 0)) FROM o),
      'open_exposure_usd', (SELECT SUM(AMOUNT_USD) FROM o),
      'open_invoices', (SELECT COUNT(*) FROM o),
      'due_3d_invoices', (SELECT COUNT_IF(FLAG_DUE_SOON) FROM o),
      'approval_bottlenecks', (SELECT COUNT_IF(FLAG_APPROVAL_DELAY) FROM o),
      'top_drivers', (SELECT ARRAY_AGG(OBJECT_CONSTRUCT('driver', driver, 'invoices', n, 'exposure_usd', usd)) WITHIN GROUP (ORDER BY n DESC) FROM d),
      'top_high_risk', (SELECT ARRAY_AGG(OBJECT_CONSTRUCT('invoice_id', INVOICE_ID, 'vendor', VENDOR_NAME, 'amount_usd', AMOUNT_USD,
                         'score', RISK_SCORE, 'root_cause', ROOT_CAUSE)) WITHIN GROUP (ORDER BY RISK_SCORE DESC, AMOUNT_USD DESC) FROM t)) AS k
  );

  narrative := AI_COMPLETE('claude-sonnet-4-5',
    'You are the Summary Agent for the Office of the CFO. Write a concise daily Accounts Payable risk briefing '
    || '(max 180 words) using ONLY these figures; do not invent numbers. Format: headline KPIs '
    || '(High Risk Invoices, High Risk Exposure, Total Open Exposure), Top Drivers as a numbered list, '
    || 'Top invoices to act on today, and 2-3 recommended actions. Use $M/$K formatting. Data: ' || TO_VARCHAR(:kpis));

  INSERT INTO CFO_AGENTIC_DM.GOLD.CFO_DAILY_BRIEFING
  SELECT CURRENT_DATE(), CURRENT_TIMESTAMP(), :kpis:high_risk_invoices::NUMBER, :kpis:high_risk_exposure_usd::NUMBER(16,2),
         :kpis:open_exposure_usd::NUMBER(16,2), :kpis:due_3d_invoices::NUMBER, :kpis:approval_bottlenecks::NUMBER,
         TO_VARCHAR(:kpis:top_drivers), :narrative;
  RETURN narrative;
END;
$$;
