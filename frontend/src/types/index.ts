import { CambridgeExam, CambridgeCriterionKey } from './cambridgeCriteria';
export * from './cambridgeCriteria';

export type UserRole = 'superadmin' | 'admin' | 'teacher' | 'student' | 'parent';

export type CEFRLevel = 'A1' | 'A2' | 'B1' | 'B2' | 'C1' | 'C2';

export type WritingType = 
  | 'Essay' 
  | 'Email' 
  | 'Article' 
  | 'Story' 
  | 'Review' 
  | 'Report' 
  | 'Proposal'
  | 'Formal Letter'
  | 'Informal Letter'
  | 'Other';

export type CalibratedPromptMode = 
  | 'b2_essay'
  | 'b2_review'
  | 'b2_formal_letter'
  | 'b2_informal_letter'
  | 'b2_story'
  | 'b2_article'
  | 'c1_essay'
  | 'c1_report'
  | 'c1_proposal'
  | 'c1_review'
  | 'c1_formal_letter'
  | 'c1_informal_letter';

export type SubmissionStatus = 
  | 'SUBMITTED' 
  | 'PROCESSING' 
  | 'PENDING_REVIEW' 
  | 'NEEDS_REVISION' 
  | 'APPROVED' 
  | 'PUBLISHED';

export interface User {
  id: string;
  name: string;
  email: string;
  dni: string; // Initial password for teachers/admins
  role: UserRole;
  avatar: string;
  phone?: string;
  schoolGrade?: string | null;
  studentAccessCode?: string | null;
  status: 'active' | 'inactive';
  courseIds: string[];
  createdAt: string;
}

export interface Course {
  id: string;
  name: string;
  code: string;
  level: CEFRLevel;
  description: string;
  teacherId: string;
  teacherName: string;
  studentIds: string[];
  schedule: string;
  academicPeriod: string;
  colorTheme?: string;
}

export interface RubricConfig {
  contentWeight: number; // e.g., 25%
  communicativeAchievementWeight: number; // 25%
  organisationWeight: number; // 25%
  languageWeight: number; // 25%
  examType?: CambridgeExam;
  customGuidelines?: string;

  // Legacy compatibility weights
  grammarWeight?: number;
  vocabularyWeight?: number;
  spellingPunctuationWeight?: number;
  coherenceCohesionWeight?: number;
  taskAchievementWeight?: number;
}

export interface Assignment {
  id: string;
  courseId: string;
  courseName: string;
  teacherId: string;
  teacherName: string;
  title: string;
  description: string;
  instructions: string;
  writingType: WritingType;
  cefrLevel: CEFRLevel;
  minWords: number;
  maxWords: number;
  dueDate: string;
  rubric: RubricConfig;
  status: 'active' | 'closed' | 'draft';
  createdAt: string;
}

export interface Mistake {
  id: string;
  original: string;
  correction: string;
  type: 'grammar' | 'vocabulary' | 'spelling' | 'punctuation' | 'syntax' | 'style';
  code?: string; // Departmental code: [WW], [WT], [WO], [SP], [GR], [INF], [^], (Spanglish), FORM/STYLE, CA/STYLE
  explanation: string;
  impactLevel: 'minor' | 'moderate' | 'major';
  status?: 'pending' | 'accepted' | 'rejected'; // One-click accept / reject
  rejectionReason?: string;
  startIndex?: number;
  endIndex?: number;
}

export interface EvaluationScores {
  content: number; // 0 to 5 (discrete integer)
  communicativeAchievement: number; // 0 to 5 (discrete integer)
  organisation: number; // 0 to 5 (discrete integer)
  language: number; // 0 to 5 (discrete integer)
  totalMarks: number; // Cambridge total mark out of 20 (sum of criteria)
  overallGrade: number; // Spanish equivalent grade (0-10, computed as totalMarks / 2)
  bandRationales?: Partial<Record<CambridgeCriterionKey, string>>; // Specific justification citing student work

  // Optional legacy fields for backwards compatibility
  grammar?: number;
  vocabulary?: number;
  spellingPunctuation?: number;
  coherenceCohesion?: number;
  taskAchievement?: number;
}

export interface AIChangeLogEntry {
  id: string;
  timestamp: string;
  category: 'score' | 'mistake_accepted' | 'mistake_rejected' | 'mistake_added' | 'mistake_edited' | 'text_edit' | 'feedback_edit';
  description: string;
  author: string;
  previousValue?: string | number;
  newValue?: string | number;
}

export interface TaskContentPoint {
  id: string;
  label: string;
  covered: boolean;
  notes?: string;
}

export interface Evaluation {
  id: string;
  submissionId: string;
  originalText: string;
  correctedText: string;
  mistakes: Mistake[];
  scores: EvaluationScores;
  aiProposedScores?: EvaluationScores; // Original AI proposal before teacher validation
  suggestedOverallGrade: number;
  generalFeedback: string;
  recommendations: string[];
  aiConfidence: number; // e.g. 96
  reviewedByTeacher: boolean;
  teacherNotes?: string;
  changeLog?: AIChangeLogEntry[];
  contentChecklist?: TaskContentPoint[];
  checklistAudit?: Record<string, string | boolean>;
  suggestedRewrites?: Array<{ original: string; suggestion: string }>;
  praiseHighlights?: string[];
  c1LevelUpGoal?: string;
  correctionMode?: string;
  approvedAt?: string;
  publishedAt?: string;
  updatedAt: string;
}

export interface Submission {
  id: string;
  assignmentId: string;
  assignmentTitle: string;
  courseId: string;
  courseName: string;
  studentId: string;
  studentName: string;
  studentEmail: string;
  studentAvatar: string;
  submissionType: 'handwritten' | 'virtual';
  imageUrl?: string;
  extractedText: string;
  originalText: string;
  wordCount: number;
  submittedAt: string;
  status: SubmissionStatus;
  evaluation?: Evaluation;
  draftText?: string;
}

export interface ActivityLog {
  id: string;
  userId: string;
  userName: string;
  role: UserRole;
  action: string;
  target: string;
  timestamp: string;
  type: 'submission' | 'approval' | 'course' | 'user' | 'assignment' | 'review';
}

export interface ToastMessage {
  id: string;
  type: 'success' | 'info' | 'warning' | 'error';
  title: string;
  message: string;
  duration?: number;
}
