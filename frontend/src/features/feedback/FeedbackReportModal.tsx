import React, { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Bug, Lightbulb, Lock, Send } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Modal } from '../../components/ui/Modal';
import { useToast } from '../../contexts/ToastContext';
import { HomeworkApiError } from '../homework/api/homeworkApi';
import {
  feedbackApi,
  type FeedbackPriority,
  type FeedbackReportType,
} from '../../services/feedbackApi';

interface FeedbackReportModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const FeedbackReportModal: React.FC<FeedbackReportModalProps> = ({
  isOpen,
  onClose,
}) => {
  const location = useLocation();
  const { showToast } = useToast();

  const [reportType, setReportType] = useState<FeedbackReportType>('bug');
  const [priority, setPriority] = useState<FeedbackPriority>('medium');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (isOpen) {
      setFormError(null);
    }
  }, [isOpen]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    if (title.trim().length < 3) {
      setFormError('Enter a short title (minimum 3 characters).');
      return;
    }
    if (description.trim().length < 10) {
      setFormError(
        'Please describe the details with at least 10 characters so we can help you better.',
      );
      return;
    }

    setIsSubmitting(true);
    try {
      const result = await feedbackApi.submitReport({
        report_type: reportType,
        priority,
        title: title.trim(),
        description: description.trim(),
        page_url: location.pathname,
      });
      showToast(
        'success',
        reportType === 'bug' ? 'Bug reported' : 'Feedback sent',
        result.message,
      );
      setTitle('');
      setDescription('');
      setPriority('medium');
      setReportType('bug');
      onClose();
    } catch (err) {
      setFormError(
        err instanceof HomeworkApiError
          ? err.message
          : 'Could not submit the report. Please try again.',
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Report a bug or send feedback"
      subtitle="Help us improve Get Idiomas by reporting issues or sharing ideas."
      maxWidth="lg"
    >
      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
        <div className="p-3 rounded-2xl bg-slate-50 border border-slate-200/80 flex items-start gap-2.5 text-xs text-slate-600">
          <Lock className="w-4 h-4 text-[#0d3471] flex-shrink-0 mt-0.5" />
          <p className="leading-relaxed">
            This report is <strong>private</strong> and goes only to the
            platform&apos;s technical administrator (SuperAdmin). The current
            page (<code className="font-mono">{location.pathname}</code>) is
            attached for context.
          </p>
        </div>

        {formError && (
          <div
            role="alert"
            className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-800"
          >
            {formError}
          </div>
        )}

        {/* Type selector */}
        <div className="grid grid-cols-2 gap-3">
          <button
            type="button"
            onClick={() => setReportType('bug')}
            className={`p-3.5 rounded-2xl border-2 text-left transition-all cursor-pointer flex items-start gap-2.5 ${
              reportType === 'bug'
                ? 'border-[#c81414] bg-rose-50/70 text-rose-950 shadow-xs'
                : 'border-slate-200 bg-white text-slate-600 hover:border-slate-300'
            }`}
          >
            <Bug
              className={`w-5 h-5 flex-shrink-0 mt-0.5 ${
                reportType === 'bug' ? 'text-[#c81414]' : 'text-slate-400'
              }`}
            />
            <div>
              <p className="text-xs font-bold">Report a Bug</p>
              <p className="text-[11px] opacity-80 mt-0.5">
                Something isn&apos;t working or showed an error
              </p>
            </div>
          </button>

          <button
            type="button"
            onClick={() => setReportType('suggestion')}
            className={`p-3.5 rounded-2xl border-2 text-left transition-all cursor-pointer flex items-start gap-2.5 ${
              reportType === 'suggestion'
                ? 'border-[#0d3471] bg-sky-50/80 text-slate-900 shadow-xs'
                : 'border-slate-200 bg-white text-slate-600 hover:border-slate-300'
            }`}
          >
            <Lightbulb
              className={`w-5 h-5 flex-shrink-0 mt-0.5 ${
                reportType === 'suggestion'
                  ? 'text-[#0d3471]'
                  : 'text-slate-400'
              }`}
            />
            <div>
              <p className="text-xs font-bold">Send Suggestion</p>
              <p className="text-[11px] opacity-80 mt-0.5">
                An idea or day-to-day improvement
              </p>
            </div>
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Short title
            </label>
            <input
              type="text"
              required
              minLength={3}
              maxLength={160}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder={
                reportType === 'bug'
                  ? 'e.g. Publishing the weekly log does not refresh the list'
                  : 'e.g. Filter students by school year'
              }
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Priority
            </label>
            <select
              value={priority}
              onChange={(e) => setPriority(e.target.value as FeedbackPriority)}
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471] font-medium"
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High / Urgent</option>
            </select>
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">
            Detailed description
          </label>
          <textarea
            rows={4}
            required
            minLength={10}
            maxLength={4000}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder={
              reportType === 'bug'
                ? 'Tell us what you were doing, what happened, and what you expected to happen...'
                : 'Tell us about your suggestion and how it would help in class or administration...'
            }
            className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
          />
        </div>

        <div className="pt-2 border-t border-slate-100 flex items-center justify-end gap-2">
          <Button type="button" variant="outline" size="sm" onClick={onClose}>
            Cancel
          </Button>
          <Button
            type="submit"
            variant="primary"
            size="sm"
            isLoading={isSubmitting}
            icon={<Send className="w-3.5 h-3.5" />}
          >
            Submit report
          </Button>
        </div>
      </form>
    </Modal>
  );
};
