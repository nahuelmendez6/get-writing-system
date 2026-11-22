import React, { useState } from 'react';
import { EvaluationScores, CambridgeExam, CAMBRIDGE_CRITERIA, getBandDescription, getExamTypeFromLevel, CambridgeCriterionKey } from '../../types';
import { Award, Info, ChevronDown, ChevronUp, BookOpen, CheckCircle2, AlertCircle } from 'lucide-react';

interface RubricScoreSlidersProps {
  scores: EvaluationScores;
  suggestedOverallGrade: number;
  isEditable?: boolean;
  onChangeScores?: (scores: EvaluationScores) => void;
  cefrLevel?: string;
  examType?: CambridgeExam;
}

export const RubricScoreSliders: React.FC<RubricScoreSlidersProps> = ({
  scores,
  suggestedOverallGrade,
  isEditable = false,
  onChangeScores,
  cefrLevel = 'B2',
  examType: initialExamType,
}) => {
  const [selectedExam, setSelectedExam] = useState<CambridgeExam>(
    initialExamType || getExamTypeFromLevel(cefrLevel)
  );
  const [expandedCriteria, setExpandedCriteria] = useState<string | null>(null);

  const criteriaKeys: CambridgeCriterionKey[] = ['content', 'communicativeAchievement', 'organisation', 'language'];

  const currentCriteriaConfig = CAMBRIDGE_CRITERIA[selectedExam];

  const handleScoreChange = (key: CambridgeCriterionKey, value: number) => {
    if (!onChangeScores) return;
    // Cambridge marks are strictly discrete integers from 0 to 5
    const integerScore = Math.max(0, Math.min(5, Math.round(Number(value))));
    const newScores: EvaluationScores = {
      ...scores,
      [key]: integerScore,
    };

    // Calculate Cambridge total out of 20 (sum of integers)
    const sum = (newScores.content ?? 0) + 
                (newScores.communicativeAchievement ?? 0) + 
                (newScores.organisation ?? 0) + 
                (newScores.language ?? 0);
    newScores.totalMarks = sum;
    // Spanish equivalent scale 0-10
    newScores.overallGrade = +(sum / 2).toFixed(1);
    onChangeScores(newScores);
  };

  const handleManualOverallChange = (value: number) => {
    if (!onChangeScores) return;
    const grade = Math.max(0, Math.min(10, Number(value)));
    onChangeScores({ ...scores, overallGrade: grade });
  };

  const totalCambridgeMarks = (scores.content ?? 0) + 
                             (scores.communicativeAchievement ?? 0) + 
                             (scores.organisation ?? 0) + 
                             (scores.language ?? 0);

  const isB2Passing = totalCambridgeMarks >= 12;

  return (
    <div className="space-y-5">
      {/* Exam Criteria Selector & Header */}
      <div className="flex items-center justify-between p-3.5 rounded-2xl bg-slate-50 border border-slate-200">
        <div className="flex items-center gap-2">
          <BookOpen className="w-4 h-4 text-[#0d3471]" />
          <div>
            <span className="text-xs font-bold text-slate-800 block">
              Rúbrica Oficial Cambridge: {selectedExam === 'CAE' ? 'C1 Advanced (CAE)' : 'B2 First (FCE)'}
            </span>
            <span className="text-[10px] text-slate-500 font-medium">
              Escala de 4 criterios (0 a 5 notas enteras). Puntuación total sobre 20.
            </span>
          </div>
        </div>
        <div className="flex items-center gap-1 bg-white p-0.5 rounded-xl border border-slate-200">
          <button
            type="button"
            onClick={() => setSelectedExam('FCE')}
            className={`px-2.5 py-1 text-[11px] font-bold rounded-lg transition-colors cursor-pointer ${
              selectedExam === 'FCE'
                ? 'bg-[#0d3471] text-white shadow-2xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            FCE (B2)
          </button>
          <button
            type="button"
            onClick={() => setSelectedExam('CAE')}
            className={`px-2.5 py-1 text-[11px] font-bold rounded-lg transition-colors cursor-pointer ${
              selectedExam === 'CAE'
                ? 'bg-[#0d3471] text-white shadow-2xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            CAE (C1)
          </button>
        </div>
      </div>

      {/* Rubric Criteria Sliders */}
      <div className="space-y-4">
        {criteriaKeys.map(key => {
          const config = currentCriteriaConfig[key];
          const val = Math.round(scores[key] ?? 0);
          const customRationale = scores.bandRationales?.[key];
          const bandDescription = getBandDescription(selectedExam, key, val, customRationale);
          const isExpanded = expandedCriteria === key;

          return (
            <div
              key={key}
              className="p-4 rounded-2xl bg-white border border-slate-200/90 shadow-2xs space-y-3"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-xs text-slate-900">{config.name}</span>
                  {key === 'content' && (
                    <span className="text-[9px] font-bold bg-emerald-100 text-emerald-800 px-1.5 py-0.5 rounded">
                      Común B1/B2/C1
                    </span>
                  )}
                  <button
                    type="button"
                    onClick={() => setExpandedCriteria(isExpanded ? null : key)}
                    className="text-[11px] text-[#0d3471] hover:underline flex items-center gap-0.5 font-semibold cursor-pointer"
                  >
                    <Info className="w-3 h-3" />
                    <span>Descriptores</span>
                    {isExpanded ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
                  </button>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="text-xs font-mono font-extrabold text-[#0d3471] bg-slate-100 px-2.5 py-0.5 rounded-lg border border-slate-200/60">
                    Banda {val} / 5
                  </span>
                </div>
              </div>

              {/* Slider & quick discrete band buttons (0 to 5) */}
              {isEditable ? (
                <div className="space-y-2">
                  <div className="flex items-center gap-3">
                    <input
                      type="range"
                      min="0"
                      max="5"
                      step="1"
                      value={val}
                      onChange={e => handleScoreChange(key, +e.target.value)}
                      className="w-full h-2 bg-slate-200 rounded-lg appearance-none cursor-pointer accent-[#0d3471]"
                    />
                    <span className="w-10 py-1 px-1 text-center text-xs font-mono font-bold rounded-lg border border-slate-200 bg-slate-50 text-slate-800">
                      {val}
                    </span>
                  </div>

                  {/* Discrete Band Buttons: 0, 1, 2, 3, 4, 5 (Strict Cambridge marks) */}
                  <div className="flex items-center gap-1 pt-0.5 flex-wrap">
                    <span className="text-[10px] text-slate-400 font-semibold mr-1">Banda:</span>
                    {[0, 1, 2, 3, 4, 5].map(b => (
                      <button
                        key={b}
                        type="button"
                        onClick={() => handleScoreChange(key, b)}
                        className={`px-2.5 py-1 text-[11px] rounded-lg font-bold transition-all cursor-pointer ${
                          val === b
                            ? 'bg-[#0d3471] text-white shadow-2xs ring-2 ring-[#0d3471]/30'
                            : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                        }`}
                      >
                        {b}
                      </button>
                    ))}
                    {val === 0 && (
                      <span className="text-[10px] text-[#c81414] font-medium ml-1">
                        (Banda 0: Totalmente irrelevante / no evaluable)
                      </span>
                    )}
                  </div>
                </div>
              ) : (
                <div className="w-full bg-slate-100 rounded-full h-2.5 overflow-hidden">
                  <div
                    className="h-full rounded-full bg-[#0d3471] transition-all duration-300"
                    style={{ width: `${(val / 5) * 100}%` }}
                  />
                </div>
              )}

              {/* Assessed Descriptor & Reasoned Rationale */}
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/60 text-[11px] text-slate-700 leading-relaxed space-y-1">
                <div className="flex items-center gap-1 font-bold text-slate-900">
                  <span>Descriptor evaluado (Banda {val}):</span>
                </div>
                <p className="text-slate-600 italic font-normal">
                  {bandDescription}
                </p>
                {customRationale && (
                  <div className="mt-1.5 pt-1.5 border-t border-slate-200 text-slate-800 text-[11px]">
                    <span className="font-bold text-[#0d3471]">Evidencia en texto del alumno: </span>
                    <span>{customRationale}</span>
                  </div>
                )}
              </div>

              {/* Collapsible Official Descriptors Reference */}
              {isExpanded && (
                <div className="mt-2 pt-2 border-t border-slate-100 space-y-1.5 text-[11px]">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    Escala Oficial Cambridge ({selectedExam}):
                  </p>
                  <div className="p-2 rounded-xl bg-emerald-50 text-emerald-900 border border-emerald-100">
                    <strong>Banda 5:</strong> {config.bands[5]}
                  </div>
                  <div className="p-2 rounded-xl bg-slate-50 text-slate-800 border border-slate-200">
                    <strong>Banda 4:</strong> {config.bands[4]}
                  </div>
                  <div className="p-2 rounded-xl bg-blue-50 text-blue-900 border border-blue-100">
                    <strong>Banda 3 (Estándar B2):</strong> {config.bands[3]}
                  </div>
                  <div className="p-2 rounded-xl bg-slate-50 text-slate-800 border border-slate-200">
                    <strong>Banda 2:</strong> {config.bands[2]}
                  </div>
                  <div className="p-2 rounded-xl bg-amber-50 text-amber-900 border border-amber-200">
                    <strong>Banda 1:</strong> {config.bands[1]}
                  </div>
                  <div className="p-2 rounded-xl bg-rose-50 text-[#c81414] border border-rose-200">
                    <strong>Banda 0:</strong> {config.bands[0]}
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Cambridge Final Mark & Benchmark Card (out of 20) */}
      <div className="p-4 rounded-3xl bg-slate-900 text-white shadow-md border border-slate-800 space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-1.5 font-bold text-xs uppercase tracking-wider text-slate-300">
              <Award className="w-4 h-4 text-amber-400" />
              <span>Calificación Oficial Cambridge</span>
            </div>
            <div className="mt-1 flex items-baseline gap-2">
              <span className="text-3xl font-black font-mono text-white tracking-tight">
                {totalCambridgeMarks}
              </span>
              <span className="text-base text-slate-400 font-bold">/ 20 puntos</span>
            </div>
          </div>

          <div className="flex flex-col sm:items-end gap-1">
            {isB2Passing ? (
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                <CheckCircle2 className="w-3.5 h-3.5" />
                <span>Nivel B2 Alcanzado (≥ 12/20)</span>
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-rose-500/20 text-rose-300 border border-rose-500/30">
                <AlertCircle className="w-3.5 h-3.5" />
                <span>Por debajo del corte B2 (&lt; 12/20)</span>
              </span>
            )}
            <span className="text-[10px] text-slate-400">
              Corte aprobado Cambridge: Promedio Banda 3 en los 4 criterios (12/20)
            </span>
          </div>
        </div>

        {/* Spanish 0-10 Conversion Notice */}
        <div className="pt-3 border-t border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
          <div className="text-slate-300">
            <span className="font-semibold text-slate-200">Conversión orientativa escala española: </span>
            <span className="font-mono font-bold text-amber-300">
              {scores.overallGrade.toFixed(1)} / 10
            </span>
            <span className="text-[10px] text-slate-400 block sm:inline sm:ml-1.5">
              (Cálculo proporcional para boletín escolar: {totalCambridgeMarks}/20 ÷ 2)
            </span>
          </div>

          {isEditable && (
            <div className="flex items-center gap-1.5 self-end sm:self-auto">
              <span className="text-[11px] text-slate-400">Ajuste manual:</span>
              <input
                type="number"
                min="0"
                max="10"
                step="0.1"
                value={scores.overallGrade}
                onChange={e => handleManualOverallChange(+e.target.value)}
                className="w-14 text-center text-xs font-bold text-white py-1 rounded-lg border border-slate-700 bg-slate-800 font-mono"
              />
              <span className="text-[11px] text-slate-400">/ 10</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
