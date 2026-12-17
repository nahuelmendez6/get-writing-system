import React, { useEffect, useState } from 'react';
import { Outlet } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';
import { FeedbackReportModal } from '../../features/feedback/FeedbackReportModal';
import { InteractiveTutorial } from '../../features/tutorial/InteractiveTutorial';
import { getTutorialStorageKey } from '../../features/tutorial/tutorialSteps';
import { Navbar } from './Navbar';
import { Sidebar } from './Sidebar';

export const AppLayout: React.FC = () => {
  const { currentUser, role } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [feedbackOpen, setFeedbackOpen] = useState(false);
  const [tutorialOpen, setTutorialOpen] = useState(false);

  const canSubmitFeedback =
    role === 'superadmin' || role === 'admin' || role === 'teacher';

  // Auto-launch the interactive tutorial once on a user's first login for their role
  useEffect(() => {
    if (!currentUser || typeof window === 'undefined') return;
    try {
      const storageKey = getTutorialStorageKey(currentUser.id, role);
      const alreadySeen = window.localStorage.getItem(storageKey);
      if (!alreadySeen) {
        const timer = window.setTimeout(() => {
          setTutorialOpen(true);
        }, 450);
        return () => window.clearTimeout(timer);
      }
    } catch {
      // Ignore storage errors in restricted browser modes
    }
    return undefined;
  }, [currentUser, role]);

  const handleCloseTutorial = () => {
    setTutorialOpen(false);
    if (currentUser && typeof window !== 'undefined') {
      try {
        window.localStorage.setItem(
          getTutorialStorageKey(currentUser.id, role),
          '1',
        );
      } catch {
        // Ignore storage errors
      }
    }
  };

  return (
    <div className="min-h-screen bg-[#e8eef6] flex flex-col">
      {/* Top Navbar */}
      <Navbar
        onToggleSidebar={() => setSidebarOpen(!sidebarOpen)}
        onOpenTutorial={() => setTutorialOpen(true)}
        onOpenFeedback={
          canSubmitFeedback ? () => setFeedbackOpen(true) : undefined
        }
      />

      <div className="flex flex-1">
        {/* Sidebar */}
        <Sidebar
          isOpen={sidebarOpen}
          onClose={() => setSidebarOpen(false)}
          onOpenFeedback={
            canSubmitFeedback ? () => setFeedbackOpen(true) : undefined
          }
        />

        {/* Main Content Area */}
        <main className="flex-1 lg:pl-64 transition-all duration-200 min-w-0 flex flex-col">
          <div className="p-4 sm:p-6 lg:p-8 flex-1 max-w-7xl w-full mx-auto">
            <Outlet />
          </div>
        </main>
      </div>

      {/* Private Bug Report & Suggestion Modal (TEACHER / ADMIN / SUPERADMIN) */}
      {canSubmitFeedback && (
        <FeedbackReportModal
          isOpen={feedbackOpen}
          onClose={() => setFeedbackOpen(false)}
        />
      )}

      {/* Role-aware Interactive Spotlight Tutorial */}
      {currentUser && (
        <InteractiveTutorial
          isOpen={tutorialOpen}
          role={role}
          onClose={handleCloseTutorial}
          onEnsureSidebarOpen={(open) => setSidebarOpen(open)}
        />
      )}
    </div>
  );
};
