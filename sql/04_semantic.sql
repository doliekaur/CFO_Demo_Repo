-- 04_semantic.sql : SEMANTIC layer - semantic view over GOLD facts & dimensions
-- Source of truth: semantic/invoice_risk_sv.yaml. Paste the YAML between the $$ markers.
-- Consumers: Streamlit app (SEMANTIC_VIEW() query in streamlit/common.py), Cortex Analyst, all specialist agents.
-- ALTER does not support instructions; DROP SEMANTIC VIEW first to apply YAML changes.
USE ROLE SYSADMIN_CHILD;
USE SCHEMA CFO_AGENTIC_DM.SEMANTIC;

DROP SEMANTIC VIEW IF EXISTS CFO_AGENTIC_DM.SEMANTIC.INVOICE_RISK_SV;

-- Validate only (TRUE), then create (FALSE)
CALL SYSTEM$CREATE_SEMANTIC_VIEW_FROM_YAML('CFO_AGENTIC_DM.SEMANTIC', $$<contents of semantic/invoice_risk_sv.yaml>$$, TRUE);
CALL SYSTEM$CREATE_SEMANTIC_VIEW_FROM_YAML('CFO_AGENTIC_DM.SEMANTIC', $$<contents of semantic/invoice_risk_sv.yaml>$$, FALSE);

-- Row-level read used by the Streamlit app (one row per invoice; facts are listed under DIMENSIONS
-- because FACTS cannot be combined with DIMENSIONS in a SEMANTIC_VIEW query)
SELECT * FROM SEMANTIC_VIEW(CFO_AGENTIC_DM.SEMANTIC.INVOICE_RISK_SV
  DIMENSIONS invoices.invoice_id, vendors.vendor_name, vendors.vendor_risk_tier, invoices.amount_usd,
             invoices.status, invoices.is_open, invoices.approver, invoices.approval_status, invoices.days_pending,
             invoices.match_status, invoices.po_number, invoices.po_variance_usd, invoices.due_in_days,
             invoices.due_bucket, invoices.risk_score, invoices.risk_level, invoices.root_cause,
             invoices.recommended_action, invoices.flag_approval_delay, invoices.flag_due_soon,
             invoices.flag_high_value, invoices.flag_po_mismatch, invoices.flag_on_hold);
