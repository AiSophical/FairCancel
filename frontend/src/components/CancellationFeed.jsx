import { Link } from 'react-router-dom'
import { CheckCircle, XCircle, Clock, AlertTriangle } from 'lucide-react'

const statusConfig = {
  completed: { icon: CheckCircle, color: 'text-emerald-500', bg: 'bg-emerald-50', label: 'Completed' },
  failed: { icon: XCircle, color: 'text-red-500', bg: 'bg-red-50', label: 'Failed' },
  pending: { icon: Clock, color: 'text-amber-500', bg: 'bg-amber-50', label: 'Pending' },
  compliance_check: { icon: AlertTriangle, color: 'text-blue-500', bg: 'bg-blue-50', label: 'Checking' },
}

export default function CancellationFeed({ cancellations }) {
  return (
    <div className="bg-white rounded-xl border border-gray-200">
      <div className="px-6 py-4 border-b border-gray-100">
        <h3 className="text-sm font-medium text-gray-500">Recent Cancellations</h3>
      </div>
      <div className="divide-y divide-gray-50">
        {cancellations.map((c) => {
          const status = statusConfig[c.status] || statusConfig.pending
          const StatusIcon = status.icon
          return (
            <Link
              key={c.cancellation_id}
              to={`/audit/${c.cancellation_id}`}
              className="flex items-center gap-4 px-6 py-3.5 hover:bg-gray-50 transition-colors"
            >
              <div className={`p-1.5 rounded-full ${status.bg}`}>
                <StatusIcon className={`w-4 h-4 ${status.color}`} />
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-medium text-gray-900 truncate">
                    {c.cancellation_id}
                  </span>
                  <span className="text-xs px-2 py-0.5 rounded-full bg-gray-100 text-gray-600">
                    {c.processor}
                  </span>
                </div>
                <p className="text-xs text-gray-500 mt-0.5">
                  {c.user_id} &middot; {c.reason || 'No reason'}
                </p>
              </div>
              <div className="text-right">
                <div className="text-sm font-medium text-gray-900">
                  Score: {c.compliance_score}
                </div>
                <p className="text-xs text-gray-500">{c.processing_time_ms}ms</p>
              </div>
            </Link>
          )
        })}
        {cancellations.length === 0 && (
          <div className="px-6 py-8 text-center text-sm text-gray-400">
            No cancellations yet. Integrate the API or widget to get started.
          </div>
        )}
      </div>
    </div>
  )
}
