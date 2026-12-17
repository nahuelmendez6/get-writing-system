import React from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { AppLayout } from '../components/layout/AppLayout';
import { LoadingSpinner } from '../components/ui/LoadingSpinner';
import { useAuth } from '../contexts/AuthContext';
import { LoginPage } from '../features/auth/LoginPage';
import { StudentCodeLoginPage } from '../features/auth/StudentCodeLoginPage';
import { BackofficePage } from '../features/backoffice/BackofficePage';
import { CourseDetailPage } from '../features/courses/CourseDetailPage';
import { CourseListPage } from '../features/courses/CourseListPage';
import { CurriculumManagementPage } from '../features/curriculum/pages/CurriculumManagementPage';
import { FamilyReportPage } from '../features/homework/pages/FamilyReportPage';
import { HomeworkCourseDashboardPage } from '../features/homework/pages/HomeworkCourseDashboardPage';
import { HomeworkPlayerPage } from '../features/homework/pages/HomeworkPlayerPage';
import { WeeklyLogChecklistPage } from '../features/homework/pages/WeeklyLogChecklistPage';
import { ParentDashboardPage } from '../features/parent/ParentDashboardPage';
import { UserManagementPage } from '../features/users/UserManagementPage';

export const AppRoutes: React.FC = () => {
  const { isAuthenticated, isAuthLoading, role } = useAuth();

  const isAdmin = role === 'superadmin' || role === 'admin';
  const isStaff = role === 'superadmin' || role === 'admin' || role === 'teacher';

  const defaultHomePath =
    role === 'superadmin'
      ? '/backoffice'
      : isStaff
        ? '/homework'
        : role === 'parent'
          ? '/parent'
          : '/student/homework';

  if (isAuthLoading) {
    return (
      <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center gap-3 text-slate-500">
        <LoadingSpinner size="lg" />
        <p className="text-xs font-semibold">Verificando sesión...</p>
      </div>
    );
  }

  return (
    <Routes>
      <Route
        path="/login"
        element={
          isAuthenticated ? (
            <Navigate to={defaultHomePath} replace />
          ) : (
            <LoginPage />
          )
        }
      />
      <Route
        path="/login/codigo"
        element={
          isAuthenticated ? (
            <Navigate to={defaultHomePath} replace />
          ) : (
            <StudentCodeLoginPage />
          )
        }
      />
      <Route path="/alumno" element={<Navigate to="/login/codigo" replace />} />

      {/* Public token-based Homework Player for primary students (GET 1-4) */}
      <Route path="/hw/:token" element={<HomeworkPlayerPage mode="token" />} />

      {/* Public mobile-first weekly report for parents (zero PII, zero learning_band) */}
      <Route path="/family-report/:token" element={<FamilyReportPage />} />

      {/* Authenticated Layout */}
      <Route
        path="/"
        element={
          isAuthenticated ? <AppLayout /> : <Navigate to="/login" replace />
        }
      >
        <Route index element={<Navigate to={defaultHomePath} replace />} />
        <Route path="dashboard" element={<Navigate to={defaultHomePath} replace />} />

        {/* SuperAdmin Backoffice (strictly SUPERADMIN only) */}
        <Route
          path="backoffice"
          element={
            role === 'superadmin' ? (
              <BackofficePage />
            ) : (
              <Navigate to={defaultHomePath} replace />
            )
          }
        />

        {/* Courses (SuperAdmin, Admin & Teacher) */}
        <Route
          path="courses"
          element={
            isStaff ? (
              <CourseListPage />
            ) : (
              <Navigate to="/student/homework" replace />
            )
          }
        />
        <Route
          path="courses/:courseId"
          element={
            isStaff ? (
              <CourseDetailPage />
            ) : (
              <Navigate to="/student/homework" replace />
            )
          }
        />

        {/* Homework Agent (SuperAdmin, Admin & Teacher; STUDENT redirected) */}
        <Route
          path="homework"
          element={
            isStaff ? (
              <WeeklyLogChecklistPage />
            ) : (
              <Navigate to="/student/homework" replace />
            )
          }
        />
        <Route
          path="homework/dashboard"
          element={
            isStaff ? (
              <HomeworkCourseDashboardPage />
            ) : (
              <Navigate to="/student/homework" replace />
            )
          }
        />

        {/* Homework Agent — Authenticated Student Player (Code / Teens JWT) */}
        <Route
          path="student/homework"
          element={
            role === 'student' ? (
              <HomeworkPlayerPage mode="jwt" />
            ) : (
              <Navigate to={defaultHomePath} replace />
            )
          }
        />

        {/* Parent / Family Portal & Direct Child Homework Access */}
        <Route
          path="parent"
          element={
            role === 'parent' ? (
              <ParentDashboardPage />
            ) : (
              <Navigate to={defaultHomePath} replace />
            )
          }
        />
        <Route
          path="parent/children/:studentId/homework"
          element={
            role === 'parent' ? (
              <HomeworkPlayerPage mode="parent" />
            ) : (
              <Navigate to={defaultHomePath} replace />
            )
          }
        />

        {/* Users (ADMIN & SUPERADMIN) */}
        <Route
          path="users"
          element={
            isAdmin ? (
              <UserManagementPage />
            ) : (
              <Navigate to={defaultHomePath} replace />
            )
          }
        />

        {/* Curriculum & Booklets Management (SUPERADMIN, ADMIN & TEACHER) */}
        <Route
          path="curriculum"
          element={
            isStaff ? (
              <CurriculumManagementPage />
            ) : (
              <Navigate to={defaultHomePath} replace />
            )
          }
        />

        {/* Fallback */}
        <Route path="*" element={<Navigate to={defaultHomePath} replace />} />
      </Route>
    </Routes>
  );
};
