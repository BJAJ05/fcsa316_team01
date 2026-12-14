import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router'
import Layout from './components/Layout.jsx'
import RequireAuth from './components/RequireAuth.jsx'
import AssignmentEditorPage from './pages/AssignmentEditorPage.jsx'
import HomePage from './pages/HomePage.jsx'
import LoginPage from './pages/LoginPage.jsx'
import NotFoundPage from './pages/NotFoundPage.jsx'
import RegisterPage from './pages/RegisterPage.jsx'
import RetryMistakesPage from './pages/RetryMistakesPage.jsx'
import SolveAssignmentPage from './pages/SolveAssignmentPage.jsx'
import StudentClassPage from './pages/StudentClassPage.jsx'
import StudentDashboardPage from './pages/StudentDashboardPage.jsx'
import StudentNotesPage from './pages/StudentNotesPage.jsx'
import SubmissionResultPage from './pages/SubmissionResultPage.jsx'
import TeacherClassPage from './pages/TeacherClassPage.jsx'
import TeacherDashboardPage from './pages/TeacherDashboardPage.jsx'

// Pages with charts are loaded only when opened: the chart library (recharts, ~400 kB) then
// stays out of the bundle that every page, including login, downloads first.
// Wrap their element in <Suspense> (see the "student/progress" route below).
const StudentProgressPage = lazy(() => import('./pages/StudentProgressPage.jsx'))
const TeacherClassReportPage = lazy(() => import('./pages/TeacherClassReportPage.jsx'))
const pageLoading = <p className="muted">Ачаалж байна…</p>

// Add one <Route> per page. Pages live in src/pages/.
// Pages that need login are wrapped in <RequireAuth> (optionally with a role).
export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="login" element={<LoginPage />} />
        <Route path="register" element={<RegisterPage />} />
        <Route
          path="teacher"
          element={
            <RequireAuth role="teacher">
              <TeacherDashboardPage />
            </RequireAuth>
          }
        />
        <Route
          path="student"
          element={
            <RequireAuth role="student">
              <StudentDashboardPage />
            </RequireAuth>
          }
        />
        <Route
          path="student/progress"
          element={
            <RequireAuth role="student">
              <Suspense fallback={pageLoading}>
                <StudentProgressPage />
              </Suspense>
            </RequireAuth>
          }
        />
        <Route
          path="student/notes"
          element={
            <RequireAuth role="student">
              <StudentNotesPage />
            </RequireAuth>
          }
        />
        <Route
          path="student/classes/:classId"
          element={
            <RequireAuth role="student">
              <StudentClassPage />
            </RequireAuth>
          }
        />
        <Route
          path="teacher/classes/:classId"
          element={
            <RequireAuth role="teacher">
              <TeacherClassPage />
            </RequireAuth>
          }
        />
        <Route
          path="teacher/classes/:classId/report"
          element={
            <RequireAuth role="teacher">
              <Suspense fallback={pageLoading}>
                <TeacherClassReportPage />
              </Suspense>
            </RequireAuth>
          }
        />
        <Route
          path="teacher/assignments/:assignmentId"
          element={
            <RequireAuth role="teacher">
              <AssignmentEditorPage />
            </RequireAuth>
          }
        />
        <Route
          path="student/assignments/:assignmentId"
          element={
            <RequireAuth role="student">
              <SolveAssignmentPage />
            </RequireAuth>
          }
        />
        <Route
          path="student/submissions/:submissionId"
          element={
            <RequireAuth role="student">
              <SubmissionResultPage />
            </RequireAuth>
          }
        />
        <Route
          path="student/submissions/:submissionId/retry"
          element={
            <RequireAuth role="student">
              <RetryMistakesPage />
            </RequireAuth>
          }
        />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
