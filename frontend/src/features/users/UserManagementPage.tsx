import React, { useCallback, useEffect, useState } from 'react';
import {
  Check,
  CheckCircle2,
  Copy,
  Edit,
  KeyRound,
  Plus,
  RefreshCw,
  Search,
  UserX,
  Users,
} from 'lucide-react';
import { RoleBadge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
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
import { UserCredentialsModal } from './UserCredentialsModal';
import { UserModal } from './UserModal';

export const UserManagementPage: React.FC = () => {
  const { currentUser } = useAuth();
  const { showToast } = useToast();

  const [users, setUsers] = useState<AdminUser[]>([]);
  const [allUsers, setAllUsers] = useState<AdminUser[]>([]);
  const [courses, setCourses] = useState<CourseSummary[]>([]);
  const [profiles, setProfiles] = useState<CurriculumProfileSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copiedCodeId, setCopiedCodeId] = useState<string | null>(null);

  const [searchTerm, setSearchTerm] = useState('');
  const [roleFilter, setRoleFilter] = useState<'all' | UserRole>('all');
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [userToEdit, setUserToEdit] = useState<AdminUser | null>(null);
  const [createdCredentialsUser, setCreatedCredentialsUser] =
    useState<AdminUser | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [loadedUsers, loadedAllUsers, loadedCourses, loadedProfiles] =
        await Promise.all([
          adminApi.listUsers({
            q: searchTerm.trim() || undefined,
            role: roleFilter === 'all' ? undefined : roleFilter,
          }),
          adminApi.listUsers(),
          adminApi.listCourses(),
          adminApi.listCurriculumProfiles().catch(() => []),
        ]);
      setUsers(loadedUsers);
      setAllUsers(loadedAllUsers);
      setCourses(loadedCourses);
      setProfiles(loadedProfiles);
    } catch (err) {
      setError(
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo cargar el listado de usuarios.',
      );
    } finally {
      setLoading(false);
    }
  }, [searchTerm, roleFilter]);

  const handleCopyCode = async (userId: string, code: string) => {
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      await navigator.clipboard.writeText(code);
    }
    setCopiedCodeId(userId);
    setTimeout(() => setCopiedCodeId((curr) => (curr === userId ? null : curr)), 2000);
  };

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleToggleActive = async (user: AdminUser) => {
    if (user.id === currentUser?.id) {
      showToast(
        'error',
        'Acción no permitida',
        'No puedes desactivar tu propia cuenta activa.',
      );
      return;
    }

    try {
      if (user.is_active) {
        await adminApi.deleteUser(user.id);
        showToast(
          'info',
          'Usuario desactivado',
          `La cuenta de ${user.full_name} ha sido desactivada.`,
        );
      } else {
        await adminApi.updateUser(user.id, { is_active: true });
        showToast(
          'success',
          'Usuario reactivado',
          `La cuenta de ${user.full_name} vuelve a estar activa.`,
        );
      }
      void loadData();
    } catch (err) {
      const message =
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo actualizar el estado del usuario.';
      showToast('error', 'Error', message);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white rounded-2xl border border-slate-200/90 border-l-4 border-l-[#c81414] p-5 shadow-card flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="w-10 h-10 rounded-xl bg-[#c81414] text-white flex items-center justify-center shadow-xs flex-shrink-0">
            <Users className="w-5 h-5" />
          </span>
          <div>
            <h1 className="text-xl sm:text-2xl font-bold text-slate-900">
              Gestión de Usuarios
            </h1>
            <p className="text-xs sm:text-sm text-slate-500 mt-0.5">
              Administración real de cuentas de dirección, docentes y alumnos de Get
              Idiomas.
            </p>
          </div>
        </div>

        <span data-tour="users-create-btn" className="inline-flex">
          <Button
            variant="primary"
            size="sm"
            onClick={() => {
              setUserToEdit(null);
              setIsModalOpen(true);
            }}
            icon={<Plus className="w-4 h-4" />}
          >
            Nuevo usuario
          </Button>
        </span>
      </div>

      {/* Password Policy Banner */}
      <div
        data-tour="users-policy"
        className="p-4 rounded-2xl bg-amber-50 border border-amber-200 flex items-start gap-3 shadow-xs"
      >
        <KeyRound className="w-5 h-5 text-amber-600 flex-shrink-0 mt-0.5" />
        <div className="text-xs text-amber-900 leading-relaxed">
          <span className="font-bold">Política institucional de credenciales:</span>
          <p className="mt-0.5 text-amber-800">
            <strong>Alumnos:</strong> código rápido (ej.{' '}
            <code className="font-mono">GET3-LUCAS-01</code>, correo opcional para Teens).{' '}
            <strong>Familias:</strong> correo + contraseña inicial automática{' '}
            <code className="font-mono">nombre+apellido</code> del hijo.{' '}
            <strong>Docentes / Dirección:</strong> correo + <strong>DNI</strong>.
          </p>
        </div>
      </div>

      {/* Search & Role Filter */}
      <div
        data-tour="users-filters"
        className="bg-white p-4 rounded-2xl border border-slate-200/90 shadow-card flex flex-col md:flex-row md:items-center justify-between gap-3"
      >
        <div className="relative flex-1 max-w-md">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Buscar por nombre o correo electrónico..."
            className="w-full pl-9 pr-4 py-2 text-xs rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
          />
        </div>

        <div className="flex items-center gap-1.5 overflow-x-auto pb-1 md:pb-0">
          <span className="text-xs text-slate-400 font-semibold mr-1">
            Rol:
          </span>
          {(
            [
              { id: 'all', label: 'Todos' },
              { id: 'student', label: 'Alumnos' },
              { id: 'parent', label: 'Familias' },
              { id: 'teacher', label: 'Docentes' },
              { id: 'admin', label: 'Admins' },
              ...(currentUser?.role === 'superadmin'
                ? [{ id: 'superadmin' as const, label: 'SuperAdmin' }]
                : []),
            ] as const
          ).map((f) => (
            <button
              key={f.id}
              type="button"
              onClick={() => setRoleFilter(f.id)}
              className={`px-3 py-1 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                roleFilter === f.id
                  ? 'bg-[#0d3471] text-white'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-800 flex items-center justify-between gap-3"
        >
          <span>{error}</span>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void loadData()}
            icon={<RefreshCw className="w-3.5 h-3.5" />}
          >
            Reintentar
          </Button>
        </div>
      )}

      {/* Users Table */}
      <div className="bg-white rounded-3xl border border-slate-200/90 shadow-card overflow-hidden">
        {loading ? (
          <div className="p-12 flex flex-col items-center gap-3 text-slate-500">
            <LoadingSpinner size="md" />
            <span className="text-xs font-medium">Cargando usuarios...</span>
          </div>
        ) : users.length === 0 ? (
          <div className="p-12 text-center text-slate-500 space-y-2">
            <Users className="w-8 h-8 text-slate-300 mx-auto" />
            <p className="text-sm font-semibold text-slate-700">
              No se encontraron usuarios
            </p>
            <p className="text-xs text-slate-400">
              Ajusta la búsqueda o crea un nuevo usuario con el botón superior.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-100/80 text-[11px] font-bold text-slate-600 uppercase tracking-wider">
                  <th className="py-3 px-4">Usuario</th>
                  <th className="py-3 px-4">Rol</th>
                  <th className="py-3 px-4">Código / Grado / Familia</th>
                  <th className="py-3 px-4">Cursos</th>
                  <th className="py-3 px-4">Estado</th>
                  <th className="py-3 px-4 text-right">Acciones</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs text-slate-700">
                {users.map((user) => {
                  const isCurrent = user.id === currentUser?.id;
                  const initials = user.first_name.slice(0, 2).toUpperCase();

                  return (
                    <tr
                      key={user.id}
                      className="hover:bg-slate-50/60 transition-colors"
                    >
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-3">
                          <div className="w-9 h-9 rounded-xl bg-[#0d3471]/10 text-[#0d3471] font-bold text-xs flex items-center justify-center flex-shrink-0">
                            {initials}
                          </div>
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="font-bold text-slate-900">
                                {user.full_name}
                              </span>
                              {isCurrent && (
                                <span className="text-[10px] bg-sky-100 text-[#0d3471] font-bold px-1.5 py-0.5 rounded">
                                  Tú
                                </span>
                              )}
                            </div>
                            <p className="text-[11px] text-slate-400">
                              {user.email ?? 'Acceso con código de alumno'}
                            </p>
                          </div>
                        </div>
                      </td>

                      <td className="py-3 px-4">
                        <RoleBadge role={user.role} size="sm" />
                      </td>

                      <td className="py-3 px-4">
                        {user.role === 'student' ? (
                          <div className="space-y-1">
                            {user.student_access_code && (
                              <button
                                type="button"
                                onClick={() =>
                                  void handleCopyCode(
                                    user.id,
                                    user.student_access_code!,
                                  )
                                }
                                title="Copiar código de alumno"
                                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-sky-50 border border-sky-200 text-[#0d3471] font-mono text-[11px] font-bold hover:bg-sky-100 cursor-pointer"
                              >
                                {user.student_access_code}
                                {copiedCodeId === user.id ? (
                                  <Check className="w-3 h-3 text-emerald-600" />
                                ) : (
                                  <Copy className="w-3 h-3 opacity-60" />
                                )}
                              </button>
                            )}
                            {user.school_grade && (
                              <p className="text-[11px] text-slate-600 font-medium">
                                {user.school_grade}
                              </p>
                            )}
                            {user.linked_parents.length > 0 && (
                              <p className="text-[10px] text-emerald-700">
                                Familia:{' '}
                                {user.linked_parents
                                  .map((p) => p.full_name)
                                  .join(', ')}
                              </p>
                            )}
                          </div>
                        ) : user.role === 'parent' ? (
                          user.linked_children.length > 0 ? (
                            <div className="flex flex-wrap gap-1">
                              {user.linked_children.map((child) => (
                                <span
                                  key={child.id}
                                  className="px-2 py-0.5 rounded-md bg-emerald-50 border border-emerald-200 text-emerald-800 text-[11px] font-semibold"
                                >
                                  {child.full_name}
                                </span>
                              ))}
                            </div>
                          ) : (
                            <span className="text-slate-400">Sin hijos vinculados</span>
                          )
                        ) : (
                          <span className="text-slate-400">—</span>
                        )}
                      </td>

                      <td className="py-3 px-4">
                        {user.courses.length === 0 ? (
                          <span className="text-slate-400">—</span>
                        ) : (
                          <div className="flex flex-wrap gap-1">
                            {user.courses.map((course) => (
                              <span
                                key={`${user.id}-${course.id}`}
                                className={`inline-flex items-center px-2 py-0.5 rounded-md font-mono text-[11px] font-semibold ${
                                  course.enrollment_status === 'pre_enrolled'
                                    ? 'bg-amber-100 text-amber-900'
                                    : 'bg-slate-100 text-slate-700'
                                }`}
                              >
                                {course.code}
                                {course.enrollment_status === 'pre_enrolled'
                                  ? ' (Summer)'
                                  : ''}
                              </span>
                            ))}
                          </div>
                        )}
                      </td>

                      <td className="py-3 px-4">
                        {user.is_active ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 font-semibold text-[11px]">
                            <CheckCircle2 className="w-3 h-3" />
                            Activo
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-slate-100 text-slate-500 font-semibold text-[11px]">
                            Inactivo
                          </span>
                        )}
                      </td>

                      <td className="py-3 px-4 text-right">
                        <div className="flex items-center justify-end gap-1.5">
                          <button
                            type="button"
                            onClick={() => {
                              setUserToEdit(user);
                              setIsModalOpen(true);
                            }}
                            className="p-1.5 text-slate-400 hover:text-[#0d3471] hover:bg-sky-50 rounded-lg transition-colors cursor-pointer"
                            title="Editar usuario"
                          >
                            <Edit className="w-4 h-4" />
                          </button>
                          {!isCurrent && (
                            <button
                              type="button"
                              onClick={() => void handleToggleActive(user)}
                              className={`p-1.5 rounded-lg transition-colors cursor-pointer ${
                                user.is_active
                                  ? 'text-slate-400 hover:text-rose-600 hover:bg-rose-50'
                                  : 'text-slate-400 hover:text-emerald-600 hover:bg-emerald-50'
                              }`}
                              title={
                                user.is_active
                                  ? 'Desactivar cuenta'
                                  : 'Reactivar cuenta'
                              }
                            >
                              {user.is_active ? (
                                <UserX className="w-4 h-4" />
                              ) : (
                                <CheckCircle2 className="w-4 h-4" />
                              )}
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <UserModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onSaved={() => void loadData()}
        onCreated={(created) => {
          if (
            created.credentials_delivery ||
            created.inline_parent_credentials
          ) {
            setCreatedCredentialsUser(created);
          }
        }}
        courses={courses}
        profiles={profiles}
        allUsers={allUsers}
        userToEdit={userToEdit}
      />

      <UserCredentialsModal
        user={createdCredentialsUser}
        onClose={() => setCreatedCredentialsUser(null)}
      />
    </div>
  );
};
