// 后端 API 数据类型

export type Subject = "chinese" | "math" | "english" | "science";

export interface KP {
  id: number;
  name: string;
  subject: string;
  is_primary?: boolean;
}

export interface Attempt {
  id: number;
  result: "correct" | "partial" | "wrong";
  student_answer: string;
  source: string;
  answered_at: string;
}

export interface TutorMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  created_at: string;
  session_id?: string;
}

export interface Mistake {
  id: number;
  subject: Subject;
  domain: string;
  grade: string;
  source: string;
  occurred_on: string;
  question_text: string;
  question_format: string;
  options: string[];
  images: string[];
  student_answer: string;
  correct_answer: string;
  error_reason: string;
  difficulty: number;
  status: string;
  ai_summary: string;
  created_at: string;
  updated_at: string;
  knowledge_points: KP[];
  explanation: string;
  explanation_mode: string;
  attempts: Attempt[];
  tutor_messages?: TutorMessage[];
}

export interface KPSuggestion {
  name: string;
  is_new: boolean;
  kp_id: number | null;
  confidence: number;
}

export interface ExtractDraft {
  question_text: string;
  options: string[];
  question_format: string;
  student_answer: string;
  correct_answer: string;
  subject: Subject;
  subject_confidence: number;
  domain: string;
  error_reason: string;
  difficulty: number;
  knowledge_points: KPSuggestion[];
  ai_summary: string;
  images: string[];
  mode: string;
}

export interface Meta {
  subjects: Record<string, string>;
  error_reasons: Record<string, string>;
  question_formats: Record<string, string>;
  statuses: Record<string, string>;
  explain_modes: Record<string, string>;
  quiz_origins: Record<string, string>;
  llm: { provider: string; configured: boolean; models: Record<string, string> };
  student: { id: number; name: string; grade: string };
}

export interface WeakPoint {
  kp_id: number;
  name: string;
  score: number;
  mistake_count: number;
  wrong_attempts: number;
  correct_attempts: number;
  last_wrong_at: string | null;
  suggestion: string;
}

export interface WeaknessSubject {
  subject: Subject;
  subject_label: string;
  mistake_count: number;
  weak_points: WeakPoint[];
  weekly: { week_start: string; count: number }[];
  summary: string;
}

export interface WeaknessData {
  days: number;
  generated_at: string;
  subjects: WeaknessSubject[];
}

export interface QuizItem {
  id: number;
  paper_id: number;
  section_id: number;
  order_no: number;
  question_type: string;
  stem: string;
  options: string[];
  answer: string;
  explanation_md: string;
  score: number;
  source_mistake_id: number | null;
  origin: string;
  kp_ids: number[];
  kp_names: string[];
  student_answer: string;
  is_correct: boolean | null;
  ai_score: number | null;
  ai_feedback: string;
}

export interface QuizSection {
  id: number;
  subject: Subject;
  subject_label: string;
  title: string;
  order_no: number;
  score: number;
  items: QuizItem[];
}

export interface QuizPaper {
  id: number;
  title: string;
  week_start: string;
  week_end: string;
  status: string;
  config: Record<string, unknown>;
  total_score: number;
  duration_min: number;
  error_message: string;
  created_at: string;
  item_count: number;
  sections: QuizSection[];
  progress?: { stage?: string; total?: number; done?: number; error?: string };
  attempt?: { id: number; submitted_at: string; total_score: number; ai_feedback: string } | null;
}

export interface QuizListItem {
  id: number;
  title: string;
  status: string;
  week_start: string;
  week_end: string;
  total_score: number;
  duration_min: number;
  created_at: string;
  item_count: number;
  error_message: string;
  attempt: { total_score: number; submitted_at: string } | null;
}

export interface DashboardData {
  student: { id: number; name: string; grade: string };
  date: string;
  total: number;
  this_week: number;
  by_subject: Record<string, number>;
  by_status: Record<string, number>;
  top_weak: {
    subject: Subject;
    subject_label: string;
    kp_id: number;
    name: string;
    score: number;
    mistake_count: number;
  }[];
  recent_mistakes: Mistake[];
  latest_paper: { id: number; title: string; status: string; total_score: number; created_at: string } | null;
  llm_provider: string;
}

export interface KPRow {
  id: number;
  subject: Subject;
  name: string;
  parent_id: number | null;
  is_group: boolean;
  aliases: string[];
  usage_count: number;
}

export interface SubmitResult {
  results: {
    item_id: number;
    order_no: number;
    is_correct: boolean;
    ai_score: number;
    ai_feedback: string;
    correct_answer: string;
    explanation_md: string;
  }[];
  correct_count: number;
  total_score: number;
  full_score: number;
  new_mistakes: number;
  feedback: string;
}
