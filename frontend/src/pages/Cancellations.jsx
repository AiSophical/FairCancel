import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { Search, Download, CheckCircle, XCircle, Clock, Loader2 } from 'lucide-react'
import { fetchCancellations } from '../lib/api'

const statusBadge = {
  completed: { icon: CheckCircle, cls: 'bg-emerald-50 text-emerald-700' },
  failed: { icon: XCircle, cls: 'bg-red-50 text-red-700' },
  pending: { icon: Clock, cls: 'bg-amber-50 text-amber-700' },
}

export default function Cancellations() {
  const [data, setData] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [search, setSearch] = useState('')
  const limit = 20

  useEffect(() => {
    async function load() {
      try {
        setLoading(true)
        const res = await fetchCancellations(page, limit)
        setData(res.cancellations || [])
        setTotal(res.total || 0)
      } catch (err) {
        setError(err.message)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [page])

  const filtered = data.filter(
    (c) => c.cancellation_id.includes(search.toUpperCase()) || (c.user_id || '').includes(search)
  )

  const exportCsv = () => {
    const headers = ['ID', 'User', 'Reason', 'Score', 'Refund', 'Status', 'Time (ms)', 'Date']
    const rows = filtered.map((c) => [
      c.cancellation_id, c.user_id, c.reason || '', c.compliance_score,
      c.refund_amount, c.status, c.processing_time_ms,
      c.requested_at ? new Date(c.requested_at).toLocaleDateString() : '',
    ])
    const csv = [headers, ...rows].map((r) => r.join(',')).join('\n')
    const blob = new Blob([csv], { type: 'text/csv' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `cancellations-page${page}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  if (error) {
    return (
      <div className="p-8">
        <div className="bg-red-50 border border-red-200 rounded-lg p-4">
          <p className="text-sm text-red-700">Failed to load cancellations: {error}</p>
          <button onClick={() => { setError(null); setPage(1) }} className="mt-2 text-sm text-red-600 underline">Retry</button>
        </div>
      </div>
    )
  }

  return (
    <div className="p-4 sm:p-8">
      <div className="flex flex-col sm:flex-row items-center justify-between mb-6 gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Cancellations</h1>
          <p className="text-sm text-gray-500 mt-1">{total} total cancellation requests</p>
        </div>
        <button onClick={exportCsv} className="flex items-center gap-2 px-4 py-2 bg-gray-900 text-white rounded-lg text-sm hover:bg-gray-800 transition-colors">
          <Download className="w-4 h-4" />
          Export CSV
        </button>
      </div>

      {/* Search */}
      <div className="flex gap-3 mb-4">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
          <input
            type="text"
            placeholder="Search by cancellation ID or user ID..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-10 pr-4 py-2.5 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500"
          />
        </div>
      </div>

      {loading && (
        <div className="flex items-center justify-center py-8">
          <Loader2 className="w-5 h-5 animate-spin text-gray-400" />
          <span className="ml-2 text-sm text-gray-500">Loading...</span>
        </div>
      )}

      {/* Table */}
      <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
        <div className="overflow-x-auto">
        <table className="w-full">
          <thead>
            <tr className="border-b border-gray-100 bg-gray-50/50">
              <th className="text-left text-xs font-medium text-gray-500 px-6 py-3">ID</th>
              <th className="text-left text-xs font-medium text-gray-500 px-4 py-3">User</th>
              <th className="text-left text-xs font-medium text-gray-500 px-4 py-3">Reason</th>
              <th className="text-left text-xs font-medium text-gray-500 px-4 py-3">Score</th>
              <th className="text-left text-xs font-medium text-gray-500 px-4 py-3">Refund</th>
              <th className="text-left text-xs font-medium text-gray-500 px-4 py-3">Status</th>
              <th className="text-left text-xs font-medium text-gray-500 px-4 py-3">Time</th>
              <th className="text-left text-xs font-medium text-gray-500 px-4 py-3">Date</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-50">
            {filtered.map((c) => {
              const st = statusBadge[c.status] || statusBadge.pending
              const StIcon = st.icon
              return (
                <tr key={c.cancellation_id} className="hover:bg-gray-50 transition-colors">
                  <td className="px-6 py-3">
                    <Link to={`/audit/${c.cancellation_id}`} className="text-sm font-mono text-indigo-600 hover:underline">
                      {c.cancellation_id}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-600">{c.user_id}</td>
                  <td className="px-4 py-3 text-sm text-gray-500">{c.reason || '—'}</td>
                  <td className="px-4 py-3">
                    <span className={`text-sm font-medium ${c.compliance_score >= 90 ? 'text-emerald-600' : c.compliance_score >= 70 ? 'text-amber-600' : 'text-red-600'}`}>
                      {c.compliance_score}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-600">
                    {c.refund_amount > 0 ? `$${c.refund_amount.toFixed(2)}` : '—'}
                  </td>
                  <td className="px-4 py-3">
                    <span className={`inline-flex items-center gap-1 text-xs font-medium px-2 py-1 rounded-full ${st.cls}`}>
                      <StIcon className="w-3 h-3" />
                      {c.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-500">{c.processing_time_ms}ms</td>
                  <td className="px-4 py-3 text-xs text-gray-400">
                    {new Date(c.requested_at).toLocaleDateString()}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
        </div>
      </div>

      {/* Pagination */}
      {total > limit && (
        <div className="flex items-center justify-between mt-4 text-sm text-gray-500">
          <span>Page {page} of {Math.ceil(total / limit)}</span>
          <div className="flex gap-2">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page <= 1}
              className="px-3 py-2 sm:py-1.5 border border-gray-200 rounded-lg disabled:opacity-50"
            >Previous</button>
            <button
              onClick={() => setPage((p) => p + 1)}
              disabled={page >= Math.ceil(total / limit)}
              className="px-3 py-2 sm:py-1.5 border border-gray-200 rounded-lg disabled:opacity-50"
            >Next</button>
          </div>
        </div>
      )}
    </div>
  )
}
