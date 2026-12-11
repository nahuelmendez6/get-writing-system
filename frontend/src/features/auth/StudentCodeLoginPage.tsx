import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Sparkles, Users } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { useAuth } from '../../contexts/AuthContext';
import { AuthLayout } from './AuthLayout';

export const StudentCodeLoginPage: React.FC = () => {
  const { studentLogin } = useAuth();
  const navigate = useNavigate();

  const [studentCode, setStudentCode] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const handleStudentSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!studentCode.trim()) return;
    setIsLoading(true);
    const success = await studentLogin(studentCode.trim());
    setIsLoading(false);
    if (success) {
      navigate('/', { replace: true });
    }
  };

  return (
    <AuthLayout>
      <div className="space-y-5">
        <div className="text-center space-y-1">
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-sky-50 text-sky-800 text-[11px] font-bold">
            <Sparkles className="w-3.5 h-3.5" />
            Acceso rápido con código
          </span>
          <h2 className="text-lg font-extrabold text-slate-900">
            ¡Entra a tus deberes!
          </h2>
          <p className="text-xs text-slate-500">
            Escribe tu código de Get Idiomas (por ejemplo{' '}
            <code className="font-mono font-bold text-[#0d3471]">
              GET3-LUCAS-01
            </code>
            ).
          </p>
        </div>

        <form
          onSubmit={(e) => void handleStudentSubmit(e)}
          className="space-y-4"
        >
          <div>
            <label
              htmlFor="login-student-code"
              className="block text-xs font-semibold text-slate-700 mb-1.5"
            >
              Código de alumno
            </label>
            <input
              id="login-student-code"
              type="text"
              autoComplete="off"
              autoCapitalize="characters"
              value={studentCode}
              onChange={(e) => setStudentCode(e.target.value.toUpperCase())}
              required
              placeholder="GET3-LUCAS-01"
              className="w-full px-4 py-3 text-center text-lg font-mono font-extrabold tracking-wider uppercase rounded-2xl border-2 border-sky-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] focus:border-[#0d3471] bg-sky-50/40 focus:bg-white transition-colors text-slate-900"
            />
          </div>

          <Button
            type="submit"
            variant="primary"
            size="md"
            isLoading={isLoading}
            className="w-full py-3 rounded-2xl font-extrabold text-sm shadow-md"
          >
            Entrar a mis deberes
          </Button>
        </form>

        <div className="pt-4 border-t border-slate-100 text-center">
          <p className="text-xs text-slate-500 mb-2">
            ¿Eres familia, docente o alumno Teen con correo propio?
          </p>
          <Link
            to="/login"
            className="inline-flex items-center justify-center gap-1.5 text-xs font-bold text-[#0d3471] hover:text-[#1e4fa4] hover:underline transition-colors"
          >
            <Users className="w-3.5 h-3.5" />
            Iniciar sesión con correo y contraseña
          </Link>
        </div>
      </div>
    </AuthLayout>
  );
};
