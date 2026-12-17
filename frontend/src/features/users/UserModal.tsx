import React, { useEffect, useMemo, useState } from 'react';
import { KeyRound, Mail, UserPlus } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Modal } from '../../components/ui/Modal';
import { useAuth } from '../../contexts/AuthContext';
import { useToast } from '../../contexts/ToastContext';
import { HomeworkApiError } from '../homework/api/homeworkApi';
import type { CurriculumProfileSummary } from '../homework/types/homework';
import {
  adminApi,
  type AdminUser,
  type CourseSummary,
} from '../../services/adminApi';
import type { UserRole } from '../../types';

const SCHOOL_GRADE_SUGGESTIONS = [
  'Infantil 5 años',
  '1º Primaria',
  '2º Primaria',
  '3º Primaria',
  '4º Primaria',
  '5º Primaria',
  '6º Primaria',
  '1º ESO',
  '2º ESO',
  '3º ESO',
  '4º ESO',
  '1º Bachillerato',
  '2º Bachillerato',
] as const;

interface UserModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSaved: () => void;
  onCreated?: (createdUser: AdminUser) => void;
  courses: CourseSummary[];
  profiles: CurriculumProfileSummary[];
  allUsers: AdminUser[];
  userToEdit?: AdminUser | null;
}

export const UserModal: React.FC<UserModalProps> = ({
  isOpen,
  onClose,
  onSaved,
  onCreated,
  courses,
  profiles,
  allUsers,
  userToEdit,
}) => {
  const { role: currentUserRole } = useAuth();
  const { showToast } = useToast();

  const [firstName, setFirstName] = useState('');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [dni, setDni] = useState('');
  const [resetPassword, setResetPassword] = useState('');
  const [role, setRole] = useState<UserRole>('student');
  const [schoolGrade, setSchoolGrade] = useState('');
  const [studentAccessCode, setStudentAccessCode] = useState('');
  const [isActive, setIsActive] = useState(true);
  const [selectedCourseIds, setSelectedCourseIds] = useState<string[]>([]);
  const [enrollmentStatus, setEnrollmentStatus] = useState<'active' | 'pre_enrolled'>('active');
  const [summerProfileId, setSummerProfileId] = useState<string>('');

  // Parent <-> Student links
  const [selectedChildIds, setSelectedChildIds] = useState<string[]>([]);
  const [selectedParentIds, setSelectedParentIds] = useState<string[]>([]);

  // Optional parent assignment checkbox when creating a new student
  const [assignParentOnCreate, setAssignParentOnCreate] = useState(false);
  const [parentAssignMode, setParentAssignMode] = useState<'create' | 'existing'>('create');
  const [existingParentId, setExistingParentId] = useState('');
  const [newParentFirstName, setNewParentFirstName] = useState('');
  const [newParentFullName, setNewParentFullName] = useState('');
  const [newParentEmail, setNewParentEmail] = useState('');
  const [newParentRelation, setNewParentRelation] = useState('Madre / Padre');
  const [sendWelcomeEmail, setSendWelcomeEmail] = useState(true);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const studentOptions = useMemo(
    () => allUsers.filter((u) => u.role === 'student' && u.is_active),
    [allUsers],
  );
  const parentOptions = useMemo(
    () => allUsers.filter((u) => u.role === 'parent' && u.is_active),
    [allUsers],
  );

  useEffect(() => {
    setFormError(null);
    if (userToEdit) {
      setFirstName(userToEdit.first_name);
      setFullName(userToEdit.full_name);
      setEmail(userToEdit.email ?? '');
      setDni('');
      setResetPassword('');
      setRole(userToEdit.role);
      setSchoolGrade(userToEdit.school_grade ?? '');
      setStudentAccessCode(userToEdit.student_access_code ?? '');
      setIsActive(userToEdit.is_active);
      setSelectedCourseIds(userToEdit.courses.map((c) => c.id));
      const firstStudentCourse = userToEdit.courses.find((c) => c.relation === 'student');
      setEnrollmentStatus(
        firstStudentCourse?.enrollment_status === 'pre_enrolled'
          ? 'pre_enrolled'
          : 'active',
      );
      setSummerProfileId(firstStudentCourse?.summer_profile_id ?? '');
      setSelectedChildIds(userToEdit.linked_children.map((c) => c.id));
      setSelectedParentIds(userToEdit.linked_parents.map((p) => p.id));
      setAssignParentOnCreate(false);
    } else {
      setFirstName('');
      setFullName('');
      setEmail('');
      setDni('');
      setResetPassword('');
      setRole('student');
      setSchoolGrade('');
      setStudentAccessCode('');
      setIsActive(true);
      setSelectedCourseIds(courses.length === 1 ? [courses[0].id] : []);
      setEnrollmentStatus('active');
      setSummerProfileId('');
      setSelectedChildIds([]);
      setSelectedParentIds([]);
      setAssignParentOnCreate(false);
      setParentAssignMode(parentOptions.length > 0 ? 'create' : 'create');
      setExistingParentId(parentOptions[0]?.id ?? '');
      setNewParentFirstName('');
      setNewParentFullName('');
      setNewParentEmail('');
      setNewParentRelation('Madre / Padre');
      setSendWelcomeEmail(true);
    }
  }, [userToEdit, isOpen, courses, parentOptions]);

  const toggleCourse = (courseId: string) => {
    setSelectedCourseIds((prev) =>
      prev.includes(courseId)
        ? prev.filter((id) => id !== courseId)
        : [...prev, courseId],
    );
  };

  const toggleChild = (studentId: string) => {
    setSelectedChildIds((prev) =>
      prev.includes(studentId)
        ? prev.filter((id) => id !== studentId)
        : [...prev, studentId],
    );
  };

  const toggleParent = (parentId: string) => {
    setSelectedParentIds((prev) =>
      prev.includes(parentId)
        ? prev.filter((id) => id !== parentId)
        : [...prev, parentId],
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const trimmedFirst = firstName.trim();
    const trimmedFull = fullName.trim() || trimmedFirst;
    const trimmedEmail = email.trim();
    const trimmedGrade = schoolGrade.trim();
    const trimmedCode = studentAccessCode.trim();

    if (!userToEdit) {
      if (dni.trim().length > 0 && dni.trim().length < 4) {
        setFormError(
          'Si indicas DNI o contraseña manual, debe tener al menos 4 caracteres.',
        );
        return;
      }
      if (role !== 'student' && !trimmedEmail) {
        setFormError('El correo electrónico es obligatorio para este rol.');
        return;
      }
      if (role === 'student' && assignParentOnCreate) {
        if (parentAssignMode === 'existing' && !existingParentId) {
          setFormError('Selecciona un padre/tutor existente.');
          return;
        }
        if (
          parentAssignMode === 'create' &&
          (!newParentFirstName.trim() || !newParentEmail.trim())
        ) {
          setFormError(
            'Completa al menos el nombre y correo electrónico del padre/tutor.',
          );
          return;
        }
      }
    }

    setIsSubmitting(true);
    try {
      if (userToEdit) {
        await adminApi.updateUser(userToEdit.id, {
          first_name: trimmedFirst,
          full_name: trimmedFull,
          email: trimmedEmail ? trimmedEmail : null,
          role,
          is_active: isActive,
          school_grade: trimmedGrade ? trimmedGrade : null,
          ...(role === 'student'
            ? {
                student_access_code: trimmedCode ? trimmedCode : null,
                enrollment_status: enrollmentStatus,
                summer_profile_id: summerProfileId || null,
                parent_ids: selectedParentIds,
              }
            : {}),
          ...(role === 'parent' ? { child_student_ids: selectedChildIds } : {}),
          ...(resetPassword.trim()
            ? { reset_password: resetPassword.trim() }
            : {}),
          course_ids:
            role === 'superadmin' || role === 'admin' || role === 'parent'
              ? []
              : selectedCourseIds,
        });
        showToast(
          'success',
          'Usuario actualizado',
          `Los datos de ${trimmedFull} se guardaron correctamente.`,
        );
      } else {
        const created = await adminApi.createUser({
          first_name: trimmedFirst,
          full_name: trimmedFull,
          email: trimmedEmail ? trimmedEmail : null,
          dni: dni.trim() ? dni.trim() : null,
          role,
          school_grade: trimmedGrade ? trimmedGrade : null,
          student_access_code:
            role === 'student' && trimmedCode ? trimmedCode : null,
          course_ids:
            role === 'superadmin' || role === 'admin' || role === 'parent'
              ? []
              : selectedCourseIds,
          ...(role === 'student'
            ? {
                enrollment_status: enrollmentStatus,
                summer_profile_id: summerProfileId || null,
                ...(assignParentOnCreate
                  ? {
                      parent_assignment:
                        parentAssignMode === 'existing'
                          ? {
                              existing_parent_id: existingParentId,
                              relationship_label: newParentRelation.trim() || null,
                            }
                          : {
                              create_parent: {
                                first_name: newParentFirstName.trim(),
                                full_name:
                                  newParentFullName.trim() ||
                                  newParentFirstName.trim(),
                                email: newParentEmail.trim(),
                                relationship_label:
                                  newParentRelation.trim() || null,
                              },
                            },
                    }
                  : {}),
              }
            : {}),
          ...(role === 'parent' ? { child_student_ids: selectedChildIds } : {}),
          send_welcome_email: sendWelcomeEmail,
        });

        const mailSuffix = created.credentials_delivery?.email_sent
          ? ' Credenciales enviadas por correo.'
          : '';
        if (created.role === 'student') {
          showToast(
            'success',
            'Alumno creado',
            `${trimmedFull} registrado con código ${created.student_access_code ?? 'generado'}.${mailSuffix}`,
          );
        } else if (created.role === 'parent') {
          showToast(
            'success',
            'Cuenta familiar creada',
            `${trimmedFull} creado correctamente.${mailSuffix}`,
          );
        } else {
          showToast(
            'success',
            'Usuario creado',
            `${trimmedFull} registrado correctamente.${mailSuffix}`,
          );
        }
        onCreated?.(created);
      }
      onSaved();
      onClose();
    } catch (err) {
      const message =
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo guardar el usuario.';
      setFormError(message);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={userToEdit ? 'Editar usuario' : 'Alta de nuevo usuario'}
      subtitle="Gestiona alumnos con código rápido, familias vinculadas, docentes y dirección."
      maxWidth="lg"
    >
      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
        <div className="p-3.5 rounded-2xl bg-amber-50 border border-amber-200/80 flex items-start gap-2.5">
          <KeyRound className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
          <div className="text-xs text-amber-900 leading-relaxed">
            {role === 'student' ? (
              <>
                <span className="font-bold">Acceso de alumnos:</span> se genera
                automáticamente un código fácil (ej.{' '}
                <code className="font-mono font-bold">GET3-LUCAS-01</code>). Si
                añades correo electrónico y dejas la contraseña vacía, se
                generará una contraseña automática y se enviará por email.
              </>
            ) : role === 'parent' ? (
              <>
                <span className="font-bold">Acceso de familias:</span> si
                asocias un hijo y dejas el campo vacío, la contraseña inicial es{' '}
                <strong>nombre+apellido</strong> del primer hijo; si no, se
                genera una contraseña automática segura.
              </>
            ) : (
              <>
                <span className="font-bold">Acceso docentes y dirección:</span>{' '}
                puedes indicar su <strong>DNI</strong> como contraseña inicial o
                dejarlo vacío para <strong>generar una contraseña automática</strong>{' '}
                (cifrada con <code className="font-mono">scrypt</code>).
              </>
            )}
          </div>
        </div>

        {formError && (
          <div
            role="alert"
            className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-800"
          >
            {formError}
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Rol institucional
            </label>
            <select
              value={role}
              onChange={(e) => setRole(e.target.value as UserRole)}
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white font-medium"
            >
              <option value="student">Alumno</option>
              <option value="parent">Padre / Familia</option>
              <option value="teacher">Docente</option>
              <option value="admin">Administrador</option>
              {currentUserRole === 'superadmin' && (
                <option value="superadmin">SuperAdmin</option>
              )}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Correo electrónico{' '}
              {role === 'student' && (
                <span className="text-slate-400 font-normal">
                  (opcional — Teens)
                </span>
              )}
            </label>
            <input
              type="email"
              required={role !== 'student'}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder={
                role === 'student'
                  ? 'Opcional (p. ej. teen@getidiomas.com)'
                  : 'usuario@getidiomas.com'
              }
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Nombre (pila)
            </label>
            <input
              type="text"
              required
              value={firstName}
              onChange={(e) => setFirstName(e.target.value)}
              placeholder="Ej. Sofía"
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Nombre completo
            </label>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Ej. Sofía Navarro"
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
            />
          </div>
        </div>

        {/* Role-specific credential & academic grade fields */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {role === 'student' ? (
            <>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Año académico / Curso escolar
                </label>
                <input
                  type="text"
                  list="school-grade-suggestions"
                  value={schoolGrade}
                  onChange={(e) => setSchoolGrade(e.target.value)}
                  placeholder="Ej. 3º Primaria, 1º ESO..."
                  className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
                />
                <datalist id="school-grade-suggestions">
                  {SCHOOL_GRADE_SUGGESTIONS.map((g) => (
                    <option key={g} value={g} />
                  ))}
                </datalist>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Código de acceso{' '}
                  <span className="text-slate-400 font-normal">
                    (auto si se deja vacío)
                  </span>
                </label>
                <input
                  type="text"
                  value={studentAccessCode}
                  onChange={(e) =>
                    setStudentAccessCode(e.target.value.toUpperCase())
                  }
                  placeholder="Ej. GET3-SOFIA-01"
                  className="w-full px-3 py-2 text-xs font-mono uppercase rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
                />
              </div>
            </>
          ) : !userToEdit &&
            (role === 'superadmin' ||
              role === 'admin' ||
              role === 'teacher' ||
              role === 'parent') ? (
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                DNI o contraseña inicial{' '}
                <span className="text-slate-400 font-normal">
                  (opcional — si se deja vacío se genera automáticamente)
                </span>
              </label>
              <input
                type="password"
                minLength={4}
                value={dni}
                onChange={(e) => setDni(e.target.value)}
                placeholder={
                  role === 'parent'
                    ? 'Vacío = nombre+apellido del hijo (o automática segura)'
                    : 'Vacío = contraseña automática segura (o introduce DNI)'
                }
                className="w-full px-3 py-2 text-xs font-mono rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
              />
            </div>
          ) : null}

          {!userToEdit && role === 'student' && email.trim() && (
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                DNI o contraseña para acceso por email{' '}
                <span className="text-slate-400 font-normal">
                  (opcional — vacía = automática)
                </span>
              </label>
              <input
                type="password"
                minLength={4}
                value={dni}
                onChange={(e) => setDni(e.target.value)}
                placeholder="Vacío = se generará una contraseña segura automáticamente"
                className="w-full px-3 py-2 text-xs font-mono rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
              />
            </div>
          )}

          {userToEdit && (
            <div className={role === 'student' ? 'sm:col-span-2' : ''}>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Restablecer contraseña (opcional)
              </label>
              <input
                type="password"
                minLength={4}
                value={resetPassword}
                onChange={(e) => setResetPassword(e.target.value)}
                placeholder="Dejar vacío para mantener la actual"
                className="w-full px-3 py-2 text-xs font-mono rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
              />
            </div>
          )}
        </div>

        {userToEdit && (
          <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={isActive}
              onChange={(e) => setIsActive(e.target.checked)}
              className="rounded border-slate-300 text-[#0d3471] focus:ring-[#0d3471]"
            />
            Cuenta activa (permite iniciar sesión)
          </label>
        )}

        {/* Courses & Enrollment options (Teacher & Student) */}
        {(role === 'teacher' || role === 'student') && courses.length > 0 && (
          <div className="space-y-2.5">
            <label className="block text-xs font-semibold text-slate-700">
              {role === 'teacher'
                ? 'Cursos asignados como docente'
                : 'Cursos en los que matricular al alumno'}
            </label>
            <div className="max-h-32 overflow-y-auto rounded-xl border border-slate-200 bg-slate-50/70 p-2.5 space-y-1.5">
              {courses.map((course) => {
                const checked = selectedCourseIds.includes(course.id);
                return (
                  <label
                    key={course.id}
                    className="flex items-center gap-2.5 text-xs text-slate-700 cursor-pointer px-2 py-1 rounded-lg hover:bg-white"
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleCourse(course.id)}
                      className="rounded border-slate-300 text-[#0d3471] focus:ring-[#0d3471]"
                    />
                    <span className="font-mono font-bold text-[#0d3471]">
                      {course.code}
                    </span>
                    <span className="truncate">{course.name}</span>
                  </label>
                );
              })}
            </div>

            {role === 'student' && selectedCourseIds.length > 0 && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Estado de matrícula
                  </label>
                  <select
                    value={enrollmentStatus}
                    onChange={(e) =>
                      setEnrollmentStatus(
                        e.target.value as 'active' | 'pre_enrolled',
                      )
                    }
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                  >
                    <option value="active">Activa (curso en marcha)</option>
                    <option value="pre_enrolled">
                      Pre-matriculado (acceso a Summer)
                    </option>
                  </select>
                </div>

                {profiles.length > 0 && (
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Nivel de repaso de Summer (opcional)
                    </label>
                    <select
                      value={summerProfileId}
                      onChange={(e) => setSummerProfileId(e.target.value)}
                      className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                    >
                      <option value="">Mismo nivel del curso</option>
                      {profiles.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.code} — {p.name}
                        </option>
                      ))}
                    </select>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* Optional Parent Assignment when creating a new student */}
        {!userToEdit && role === 'student' && (
          <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-3.5 space-y-3">
            <label className="flex items-center gap-2.5 text-xs font-bold text-slate-800 cursor-pointer">
              <input
                type="checkbox"
                checked={assignParentOnCreate}
                onChange={(e) => setAssignParentOnCreate(e.target.checked)}
                className="rounded border-slate-300 text-[#0d3471] focus:ring-[#0d3471]"
              />
              <UserPlus className="w-4 h-4 text-[#0d3471]" />
              Asociar cuenta de padre/tutor (opcional)
            </label>

            {assignParentOnCreate && (
              <div className="space-y-3 pt-1 border-t border-slate-200/80">
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setParentAssignMode('create')}
                    className={`px-3 py-1 rounded-lg text-xs font-semibold cursor-pointer ${
                      parentAssignMode === 'create'
                        ? 'bg-[#0d3471] text-white'
                        : 'bg-white border border-slate-200 text-slate-600'
                    }`}
                  >
                    Crear nuevo padre
                  </button>
                  {parentOptions.length > 0 && (
                    <button
                      type="button"
                      onClick={() => setParentAssignMode('existing')}
                      className={`px-3 py-1 rounded-lg text-xs font-semibold cursor-pointer ${
                        parentAssignMode === 'existing'
                          ? 'bg-[#0d3471] text-white'
                          : 'bg-white border border-slate-200 text-slate-600'
                      }`}
                    >
                      Vincular existente
                    </button>
                  )}
                </div>

                {parentAssignMode === 'existing' ? (
                  <select
                    value={existingParentId}
                    onChange={(e) => setExistingParentId(e.target.value)}
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                  >
                    <option value="">Selecciona un padre/tutor...</option>
                    {parentOptions.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.full_name} ({p.email})
                      </option>
                    ))}
                  </select>
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    <input
                      type="text"
                      value={newParentFirstName}
                      onChange={(e) => setNewParentFirstName(e.target.value)}
                      placeholder="Nombre del padre/madre"
                      className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                    />
                    <input
                      type="text"
                      value={newParentFullName}
                      onChange={(e) => setNewParentFullName(e.target.value)}
                      placeholder="Nombre completo del padre/madre"
                      className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                    />
                    <input
                      type="email"
                      value={newParentEmail}
                      onChange={(e) => setNewParentEmail(e.target.value)}
                      placeholder="Email del padre/madre"
                      className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                    />
                    <input
                      type="text"
                      value={newParentRelation}
                      onChange={(e) => setNewParentRelation(e.target.value)}
                      placeholder="Parentesco (Madre, Padre, Tutor)"
                      className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                    />
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* Edit existing student's linked parents */}
        {userToEdit && role === 'student' && parentOptions.length > 0 && (
          <div className="space-y-1.5">
            <label className="block text-xs font-semibold text-slate-700">
              Padres / tutores vinculados
            </label>
            <div className="max-h-32 overflow-y-auto rounded-xl border border-slate-200 bg-slate-50/70 p-2.5 space-y-1.5">
              {parentOptions.map((parent) => (
                <label
                  key={parent.id}
                  className="flex items-center gap-2.5 text-xs text-slate-700 cursor-pointer px-2 py-1 rounded-lg hover:bg-white"
                >
                  <input
                    type="checkbox"
                    checked={selectedParentIds.includes(parent.id)}
                    onChange={() => toggleParent(parent.id)}
                    className="rounded border-slate-300 text-[#0d3471] focus:ring-[#0d3471]"
                  />
                  <span className="font-semibold">{parent.full_name}</span>
                  <span className="text-slate-400 truncate">{parent.email}</span>
                </label>
              ))}
            </div>
          </div>
        )}

        {/* Children selector when creating/editing a parent */}
        {role === 'parent' && (
          <div className="space-y-1.5">
            <label className="block text-xs font-semibold text-slate-700">
              Hijos / estudiantes asociados{' '}
              <span className="text-slate-400 font-normal">
                (opcional — si se asocia, la clave inicial usa nombre+apellido del hijo)
              </span>
            </label>
            <div className="max-h-36 overflow-y-auto rounded-xl border border-slate-200 bg-slate-50/70 p-2.5 space-y-1.5">
              {studentOptions.length === 0 ? (
                <p className="text-xs text-slate-400 px-2 py-1">
                  Aún no hay alumnos registrados. Crea primero al estudiante.
                </p>
              ) : (
                studentOptions.map((student) => (
                  <label
                    key={student.id}
                    className="flex items-center gap-2.5 text-xs text-slate-700 cursor-pointer px-2 py-1 rounded-lg hover:bg-white"
                  >
                    <input
                      type="checkbox"
                      checked={selectedChildIds.includes(student.id)}
                      onChange={() => toggleChild(student.id)}
                      className="rounded border-slate-300 text-[#0d3471] focus:ring-[#0d3471]"
                    />
                    <span className="font-semibold">{student.full_name}</span>
                    {student.student_access_code && (
                      <span className="font-mono text-[11px] text-[#0d3471] bg-sky-50 px-1.5 py-0.5 rounded">
                        {student.student_access_code}
                      </span>
                    )}
                    {student.school_grade && (
                      <span className="text-slate-400 text-[11px]">
                        · {student.school_grade}
                      </span>
                    )}
                  </label>
                ))
              )}
            </div>
          </div>
        )}

        {!userToEdit &&
          (email.trim().length > 0 ||
            (role === 'student' &&
              assignParentOnCreate &&
              parentAssignMode === 'create' &&
              newParentEmail.trim().length > 0)) && (
            <label className="flex items-center gap-2.5 p-3 rounded-xl border border-sky-200/80 bg-sky-50/50 text-xs font-semibold text-slate-800 cursor-pointer">
              <input
                type="checkbox"
                checked={sendWelcomeEmail}
                onChange={(e) => setSendWelcomeEmail(e.target.checked)}
                className="rounded border-slate-300 text-[#0d3471] focus:ring-[#0d3471]"
              />
              <Mail className="w-4 h-4 text-[#0d3471] flex-shrink-0" />
              Enviar credenciales (usuario y contraseña inicial) por correo electrónico
            </label>
          )}

        <div className="pt-3 border-t border-slate-100 flex items-center justify-end gap-2.5">
          <Button type="button" variant="outline" size="sm" onClick={onClose}>
            Cancelar
          </Button>
          <Button
            type="submit"
            variant="primary"
            size="sm"
            isLoading={isSubmitting}
          >
            {userToEdit ? 'Guardar cambios' : 'Crear usuario'}
          </Button>
        </div>
      </form>
    </Modal>
  );
};
