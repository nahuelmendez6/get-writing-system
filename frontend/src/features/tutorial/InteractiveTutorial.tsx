import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Compass,
  ExternalLink,
  Sparkles,
  X,
} from 'lucide-react';
import { Button } from '../../components/ui/Button';
import type { UserRole } from '../../types';
import {
  getTutorialStepsForRole,
  type TutorialStep,
} from './tutorialSteps';

interface InteractiveTutorialProps {
  isOpen: boolean;
  role: UserRole;
  onClose: (completed: boolean) => void;
  onEnsureSidebarOpen?: (open: boolean) => void;
}

interface TargetRect {
  top: number;
  left: number;
  width: number;
  height: number;
}

const SPOTLIGHT_PADDING = 8;

export const InteractiveTutorial: React.FC<InteractiveTutorialProps> = ({
  isOpen,
  role,
  onClose,
  onEnsureSidebarOpen,
}) => {
  const navigate = useNavigate();
  const location = useLocation();
  const steps = useMemo(() => getTutorialStepsForRole(role), [role]);
  const [stepIndex, setStepIndex] = useState(0);
  const [targetRect, setTargetRect] = useState<TargetRect | null>(null);

  const currentStep: TutorialStep | undefined = steps[stepIndex];
  const isFirst = stepIndex === 0;
  const isLast = stepIndex === steps.length - 1;

  // Reset to first step whenever reopened
  useEffect(() => {
    if (isOpen) {
      setStepIndex(0);
    }
  }, [isOpen, role]);

  const measureTarget = useCallback(() => {
    if (!isOpen || !currentStep?.selector || typeof document === 'undefined') {
      setTargetRect(null);
      return;
    }
    const el = document.querySelector(currentStep.selector);
    if (!el) {
      setTargetRect(null);
      return;
    }
    const rect = el.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) {
      setTargetRect(null);
      return;
    }
    setTargetRect({
      top: rect.top,
      left: rect.left,
      width: rect.width,
      height: rect.height,
    });
  }, [isOpen, currentStep]);

  // Open mobile sidebar when step highlights a sidebar nav item
  useEffect(() => {
    if (!isOpen || !currentStep) return;
    if (currentStep.requiresSidebar) {
      onEnsureSidebarOpen?.(true);
    } else {
      onEnsureSidebarOpen?.(false);
    }
  }, [isOpen, currentStep, onEnsureSidebarOpen]);

  // Measure target element with slight delay for sidebar transition / route render
  useEffect(() => {
    if (!isOpen) {
      setTargetRect(null);
      return;
    }
    const timer = window.setTimeout(() => {
      if (currentStep?.selector) {
        const el = document.querySelector(currentStep.selector);
        el?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
      measureTarget();
    }, 180);

    window.addEventListener('resize', measureTarget);
    window.addEventListener('scroll', measureTarget, true);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener('resize', measureTarget);
      window.removeEventListener('scroll', measureTarget, true);
    };
  }, [isOpen, currentStep, location.pathname, measureTarget]);

  const handleNext = useCallback(() => {
    if (isLast) {
      onEnsureSidebarOpen?.(false);
      onClose(true);
    } else {
      setStepIndex((i) => Math.min(i + 1, steps.length - 1));
    }
  }, [isLast, onClose, onEnsureSidebarOpen, steps.length]);

  const handlePrev = useCallback(() => {
    setStepIndex((i) => Math.max(i - 1, 0));
  }, []);

  const handleSkip = useCallback(() => {
    onEnsureSidebarOpen?.(false);
    onClose(false);
  }, [onClose, onEnsureSidebarOpen]);

  // Keyboard navigation
  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        handleSkip();
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        handleNext();
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        handlePrev();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, handleNext, handlePrev, handleSkip]);

  if (!isOpen || !currentStep) return null;

  // Compute smart floating card position
  const viewportWidth =
    typeof window !== 'undefined' ? window.innerWidth : 1280;
  const viewportHeight =
    typeof window !== 'undefined' ? window.innerHeight : 800;
  const cardWidth = Math.min(390, viewportWidth - 32);

  let cardStyle: React.CSSProperties;
  if (!targetRect || viewportWidth < 768) {
    // Centered modal style on mobile or welcome/closing steps
    cardStyle = {
      position: 'fixed',
      top: '50%',
      left: '50%',
      transform: 'translate(-50%, -50%)',
      width: cardWidth,
    };
  } else if (targetRect.left < 280 && targetRect.left + targetRect.width + 24 + cardWidth < viewportWidth) {
    // Place to the right of sidebar item
    const clampedTop = Math.min(
      Math.max(targetRect.top - 16, 20),
      viewportHeight - 310,
    );
    cardStyle = {
      position: 'fixed',
      top: clampedTop,
      left: targetRect.left + targetRect.width + 20,
      width: cardWidth,
    };
  } else {
    // Place below (or above if near bottom) navbar / content element
    const spaceBelow = viewportHeight - (targetRect.top + targetRect.height);
    const placeBelow = spaceBelow >= 270;
    const desiredLeft = Math.min(
      Math.max(targetRect.left + targetRect.width / 2 - cardWidth / 2, 16),
      viewportWidth - cardWidth - 16,
    );
    cardStyle = {
      position: 'fixed',
      left: desiredLeft,
      top: placeBelow
        ? targetRect.top + targetRect.height + 16
        : Math.max(16, targetRect.top - 270),
      width: cardWidth,
    };
  }

  const progressPct = Math.round(((stepIndex + 1) / steps.length) * 100);
  const canNavigateToStep =
    Boolean(currentStep.route) && location.pathname !== currentStep.route;

  return (
    <div
      className="fixed inset-0 z-[70]"
      role="dialog"
      aria-modal="true"
      aria-label="Tutorial interactivo de Get Idiomas"
    >
      {/* Backdrop or Spotlight Cutout */}
      {targetRect ? (
        <>
          {/* Clickable dim layer to avoid accidental clicks behind */}
          <div
            className="fixed inset-0 bg-transparent"
            onClick={handleSkip}
            aria-hidden="true"
          />
          <div
            aria-hidden="true"
            className="fixed rounded-2xl pointer-events-none transition-all duration-300 ease-out ring-2 ring-sky-300 shadow-[0_0_0_9999px_rgba(6,23,52,0.62)]"
            style={{
              top: Math.max(4, targetRect.top - SPOTLIGHT_PADDING),
              left: Math.max(4, targetRect.left - SPOTLIGHT_PADDING),
              width: targetRect.width + SPOTLIGHT_PADDING * 2,
              height: targetRect.height + SPOTLIGHT_PADDING * 2,
            }}
          />
        </>
      ) : (
        <div
          className="fixed inset-0 bg-[#061734]/65 backdrop-blur-[2px]"
          onClick={handleSkip}
          aria-hidden="true"
        />
      )}

      {/* Floating Tutorial Card */}
      <div
        style={cardStyle}
        className="z-[71] bg-white rounded-3xl border border-slate-200 shadow-2xl overflow-hidden transition-all duration-300"
      >
        {/* Progress strip */}
        <div className="h-1.5 w-full bg-slate-100">
          <div
            className="h-full bg-gradient-to-r from-[#0d3471] to-[#c81414] transition-all duration-300"
            style={{ width: `${progressPct}%` }}
          />
        </div>

        <div className="p-5 space-y-4">
          {/* Header */}
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-2">
              <span className="w-8 h-8 rounded-xl bg-[#0d3471] text-white flex items-center justify-center flex-shrink-0 shadow-xs">
                {isLast ? (
                  <CheckCircle2 className="w-4 h-4" />
                ) : isFirst ? (
                  <Sparkles className="w-4 h-4" />
                ) : (
                  <Compass className="w-4 h-4" />
                )}
              </span>
              <div>
                <p className="text-[10px] font-bold uppercase tracking-wider text-[#0d3471]">
                  Tutorial interactivo · Paso {stepIndex + 1} de {steps.length}
                </p>
                <h3 className="text-sm font-extrabold text-slate-900 leading-snug">
                  {currentStep.title}
                </h3>
              </div>
            </div>

            <button
              type="button"
              onClick={handleSkip}
              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors cursor-pointer"
              aria-label="Cerrar tutorial"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {/* Body */}
          <p className="text-xs text-slate-600 leading-relaxed">
            {currentStep.description}
          </p>

          {currentStep.tip && (
            <div className="p-2.5 rounded-xl bg-sky-50/90 border border-sky-200/70 text-[11px] text-sky-900 leading-relaxed">
              <strong>Consejo:</strong> {currentStep.tip}
            </div>
          )}

          {canNavigateToStep && currentStep.route && (
            <button
              type="button"
              onClick={() => {
                navigate(currentStep.route!);
                onEnsureSidebarOpen?.(false);
              }}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-sky-50 text-[#0d3471] text-xs font-bold transition-colors cursor-pointer"
            >
              <ExternalLink className="w-3.5 h-3.5" />
              {currentStep.routeLabel ?? 'Abrir esta sección'}
            </button>
          )}

          {/* Step dots */}
          <div className="flex items-center justify-center gap-1.5 pt-1">
            {steps.map((s, idx) => (
              <button
                key={s.id}
                type="button"
                onClick={() => setStepIndex(idx)}
                aria-label={`Ir al paso ${idx + 1}`}
                className={`h-2 rounded-full transition-all cursor-pointer ${
                  idx === stepIndex
                    ? 'w-6 bg-[#0d3471]'
                    : idx < stepIndex
                      ? 'w-2 bg-sky-300'
                      : 'w-2 bg-slate-200 hover:bg-slate-300'
                }`}
              />
            ))}
          </div>

          {/* Controls */}
          <div className="pt-2 border-t border-slate-100 flex items-center justify-between gap-2">
            <button
              type="button"
              onClick={handleSkip}
              className="text-xs font-semibold text-slate-400 hover:text-slate-700 cursor-pointer"
            >
              Saltar
            </button>

            <div className="flex items-center gap-2">
              {!isFirst && (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handlePrev}
                  icon={<ArrowLeft className="w-3.5 h-3.5" />}
                >
                  Anterior
                </Button>
              )}
              <Button
                type="button"
                variant="primary"
                size="sm"
                onClick={handleNext}
                icon={
                  isLast ? (
                    <CheckCircle2 className="w-3.5 h-3.5" />
                  ) : (
                    <ArrowRight className="w-3.5 h-3.5" />
                  )
                }
              >
                {isLast ? 'Finalizar' : 'Siguiente'}
              </Button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
