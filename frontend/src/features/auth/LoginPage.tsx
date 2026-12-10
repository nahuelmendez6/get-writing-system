import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { GraduationCap, KeyRound, Lock, Mail, Sparkles, Users } from 'lucide-react';
import logoGetIdiomas from '../../assets/Logo-Get-Idiomas512.webp';
import { Button } from '../../components/ui/Button';
import { useAuth } from '../../contexts/AuthContext';

type LoginTab = 'student' | 'account';

export const LoginPage: React.FC = () => {
  const { login, studentLogin } = useAuth();
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState<LoginTab>('student');
  const [studentCode, setStudentCode] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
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
          <div className="py-7 px-6 sm:px-8">
            {/* Role mode switcher */}
            <div
              role="tablist"
              aria-label="Tipo de acceso"
              className="grid grid-cols-2 gap-1.5 p-1 rounded-2xl bg-slate-100 mb-6"
            >
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === 'student'}
                onClick={() => setActiveTab('student')}
                className={`flex items-center justify-center gap-1.5 py-2.5 px-3 rounded-xl text-xs font-bold transition-all cursor-pointer ${
                  activeTab === 'student'
                    ? 'bg-white text-[#0d3471] shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <GraduationCap className="w-4 h-4" />
                Soy alumno
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === 'account'}
                onClick={() => setActiveTab('account')}
                className={`flex items-center justify-center gap-1.5 py-2.5 px-3 rounded-xl text-xs font-bold transition-all cursor-pointer ${
                  activeTab === 'account'
                    ? 'bg-white text-[#0d3471] shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <Users className="w-4 h-4" />
                Familias y Docentes
              </button>
            </div>

            {activeTab === 'student' ? (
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
                      onChange={(e) =>
                        setStudentCode(e.target.value.toUpperCase())
                      }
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

                <p className="text-[11px] text-center text-slate-400">
                  ¿Eres alumno Teen con correo propio? Puedes entrar en{' '}
                  <button
                    type="button"
                    onClick={() => setActiveTab('account')}
                    className="underline font-semibold text-[#0d3471] cursor-pointer"
                  >
                    Familias y Docentes
                  </button>
                  .
                </p>
              </div>
            ) : (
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
                      contraseña inicial es el{' '}
                      <strong>nombre+apellido</strong> de tu hijo/a en minúsculas
                      y sin espacios (ej. <code className="font-mono">lucasmartin</code>).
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
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
