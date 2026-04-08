import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import {
  FileText, Shield, Search, Loader2, CheckCircle, XCircle, Clock
} from 'lucide-react'
import { fetchCancellations } from '../lib/api'

const STATUS_BADGE = {
  completed: { icon: CheckCircle, color: 'text-emerald-600 bg-emerald-50', label: 'Completed' },
  failed: { icon: XCircle, color: 'text-red-600 bg-red-50', label: 'Failed' },
  pending: { icon: Clock, color: 'text-amber-600 bg-amber-50', label: 'Pending' },
  processing: { icon: Clock, color: 'text-blue-600 bg-blue-50', label: 'Processing' },
}

export default function AuditTrailIndex() {
  const [cancellations, setCancellations] = useState([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')

  const [error, setError] = useState(null)

  useEffect(() => {
    fetchCancellations(1, 100)
      .then((data) => setCancellations(data.items || []))
      .catch((err) => {
        console.error('Failed to load cancellations:', err)
        setError('Failed to load audit data. Please try again.')
      })
      .finally(() => setLoading(false))
  }, [])

  const filtered = cancellations.filter(
    (c) =>
      c.cancellation_id?.toLowerCase().includes(search.toLowerCase()) ||
      c.user_id?.toLowerCase().includes(search.toLowerCase()) ||
      c.user_email?.toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div className="p-4 sm:p-8">
      <div className="flex flex-col sm:flex-row items-center justify-between mb-8 gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Audit Trail</h1>
          <p className="text-sm text-gray-500 mt-1">
            HMAC-SHA256 tamper-evident audit chains for every cancellation
          </p>
        </div>
        <div className="flex items-center gap-2 px-3 py-1.5 bg-emerald-50 text-emerald-700 rounded-lg text-xs font-medium">
          <Shield className="w-3.5 h-3.5" />
          3-year retention active
        </div>
      </div>

      {/* Search */}
      <div className="relative mb-6">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
        <input
          type="text"
          placeholder="Search by cancellation ID, user ID, or email..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full pl-10 pr-4 py-2.5 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500"
        />
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-64">
          <Loader2 className="w-6 h-6 animate-spin text-gray-400" />
        </div>
      ) : error ? (
        <div className="bg-red-50 border border-red-200 rounded-xl p-8 text-center">
          <XCircle className="w-10 h-10 text-red-400 mx-auto mb-3" />
          <p className="text-sm text-red-700">{error}</p>
          <button
            onClick={() => { setError(null); setLoading(true); fetchCancellations(1, 100).then((data) => setCancellations(data.items || [])).catch((err) => { console.error(err); setError('Failed to load audit data.'); }).finally(() => setLoading(false)); }}
            className="mt-4 text-sm text-red-600 hover:text-red-700 font-medium underline"
          >
            Retry
          </button>
        </div>
      ) : filtered.length === 0 ? (
        <div className="bg-white rounded-xl border border-gray-200 p-12 text-center">
          <FileText className="w-12 h-12 text-gray-300 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">No audit entries yet</h3>
          <p className="text-sm text-gray-500 max-w-md mx-auto">
            Audit trails are automatically created when cancellation requests are processed through the API or widget. Each entry is cryptographically chained using HMAC-SHA256.
          </p>
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
          <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-gray-50 border-b border-gray-200">
              <tr>
                <th className="text-left text-xs font-medium text-gray-500 uppercase px-4 py-3">Cancellation ID</th>
                <th className="text-left text-xs font-medium text-gray-500 uppercase px-4 py-3">User</th>
                <th className="text-left text-xs font-medium text-gray-500 uppercase px-4 py-3">Status</th>
                <th className="text-left text-xs font-medium text-gray-500 uppercase px-4 py-3">Score</th>
                <th className="text-left text-xs font-medium text-gray-500 uppercase px-4 py-3">Date</th>
                <th className="text-left text-xs font-medium text-gray-500 uppercase px-4 py-3">Audit</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {filtered.map((c) => {
                const badge = STATUS_BADGE[c.status] || STATUS_BADGE.pending
                const BadgeIcon = badge.icon
                return (
                  <tr key={c.cancellation_id} className="hover:bg-gray-50">
                    <td className="px-4 py-3 font-mono text-xs text-gray-600">{c.cancellation_id}</td>
                    <td className="px-4 py-3 text-sm text-gray-700">{c.user_email || c.user_id}</td>
                    <td className="px-4 py-3">
                      <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium ${badge.color}`}>
                        <BadgeIcon className="w-3 h-3" />
                        {badge.label}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-sm text-gray-700">{c.compliance_score ?? '-'}</td>
                    <td className="px-4 py-3 text-sm text-gray-500">
                      {c.requested_at ? new Date(c.requested_at).toLocaleDateString() : '-'}
                    </td>
                    <td className="px-4 py-3">
                      <Link
                        to={`/audit/${c.cancellation_id}`}
                        className="inline-flex items-center gap-1 text-xs font-medium text-emerald-600 hover:text-emerald-700"
                      >
                        <FileText className="w-3.5 h-3.5" />
                        View Chain
                      </Link>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
          </div>
        </div>
      )}
    </div>
  )
}
