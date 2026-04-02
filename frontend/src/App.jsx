import { useState, useEffect } from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import Layout from './components/Layout'
import Landing from './pages/Landing'
import Signup from './pages/Signup'
import Login from './pages/Login'
import Onboarding from './pages/Onboarding'
import Docs from './pages/Docs'
import Legal from './pages/Legal'
import Dashboard from './pages/Dashboard'
import Cancellations from './pages/Cancellations'
import Compliance from './pages/Compliance'
import AuditTrail from './pages/AuditTrail'
import AuditTrailIndex from './pages/AuditTrailIndex'
import Settings from './pages/Settings'
import { fetchMe } from './lib/api'

function ProtectedRoute({ children }) {
  const [auth, setAuth] = useState(undefined) // undefined = loading

  useEffect(() => {
    fetchMe().then((user) => setAuth(user)).catch(() => setAuth(null))
  }, [])

  if (auth === undefined) return null // loading
  if (!auth) return <Navigate to="/login" replace />
  return children
}

export default function App() {
  return (
    <Routes>
      {/* Public pages */}
      <Route path="/" element={<Landing />} />
      <Route path="/signup" element={<Signup />} />
      <Route path="/login" element={<Login />} />
      <Route path="/onboarding" element={<Onboarding />} />
      <Route path="/docs" element={<Docs />} />
      <Route path="/legal" element={<Legal />} />

      {/* Dashboard (authenticated) */}
      <Route element={<ProtectedRoute><Layout /></ProtectedRoute>}>
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/cancellations" element={<Cancellations />} />
        <Route path="/compliance" element={<Compliance />} />
        <Route path="/audit" element={<AuditTrailIndex />} />
        <Route path="/audit/:cancellationId" element={<AuditTrail />} />
        <Route path="/settings" element={<Settings />} />
      </Route>
    </Routes>
  )
}
