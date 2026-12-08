import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { GraduationCap, KeyRound, Lock, Mail } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { useAuth } from '../../contexts/AuthContext';

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    const success = await login(email.trim(), password);
    setIsLoading(false);
    if (success) {
      navigate('/', { replace: true });
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#061734] via-[#0a2754] to-slate-950 flex flex-col justify-center py-12 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center">
        <div className="relative mx-auto w-14 h-14 rounded-2xl bg-[#0d3471] flex items-center justify-center text-white shadow-xl shadow-[#0d3471]/30 mb-4 border border-white/10">
          <GraduationCap className="w-8 h-8 text-white" />
          <span className="absolute -top-1 -right-1 w-3.5 h-3.5 bg-[#c81414] rounded-full ring-2 ring-[#061734]" />
        </div>
        <h1 className="text-3xl font-extrabold text-white tracking-tight">
          Get Idiomas
        </h1>
        <p className="mt-2 text-sm text-slate-300">
          Plataforma de Deberes Inteligentes y Seguimiento Académico
        </p>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md px-4 sm:px-0">
        <div className="bg-white py-8 px-6 sm:px-8 shadow-2xl rounded-3xl border border-slate-100">
          <div className="mb-6">
            <h2 className="text-lg font-bold text-slate-900">
              Acceso a la plataforma
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              Introduce tu correo institucional y tu contraseña para continuar.
            </p>
          </div>

          <div className="mb-5 p-3.5 rounded-2xl bg-slate-50 border border-slate-200/90 flex items-start gap-3">
            <KeyRound className="w-4 h-4 text-[#0d3471] flex-shrink-0 mt-0.5" />
            <p className="text-xs text-slate-600 leading-relaxed">
              <strong className="text-slate-900">Primer acceso:</strong> la
              contraseña inicial de cada usuario es su <strong>DNI</strong>.
            </p>
          </div>

          <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
            <div>
              <label
                htmlFor="login-email"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Correo electrónico
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                <input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  placeholder="nombre@getidiomas.com"
                  className="w-full pl-9 pr-3 py-2 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white transition-colors text-slate-800"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="login-password"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                Contraseña (DNI inicial)
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                <input
                  id="login-password"
                  type="password"
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  placeholder="Introduce tu contraseña"
                  className="w-full pl-9 pr-3 py-2 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white transition-colors text-slate-800"
                />
              </div>
            </div>

            <div className="pt-2">
              <Button
                type="submit"
                variant="primary"
                size="md"
                isLoading={isLoading}
                className="w-full py-2.5 rounded-xl font-bold text-sm shadow-md"
              >
                Iniciar sesión
              </Button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
};
