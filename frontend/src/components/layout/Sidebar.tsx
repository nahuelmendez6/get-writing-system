import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  BarChart3,
  BookOpen,
  ClipboardCheck,
  GraduationCap,
  ShieldCheck,
  Users,
  type LucideIcon,
} from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';

interface SidebarProps {
  isOpen: boolean;
  onClose: () => void;
}

interface NavSection {
  title: string;
  items: {
    to: string;
    label: string;
    icon: LucideIcon;
  }[];
}

export const Sidebar: React.FC<SidebarProps> = ({ isOpen, onClose }) => {
  const { role } = useAuth();

  const adminSections: NavSection[] = [
    {
      title: 'Deberes Inteligentes',
      items: [
        { to: '/homework', label: 'Deberes IA', icon: ClipboardCheck },
        {
          to: '/homework/dashboard',
          label: 'Seguimiento Deberes',
          icon: BarChart3,
        },
      ],
    },
    {
      title: 'Administración',
      items: [
        { to: '/courses', label: 'Cursos', icon: BookOpen },
        { to: '/users', label: 'Gestión de Usuarios', icon: Users },
      ],
    },
  ];

  const teacherSections: NavSection[] = [
    {
      title: 'Deberes Inteligentes',
      items: [
        { to: '/homework', label: 'Deberes IA', icon: ClipboardCheck },
        {
          to: '/homework/dashboard',
          label: 'Seguimiento Deberes',
          icon: BarChart3,
        },
      ],
    },
    {
      title: 'Gestión Académica',
      items: [{ to: '/courses', label: 'Mis Cursos', icon: BookOpen }],
    },
  ];

  const studentSections: NavSection[] = [
    {
      title: 'Mi Práctica',
      items: [
        { to: '/student/homework', label: 'Mis Deberes', icon: ClipboardCheck },
      ],
    },
  ];

  const sections =
    role === 'admin'
      ? adminSections
      : role === 'teacher'
        ? teacherSections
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
        className={`fixed top-0 bottom-0 left-0 z-40 w-64 bg-white border-r border-slate-200/80 transition-transform duration-200 ease-in-out lg:translate-x-0 ${
          isOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex flex-col h-full">
          {/* Get Idiomas brand header */}
          <div className="h-16 flex items-center px-5 border-b border-slate-200/80 gap-3 bg-white">
            <div className="relative w-9 h-9 rounded-xl bg-[#0d3471] flex items-center justify-center text-white shadow-xs flex-shrink-0">
              <GraduationCap className="w-5 h-5 text-white" />
              <span className="absolute -top-0.5 -right-0.5 w-2.5 h-2.5 bg-[#c81414] rounded-full ring-2 ring-white" />
            </div>
            <div className="min-w-0">
              <span className="font-bold text-slate-900 text-sm tracking-tight truncate block">
                Get Idiomas
              </span>
              <span className="text-[10px] text-[#0d3471] font-bold tracking-wider uppercase block">
                Deberes Inteligentes
              </span>
            </div>
          </div>

          {/* Navigation Links */}
          <div className="flex-1 py-4 px-3 space-y-6 overflow-y-auto">
            {sections.map((section) => (
              <div key={section.title} className="space-y-1">
                <div className="px-3 pb-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  {section.title}
                </div>
                {section.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === '/homework'}
                      onClick={() => onClose()}
                      className={({ isActive }) =>
                        `group relative flex items-center justify-between px-3 py-2 rounded-xl text-xs font-medium transition-all ${
                          isActive
                            ? 'bg-[#0d3471]/10 text-[#0d3471] font-semibold'
                            : 'text-slate-600 hover:bg-slate-100/80 hover:text-slate-900'
                        }`
                      }
                    >
                      {({ isActive }) => (
                        <>
                          {isActive && (
                            <span className="absolute left-0 top-1.5 bottom-1.5 w-1 rounded-r-md bg-[#0d3471]" />
                          )}
                          <div className="flex items-center gap-2.5 min-w-0">
                            <Icon
                              className={`w-4 h-4 flex-shrink-0 transition-colors ${
                                isActive
                                  ? 'text-[#0d3471]'
                                  : 'text-slate-400 group-hover:text-slate-700'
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

          {/* Bottom Institutional Privacy Note */}
          <div className="p-3 border-t border-slate-200/80 bg-slate-50/50">
            <div className="p-3 rounded-xl bg-white border border-slate-200/90 text-xs shadow-2xs">
              <div className="flex items-center gap-2 text-slate-800 font-semibold mb-1">
                <ShieldCheck className="w-4 h-4 text-[#0d3471]" />
                <span className="text-[11px]">Entorno Seguro</span>
              </div>
              <p className="text-[10px] text-slate-500 leading-relaxed">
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
