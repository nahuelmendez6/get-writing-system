import React, { useState } from 'react';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  KeyRound,
  Mail,
} from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Modal } from '../../components/ui/Modal';
import type { AdminUser } from '../../services/adminApi';

interface UserCredentialsModalProps {
  user: AdminUser | null;
  onClose: () => void;
}

export const UserCredentialsModal: React.FC<UserCredentialsModalProps> = ({
  user,
  onClose,
}) => {
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  if (!user) return null;

  const delivery = user.credentials_delivery ?? null;
  const inlineParent = user.inline_parent_credentials ?? null;

  const copyText = async (key: string, value: string) => {
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      await navigator.clipboard.writeText(value);
    }
    setCopiedKey(key);
    setTimeout(() => setCopiedKey((curr) => (curr === key ? null : curr)), 2000);
  };

  return (
    <Modal
      isOpen={Boolean(user)}
      onClose={onClose}
      title="Credenciales de acceso generadas"
      subtitle={`Cuenta creada para ${user.full_name}. Guarda o copia estos datos antes de cerrar esta ventana.`}
      maxWidth="lg"
    >
      <div className="space-y-4">
        {delivery && (
          <div
            className={`p-3.5 rounded-2xl border flex items-start gap-2.5 text-xs ${
              delivery.email_sent
                ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                : 'bg-amber-50 border-amber-200 text-amber-900'
            }`}
          >
            {delivery.email_sent ? (
              <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0 mt-0.5" />
            ) : (
              <AlertTriangle className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
            )}
            <div className="space-y-0.5">
              <p className="font-bold">
                {delivery.email_sent
                  ? 'Correo de bienvenida enviado'
                  : 'Credenciales listas para compartir manualmente'}
              </p>
              <p>{delivery.detail}</p>
            </div>
          </div>
        )}

        <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-4 space-y-3">
          <div className="flex items-center gap-2 text-xs font-bold text-slate-800">
            <KeyRound className="w-4 h-4 text-[#0d3471]" />
            Datos de acceso ({user.full_name})
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {delivery?.login_email && (
              <div className="bg-white rounded-xl border border-slate-200 p-3 flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-[11px] font-semibold text-slate-500">
                    Usuario (correo)
                  </p>
                  <p className="text-xs font-mono font-bold text-slate-900 truncate">
                    {delivery.login_email}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => void copyText('email', delivery.login_email!)}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-[#0d3471] hover:bg-sky-50 cursor-pointer flex-shrink-0"
                  title="Copiar correo"
                >
                  {copiedKey === 'email' ? (
                    <Check className="w-4 h-4 text-emerald-600" />
                  ) : (
                    <Copy className="w-4 h-4" />
                  )}
                </button>
              </div>
            )}

            {delivery?.initial_password && (
              <div className="bg-white rounded-xl border border-slate-200 p-3 flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-[11px] font-semibold text-slate-500">
                    Contraseña inicial{' '}
                    {delivery.password_auto_generated ? '(automática)' : ''}
                  </p>
                  <p className="text-xs font-mono font-bold text-[#0d3471] truncate">
                    {delivery.initial_password}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    void copyText('password', delivery.initial_password!)
                  }
                  className="p-1.5 rounded-lg text-slate-400 hover:text-[#0d3471] hover:bg-sky-50 cursor-pointer flex-shrink-0"
                  title="Copiar contraseña"
                >
                  {copiedKey === 'password' ? (
                    <Check className="w-4 h-4 text-emerald-600" />
                  ) : (
                    <Copy className="w-4 h-4" />
                  )}
                </button>
              </div>
            )}

            {delivery?.student_access_code && (
              <div className="bg-white rounded-xl border border-slate-200 p-3 flex items-center justify-between gap-2 sm:col-span-2">
                <div className="min-w-0">
                  <p className="text-[11px] font-semibold text-slate-500">
                    Código rápido de alumno
                  </p>
                  <p className="text-xs font-mono font-bold text-[#0d3471] truncate">
                    {delivery.student_access_code}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    void copyText('code', delivery.student_access_code!)
                  }
                  className="p-1.5 rounded-lg text-slate-400 hover:text-[#0d3471] hover:bg-sky-50 cursor-pointer flex-shrink-0"
                  title="Copiar código"
                >
                  {copiedKey === 'code' ? (
                    <Check className="w-4 h-4 text-emerald-600" />
                  ) : (
                    <Copy className="w-4 h-4" />
                  )}
                </button>
              </div>
            )}
          </div>

          {delivery?.shareable_message && (
            <div className="pt-1 flex justify-end">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() =>
                  void copyText('msg', delivery.shareable_message)
                }
                icon={
                  copiedKey === 'msg' ? (
                    <Check className="w-3.5 h-3.5 text-emerald-600" />
                  ) : (
                    <Copy className="w-3.5 h-3.5" />
                  )
                }
              >
                {copiedKey === 'msg'
                  ? 'Mensaje copiado'
                  : 'Copiar mensaje completo'}
              </Button>
            </div>
          )}
        </div>

        {inlineParent && (
          <div className="rounded-2xl border border-sky-200 bg-sky-50/50 p-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-bold text-slate-800">
                <Mail className="w-4 h-4 text-[#0d3471]" />
                Cuenta de padre/tutor creada ({inlineParent.full_name})
              </div>
              <span
                className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                  inlineParent.email_sent
                    ? 'bg-emerald-100 text-emerald-800'
                    : 'bg-amber-100 text-amber-800'
                }`}
              >
                {inlineParent.email_sent ? 'Email enviado' : 'Copia manual'}
              </span>
            </div>

            <p className="text-[11px] text-slate-600">{inlineParent.detail}</p>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="bg-white rounded-xl border border-slate-200 p-3 flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-[11px] font-semibold text-slate-500">
                    Correo del padre/tutor
                  </p>
                  <p className="text-xs font-mono font-bold text-slate-900 truncate">
                    {inlineParent.email}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => void copyText('p-email', inlineParent.email)}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-[#0d3471] hover:bg-sky-50 cursor-pointer flex-shrink-0"
                  title="Copiar correo del padre"
                >
                  {copiedKey === 'p-email' ? (
                    <Check className="w-4 h-4 text-emerald-600" />
                  ) : (
                    <Copy className="w-4 h-4" />
                  )}
                </button>
              </div>

              <div className="bg-white rounded-xl border border-slate-200 p-3 flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-[11px] font-semibold text-slate-500">
                    Contraseña inicial
                  </p>
                  <p className="text-xs font-mono font-bold text-[#0d3471] truncate">
                    {inlineParent.initial_password}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    void copyText('p-pw', inlineParent.initial_password)
                  }
                  className="p-1.5 rounded-lg text-slate-400 hover:text-[#0d3471] hover:bg-sky-50 cursor-pointer flex-shrink-0"
                  title="Copiar contraseña del padre"
                >
                  {copiedKey === 'p-pw' ? (
                    <Check className="w-4 h-4 text-emerald-600" />
                  ) : (
                    <Copy className="w-4 h-4" />
                  )}
                </button>
              </div>
            </div>

            {inlineParent.shareable_message && (
              <div className="flex justify-end">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    void copyText('p-msg', inlineParent.shareable_message)
                  }
                  icon={
                    copiedKey === 'p-msg' ? (
                      <Check className="w-3.5 h-3.5 text-emerald-600" />
                    ) : (
                      <Copy className="w-3.5 h-3.5" />
                    )
                  }
                >
                  {copiedKey === 'p-msg'
                    ? 'Mensaje del padre copiado'
                    : 'Copiar mensaje del padre'}
                </Button>
              </div>
            )}
          </div>
        )}

        <p className="text-[11px] text-slate-500">
          Por seguridad, la contraseña inicial solo se muestra en este momento y
          nunca se almacena en texto plano.
        </p>

        <div className="pt-2 border-t border-slate-100 flex justify-end">
          <Button type="button" variant="primary" size="sm" onClick={onClose}>
            Entendido
          </Button>
        </div>
      </div>
    </Modal>
  );
};
