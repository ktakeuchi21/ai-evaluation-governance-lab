-- DESIGN SKETCH ONLY: future Delta tables, never executed by the application.
-- Choose an isolated synthetic catalog/schema before adapting this into migrations.
-- UUID fields are strings; TIMESTAMP fields use UTC; payload strings contain JSON.
CREATE TABLE IF NOT EXISTS cases (
  case_id STRING, patient_id STRING, status STRING,
  created_at TIMESTAMP, updated_at TIMESTAMP
) USING DELTA;

CREATE TABLE IF NOT EXISTS agent_runs (
  run_id STRING, case_id STRING, agent_version STRING,
  model_provider STRING, model_name STRING, started_at TIMESTAMP,
  completed_at TIMESTAMP, status STRING
) USING DELTA;

CREATE TABLE IF NOT EXISTS tool_calls (
  tool_call_id STRING, run_id STRING, tool_name STRING,
  arguments STRING, result STRING, started_at TIMESTAMP,
  completed_at TIMESTAMP, success BOOLEAN
) USING DELTA;

CREATE TABLE IF NOT EXISTS evaluation_results (
  evaluation_id STRING, run_id STRING, metric_name STRING,
  metric_value DOUBLE, passed BOOLEAN
) USING DELTA;

CREATE TABLE IF NOT EXISTS model_usage (
  usage_id STRING, run_id STRING, model_provider STRING, model_name STRING,
  input_tokens BIGINT, output_tokens BIGINT, inference_cost DECIMAL(18,8),
  currency STRING, pricing_version STRING, recorded_at TIMESTAMP
) USING DELTA;
