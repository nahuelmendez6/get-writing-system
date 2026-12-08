import React from 'react';
import { useNavigate } from 'react-router-dom';
import { GraduationCap, LogOut, Menu } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import type { UserRole } from '../../types';

interface NavbarProps {
  onToggleSidebar: () => void;
}

const ROLE_LABELS: Record<UserRole, string> = {
  admin: 'Dirección',
  teacher: 'Docente',
  student: 'Alumno',
};

const ROLE_BADGE_STYLES: Record<UserRole, string> = {
  admin: 'bg-[#0d3471]/10 text-[#0d3471] border-[#0d3471]/20',
  teacher: 'bg-sky-50 text-sky-800 border-sky-200',
  student: 'bg-emerald-50 text-emerald-800 border-emerald-200',
};

export const Navbar: React.FC<NavbarProps> = ({ onToggleSidebar }) => {
  const { currentUser, role, logout } = useAuth();
  const navigate = useNavigate();

  return (
    <header className="sticky top-0 z-30 bg-white/95 backdrop-blur-md border-b border-slate-200/80 shadow-2xs">
      <div className="px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        {/* Left: Mobile trigger & Get Idiomas brand */}
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onToggleSidebar}
            className="lg:hidden p-2 rounded-xl text-slate-500 hover:text-slate-800 hover:bg-slate-100 transition-colors cursor-pointer"
            aria-label="Abrir menú de navegación"
          >
            <Menu className="w-5 h-5" />
          </button>

          <div className="flex items-center gap-2.5">
            <div className="relative w-8 h-8 rounded-xl bg-[#0d3471] flex items-center justify-center text-white shadow-2xs">
              <GraduationCap className="w-4 h-4 text-white" />
              <span className="absolute -top-0.5 -right-0.5 w-2 h-2 bg-[#c81414] rounded-full ring-2 ring-white" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-bold text-slate-900 tracking-tight text-sm sm:text-base">
                  Get Idiomas
                </span>
                <span className="hidden sm:inline-flex text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 border border-slate-200">
                  Deberes Inteligentes
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Right: Authenticated User & Logout */}
        <div className="flex items-center gap-3">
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
                <div className="w-9 h-9 rounded-xl bg-[#0d3471] text-white font-bold text-xs flex items-center justify-center shadow-2xs">
                  {currentUser.name.slice(0, 2).toUpperCase()}
                </div>
              </div>

              <button
                type="button"
                onClick={() => {
                  logout();
                  navigate('/login');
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
