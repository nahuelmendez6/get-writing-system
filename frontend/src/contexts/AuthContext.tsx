import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from 'react';
import {
  getStoredAccessToken,
  HomeworkApiError,
} from '../features/homework/api/homeworkApi';
import {
  authApi,
  clearStoredAccessToken,
  getStoredAuthUser,
  type AuthenticatedUser,
} from '../services/authApi';
import type { User, UserRole } from '../types';
import { useToast } from './ToastContext';

interface AuthContextType {
  currentUser: User | null;
  role: UserRole;
  isAuthenticated: boolean;
  isAuthLoading: boolean;
  login: (email: string, password: string) => Promise<boolean>;
  studentLogin: (accessCode: string) => Promise<boolean>;
  logout: () => void;
  refreshCurrentUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

function mapAuthenticatedUser(authUser: AuthenticatedUser): User {
  const initials = encodeURIComponent(authUser.full_name || authUser.first_name);
  return {
    id: authUser.id,
    name: authUser.full_name,
    email: authUser.email ?? authUser.student_access_code ?? '',
    dni: '',
    role: authUser.role,
    avatar: `https://ui-avatars.com/api/?name=${initials}&background=0d3471&color=fff&bold=true`,
    schoolGrade: authUser.school_grade ?? null,
    studentAccessCode: authUser.student_access_code ?? null,
    status: authUser.is_active ? 'active' : 'inactive',
    courseIds: [],
    createdAt: authUser.created_at,
  };
}

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({
  children,
}) => {
  const [currentUser, setCurrentUser] = useState<User | null>(() => {
    const token = getStoredAccessToken();
    const cached = getStoredAuthUser();
    if (!token || !cached) {
      return null;
    }
    return mapAuthenticatedUser(cached);
  });
  const [isAuthLoading, setIsAuthLoading] = useState<boolean>(() =>
    Boolean(getStoredAccessToken()),
  );
  const { showToast } = useToast();

  const refreshCurrentUser = useCallback(async () => {
    const token = getStoredAccessToken();
    if (!token) {
      setCurrentUser(null);
      setIsAuthLoading(false);
      return;
    }

    try {
      const me = await authApi.getMe(token);
      setCurrentUser(mapAuthenticatedUser(me));
    } catch (err) {
      if (err instanceof HomeworkApiError && err.status === 401) {
        clearStoredAccessToken();
        setCurrentUser(null);
      }
    } finally {
      setIsAuthLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!getStoredAccessToken()) {
      setIsAuthLoading(false);
      return;
    }
    void refreshCurrentUser();
  }, [refreshCurrentUser]);

  const login = async (email: string, password: string): Promise<boolean> => {
    try {
      const result = await authApi.login({ email, password });
      const mapped = mapAuthenticatedUser(result.user);
      setCurrentUser(mapped);
      showToast(
        'success',
        'Sesión iniciada',
        `Bienvenido/a, ${result.user.first_name}.`,
      );
      return true;
    } catch (err) {
      const message =
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo iniciar sesión. Revisa tus credenciales.';
      showToast('error', 'Acceso denegado', message);
      return false;
    }
  };

  const studentLogin = async (accessCode: string): Promise<boolean> => {
    try {
      const result = await authApi.studentLogin({ access_code: accessCode });
      const mapped = mapAuthenticatedUser(result.user);
      setCurrentUser(mapped);
      showToast(
        'success',
        '¡Hola!',
        `Bienvenido/a, ${result.user.first_name}. ¡A practicar!`,
      );
      return true;
    } catch (err) {
      const message =
        err instanceof HomeworkApiError
          ? err.message
          : 'Código de alumno no reconocido. Revisa las letras y números.';
      showToast('error', 'Código incorrecto', message);
      return false;
    }
  };

  const logout = useCallback(() => {
    authApi.logout();
    setCurrentUser(null);
    showToast('info', 'Sesión cerrada', 'Has cerrado sesión correctamente.');
  }, [showToast]);

  const role: UserRole = currentUser?.role ?? 'student';
  const isAuthenticated = Boolean(currentUser && getStoredAccessToken());

  return (
    <AuthContext.Provider
      value={{
        currentUser,
        role,
        isAuthenticated,
        isAuthLoading,
        login,
        studentLogin,
        logout,
        refreshCurrentUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
