import { useState, useEffect } from 'react'
import { ShieldCheck, XCircle, DollarSign, Clock, AlertTriangle, Loader2 } from 'lucide-react'
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts'
import StatsCard from '../components/StatsCard'
import ComplianceScore from '../components/ComplianceScore'
import CancellationFeed from '../components/CancellationFeed'
import ProcessorStatus from '../components/ProcessorStatus'
import { fetchDashboardStats, fetchCancellations } from '../lib/api'

const DEMO_CHART = Array.from({ length: 14 }, (_, i) => ({
  date: `Mar ${17 + i}`,
  cancellations: Math.floor(Math.random() * 30 + 15),
  compliant: Math.floor(Math.random() * 25 + 15),
}))

export default function Dashboard() {
  const [stats, setStats] = useState(null)
  const [cancellations, setCancellations] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    async function load() {
      try {
        setLoading(true)
        const [statsData, cancelData] = await Promise.all([
          fetchDashboardStats(),
          fetchCancellations(1, 5),
        ])
        setStats(statsData)
        setCancellations(cancelData.cancellations || [])
      } catch (err) {
        setError(err.message)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-6 h-6 animate-spin text-gray-400" />
        <span className="ml-2 text-sm text-gray-500">Loading dashboard...</span>
      </div>
    )
  }

  if (error) {
    return (
      <div className="p-8">
        <div className="bg-red-50 border border-red-200 rounded-lg p-4">
          <p className="text-sm text-red-700">Failed to load dashboard: {error}</p>
          <button onClick={() => window.location.reload()} className="mt-2 text-sm text-red-600 underline">Retry</button>
        </div>
      </div>
    )
  }

  return (
    <div className="p-4 sm:p-8">
      <div className="flex flex-col sm:flex-row items-center justify-between mb-8 gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
          <p className="text-sm text-gray-500 mt-1">
            Multi-jurisdictional subscription compliance overview
          </p>
        </div>
        <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-emerald-50 text-emerald-700 text-sm">
          <ShieldCheck className="w-4 h-4" />
          All systems operational
        </div>
      </div>

      {/* Stats grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4 mb-6">
        <StatsCard
          title="Compliance Score"
          value={`${stats.compliance_score}/100`}
          icon={ShieldCheck}
          color="emerald"
        />
        <StatsCard
          title="Cancellations (30d)"
          value={stats.total_cancellations}
          subtitle={`${stats.cancellations_today} today`}
          icon={XCircle}
          color="amber"
          trend={-5}
        />
        <StatsCard
          title="Avg Processing Time"
          value={`${stats.avg_processing_ms}ms`}
          icon={Clock}
          color="purple"
          trend={-12}
        />
        <StatsCard
          title="Fine Risk Exposure"
          value={stats.fine_risk}
          subtitle="$53K/violation/day (ROSCA)"
          icon={AlertTriangle}
          color="emerald"
        />
      </div>

      {/* Middle row: chart + compliance score */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 sm:gap-4 mb-6">
        <div className="md:col-span-2 bg-white rounded-xl border border-gray-200 p-6">
          <h3 className="text-sm font-medium text-gray-500 mb-4">Cancellations (14 days)</h3>
          <ResponsiveContainer width="100%" height={220}>
            <AreaChart data={DEMO_CHART}>
              <defs>
                <linearGradient id="colorCancel" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#6366f1" stopOpacity={0.1} />
                  <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                </linearGradient>
                <linearGradient id="colorCompliant" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#10b981" stopOpacity={0.1} />
                  <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                </linearGradient>
              </defs>
              <XAxis dataKey="date" tick={{ fontSize: 12 }} stroke="#d1d5db" />
              <YAxis tick={{ fontSize: 12 }} stroke="#d1d5db" />
              <Tooltip
                contentStyle={{ borderRadius: '8px', fontSize: '13px', border: '1px solid #e5e7eb' }}
              />
              <Area
                type="monotone" dataKey="cancellations" name="Total"
                stroke="#6366f1" fill="url(#colorCancel)" strokeWidth={2}
              />
              <Area
                type="monotone" dataKey="compliant" name="Compliant"
                stroke="#10b981" fill="url(#colorCompliant)" strokeWidth={2}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
        <ComplianceScore score={stats?.compliance_score || 0} />
      </div>

      {/* Bottom row: feed + processor status */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 sm:gap-4">
        <div className="md:col-span-2">
          <CancellationFeed cancellations={cancellations} />
        </div>
        <ProcessorStatus />
      </div>
    </div>
  )
}
