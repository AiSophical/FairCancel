import { CheckCircle, XCircle, Clock } from 'lucide-react'

const processors = [
  { id: 'stripe', name: 'Stripe', status: 'active', latency: '35ms', color: '#635bff' },
  { id: 'paypal', name: 'PayPal', status: 'coming_soon', latency: '—', color: '#003087' },
  { id: 'adyen', name: 'Adyen', status: 'coming_soon', latency: '—', color: '#0abf53' },
  { id: 'recurly', name: 'Recurly', status: 'coming_soon', latency: '—', color: '#f55b7a' },
]

export default function ProcessorStatus() {
  return (
    <div className="bg-white rounded-xl border border-gray-200 p-6">
      <h3 className="text-sm font-medium text-gray-500 mb-4">Payment Processors</h3>
      <div className="space-y-3">
        {processors.map((p) => (
          <div key={p.id} className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-2 h-2 rounded-full" style={{
                backgroundColor: p.status === 'active' ? '#10b981' : '#d1d5db',
              }} />
              <span className="text-sm font-medium text-gray-700">{p.name}</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs text-gray-500">{p.latency}</span>
              {p.status === 'active' ? (
                <span className="text-xs px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700">Active</span>
              ) : (
                <span className="text-xs px-2 py-0.5 rounded-full bg-gray-100 text-gray-500">Phase 3</span>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
