import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { GraduationCap, KeyRound, Lock, Mail } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { useAuth } from '../../contexts/AuthContext';
import { AuthLayout } from './AuthLayout';

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const handleAccountSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    const success = await login(email.trim(), password);
    setIsLoading(false);
    if (success) {
      navigate('/', { replace: true });
    }
  };

  return (
    <AuthLayout>
      <div>
        <div className="mb-5">
          <h2 className="text-lg font-bold text-slate-900 leading-tight">
            Acceso Familias, Docentes y Dirección
          </h2>
          <p className="text-xs text-slate-500 mt-1">
            Introduce tu correo electrónico y contraseña para continuar.
          </p>
        </div>

        <div className="mb-5 p-3.5 rounded-2xl bg-slate-50 border border-slate-200/90 flex items-start gap-3">
          <KeyRound className="w-4 h-4 text-[#0d3471] flex-shrink-0 mt-0.5" />
          <div className="text-xs text-slate-600 leading-relaxed space-y-1">
            <p>
              <strong className="text-slate-900">Familias:</strong> la
              contraseña inicial es el <strong>nombre+apellido</strong> de tu
              hijo/a en minúsculas y sin espacios (ej.{' '}
              <code className="font-mono">lucasmartin</code>).
            </p>
            <p>
              <strong className="text-slate-900">Docentes:</strong> la
              contraseña inicial es tu <strong>DNI</strong>.
            </p>
          </div>
        </div>

        <form
          onSubmit={(e) => void handleAccountSubmit(e)}
          className="space-y-4"
        >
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
              Contraseña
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

        <div className="mt-6 pt-4 border-t border-slate-100 text-center">
          <p className="text-xs text-slate-500 mb-2">
            ¿Eres alumno y tienes un código de acceso?
          </p>
          <Link
            to="/login/codigo"
            className="inline-flex items-center justify-center gap-1.5 text-xs font-bold text-[#0d3471] hover:text-[#1e4fa4] hover:underline transition-colors"
          >
            <GraduationCap className="w-4 h-4" />
            Entrar con código de alumno
          </Link>
        </div>
      </div>
    </AuthLayout>
  );
};
