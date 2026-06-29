-- Extensions
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Table: agent_runs
CREATE TABLE agent_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  prompt TEXT NOT NULL,
  final_response TEXT,
  status TEXT NOT NULL DEFAULT 'running'
    CHECK (status IN ('running', 'success', 'error', 'deleted')),
  eval_score FLOAT CHECK (eval_score >= 0 AND eval_score <= 10),
  total_tokens INTEGER DEFAULT 0,
  total_cost FLOAT DEFAULT 0.0,
  duration_ms INTEGER,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Table: trace_events
CREATE TABLE trace_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id UUID NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
  step_number INTEGER NOT NULL,
  tool_name TEXT NOT NULL,
  input_payload JSONB NOT NULL DEFAULT '{}',
  output_payload JSONB,
  latency_ms INTEGER NOT NULL,
  tokens_in INTEGER DEFAULT 0,
  tokens_out INTEGER DEFAULT 0,
  cost_usd FLOAT DEFAULT 0.0,
  error TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes
CREATE INDEX idx_agent_runs_user_id ON agent_runs(user_id);
CREATE INDEX idx_agent_runs_session_id ON agent_runs(session_id);
CREATE INDEX idx_agent_runs_status ON agent_runs(status);
CREATE INDEX idx_agent_runs_created_at_desc ON agent_runs(created_at DESC);
CREATE INDEX idx_trace_events_run_id ON trace_events(run_id);
CREATE INDEX idx_trace_events_tool_name ON trace_events(tool_name);
CREATE INDEX idx_trace_events_created_at_desc ON trace_events(created_at DESC);

-- Auto update trigger
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_agent_runs_updated_at
BEFORE UPDATE ON agent_runs
FOR EACH ROW
EXECUTE FUNCTION update_updated_at_column();

-- Row level security
ALTER TABLE agent_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE trace_events ENABLE ROW LEVEL SECURITY;

CREATE POLICY "allow_all" ON agent_runs FOR ALL USING (true);
CREATE POLICY "allow_all" ON trace_events FOR ALL USING (true);

-- Sample data: agent_runs
INSERT INTO agent_runs (
  id,
  session_id,
  user_id,
  prompt,
  final_response,
  status,
  eval_score,
  total_tokens,
  total_cost,
  duration_ms,
  created_at,
  updated_at
) VALUES
(
  '11111111-1111-4111-8111-111111111111',
  'session_001',
  'user_001',
  'Search for latest AI news and summarize it',
  'Here is a concise summary of the latest AI news across model releases, regulation, and enterprise adoption.',
  'success',
  8.2,
  1842,
  0.0092,
  3200,
  NOW() - INTERVAL '2 days',
  NOW() - INTERVAL '2 days'
),
(
  '22222222-2222-4222-8222-222222222222',
  'session_002',
  'user_001',
  'Read my calendar for tomorrow and email my manager the schedule',
  'Your calendar was reviewed and the schedule email was sent to your manager.',
  'success',
  7.5,
  2310,
  0.0116,
  5100,
  NOW() - INTERVAL '1 day',
  NOW() - INTERVAL '1 day'
),
(
  '33333333-3333-4333-8333-333333333333',
  'session_003',
  'user_002',
  'Find the top 5 Python libraries for data visualization',
  NULL,
  'error',
  NULL,
  890,
  0.0045,
  1800,
  NOW(),
  NOW()
);

-- Sample data: trace_events
INSERT INTO trace_events (
  run_id,
  step_number,
  tool_name,
  input_payload,
  output_payload,
  latency_ms,
  tokens_in,
  tokens_out,
  cost_usd,
  error,
  created_at
) VALUES
(
  '11111111-1111-4111-8111-111111111111',
  1,
  'web_search',
  '{"query": "latest AI news today", "max_results": 5}'::jsonb,
  '{"results_found": 5, "sources": ["technology news", "research lab blog", "industry report"]}'::jsonb,
  830,
  320,
  460,
  0.0039,
  NULL,
  NOW() - INTERVAL '2 days'
),
(
  '11111111-1111-4111-8111-111111111111',
  2,
  'summarize',
  '{"format": "bullet_summary", "audience": "general"}'::jsonb,
  '{"summary_length": "short", "topics": ["model releases", "AI policy", "enterprise adoption"]}'::jsonb,
  640,
  590,
  472,
  0.0053,
  NULL,
  NOW() - INTERVAL '2 days' + INTERVAL '5 seconds'
),
(
  '22222222-2222-4222-8222-222222222222',
  1,
  'read_calendar',
  '{"date": "tomorrow", "calendar": "primary"}'::jsonb,
  '{"events_found": 4, "busy_blocks": 3}'::jsonb,
  720,
  280,
  360,
  0.0032,
  NULL,
  NOW() - INTERVAL '1 day'
),
(
  '22222222-2222-4222-8222-222222222222',
  2,
  'send_email',
  '{"recipient": "manager@example.com", "subject": "Tomorrow schedule"}'::jsonb,
  '{"sent": true, "message_id": "msg_9f42a7"}'::jsonb,
  1150,
  910,
  760,
  0.0084,
  NULL,
  NOW() - INTERVAL '1 day' + INTERVAL '8 seconds'
),
(
  '33333333-3333-4333-8333-333333333333',
  1,
  'web_search',
  '{"query": "top Python data visualization libraries", "max_results": 5}'::jsonb,
  '{"results_found": 5, "libraries": ["Matplotlib", "Seaborn", "Plotly", "Bokeh", "Altair"]}'::jsonb,
  540,
  260,
  310,
  0.0028,
  NULL,
  NOW()
),
(
  '33333333-3333-4333-8333-333333333333',
  2,
  'fetch_package_stats',
  '{"libraries": ["Matplotlib", "Seaborn", "Plotly", "Bokeh", "Altair"], "metric": "monthly_downloads"}'::jsonb,
  NULL,
  1180,
  210,
  110,
  0.0017,
  'Package statistics provider timed out after 1000ms',
  NOW() + INTERVAL '4 seconds'
);
