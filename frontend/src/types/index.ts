export type JobStatus = "pending" | "processing" | "done" | "error";

export interface Job {
  id: string;
  filename: string;
  file_type: string;
  status: JobStatus;
  pii_count: number;
  created_at: string;
  processed_at?: string;
  error_message?: string;
}
