import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  BookOpen,
  Bug,
  ClipboardCheck,
  FolderKanban,
  ShieldCheck,
  Users,
  type LucideIcon,
} from 'lucide-react';
import logoGetIdiomas from '../../assets/Logo-Get-Idiomas512.webp';
import { useAuth } from '../../contexts/AuthContext';

interface SidebarProps {
  isOpen: boolean;
  onClose: () => void;
  onOpenFeedback?: () => void;
}

interface NavSection {
  title: string;
  items: {
    to: string;
    label: string;
    icon: LucideIcon;
    tourId: string;
  }[];
}

export const Sidebar: React.FC<SidebarProps> = ({
  isOpen,
  onClose,
  onOpenFeedback,
}) => {
  const { role } = useAuth();
  const canSubmitFeedback =
    role === 'superadmin' || role === 'admin' || role === 'teacher';

  const adminSections: NavSection[] = [
    {
      title: 'Get 10',
      items: [
        {
          to: '/homework',
          label: 'Deberes IA',
          icon: ClipboardCheck,
          tourId: 'nav-homework',
        },
        {
          to: '/homework/dashboard',
          label: 'Seguimiento Deberes',
          icon: BarChart3,
          tourId: 'nav-homework-dashboard',
        },
      ],
    },
    {
      title: 'Administración',
      items: [
        {
          to: '/courses',
          label: 'Cursos',
          icon: BookOpen,
          tourId: 'nav-courses',
        },
        {
          to: '/curriculum',
          label: 'Currículos y Booklets',
          icon: FolderKanban,
          tourId: 'nav-curriculum',
        },
        {
          to: '/users',
          label: 'Gestión de Usuarios',
          icon: Users,
          tourId: 'nav-users',
        },
      ],
    },
  ];

  const teacherSections: NavSection[] = [
    {
      title: 'Get 10',
      items: [
        {
          to: '/homework',
          label: 'Deberes IA',
          icon: ClipboardCheck,
          tourId: 'nav-homework',
        },
        {
          to: '/homework/dashboard',
          label: 'Seguimiento Deberes',
          icon: BarChart3,
          tourId: 'nav-homework-dashboard',
        },
      ],
    },
    {
      title: 'Gestión Académica',
      items: [
        {
          to: '/courses',
          label: 'Mis Cursos',
          icon: BookOpen,
          tourId: 'nav-courses',
        },
        {
          to: '/curriculum',
          label: 'Currículos y Booklets',
          icon: FolderKanban,
          tourId: 'nav-curriculum',
        },
      ],
    },
  ];

  const studentSections: NavSection[] = [
    {
      title: 'Mi Práctica',
      items: [
        {
          to: '/student/homework',
          label: 'Mis Deberes',
          icon: ClipboardCheck,
          tourId: 'nav-student-homework',
        },
      ],
    },
  ];

  const parentSections: NavSection[] = [
    {
      title: 'Área de Familias',
      items: [
        {
          to: '/parent',
          label: 'Mis Hijos y Deberes',
          icon: Users,
          tourId: 'nav-parent',
        },
      ],
    },
  ];

  const superadminSections: NavSection[] = [
    {
      title: 'Sistema (SuperAdmin)',
      items: [
        {
          to: '/backoffice',
          label: 'Panel de Control',
          icon: Activity,
          tourId: 'nav-backoffice',
        },
      ],
    },
    ...adminSections,
  ];

  const sections =
    role === 'superadmin'
      ? superadminSections
      : role === 'admin'
        ? adminSections
        : role === 'teacher'
          ? teacherSections
          : role === 'parent'
            ? parentSections
            : studentSections;

  return (
    <>
      {/* Mobile backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/40 backdrop-blur-xs lg:hidden"
          onClick={onClose}
        />
      )}

      {/* Sidebar container */}
      <aside
        className={`fixed top-0 bottom-0 left-0 z-40 w-64 bg-gradient-to-br from-[#061734] via-[#0a2754] to-slate-950 text-white border-r border-white/10 shadow-2xl shadow-[#061734]/30 transition-transform duration-200 ease-in-out lg:translate-x-0 ${
          isOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex flex-col h-full">
          {/* Get Idiomas brand header */}
          <div className="h-16 flex items-center px-5 border-b border-white/10 gap-3 bg-white/[0.03]">
            <img
              src={logoGetIdiomas}
              alt="Logo Get Idiomas"
              className="w-10 h-10 rounded-full object-contain bg-white p-0.5 shadow-md ring-2 ring-white/25 flex-shrink-0"
            />
            <div className="min-w-0">
              <span className="font-bold text-white text-[15px] tracking-tight truncate block leading-tight">
                Get Idiomas
              </span>
              <span className="text-[10px] text-sky-300/90 font-semibold tracking-wider uppercase block mt-0.5">
                Get 10
              </span>
            </div>
          </div>

          {/* Navigation Links */}
          <div className="flex-1 py-5 px-3 space-y-6 overflow-y-auto sidebar-scroll">
            {sections.map((section) => (
              <div key={section.title} className="space-y-1">
                <div className="px-3 pb-1.5 text-[10px] font-bold uppercase tracking-wider text-sky-200/55">
                  {section.title}
                </div>
                {section.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === '/homework'}
                      data-tour={item.tourId}
                      onClick={() => onClose()}
                      className={({ isActive }) =>
                        `group relative flex items-center justify-between px-3 py-2.5 rounded-xl text-xs font-medium transition-all ${
                          isActive
                            ? 'bg-white/15 text-white font-semibold shadow-sm ring-1 ring-white/15'
                            : 'text-slate-300 hover:bg-white/10 hover:text-white'
                        }`
                      }
                    >
                      {({ isActive }) => (
                        <>
                          {isActive && (
                            <span className="absolute left-0 top-1.5 bottom-1.5 w-1 rounded-r-md bg-[#c81414]" />
                          )}
                          <div className="flex items-center gap-2.5 min-w-0">
                            <Icon
                              className={`w-4 h-4 flex-shrink-0 transition-colors ${
                                isActive
                                  ? 'text-white'
                                  : 'text-sky-200/70 group-hover:text-white'
                              }`}
                            />
                            <span className="truncate">{item.label}</span>
                          </div>
                        </>
                      )}
                    </NavLink>
                  );
                })}
              </div>
            ))}
          </div>

          {/* Bottom Staff Feedback Button + Institutional Privacy Note */}
          <div className="p-3 border-t border-white/10 bg-[#061734]/40 space-y-2.5">
            {canSubmitFeedback && onOpenFeedback && (
              <button
                type="button"
                onClick={() => {
                  onClose();
                  onOpenFeedback();
                }}
                className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl bg-white/10 hover:bg-white/15 border border-white/15 text-xs font-semibold text-white transition-colors cursor-pointer"
              >
                <Bug className="w-3.5 h-3.5 text-amber-300" />
                <span>Reportar bug / sugerencia</span>
              </button>
            )}
            <div className="p-3 rounded-xl bg-white/[0.07] border border-white/10 text-xs">
              <div className="flex items-center gap-2 text-white font-semibold mb-1">
                <ShieldCheck className="w-4 h-4 text-sky-300" />
                <span className="text-[11px]">Entorno Seguro</span>
              </div>
              <p className="text-[10px] text-slate-300/85 leading-relaxed">
                Sesiones protegidas con JWT, bandas privadas docentes y práctica
                guiada sin chat libre.
              </p>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
};
