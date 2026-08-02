export type SystemHealth =
  | "HEALTHY"
  | "UPDATING"
  | "FAILED"
  | "STALE"
  | "NEVER_UPDATED";

export type SyncStatus =
  | "SUCCESS"
  | "RUNNING"
  | "FAILED"
  | "PARTIAL"
  | "SKIPPED"
  | string;

export type DatasetStatusResponse = {
  dataset: string;
  status: SyncStatus;
  last_started_at: string | null;
  last_finished_at: string | null;
  duration_seconds: number | null;
  records_processed: number | null;
  error_message: string | null;
};

export type SystemStatusResponse = {
  status: SystemHealth;
  current_season: number;
  latest_run_id: number | null;
  latest_run_status: SyncStatus | null;
  latest_run_started_at: string | null;
  latest_run_finished_at: string | null;
  last_successful_update_at: string | null;
  age_minutes: number | null;
  stale_after_minutes: number;
  datasets: DatasetStatusResponse[];
};

export type DataSyncRunSummary = {
  id: number;
  season: number;
  status: SyncStatus;
  started_at: string;
  finished_at: string | null;
  duration_seconds: number | null;
  total_steps: number;
  successful_steps: number;
  failed_steps: number;
  error_message: string | null;
};

export type DataSyncStep = {
  id: number;
  run_id: number;
  step_name: string;
  status: SyncStatus;
  started_at: string;
  finished_at: string | null;
  duration_seconds: number | null;
  records_processed: number | null;
  error_message: string | null;
};

export type DataSyncRunDetail = DataSyncRunSummary & {
  steps: DataSyncStep[];
};

export type SyncHistoryResponse = {
  page: number;
  page_size: number;
  total_runs: number;
  total_pages: number;
  runs: DataSyncRunSummary[];
};

export type DatasetDefinition = {
  key: string;
  label: string;
  aliases: string[];
};
