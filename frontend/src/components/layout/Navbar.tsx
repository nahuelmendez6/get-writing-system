import React from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Bug, HelpCircle, LogOut, Menu } from 'lucide-react';
import logoGetIdiomas from '../../assets/Logo-Get-Idiomas512.webp';
import { useAuth } from '../../contexts/AuthContext';
import type { UserRole } from '../../types';

interface NavbarProps {
  onToggleSidebar: () => void;
  onOpenTutorial?: () => void;
  onOpenFeedback?: () => void;
}

const ROLE_LABELS: Record<UserRole, string> = {
  superadmin: 'SuperAdmin',
  admin: 'Dirección',
  teacher: 'Docente',
  student: 'Alumno',
  parent: 'Familia',
};

const ROLE_BADGE_STYLES: Record<UserRole, string> = {
  superadmin: 'bg-[#c81414]/10 text-[#c81414] border-[#c81414]/25',
  admin: 'bg-[#0d3471]/10 text-[#0d3471] border-[#0d3471]/20',
  teacher: 'bg-sky-50 text-sky-800 border-sky-200',
  student: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  parent: 'bg-teal-50 text-teal-800 border-teal-200',
};

interface SectionMeta {
  title: string;
  subtitle: string;
  dotClass: string;
  badgeClass: string;
}

function getSectionMeta(pathname: string): SectionMeta {
  if (pathname.startsWith('/backoffice')) {
    return {
      title: 'Panel de Control',
      subtitle: 'Backoffice SuperAdmin, logs y costes IA',
      dotClass: 'bg-[#c81414]',
      badgeClass: 'bg-rose-50 text-rose-900 border-rose-200',
    };
  }
  if (pathname.startsWith('/parent')) {
    return {
      title: 'Área de Familias',
      subtitle: 'Hijos, deberes y comunicaciones',
      dotClass: 'bg-emerald-600',
      badgeClass: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    };
  }
  if (pathname.startsWith('/homework/dashboard')) {
    return {
      title: 'Seguimiento Deberes',
      subtitle: 'Supervisión grupal y familias',
      dotClass: 'bg-sky-600',
      badgeClass: 'bg-sky-50 text-sky-900 border-sky-200',
    };
  }
  if (pathname.startsWith('/homework')) {
    return {
      title: 'Deberes IA',
      subtitle: 'Checklist semanal de aula',
      dotClass: 'bg-[#0d3471]',
      badgeClass: 'bg-[#0d3471]/10 text-[#0d3471] border-[#0d3471]/20',
    };
  }
  if (pathname.startsWith('/courses')) {
    return {
      title: 'Cursos',
      subtitle: 'Grupos, perfiles y matrículas',
      dotClass: 'bg-emerald-600',
      badgeClass: 'bg-emerald-50 text-emerald-900 border-emerald-200',
    };
  }
  if (pathname.startsWith('/curriculum')) {
    return {
      title: 'Currículos y Booklets',
      subtitle: 'Ingesta asistida con IA y catálogo',
      dotClass: 'bg-indigo-600',
      badgeClass: 'bg-indigo-50 text-indigo-900 border-indigo-200',
    };
  }
  if (pathname.startsWith('/users')) {
    return {
      title: 'Gestión de Usuarios',
      subtitle: 'Cuentas y roles institucionales',
      dotClass: 'bg-[#c81414]',
      badgeClass: 'bg-rose-50 text-rose-900 border-rose-200',
    };
  }
  if (pathname.startsWith('/student/homework')) {
    return {
      title: 'Mis Deberes',
      subtitle: 'Práctica diaria guiada',
      dotClass: 'bg-amber-500',
      badgeClass: 'bg-amber-50 text-amber-900 border-amber-200',
    };
  }
  return {
    title: 'Get Idiomas',
    subtitle: 'Get 10',
    dotClass: 'bg-[#0d3471]',
    badgeClass: 'bg-slate-100 text-slate-700 border-slate-200',
  };
}

export const Navbar: React.FC<NavbarProps> = ({
  onToggleSidebar,
  onOpenTutorial,
  onOpenFeedback,
}) => {
  const { currentUser, role, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const section = getSectionMeta(location.pathname);
  const canSubmitFeedback =
    role === 'superadmin' || role === 'admin' || role === 'teacher';

  return (
    <header className="sticky top-0 z-30 lg:pl-64 bg-white/95 backdrop-blur-md border-b border-slate-200/90 shadow-xs">
      <div className="px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        {/* Left: Mobile trigger & brand / Desktop active section indicator */}
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={onToggleSidebar}
            className="lg:hidden p-2 rounded-xl text-slate-600 hover:text-slate-900 hover:bg-slate-100 transition-colors cursor-pointer"
            aria-label="Abrir menú de navegación"
          >
            <Menu className="w-5 h-5" />
          </button>

          {/* Mobile brand lockup */}
          <div className="flex lg:hidden items-center gap-2.5">
            <img
              src={logoGetIdiomas}
              alt="Logo Get Idiomas"
              className="w-9 h-9 rounded-full object-contain bg-white p-0.5 shadow-xs ring-1 ring-slate-200 flex-shrink-0"
            />
            <div>
              <div className="flex items-center gap-2">
                <span className="font-bold text-slate-900 tracking-tight text-sm sm:text-base">
                  Get Idiomas
                </span>
                <span className="hidden sm:inline-flex text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 border border-slate-200">
                  Get 10
                </span>
              </div>
            </div>
          </div>

          {/* Desktop active section pill */}
          <div className="hidden lg:flex items-center gap-2.5 min-w-0">
            <span
              className={`inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-bold border ${section.badgeClass}`}
            >
              <span className={`w-2 h-2 rounded-full ${section.dotClass}`} />
              {section.title}
            </span>
            <span className="text-xs text-slate-500 font-medium truncate">
              {section.subtitle}
            </span>
          </div>
        </div>

        {/* Right: Quick Tools (Feedback + Tutorial), Authenticated User & Logout */}
        <div className="flex items-center gap-2 sm:gap-3">
          {currentUser && canSubmitFeedback && onOpenFeedback && (
            <button
              type="button"
              data-tour="navbar-feedback"
              onClick={onOpenFeedback}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border border-amber-200/90 bg-amber-50 hover:bg-amber-100/80 text-amber-900 text-xs font-semibold transition-colors cursor-pointer"
              title="Reportar un bug o enviar una sugerencia"
            >
              <Bug className="w-3.5 h-3.5 text-amber-700" />
              <span className="hidden md:inline">Reportar</span>
            </button>
          )}

          {currentUser && onOpenTutorial && (
            <button
              type="button"
              data-tour="navbar-tutorial"
              onClick={onOpenTutorial}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border border-slate-200 bg-slate-50 hover:bg-sky-50 hover:border-sky-200 text-slate-700 hover:text-[#0d3471] text-xs font-semibold transition-colors cursor-pointer"
              title="Abrir tutorial interactivo"
            >
              <HelpCircle className="w-3.5 h-3.5" />
              <span className="hidden md:inline">Tutorial</span>
            </button>
          )}

          {currentUser ? (
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-2.5 text-right">
                <div className="hidden sm:block">
                  <p className="text-xs font-bold text-slate-900 leading-tight">
                    {currentUser.name}
                  </p>
                  <span
                    className={`mt-0.5 inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider border ${ROLE_BADGE_STYLES[role]}`}
                  >
                    {ROLE_LABELS[role]}
                  </span>
                </div>
                <div className="w-9 h-9 rounded-xl bg-[#0d3471] text-white font-bold text-xs flex items-center justify-center shadow-xs">
                  {currentUser.name.slice(0, 2).toUpperCase()}
                </div>
              </div>

              <button
                type="button"
                onClick={() => {
                  const loginTarget =
                    role === 'student' && currentUser.studentAccessCode
                      ? '/login/codigo'
                      : '/login';
                  logout();
                  navigate(loginTarget);
                }}
                className="p-2 rounded-xl text-slate-400 hover:text-[#c81414] hover:bg-red-50 transition-colors cursor-pointer"
                title="Cerrar sesión"
                aria-label="Cerrar sesión"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => navigate('/login')}
              className="text-xs font-semibold text-[#0d3471] hover:underline"
            >
              Iniciar sesión
            </button>
          )}
        </div>
      </div>
    </header>
  );
};
