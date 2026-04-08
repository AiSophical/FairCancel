import { useState, useEffect } from 'react'
import { AlertTriangle, FileText, Globe, CreditCard, Scale, Loader2 } from 'lucide-react'
import ComplianceScore from '../components/ComplianceScore'
import ComplianceRules from '../components/ComplianceRules'
import { fetchComplianceOverview } from '../lib/api'

// XSS prevention — escape all dynamic values before embedding in HTML
function escapeHtml(text) {
  const map = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;' }
  return String(text).replace(/[&<>"']/g, (m) => map[m])
}

function exportCompliancePdf(rules, score) {
  const rows = rules.map((r) =>
    `<tr><td>${escapeHtml(r.rule_id)}</td><td>${escapeHtml(r.name)}</td><td>${escapeHtml(r.jurisdiction)}</td><td>${r.passed ? 'PASS' : 'FAIL'}</td><td>${escapeHtml(r.message)}</td></tr>`
  ).join('')
  const safeScore = escapeHtml(score)
  const html = `<!DOCTYPE html><html><head><title>FairCancel Compliance Report</title>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline';">
<style>body{font-family:sans-serif;padding:40px;max-width:900px;margin:0 auto}table{width:100%;border-collapse:collapse;margin-top:20px}th,td{padding:8px 12px;border:1px solid #e5e7eb;font-size:13px;text-align:left}th{background:#f9fafb;font-weight:600}h1{font-size:22px}@media print{body{padding:20px}}</style>
</head><body><h1>FairCancel Compliance Report</h1>
<p>Generated: ${escapeHtml(new Date().toISOString())} &middot; Baseline Score: <strong>${safeScore}/100</strong></p>
<table><thead><tr><th>Rule ID</th><th>Name</th><th>Jurisdiction</th><th>Status</th><th>Message</th></tr></thead><tbody>${rows}</tbody></table>
<p style="margin-top:30px;font-size:11px;color:#999">FairCancel compliance automation — not legal advice. Consult qualified counsel.</p>
</body></html>`
  // Use Blob URL instead of document.write() to preserve CSP and prevent XSS
  const blob = new Blob([html], { type: 'text/html' })
  const url = URL.createObjectURL(blob)
  window.open(url, '_blank')
  // Revoke after a delay to allow the window to load
  setTimeout(() => URL.revokeObjectURL(url), 60000)
}

const DEADLINES = [
  { date: 'Apr 2026', rule: 'Visa Subscription Controls (issuer + merchant)', urgency: 'critical', daysLeft: 16 },
  { date: 'Jun 19, 2026', rule: 'EU CRD Withdrawal Button (Dir. 2023/2673)', urgency: 'warning', daysLeft: 78 },
  { date: 'Autumn 2026', rule: 'UK DMCCA Subscriptions', urgency: 'info', daysLeft: 180 },
]

export default function Compliance() {
  const [rules, setRules] = useState([])
  const [score, setScore] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    async function load() {
      try {
        setLoading(true)
        const data = await fetchComplianceOverview()
        setRules(data.rules || [])
        setScore(data.baseline_score || 0)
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
        <span className="ml-2 text-sm text-gray-500">Loading compliance data...</span>
      </div>
    )
  }

  if (error) {
    return (
      <div className="p-8">
        <div className="bg-red-50 border border-red-200 rounded-lg p-4">
          <p className="text-sm text-red-700">Failed to load compliance: {error}</p>
          <button onClick={() => window.location.reload()} className="mt-2 text-sm text-red-600 underline">Retry</button>
        </div>
      </div>
    )
  }

  const byJurisdiction = (prefix) => rules.filter((r) => r.jurisdiction.startsWith(prefix))
  const passing = rules.filter((r) => r.passed).length

  return (
    <div className="p-4 sm:p-8">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Compliance</h1>
          <p className="text-sm text-gray-500 mt-1">
            Multi-jurisdictional compliance monitoring across 4 regulatory levels
          </p>
        </div>
        <button onClick={() => exportCompliancePdf(rules, score)} className="flex items-center gap-2 px-4 py-2 bg-gray-900 text-white rounded-lg text-sm hover:bg-gray-800">
          <FileText className="w-4 h-4" />
          Export PDF Report
        </button>
      </div>

      {/* Top stats — dynamically computed */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4 mb-6">
        {[
          { label: 'Federal US', icon: Scale, prefix: 'US-Federal' },
          { label: 'State Laws', icon: Globe, prefix: 'US-' },
          { label: 'EU + UK', icon: Globe, prefix: 'EU' },
          { label: 'Card Networks', icon: CreditCard, prefix: 'CARD' },
        ].map(({ label, icon: Icon, prefix }) => {
          const group = prefix === 'US-' ? rules.filter((r) => r.jurisdiction.startsWith('US-') && r.jurisdiction !== 'US-Federal')
            : prefix === 'EU' ? rules.filter((r) => r.jurisdiction.startsWith('EU') || r.jurisdiction.startsWith('UK'))
            : byJurisdiction(prefix)
          const pass = group.filter((r) => r.passed).length
          const allPass = pass === group.length
          return (
            <div key={label} className="bg-white rounded-xl border border-gray-200 p-5">
              <div className="flex items-center gap-2 text-sm text-gray-500 mb-2">
                <Icon className="w-4 h-4" />
                <span>{label}</span>
              </div>
              <p className={`text-2xl font-bold ${allPass ? 'text-emerald-600' : 'text-red-600'}`}>
                {pass}/{group.length} Pass
              </p>
            </div>
          )
        })}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 sm:gap-4 mb-6">
        <div className="md:col-span-2">
          <ComplianceRules rules={rules} />
        </div>
        <div className="space-y-4">
          <ComplianceScore score={score} />

          {/* Upcoming deadlines */}
          <div className="bg-white rounded-xl border border-gray-200 p-6">
            <h3 className="text-sm font-medium text-gray-500 mb-4">Upcoming Deadlines</h3>
            <div className="space-y-3">
              {DEADLINES.map((d) => (
                <div key={d.rule} className="flex items-start gap-3">
                  <AlertTriangle className={`w-4 h-4 mt-0.5 ${
                    d.urgency === 'critical' ? 'text-red-500' : d.urgency === 'warning' ? 'text-amber-500' : 'text-gray-400'
                  }`} />
                  <div>
                    <p className="text-sm font-medium text-gray-900">{d.rule}</p>
                    <p className="text-xs text-gray-500">
                      {d.date} &middot; <span className={
                        d.urgency === 'critical' ? 'text-red-600 font-medium' : 'text-gray-500'
                      }>{d.daysLeft} days left</span>
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Legal disclaimer */}
      <div className="bg-amber-50 border border-amber-200 rounded-lg p-4 mt-4">
        <p className="text-xs text-amber-800">
          <strong>Disclaimer:</strong> FairCancel is a compliance automation tool, not legal advice.
          Compliance scores indicate alignment with known regulatory requirements but do not guarantee
          legal compliance. Consult qualified legal counsel for jurisdiction-specific guidance.
        </p>
      </div>
    </div>
  )
}
