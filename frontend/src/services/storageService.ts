import { User, Course, Assignment, Submission, ActivityLog } from '../types';
import { INITIAL_USERS } from '../mocks/users';
import { INITIAL_COURSES } from '../mocks/courses';
import { INITIAL_ASSIGNMENTS } from '../mocks/assignments';
import { INITIAL_SUBMISSIONS } from '../mocks/submissions';

const STORAGE_KEYS = {
  USERS: 'ai_writing_users_v3',
  COURSES: 'ai_writing_courses_v3',
  ASSIGNMENTS: 'ai_writing_assignments_v3',
  SUBMISSIONS: 'ai_writing_submissions_v3',
  CURRENT_USER: 'ai_writing_current_user_v3',
  ACTIVITY_LOGS: 'ai_writing_activity_logs_v3',
};

const INITIAL_ACTIVITY_LOGS: ActivityLog[] = [
  {
    id: 'log-1',
    userId: 'user-teacher-1',
    userName: 'Prof. Laura Morales',
    role: 'teacher',
    action: 'Published assessment',
    target: 'Formal Email: Hotel Service Complaint (Carlos Gómez)',
    timestamp: '2026-10-23T14:05:00Z',
    type: 'approval',
  },
  {
    id: 'log-2',
    userId: 'user-student-1',
    userName: 'Carlos Gómez',
    role: 'student',
    action: 'Submitted handwritten writing',
    target: 'FCE Essay: Advantages and Disadvantages of Remote Working',
    timestamp: '2026-10-28T16:20:00Z',
    type: 'submission',
  },
  {
    id: 'log-3',
    userId: 'user-admin-1',
    userName: 'Lic. Roberto Santillán',
    role: 'admin',
    action: 'Created new course',
    target: 'Business English & Professional Communication',
    timestamp: '2026-10-29T11:00:00Z',
    type: 'course',
  },
  {
    id: 'log-4',
    userId: 'user-student-4',
    userName: 'Elena Álvarez',
    role: 'student',
    action: 'Submitted online writing',
    target: 'Academic Article: Artificial Intelligence in Higher Education',
    timestamp: '2026-10-31T09:30:00Z',
    type: 'submission',
  }
];

function safeSetItem(key: string, value: string): boolean {
  try {
    localStorage.setItem(key, value);
    return true;
  } catch (err: any) {
    console.warn(`[storageService] Quota/Storage warning for key "${key}":`, err);
    return false;
  }
}

export const storageService = {
  initStorage() {
    if (!localStorage.getItem(STORAGE_KEYS.USERS)) {
      safeSetItem(STORAGE_KEYS.USERS, JSON.stringify(INITIAL_USERS));
    }
    if (!localStorage.getItem(STORAGE_KEYS.COURSES)) {
      safeSetItem(STORAGE_KEYS.COURSES, JSON.stringify(INITIAL_COURSES));
    }
    if (!localStorage.getItem(STORAGE_KEYS.ASSIGNMENTS)) {
      safeSetItem(STORAGE_KEYS.ASSIGNMENTS, JSON.stringify(INITIAL_ASSIGNMENTS));
    }
    if (!localStorage.getItem(STORAGE_KEYS.SUBMISSIONS)) {
      safeSetItem(STORAGE_KEYS.SUBMISSIONS, JSON.stringify(INITIAL_SUBMISSIONS));
    }
    if (!localStorage.getItem(STORAGE_KEYS.ACTIVITY_LOGS)) {
      safeSetItem(STORAGE_KEYS.ACTIVITY_LOGS, JSON.stringify(INITIAL_ACTIVITY_LOGS));
    }
    if (!localStorage.getItem(STORAGE_KEYS.CURRENT_USER)) {
      // Default to Teacher for rich demonstration or Admin
      safeSetItem(STORAGE_KEYS.CURRENT_USER, JSON.stringify(INITIAL_USERS[1])); // Prof. Laura Morales
    }
  },

  resetAllData() {
    safeSetItem(STORAGE_KEYS.USERS, JSON.stringify(INITIAL_USERS));
    safeSetItem(STORAGE_KEYS.COURSES, JSON.stringify(INITIAL_COURSES));
    safeSetItem(STORAGE_KEYS.ASSIGNMENTS, JSON.stringify(INITIAL_ASSIGNMENTS));
    safeSetItem(STORAGE_KEYS.SUBMISSIONS, JSON.stringify(INITIAL_SUBMISSIONS));
    safeSetItem(STORAGE_KEYS.ACTIVITY_LOGS, JSON.stringify(INITIAL_ACTIVITY_LOGS));
    safeSetItem(STORAGE_KEYS.CURRENT_USER, JSON.stringify(INITIAL_USERS[1]));
  },

  getUsers(): User[] {
    this.initStorage();
    try {
      const data = localStorage.getItem(STORAGE_KEYS.USERS);
      return data ? JSON.parse(data) : INITIAL_USERS;
    } catch {
      return INITIAL_USERS;
    }
  },

  saveUsers(users: User[]) {
    safeSetItem(STORAGE_KEYS.USERS, JSON.stringify(users));
  },

  getCourses(): Course[] {
    this.initStorage();
    try {
      const data = localStorage.getItem(STORAGE_KEYS.COURSES);
      return data ? JSON.parse(data) : INITIAL_COURSES;
    } catch {
      return INITIAL_COURSES;
    }
  },

  saveCourses(courses: Course[]) {
    safeSetItem(STORAGE_KEYS.COURSES, JSON.stringify(courses));
  },

  getAssignments(): Assignment[] {
    this.initStorage();
    try {
      const data = localStorage.getItem(STORAGE_KEYS.ASSIGNMENTS);
      return data ? JSON.parse(data) : INITIAL_ASSIGNMENTS;
    } catch {
      return INITIAL_ASSIGNMENTS;
    }
  },

  saveAssignments(assignments: Assignment[]) {
    safeSetItem(STORAGE_KEYS.ASSIGNMENTS, JSON.stringify(assignments));
  },

  getSubmissions(): Submission[] {
    this.initStorage();
    try {
      const data = localStorage.getItem(STORAGE_KEYS.SUBMISSIONS);
      return data ? JSON.parse(data) : INITIAL_SUBMISSIONS;
    } catch {
      return INITIAL_SUBMISSIONS;
    }
  },

  saveSubmissions(submissions: Submission[]) {
    try {
      localStorage.setItem(STORAGE_KEYS.SUBMISSIONS, JSON.stringify(submissions));
    } catch (err: any) {
      console.warn('[storageService] Storage quota exceeded while saving submissions. Applying compaction...');

      // Level 1: Clean large base64 images from submissions older than the latest 2
      const compactedL1 = submissions.map((sub, idx) => {
        if (idx > 1 && sub.imageUrl && sub.imageUrl.startsWith('data:') && sub.imageUrl.length > 50000) {
          return { ...sub, imageUrl: '' };
        }
        return sub;
      });

      try {
        localStorage.setItem(STORAGE_KEYS.SUBMISSIONS, JSON.stringify(compactedL1));
        return;
      } catch {
        // Level 2: Strip all heavy data URLs across all submissions
        const compactedL2 = compactedL1.map(sub => {
          if (sub.imageUrl && sub.imageUrl.startsWith('data:image/') && !sub.imageUrl.startsWith('data:image/svg')) {
            return { ...sub, imageUrl: '' };
          }
          return sub;
        });

        try {
          localStorage.setItem(STORAGE_KEYS.SUBMISSIONS, JSON.stringify(compactedL2));
          return;
        } catch {
          // Level 3: Keep only the 15 most recent submissions without images
          try {
            localStorage.setItem(STORAGE_KEYS.SUBMISSIONS, JSON.stringify(compactedL2.slice(0, 15)));
          } catch (criticalErr) {
            console.error('[storageService] Unable to persist submissions to localStorage even after full compaction:', criticalErr);
          }
        }
      }
    }
  },

  getCurrentUser(): User | null {
    this.initStorage();
    try {
      const data = localStorage.getItem(STORAGE_KEYS.CURRENT_USER);
      return data ? JSON.parse(data) : INITIAL_USERS[1];
    } catch {
      return INITIAL_USERS[1];
    }
  },

  setCurrentUser(user: User) {
    safeSetItem(STORAGE_KEYS.CURRENT_USER, JSON.stringify(user));
  },

  getActivityLogs(): ActivityLog[] {
    this.initStorage();
    try {
      const data = localStorage.getItem(STORAGE_KEYS.ACTIVITY_LOGS);
      return data ? JSON.parse(data) : INITIAL_ACTIVITY_LOGS;
    } catch {
      return INITIAL_ACTIVITY_LOGS;
    }
  },

  addActivityLog(log: Omit<ActivityLog, 'id' | 'timestamp'>) {
    const logs = this.getActivityLogs();
    const newLog: ActivityLog = {
      ...log,
      id: `log-${Date.now()}`,
      timestamp: new Date().toISOString()
    };
    logs.unshift(newLog);
    // Keep max 50 logs
    const trimmed = logs.slice(0, 50);
    safeSetItem(STORAGE_KEYS.ACTIVITY_LOGS, JSON.stringify(trimmed));
  }
};
