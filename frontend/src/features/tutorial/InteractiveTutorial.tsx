import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Compass,
  ExternalLink,
  ListChecks,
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
  const [showChapterMenu, setShowChapterMenu] = useState(false);

  const currentStep: TutorialStep | undefined = steps[stepIndex];
  const isFirst = stepIndex === 0;
  const isLast = stepIndex === steps.length - 1;

  // Group chapters for the quick-jump index
  const chapters = useMemo(() => {
    const map = new Map<
      string,
      { chapter: string; startIndex: number; count: number }
    >();
    steps.forEach((step, idx) => {
      const existing = map.get(step.chapter);
      if (existing) {
        existing.count += 1;
      } else {
        map.set(step.chapter, {
          chapter: step.chapter,
          startIndex: idx,
          count: 1,
        });
      }
    });
    return Array.from(map.values());
  }, [steps]);

  // Reset to first step whenever reopened
  useEffect(() => {
    if (isOpen) {
      setStepIndex(0);
      setShowChapterMenu(false);
    }
  }, [isOpen, role]);

  const measureTarget = useCallback(() => {
    if (!isOpen || !currentStep?.selector || typeof document === 'undefined') {
      setTargetRect(null);
      return false;
    }
    const el = document.querySelector(currentStep.selector);
    if (!el) {
      setTargetRect(null);
      return false;
    }
    const rect = el.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) {
      setTargetRect(null);
      return false;
    }
    setTargetRect({
      top: rect.top,
      left: rect.left,
      width: rect.width,
      height: rect.height,
    });
    return true;
  }, [isOpen, currentStep]);

  // Auto-navigate to the step's target route when autoNavigate is enabled
  useEffect(() => {
    if (!isOpen || !currentStep) return;
    if (
      currentStep.autoNavigate &&
      currentStep.route &&
      location.pathname !== currentStep.route
    ) {
      navigate(currentStep.route);
    }
  }, [isOpen, currentStep, location.pathname, navigate]);

  // Open mobile sidebar when step highlights a sidebar nav item
  useEffect(() => {
    if (!isOpen || !currentStep) return;
    if (currentStep.requiresSidebar) {
      onEnsureSidebarOpen?.(true);
    } else {
      onEnsureSidebarOpen?.(false);
    }
  }, [isOpen, currentStep, onEnsureSidebarOpen]);

  // Measure target element with retries to handle route transitions & async data loading
  useEffect(() => {
    if (!isOpen) {
      setTargetRect(null);
      return;
    }

    const attemptScrollAndMeasure = () => {
      if (currentStep?.selector) {
        const el = document.querySelector(currentStep.selector);
        if (el) {
          el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
      }
      return measureTarget();
    };

    const timers: number[] = [];
    for (const delay of [160, 450, 900, 1500]) {
      const id = window.setTimeout(() => {
        attemptScrollAndMeasure();
      }, delay);
      timers.push(id);
    }

    const onViewportChange = () => {
      measureTarget();
    };
    window.addEventListener('resize', onViewportChange);
    window.addEventListener('scroll', onViewportChange, true);
    return () => {
      timers.forEach((t) => window.clearTimeout(t));
      window.removeEventListener('resize', onViewportChange);
      window.removeEventListener('scroll', onViewportChange, true);
    };
  }, [isOpen, currentStep, location.pathname, measureTarget]);

  const handleNext = useCallback(() => {
    setShowChapterMenu(false);
    if (isLast) {
      onEnsureSidebarOpen?.(false);
      onClose(true);
    } else {
      setStepIndex((i) => Math.min(i + 1, steps.length - 1));
    }
  }, [isLast, onClose, onEnsureSidebarOpen, steps.length]);

  const handlePrev = useCallback(() => {
    setShowChapterMenu(false);
    setStepIndex((i) => Math.max(i - 1, 0));
  }, []);

  const handleSkip = useCallback(() => {
    setShowChapterMenu(false);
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

  // Compute smart viewport-safe floating card position
  const viewportWidth =
    typeof window !== 'undefined' ? window.innerWidth : 1280;
  const viewportHeight =
    typeof window !== 'undefined' ? window.innerHeight : 800;
  const cardWidth = Math.min(460, viewportWidth - 28);
  const estimatedCardHeight = Math.min(500, viewportHeight - 48);

  let cardStyle: React.CSSProperties;
  const targetIsLarge =
    targetRect !== null &&
    (targetRect.height > viewportHeight * 0.55 ||
      targetRect.width > viewportWidth * 0.72);

  if (!targetRect || viewportWidth < 768) {
    // Centered modal style on mobile or welcome/closing steps
    cardStyle = {
      position: 'fixed',
      top: '50%',
      left: '50%',
      transform: 'translate(-50%, -50%)',
      width: cardWidth,
    };
  } else if (
    targetRect.left < 280 &&
    targetRect.left + targetRect.width + 24 + cardWidth < viewportWidth
  ) {
    // Place to the right of sidebar item
    const clampedTop = Math.min(
      Math.max(targetRect.top - 16, 16),
      Math.max(16, viewportHeight - estimatedCardHeight - 16),
    );
    cardStyle = {
      position: 'fixed',
      top: clampedTop,
      left: targetRect.left + targetRect.width + 20,
      width: cardWidth,
    };
  } else if (targetIsLarge) {
    // Anchor cleanly to bottom-right so large spotlighted sections stay visible
    cardStyle = {
      position: 'fixed',
      right: 20,
      bottom: 20,
      width: cardWidth,
    };
  } else {
    // Place below, above, or beside the spotlighted control
    const spaceBelow = viewportHeight - (targetRect.top + targetRect.height);
    const spaceAbove = targetRect.top;
    const desiredLeft = Math.min(
      Math.max(targetRect.left + targetRect.width / 2 - cardWidth / 2, 16),
      viewportWidth - cardWidth - 16,
    );

    if (spaceBelow >= 300) {
      cardStyle = {
        position: 'fixed',
        left: desiredLeft,
        top: Math.min(
          targetRect.top + targetRect.height + 16,
          Math.max(16, viewportHeight - estimatedCardHeight - 16),
        ),
        width: cardWidth,
      };
    } else if (spaceAbove >= 300) {
      cardStyle = {
        position: 'fixed',
        left: desiredLeft,
        bottom: Math.max(16, viewportHeight - targetRect.top + 16),
        width: cardWidth,
      };
    } else if (targetRect.left - cardWidth - 20 >= 16) {
      // Place to the left of right-aligned panel (e.g. sticky summary)
      cardStyle = {
        position: 'fixed',
        left: targetRect.left - cardWidth - 20,
        top: Math.min(
          Math.max(targetRect.top, 20),
          Math.max(20, viewportHeight - estimatedCardHeight - 20),
        ),
        width: cardWidth,
      };
    } else {
      cardStyle = {
        position: 'fixed',
        right: 20,
        bottom: 20,
        width: cardWidth,
      };
    }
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
        className="z-[71] bg-white rounded-3xl border border-slate-200 shadow-2xl overflow-hidden transition-all duration-300 flex flex-col max-h-[84vh]"
      >
        {/* Progress strip */}
        <div className="h-1.5 w-full bg-slate-100 flex-shrink-0">
          <div
            className="h-full bg-gradient-to-r from-[#0d3471] to-[#c81414] transition-all duration-300"
            style={{ width: `${progressPct}%` }}
          />
        </div>

        {/* Header */}
        <div className="px-5 pt-4 pb-3 border-b border-slate-100 flex items-start justify-between gap-2 flex-shrink-0">
          <div className="flex items-start gap-2.5 min-w-0">
            <span className="w-8 h-8 rounded-xl bg-[#0d3471] text-white flex items-center justify-center flex-shrink-0 shadow-xs mt-0.5">
              {isLast ? (
                <CheckCircle2 className="w-4 h-4" />
              ) : isFirst ? (
                <Sparkles className="w-4 h-4" />
              ) : (
                <Compass className="w-4 h-4" />
              )}
            </span>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-[10px] font-extrabold uppercase tracking-wider px-2 py-0.5 rounded-full bg-[#0d3471]/10 text-[#0d3471]">
                  {currentStep.chapter}
                </span>
                <span className="text-[10px] font-bold text-slate-400">
                  Paso {stepIndex + 1} de {steps.length}
                </span>
              </div>
              <h3 className="text-sm font-extrabold text-slate-900 leading-snug mt-1">
                {currentStep.title}
              </h3>
            </div>
          </div>

          <div className="flex items-center gap-1 flex-shrink-0">
            {chapters.length > 1 && (
              <button
                type="button"
                onClick={() => setShowChapterMenu((prev) => !prev)}
                className={`inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[11px] font-bold transition-colors cursor-pointer ${
                  showChapterMenu
                    ? 'bg-[#0d3471] text-white'
                    : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                }`}
                aria-expanded={showChapterMenu}
                aria-label="Abrir índice de capítulos"
              >
                <ListChecks className="w-3.5 h-3.5" />
                Índice
              </button>
            )}
            <button
              type="button"
              onClick={handleSkip}
              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors cursor-pointer"
              aria-label="Cerrar tutorial"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Scrollable Body */}
        <div className="p-5 overflow-y-auto space-y-3.5 flex-1">
          {showChapterMenu ? (
            <div className="space-y-2">
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                Salta directamente a cualquier capítulo o paso:
              </p>
              <div className="space-y-2">
                {chapters.map((ch) => {
                  const isCurrentChapter = currentStep.chapter === ch.chapter;
                  const chapterSteps = steps
                    .map((s, idx) => ({ s, idx }))
                    .filter((entry) => entry.s.chapter === ch.chapter);
                  return (
                    <div
                      key={ch.chapter}
                      className={`rounded-xl border p-2.5 space-y-1.5 ${
                        isCurrentChapter
                          ? 'border-[#0d3471]/40 bg-sky-50/50'
                          : 'border-slate-200 bg-slate-50/60'
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => {
                          setStepIndex(ch.startIndex);
                          setShowChapterMenu(false);
                        }}
                        className="w-full flex items-center justify-between text-left text-xs font-extrabold text-[#0d3471] hover:underline cursor-pointer"
                      >
                        <span>{ch.chapter}</span>
                        <span className="text-[10px] font-semibold text-slate-500">
                          {ch.count} {ch.count === 1 ? 'paso' : 'pasos'}
                        </span>
                      </button>
                      <div className="space-y-1 pl-1">
                        {chapterSteps.map(({ s, idx }) => (
                          <button
                            key={s.id}
                            type="button"
                            onClick={() => {
                              setStepIndex(idx);
                              setShowChapterMenu(false);
                            }}
                            className={`w-full text-left text-[11px] px-2 py-1 rounded-lg transition-colors cursor-pointer ${
                              idx === stepIndex
                                ? 'bg-[#0d3471] text-white font-bold'
                                : 'text-slate-700 hover:bg-white'
                            }`}
                          >
                            {idx + 1}. {s.title}
                          </button>
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ) : (
            <>
              <p className="text-xs text-slate-600 leading-relaxed">
                {currentStep.description}
              </p>

              {/* Exhaustive button-by-button highlights */}
              {currentStep.highlights && currentStep.highlights.length > 0 && (
                <ul className="space-y-2">
                  {currentStep.highlights.map((item) => (
                    <li
                      key={item.label}
                      className="rounded-xl border border-slate-200/90 bg-slate-50/80 px-3 py-2 text-[11px] leading-relaxed"
                    >
                      <span className="font-extrabold text-[#0d3471]">
                        {item.label}:{' '}
                      </span>
                      <span className="text-slate-700">{item.detail}</span>
                    </li>
                  ))}
                </ul>
              )}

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
            </>
          )}
        </div>

        {/* Footer Controls */}
        <div className="px-5 py-3.5 border-t border-slate-100 bg-white flex-shrink-0 space-y-2.5">
          {/* Compact progress dots */}
          <div className="flex flex-wrap items-center justify-center gap-1">
            {steps.map((s, idx) => (
              <button
                key={s.id}
                type="button"
                title={`${idx + 1}. ${s.title}`}
                onClick={() => {
                  setStepIndex(idx);
                  setShowChapterMenu(false);
                }}
                aria-label={`Ir al paso ${idx + 1}: ${s.title}`}
                className={`h-1.5 rounded-full transition-all cursor-pointer ${
                  idx === stepIndex
                    ? 'w-5 bg-[#0d3471]'
                    : idx < stepIndex
                      ? 'w-1.5 bg-sky-300'
                      : 'w-1.5 bg-slate-200 hover:bg-slate-300'
                }`}
              />
            ))}
          </div>

          <div className="flex items-center justify-between gap-2">
            <button
              type="button"
              onClick={handleSkip}
              className="text-xs font-semibold text-slate-400 hover:text-slate-700 cursor-pointer"
            >
              Cerrar guía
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
