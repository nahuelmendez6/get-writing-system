import React, { useEffect, useState } from 'react';
import { KeyRound } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Modal } from '../../components/ui/Modal';
import { useToast } from '../../contexts/ToastContext';
import { HomeworkApiError } from '../homework/api/homeworkApi';
import {
  adminApi,
  type AdminUser,
  type CourseSummary,
} from '../../services/adminApi';
import type { UserRole } from '../../types';

interface UserModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSaved: () => void;
  courses: CourseSummary[];
  userToEdit?: AdminUser | null;
}

export const UserModal: React.FC<UserModalProps> = ({
  isOpen,
  onClose,
  onSaved,
  courses,
  userToEdit,
}) => {
  const { showToast } = useToast();

  const [firstName, setFirstName] = useState('');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [dni, setDni] = useState('');
  const [resetPassword, setResetPassword] = useState('');
  const [role, setRole] = useState<UserRole>('student');
  const [birthDate, setBirthDate] = useState('');
  const [isActive, setIsActive] = useState(true);
  const [selectedCourseIds, setSelectedCourseIds] = useState<string[]>([]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    setFormError(null);
    if (userToEdit) {
      setFirstName(userToEdit.first_name);
      setFullName(userToEdit.full_name);
      setEmail(userToEdit.email);
      setDni('');
      setResetPassword('');
      setRole(userToEdit.role);
      setBirthDate(userToEdit.birth_date ?? '');
      setIsActive(userToEdit.is_active);
      setSelectedCourseIds(userToEdit.courses.map((c) => c.id));
    } else {
      setFirstName('');
      setFullName('');
      setEmail('');
      setDni('');
      setResetPassword('');
      setRole('student');
      setBirthDate('');
      setIsActive(true);
      setSelectedCourseIds(courses.length === 1 ? [courses[0].id] : []);
    }
  }, [userToEdit, isOpen, courses]);

  const toggleCourse = (courseId: string) => {
    setSelectedCourseIds((prev) =>
      prev.includes(courseId)
        ? prev.filter((id) => id !== courseId)
        : [...prev, courseId],
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const trimmedFirst = firstName.trim();
    const trimmedFull = fullName.trim() || trimmedFirst;
    const trimmedEmail = email.trim();

    if (!userToEdit && dni.trim().length < 4) {
      setFormError(
        'El DNI (contraseña inicial) es obligatorio y debe tener al menos 4 caracteres.',
      );
      return;
    }

    setIsSubmitting(true);
    try {
      if (userToEdit) {
        await adminApi.updateUser(userToEdit.id, {
          first_name: trimmedFirst,
          full_name: trimmedFull,
          email: trimmedEmail,
          role,
          is_active: isActive,
          birth_date: birthDate.trim() ? birthDate.trim() : null,
          ...(resetPassword.trim()
            ? { reset_password: resetPassword.trim() }
            : {}),
          course_ids: role === 'admin' ? [] : selectedCourseIds,
        });
        showToast(
          'success',
          'Usuario actualizado',
          `Los datos de ${trimmedFull} se guardaron correctamente.`,
        );
      } else {
        await adminApi.createUser({
          first_name: trimmedFirst,
          full_name: trimmedFull,
          email: trimmedEmail,
          dni: dni.trim(),
          role,
          birth_date: birthDate.trim() ? birthDate.trim() : null,
          course_ids: role === 'admin' ? [] : selectedCourseIds,
        });
        showToast(
          'success',
          'Usuario creado',
          `${trimmedFull} registrado con su DNI como contraseña inicial (almacenado de forma cifrada).`,
        );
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
      subtitle="Gestiona perfil institucional, rol y asignación a cursos reales."
      maxWidth="lg"
    >
      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
        <div className="p-3.5 rounded-2xl bg-amber-50 border border-amber-200/80 flex items-start gap-2.5">
          <KeyRound className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
          <div className="text-xs text-amber-900 leading-relaxed">
            <span className="font-bold">Política de contraseña inicial:</span>{' '}
            la contraseña inicial de cada usuario es su <strong>DNI</strong>. Se
            almacena inmediatamente hasheada y nunca se muestra ni guarda en texto
            plano.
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

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Correo electrónico
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="usuario@getidiomas.com"
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
            />
          </div>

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
              <option value="teacher">Docente</option>
              <option value="admin">Administrador</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {!userToEdit ? (
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                DNI (Contraseña inicial)
              </label>
              <input
                type="password"
                required
                minLength={4}
                value={dni}
                onChange={(e) => setDni(e.target.value)}
                placeholder="Introduce el DNI del usuario"
                className="w-full px-3 py-2 text-xs font-mono rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
              />
            </div>
          ) : (
            <div>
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

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Fecha de nacimiento (opcional)
            </label>
            <input
              type="date"
              value={birthDate}
              onChange={(e) => setBirthDate(e.target.value)}
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
            />
          </div>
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

        {role !== 'admin' && courses.length > 0 && (
          <div className="space-y-1.5">
            <label className="block text-xs font-semibold text-slate-700">
              {role === 'teacher'
                ? 'Cursos asignados como docente'
                : 'Cursos en los que matricular al alumno (banda inicial: core)'}
            </label>
            <div className="max-h-36 overflow-y-auto rounded-xl border border-slate-200 bg-slate-50/70 p-2.5 space-y-1.5">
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
          </div>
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
