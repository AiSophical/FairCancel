import { CheckCircle, XCircle, AlertTriangle, Shield } from 'lucide-react'

const severityIcon = {
  critical: XCircle,
  warning: AlertTriangle,
  info: Shield,
}

const jurisdictionColors = {
  'US-Federal': 'bg-blue-100 text-blue-700',
  'US-CA': 'bg-indigo-100 text-indigo-700',
  'US-NY': 'bg-violet-100 text-violet-700',
  'US-CO': 'bg-purple-100 text-purple-700',
  'EU': 'bg-emerald-100 text-emerald-700',
  'UK': 'bg-sky-100 text-sky-700',
  'CARD-VISA': 'bg-amber-100 text-amber-700',
  'CARD-MC': 'bg-orange-100 text-orange-700',
}

export default function ComplianceRules({ rules }) {
  return (
    <div className="bg-white rounded-xl border border-gray-200">
      <div className="px-6 py-4 border-b border-gray-100">
        <h3 className="text-sm font-medium text-gray-500">Compliance Rules Status</h3>
      </div>
      <div className="divide-y divide-gray-50">
        {rules.map((rule) => (
          <div key={rule.rule_id} className="flex items-center gap-4 px-6 py-3.5">
            <div className={`p-1.5 rounded-full ${rule.passed ? 'bg-emerald-50' : 'bg-red-50'}`}>
              {rule.passed ? (
                <CheckCircle className="w-4 h-4 text-emerald-500" />
              ) : (
                <XCircle className="w-4 h-4 text-red-500" />
              )}
            </div>
            <div className="flex-1">
              <div className="flex items-center gap-2">
                <span className="text-sm font-medium text-gray-900">{rule.name}</span>
                <span className={`text-xs px-2 py-0.5 rounded-full ${jurisdictionColors[rule.jurisdiction] || 'bg-gray-100 text-gray-600'}`}>
                  {rule.jurisdiction}
                </span>
              </div>
              <p className="text-xs text-gray-500 mt-0.5">{rule.message}</p>
            </div>
            <span className={`text-xs font-medium px-2 py-1 rounded ${
              rule.passed ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'
            }`}>
              {rule.passed ? 'PASS' : 'FAIL'}
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}
