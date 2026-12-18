import React, { useEffect, useState } from 'react';
import { GraduationCap, UserMinus, UserPlus, Users } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { Modal } from '../../components/ui/Modal';
import { useToast } from '../../contexts/ToastContext';
import { HomeworkApiError } from '../homework/api/homeworkApi';
import {
  adminApi,
  type AdminUser,
  type CourseSummary,
} from '../../services/adminApi';

interface CourseMembersModalProps {
  isOpen: boolean;
  onClose: () => void;
  course: CourseSummary | null;
  onUpdated: (updated: CourseSummary) => void;
}

export const CourseMembersModal: React.FC<CourseMembersModalProps> = ({
  isOpen,
  onClose,
  course,
  onUpdated,
}) => {
  const { showToast } = useToast();
  const [activeTab, setActiveTab] = useState<'students' | 'teachers'>('students');
  const [allUsers, setAllUsers] = useState<AdminUser[]>([]);
  const [loading, setLoading] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen || !course) return;
    setLoading(true);
    void (async () => {
      try {
        const users = await adminApi.listUsers();
        setAllUsers(users.filter((u) => u.is_active));
      } catch {
        setAllUsers([]);
      } finally {
        setLoading(false);
      }
    })();
  }, [isOpen, course]);

  if (!course) return null;

  const students = allUsers.filter((u) => u.role === 'student');
  const teachers = allUsers.filter((u) => u.role === 'teacher');

  const enrolledIds = new Set(course.students.map((s) => s.id));
  const assignedTeacherIds = new Set(course.teachers.map((t) => t.id));

  const handleToggleStudent = async (student: AdminUser) => {
    setBusyId(student.id);
    try {
      const updated = enrolledIds.has(student.id)
        ? await adminApi.removeStudentFromCourse(course.id, student.id)
        : await adminApi.enrollStudentInCourse(course.id, student.id);
      onUpdated(updated);
      showToast(
        'success',
        enrolledIds.has(student.id) ? 'Student removed' : 'Student enrolled',
        `${student.full_name} updated in ${course.code}.`,
      );
    } catch (err) {
      showToast(
        'error',
        'Error updating enrolment',
        err instanceof HomeworkApiError ? err.message : 'Please try again.',
      );
    } finally {
      setBusyId(null);
    }
  };

  const handleToggleTeacher = async (teacher: AdminUser) => {
    setBusyId(teacher.id);
    try {
      const updated = assignedTeacherIds.has(teacher.id)
        ? await adminApi.removeTeacherFromCourse(course.id, teacher.id)
        : await adminApi.assignTeacherToCourse(course.id, teacher.id);
      onUpdated(updated);
      showToast(
        'success',
        assignedTeacherIds.has(teacher.id)
          ? 'Teacher removed'
          : 'Teacher assigned',
        `${teacher.full_name} updated in ${course.code}.`,
      );
    } catch (err) {
      showToast(
        'error',
        'Error updating teacher',
        err instanceof HomeworkApiError ? err.message : 'Please try again.',
      );
    } finally {
      setBusyId(null);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={`Participants — ${course.name}`}
      subtitle={`Code: ${course.code} · ${course.teachers.length} teacher${course.teachers.length === 1 ? '' : 's'} · ${course.student_count} student${course.student_count === 1 ? '' : 's'}`}
      maxWidth="xl"
    >
      <div className="space-y-4">
        <div className="flex items-center gap-2 border-b border-slate-200">
          <button
            type="button"
            onClick={() => setActiveTab('students')}
            className={`inline-flex items-center gap-1.5 px-3 py-2 text-xs font-bold border-b-2 transition-colors cursor-pointer ${
              activeTab === 'students'
                ? 'border-[#0d3471] text-[#0d3471]'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            <Users className="w-3.5 h-3.5" />
            Students ({course.student_count})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('teachers')}
            className={`inline-flex items-center gap-1.5 px-3 py-2 text-xs font-bold border-b-2 transition-colors cursor-pointer ${
              activeTab === 'teachers'
                ? 'border-[#0d3471] text-[#0d3471]'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            <GraduationCap className="w-3.5 h-3.5" />
            Teachers ({course.teachers.length})
          </button>
        </div>

        {loading ? (
          <div className="py-8 flex justify-center">
            <LoadingSpinner size="md" />
          </div>
        ) : activeTab === 'students' ? (
          <div className="divide-y divide-slate-100 max-h-80 overflow-y-auto pr-1">
            {students.length === 0 ? (
              <p className="text-xs text-slate-500 py-6 text-center">
                No active students are registered yet.
              </p>
            ) : (
              students.map((student) => {
                const isEnrolled = enrolledIds.has(student.id);
                return (
                  <div
                    key={student.id}
                    className="py-2.5 flex items-center justify-between gap-3"
                  >
                    <div>
                      <p className="text-xs font-bold text-slate-800">
                        {student.full_name}
                      </p>
                      <p className="text-[11px] text-slate-500">{student.email}</p>
                    </div>
                    <Button
                      type="button"
                      variant={isEnrolled ? 'outline' : 'primary'}
                      size="sm"
                      isLoading={busyId === student.id}
                      onClick={() => void handleToggleStudent(student)}
                      className={
                        isEnrolled
                          ? 'text-xs text-rose-600 hover:bg-rose-50 border-rose-200 py-1'
                          : 'text-xs py-1'
                      }
                      icon={
                        isEnrolled ? (
                          <UserMinus className="w-3.5 h-3.5" />
                        ) : (
                          <UserPlus className="w-3.5 h-3.5" />
                        )
                      }
                    >
                      {isEnrolled ? 'Remove' : 'Enrol'}
                    </Button>
                  </div>
                );
              })
            )}
          </div>
        ) : (
          <div className="divide-y divide-slate-100 max-h-80 overflow-y-auto pr-1">
            {teachers.length === 0 ? (
              <p className="text-xs text-slate-500 py-6 text-center">
                No active teachers are registered yet.
              </p>
            ) : (
              teachers.map((teacher) => {
                const isAssigned = assignedTeacherIds.has(teacher.id);
                return (
                  <div
                    key={teacher.id}
                    className="py-2.5 flex items-center justify-between gap-3"
                  >
                    <div>
                      <p className="text-xs font-bold text-slate-800">
                        {teacher.full_name}
                      </p>
                      <p className="text-[11px] text-slate-500">{teacher.email}</p>
                    </div>
                    <Button
                      type="button"
                      variant={isAssigned ? 'outline' : 'primary'}
                      size="sm"
                      isLoading={busyId === teacher.id}
                      onClick={() => void handleToggleTeacher(teacher)}
                      className={
                        isAssigned
                          ? 'text-xs text-rose-600 hover:bg-rose-50 border-rose-200 py-1'
                          : 'text-xs py-1'
                      }
                      icon={
                        isAssigned ? (
                          <UserMinus className="w-3.5 h-3.5" />
                        ) : (
                          <UserPlus className="w-3.5 h-3.5" />
                        )
                      }
                    >
                      {isAssigned ? 'Remove' : 'Assign'}
                    </Button>
                  </div>
                );
              })
            )}
          </div>
        )}

        <div className="pt-4 border-t border-slate-100 flex justify-end">
          <Button type="button" variant="secondary" size="sm" onClick={onClose}>
            Close
          </Button>
        </div>
      </div>
    </Modal>
  );
};
