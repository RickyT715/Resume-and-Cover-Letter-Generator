export type TaskStatus = 'pending' | 'running' | 'completed' | 'failed' | 'skipped';

export type TaskStep =
  | 'generate_resume'
  | 'compile_latex'
  | 'extract_text'
  | 'generate_cover_letter'
  | 'create_cover_pdf';

export interface StepProgress {
  step: TaskStep;
  status: TaskStatus;
  message: string;
  attempt: number;
  started_at?: string;
  completed_at?: string;
}

export interface Task {
  id: string;
  task_number: number;
  job_description: string;
  status: TaskStatus;
  generate_cover_letter: boolean;
  steps: StepProgress[];
  resume_pdf_path?: string;
  cover_letter_pdf_path?: string;
  error_message?: string;
  created_at: string;
  completed_at?: string;
}

export interface ProgressUpdate {
  task_id: string;
  task_number: number;
  step: TaskStep;
  status: TaskStatus;
  message: string;
  attempt: number;
}

export interface WebSocketMessage {
  type: 'progress';
  data: ProgressUpdate;
}
