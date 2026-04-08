import { useState, useEffect } from 'react'
import { useParams, Link } from 'react-router-dom'
import {
  ArrowLeft, Download, ShieldCheck, Clock, CheckCircle, FileText,
  Mail, CreditCard, Shield, AlertTriangle, Loader2, XCircle
} from 'lucide-react'
import { fetchAuditTrail, exportAuditJson, exportReport } from '../lib/api'

const EVENT_ICONS = {
  cancel_requested: { icon: Clock, color: 'bg-blue-100 text-blue-600' },
  compliance_checked: { icon: ShieldCheck, color: 'bg-emerald-100 text-emerald-600' },
  refund_calculated: { icon: CreditCard, color: 'bg-purple-100 text-purple-600' },
  refund_issued: { icon: CreditCard, color: 'bg-purple-100 text-purple-600' },
  cancel_completed: { icon: CheckCircle, color: 'bg-emerald-100 text-emerald-600' },
  cancel_failed: { icon: XCircle, color: 'bg-red-100 text-red-600' },
  notification_sent: { icon: Mail, color: 'bg-amber-100 text-amber-600' },
  notification_failed: { icon: AlertTriangle, color: 'bg-red-100 text-red-600' },
}

const DEFAULT_ICON = { icon: Clock, color: 'bg-gray-100 text-gray-600' }

export default function AuditTrail() {
  const { cancellationId } = useParams()
  const [trail, setTrail] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    async function load() {
      try {
        setLoading(true)
        const data = await fetchAuditTrail(cancellationId)
        setTrail(data)
      } catch (err) {
        setError(err.message)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [cancellationId])

  const handleExportJson = async () => {
    try {
      const data = await exportAuditJson(cancellationId)
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `audit-${cancellationId}.json`
      a.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      alert('Failed to export: ' + err.message)
    }
  }

  const handleExportPdf = async () => {
    try {
      const html = await exportReport(cancellationId)
      // Use Blob URL instead of document.write() to preserve CSP and prevent XSS
      const blob = new Blob([html], { type: 'text/html' })
      const url = URL.createObjectURL(blob)
      window.open(url, '_blank')
      setTimeout(() => URL.revokeObjectURL(url), 60000)
    } catch (err) {
      alert('Failed to generate report: ' + err.message)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-6 h-6 animate-spin text-gray-400" />
        <span className="ml-2 text-sm text-gray-500">Loading audit trail...</span>
      </div>
    )
  }

  if (error) {
    return (
      <div className="p-8">
        <div className="bg-red-50 border border-red-200 rounded-lg p-4">
          <p className="text-sm text-red-700">Failed to load audit trail: {error}</p>
          <Link to="/cancellations" className="mt-2 text-sm text-red-600 underline">Back to cancellations</Link>
        </div>
      </div>
    )
  }

  const entries = trail?.entries || []
  const integrity = trail?.chain_integrity || 'UNKNOWN'
  const isVerified = integrity === 'VERIFIED'

  return (
    <div className="p-8">
      <div className="flex items-center justify-between mb-8">
        <div className="flex items-center gap-4">
          <Link to="/cancellations" className="p-2 hover:bg-gray-100 rounded-lg transition-colors">
            <ArrowLeft className="w-5 h-5 text-gray-500" />
          </Link>
          <div>
            <h1 className="text-2xl font-bold text-gray-900">Audit Trail</h1>
            <p className="text-sm text-gray-500 mt-0.5 font-mono">{cancellationId}</p>
          </div>
        </div>
        <div className="flex gap-2">
          <button onClick={handleExportJson} className="flex items-center gap-2 px-4 py-2 border border-gray-200 rounded-lg text-sm text-gray-600 hover:bg-gray-50">
            <FileText className="w-4 h-4" />
            Export JSON
          </button>
          <button onClick={handleExportPdf} className="flex items-center gap-2 px-4 py-2 bg-gray-900 text-white rounded-lg text-sm hover:bg-gray-800">
            <Download className="w-4 h-4" />
            PDF Report
          </button>
        </div>
      </div>

      {/* Chain integrity banner */}
      <div className={`flex items-center gap-3 ${isVerified ? 'bg-emerald-50 border-emerald-200' : 'bg-red-50 border-red-200'} border rounded-lg p-4 mb-6`}>
        <Shield className={`w-5 h-5 ${isVerified ? 'text-emerald-600' : 'text-red-600'}`} />
        <div>
          <p className={`text-sm font-medium ${isVerified ? 'text-emerald-800' : 'text-red-800'}`}>
            Chain Integrity: {integrity}
          </p>
          <p className={`text-xs ${isVerified ? 'text-emerald-600' : 'text-red-600'}`}>
            HMAC-SHA256 tamper-evident chain — {entries.length} entries recorded.
            Suitable for FTC/ROSCA compliance evidence. 3-year retention policy active.
          </p>
        </div>
      </div>

      {/* Timeline */}
      <div className="bg-white rounded-xl border border-gray-200 p-6">
        <h3 className="text-sm font-medium text-gray-500 mb-6">Event Timeline</h3>
        <div className="space-y-0">
          {entries.map((entry, i) => {
            const { icon: Icon, color } = EVENT_ICONS[entry.event_type] || DEFAULT_ICON
            const isLast = i === entries.length - 1
            return (
              <div key={i} className="flex gap-4">
                <div className="flex flex-col items-center">
                  <div className={`p-2 rounded-full ${color}`}>
                    <Icon className="w-4 h-4" />
                  </div>
                  {!isLast && <div className="w-px flex-1 bg-gray-200 my-1" />}
                </div>
                <div className={`flex-1 ${isLast ? 'pb-0' : 'pb-6'}`}>
                  <div className="flex items-center gap-3">
                    <span className="text-sm font-medium text-gray-900">
                      {entry.event_type.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}
                    </span>
                    <span className="text-xs text-gray-400">
                      {new Date(entry.timestamp * 1000).toLocaleTimeString()}
                    </span>
                  </div>
                  <div className="mt-2 bg-gray-50 rounded-lg p-3">
                    <pre className="text-xs text-gray-600 overflow-auto">
                      {JSON.stringify(entry.data, null, 2)}
                    </pre>
                  </div>
                  <div className="mt-1.5 flex items-center gap-2">
                    <span className="text-[10px] font-mono text-gray-400">
                      HMAC: {entry.hash}
                    </span>
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
