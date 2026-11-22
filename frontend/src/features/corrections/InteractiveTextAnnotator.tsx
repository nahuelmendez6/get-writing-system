import React from 'react';
import { Mistake } from '../../types';

interface InteractiveTextAnnotatorProps {
  text: string;
  mistakes: Mistake[];
  selectedMistakeId?: string | null;
  onSelectMistake?: (mistake: Mistake) => void;
  className?: string;
}

export const InteractiveTextAnnotator: React.FC<InteractiveTextAnnotatorProps> = ({
  text,
  mistakes,
  selectedMistakeId,
  onSelectMistake,
  className = '',
}) => {
  if (!mistakes || mistakes.length === 0) {
    return (
      <div className={`whitespace-pre-line leading-relaxed font-sans select-text ${className}`}>
        {text}
      </div>
    );
  }

  // Find all occurrences of mistake.original in the text
  interface MatchRange {
    start: number;
    end: number;
    mistake: Mistake;
  }

  const matches: MatchRange[] = [];

  mistakes.forEach(mistake => {
    if (!mistake.original || mistake.original.trim().length === 0) return;
    const searchStr = mistake.original;
    let pos = 0;
    while (pos < text.length) {
      const idx = text.toLowerCase().indexOf(searchStr.toLowerCase(), pos);
      if (idx === -1) break;
      matches.push({
        start: idx,
        end: idx + searchStr.length,
        mistake
      });
      pos = idx + searchStr.length;
    }
  });

  // Sort matches by start index, filter overlaps (keep earlier or longer)
  matches.sort((a, b) => a.start - b.start || (b.end - b.start) - (a.end - a.start));

  const nonOverlappingMatches: MatchRange[] = [];
  let lastEnd = 0;
  for (const m of matches) {
    if (m.start >= lastEnd) {
      nonOverlappingMatches.push(m);
      lastEnd = m.end;
    }
  }

  // Build segments of plain text and interactive highlighted spans
  const segments: React.ReactNode[] = [];
  let currentIndex = 0;

  nonOverlappingMatches.forEach((range, idx) => {
    // Plain text before match
    if (range.start > currentIndex) {
      segments.push(
        <span key={`text-${currentIndex}`}>
          {text.substring(currentIndex, range.start)}
        </span>
      );
    }

    const { mistake } = range;
    const isSelected = selectedMistakeId === mistake.id;
    const status = mistake.status || 'pending';
    const originalSlice = text.substring(range.start, range.end);

    // Color code according to mistake type & acceptance status
    let badgeClasses = 'bg-amber-100/80 text-amber-950 border-b-2 border-amber-500 hover:bg-amber-200';
    if (status === 'accepted') {
      badgeClasses = 'bg-emerald-100/80 text-emerald-950 border-b-2 border-emerald-500 hover:bg-emerald-200';
    } else if (status === 'rejected') {
      badgeClasses = 'bg-slate-200/60 text-slate-500 line-through decoration-rose-500 border-b border-slate-300';
    } else {
      // Pending by type
      if (mistake.type === 'grammar') badgeClasses = 'bg-indigo-100/80 text-indigo-950 border-b-2 border-indigo-500 hover:bg-indigo-200';
      if (mistake.type === 'vocabulary') badgeClasses = 'bg-emerald-100/80 text-emerald-950 border-b-2 border-emerald-500 hover:bg-emerald-200';
      if (mistake.type === 'spelling') badgeClasses = 'bg-amber-100/80 text-amber-950 border-b-2 border-amber-500 hover:bg-amber-200';
      if (mistake.type === 'style') badgeClasses = 'bg-rose-100/80 text-rose-950 border-b-2 border-rose-500 hover:bg-rose-200';
    }

    if (isSelected) {
      badgeClasses += ' ring-2 ring-[#0d3471] ring-offset-1 font-bold';
    }

    segments.push(
      <mark
        key={`match-${range.start}-${idx}`}
        id={`text-highlight-${mistake.id}`}
        onClick={() => onSelectMistake?.(mistake)}
        title={`${mistake.type.toUpperCase()}: ${originalSlice} → ${mistake.correction} (${status})`}
        className={`inline-block px-1 py-0.5 rounded-sm transition-all cursor-pointer font-medium ${badgeClasses}`}
      >
        {originalSlice}
      </mark>
    );

    currentIndex = range.end;
  });

  // Remaining text
  if (currentIndex < text.length) {
    segments.push(
      <span key={`text-end-${currentIndex}`}>
        {text.substring(currentIndex)}
      </span>
    );
  }

  return (
    <div className={`whitespace-pre-line leading-relaxed font-sans select-text ${className}`}>
      {segments}
    </div>
  );
};
