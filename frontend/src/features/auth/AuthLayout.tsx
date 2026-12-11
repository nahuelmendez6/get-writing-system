import React from 'react';
import logoGetIdiomas from '../../assets/Logo-Get-Idiomas512.webp';

interface AuthLayoutProps {
  children: React.ReactNode;
}

export const AuthLayout: React.FC<AuthLayoutProps> = ({ children }) => {
  return (
    <div className="min-h-screen bg-gradient-to-br from-[#061734] via-[#0a2754] to-slate-950 flex flex-col justify-center py-12 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center">
        <div className="mx-auto w-20 h-20 rounded-full bg-white p-1 shadow-2xl shadow-black/30 mb-4 ring-4 ring-white/20 flex items-center justify-center">
          <img
            src={logoGetIdiomas}
            alt="Logo Get Idiomas"
            className="w-full h-full rounded-full object-contain"
          />
        </div>
        <h1 className="text-3xl font-extrabold text-white tracking-tight">
          Get Idiomas
        </h1>
        <p className="mt-2 text-sm text-sky-200/85">
          Plataforma de Deberes Inteligentes y Seguimiento Académico
        </p>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md px-4 sm:px-0">
        <div className="bg-white shadow-2xl rounded-3xl border border-slate-200/90 overflow-hidden">
          <div className="h-1.5 bg-gradient-to-r from-[#0d3471] via-[#1e4fa4] to-[#c81414]" />
          <div className="py-7 px-6 sm:px-8">{children}</div>
        </div>
      </div>
    </div>
  );
};
