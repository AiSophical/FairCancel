export default function ComplianceScore({ score }) {
  const radius = 60
  const circumference = 2 * Math.PI * radius
  const offset = circumference - (score / 100) * circumference

  const color =
    score >= 90 ? '#10b981' : score >= 70 ? '#f59e0b' : '#ef4444'

  const label =
    score >= 90 ? 'Excellent' : score >= 70 ? 'Fair' : 'At Risk'

  return (
    <div className="bg-white rounded-xl border border-gray-200 p-6">
      <h3 className="text-sm font-medium text-gray-500 mb-4">Compliance Score</h3>
      <div className="flex items-center justify-center">
        <div className="relative">
          <svg width="160" height="160" className="-rotate-90">
            <circle
              cx="80" cy="80" r={radius}
              fill="none" stroke="#e5e7eb" strokeWidth="12"
            />
            <circle
              cx="80" cy="80" r={radius}
              fill="none" stroke={color} strokeWidth="12"
              strokeLinecap="round"
              strokeDasharray={circumference}
              strokeDashoffset={offset}
              className="transition-all duration-700"
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className="text-4xl font-bold text-gray-900">{score}</span>
            <span className="text-sm" style={{ color }}>{label}</span>
          </div>
        </div>
      </div>
    </div>
  )
}
