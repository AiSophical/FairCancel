import { Outlet, NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard, XCircle, ShieldCheck, Settings, FileText, Activity, LogOut
} from 'lucide-react'
import { logout } from '../lib/api'

const nav = [
  { to: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/cancellations', icon: XCircle, label: 'Cancellations' },
  { to: '/compliance', icon: ShieldCheck, label: 'Compliance' },
  { to: '/audit', icon: FileText, label: 'Audit Trail' },
  { to: '/settings', icon: Settings, label: 'Settings' },
]

export default function Layout() {
  const navigate = useNavigate()

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  return (
    <div className="flex h-screen bg-gray-50">
      {/* Sidebar */}
      <aside className="w-64 bg-gray-900 text-gray-300 flex flex-col">
        <div className="p-6 border-b border-gray-800">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-7 h-7 text-emerald-400" />
            <span className="text-xl font-bold text-white">SubGuard</span>
          </div>
          <p className="text-xs text-gray-500 mt-1">Subscription Compliance</p>
        </div>

        <nav className="flex-1 p-4 space-y-1">
          {nav.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors ${
                  isActive
                    ? 'bg-emerald-500/10 text-emerald-400'
                    : 'hover:bg-gray-800 text-gray-400'
                }`
              }
            >
              <Icon className="w-5 h-5" />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-gray-800 space-y-3">
          <button
            onClick={handleLogout}
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-sm text-gray-400 hover:bg-gray-800 w-full transition-colors"
          >
            <LogOut className="w-5 h-5" />
            Log out
          </button>
          <div className="flex items-center gap-2 text-xs text-gray-600">
            <Activity className="w-3 h-3" />
            <span>v0.1.0 MVP</span>
          </div>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-auto">
        <Outlet />
      </main>
    </div>
  )
}
