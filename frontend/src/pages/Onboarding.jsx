import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ShieldCheck, Key, Code, Globe, CheckCircle, ArrowRight, ArrowLeft,
  Copy, Check, Loader2,
} from 'lucide-react'
import { fetchMe } from '../lib/api'

const STEPS = [
  { label: 'API Key', icon: Key },
  { label: 'Widget', icon: Code },
  { label: 'Jurisdictions', icon: Globe },
  { label: 'Done', icon: CheckCircle },
]

const JURISDICTIONS = [
  { id: 'US', label: 'US Federal (ROSCA, FTC Section 5)', desc: 'Active — $53K/day/violation', recommended: true },
  { id: 'US-CA', label: 'California (Auto-Renewal Law)', desc: 'Active — strictest US state law', recommended: true },
  { id: 'US-NY', label: 'New York (GBL 29-BB)', desc: 'Active', recommended: false },
  { id: 'US-CO', label: 'Colorado (CPA)', desc: 'Active', recommended: false },
  { id: 'EU', label: 'EU (Consumer Rights Directive + GDPR)', desc: 'Withdrawal button deadline: June 19, 2026', recommended: true },
  { id: 'UK', label: 'UK (DMCCA)', desc: 'Enforcement: Fall 2026', recommended: false },
  { id: 'VISA', label: 'Visa Subscription Rules', desc: 'Tightened controls: April 2026', recommended: true },
  { id: 'MC', label: 'Mastercard Subscription Rules', desc: 'Active', recommended: false },
]

const PROCESSORS = ['stripe', 'paypal', 'adyen', 'recurly']

export default function Onboarding() {
  const navigate = useNavigate()
  const [step, setStep] = useState(0)
  const [apiKey, setApiKey] = useState('')
  const [copied, setCopied] = useState(false)
  const [processor, setProcessor] = useState('stripe')
  const [jurisdictions, setJurisdictions] = useState(
    JURISDICTIONS.filter((j) => j.recommended).map((j) => j.id)
  )
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    fetchMe().then((me) => {
      if (me?.api_key) setApiKey(me.api_key)
    }).catch((err) => {
      console.error('Failed to fetch session:', err)
    })
  }, [])

  const copyKey = () => {
    navigator.clipboard.writeText(apiKey)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const toggleJurisdiction = (id) => {
    setJurisdictions((prev) =>
      prev.includes(id) ? prev.filter((j) => j !== id) : [...prev, id]
    )
  }

  const finishOnboarding = async () => {
    setSaving(true)
    try {
      await fetch('/api/v1/billing/onboarding-complete', {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ processor, jurisdictions }),
      })
    } catch {
      // Non-blocking — dashboard works regardless
    }
    localStorage.removeItem('sg_onboarding')
    setSaving(false)
    setStep(3)
  }

  const widgetCode = `<script
  src="https://js.faircancel.com/cancel-widget.js"
  data-key="${apiKey}"
  data-processor="${processor}"
></script>

<!-- Place where you want the cancel button -->
<div id="faircancel-cancel"></div>`

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <div className="bg-white border-b border-gray-200">
        <div className="max-w-3xl mx-auto px-6 py-4 flex items-center gap-2">
          <ShieldCheck className="w-6 h-6 text-emerald-500" />
          <span className="text-lg font-bold text-gray-900">FairCancel</span>
          <span className="text-sm text-gray-400 ml-2">Setup</span>
        </div>
      </div>

      {/* Progress */}
      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-6 sm:py-8">
        <div className="flex items-center justify-between mb-12">
          {STEPS.map((s, i) => {
            const Icon = s.icon
            const done = i < step
            const active = i === step
            return (
              <div key={s.label} className="flex items-center gap-3">
                <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium ${
                  done ? 'bg-emerald-500 text-white' :
                  active ? 'bg-emerald-100 text-emerald-700 ring-2 ring-emerald-500' :
                  'bg-gray-100 text-gray-400'
                }`}>
                  {done ? <CheckCircle className="w-4 h-4" /> : <Icon className="w-4 h-4" />}
                </div>
                <span className={`text-sm hidden sm:block ${active ? 'text-gray-900 font-medium' : 'text-gray-400'}`}>
                  {s.label}
                </span>
                {i < STEPS.length - 1 && (
                  <div className={`w-4 sm:w-12 lg:w-24 h-px ${done ? 'bg-emerald-500' : 'bg-gray-200'}`} />
                )}
              </div>
            )
          })}
        </div>

        {/* Step 0: API Key */}
        {step === 0 && (
          <div className="bg-white rounded-2xl border border-gray-200 p-4 sm:p-8">
            <h2 className="text-xl font-bold text-gray-900 mb-2">Your API Key</h2>
            <p className="text-sm text-gray-500 mb-6">
              Use this key in the <code className="bg-gray-100 px-1.5 py-0.5 rounded text-xs">X-API-Key</code> header
              for all API requests. Keep it secret.
            </p>
            <div className="flex gap-2 mb-6">
              <div className="flex-1 bg-gray-50 border border-gray-200 rounded-lg px-4 py-3 font-mono text-sm text-gray-600 break-all">
                {apiKey || 'Loading...'}
              </div>
              <button onClick={copyKey} className="flex items-center gap-2 px-4 border border-gray-200 rounded-lg text-sm hover:bg-gray-50">
                {copied ? <Check className="w-4 h-4 text-emerald-500" /> : <Copy className="w-4 h-4" />}
                {copied ? 'Copied' : 'Copy'}
              </button>
            </div>

            <div className="bg-amber-50 border border-amber-200 rounded-lg p-4 text-sm text-amber-700 mb-6">
              Save this key now — it won't be shown again in full after you leave this page.
            </div>

            <div className="flex justify-end">
              <button onClick={() => setStep(1)} className="flex items-center gap-2 bg-emerald-500 text-white px-6 py-2.5 rounded-lg text-sm font-medium hover:bg-emerald-600">
                Next: Widget Setup <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}

        {/* Step 1: Widget */}
        {step === 1 && (
          <div className="bg-white rounded-2xl border border-gray-200 p-4 sm:p-8">
            <h2 className="text-xl font-bold text-gray-900 mb-2">Cancel Widget</h2>
            <p className="text-sm text-gray-500 mb-6">
              Add this snippet to your website. Your customers get a compliance-checked 1-click cancel button.
            </p>

            <div className="mb-6">
              <label className="block text-sm font-medium text-gray-700 mb-2">Payment processor</label>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                {PROCESSORS.map((p) => (
                  <button
                    key={p}
                    onClick={() => setProcessor(p)}
                    className={`px-4 py-2.5 rounded-lg text-sm font-medium border transition-colors capitalize ${
                      processor === p
                        ? 'bg-emerald-50 border-emerald-500 text-emerald-700'
                        : 'border-gray-200 text-gray-600 hover:bg-gray-50'
                    }`}
                  >
                    {p}
                  </button>
                ))}
              </div>
            </div>

            <pre className="bg-gray-900 text-gray-300 rounded-lg p-3 sm:p-5 text-xs sm:text-sm overflow-x-auto mb-6 leading-relaxed">
              {widgetCode}
            </pre>

            <p className="text-xs text-gray-400 mb-6">
              Or use the REST API directly: <code className="bg-gray-100 px-1.5 py-0.5 rounded">POST /api/v1/cancel</code>
            </p>

            <div className="flex justify-between">
              <button onClick={() => setStep(0)} className="flex items-center gap-2 text-gray-500 px-4 py-2.5 rounded-lg text-sm hover:bg-gray-50">
                <ArrowLeft className="w-4 h-4" /> Back
              </button>
              <button onClick={() => setStep(2)} className="flex items-center gap-2 bg-emerald-500 text-white px-6 py-2.5 rounded-lg text-sm font-medium hover:bg-emerald-600">
                Next: Jurisdictions <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}

        {/* Step 2: Jurisdictions */}
        {step === 2 && (
          <div className="bg-white rounded-2xl border border-gray-200 p-4 sm:p-8">
            <h2 className="text-xl font-bold text-gray-900 mb-2">Select Jurisdictions</h2>
            <p className="text-sm text-gray-500 mb-6">
              Where does your business operate? FairCancel applies the correct compliance rules automatically.
              Recommended jurisdictions are pre-selected.
            </p>

            <div className="space-y-2 mb-8">
              {JURISDICTIONS.map((j) => {
                const active = jurisdictions.includes(j.id)
                return (
                  <button
                    key={j.id}
                    onClick={() => toggleJurisdiction(j.id)}
                    className={`w-full flex items-center gap-4 p-4 rounded-xl border text-left transition-colors ${
                      active
                        ? 'bg-emerald-50 border-emerald-200'
                        : 'border-gray-200 hover:bg-gray-50'
                    }`}
                  >
                    <div className={`w-5 h-5 rounded border-2 flex items-center justify-center shrink-0 ${
                      active ? 'bg-emerald-500 border-emerald-500' : 'border-gray-300'
                    }`}>
                      {active && <CheckCircle className="w-3.5 h-3.5 text-white" />}
                    </div>
                    <div className="flex-1">
                      <div className="flex items-center gap-2">
                        <span className={`text-sm font-medium ${active ? 'text-emerald-900' : 'text-gray-900'}`}>
                          {j.label}
                        </span>
                        {j.recommended && (
                          <span className="text-xs bg-emerald-100 text-emerald-700 px-2 py-0.5 rounded-full">
                            Recommended
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-gray-400 mt-0.5">{j.desc}</p>
                    </div>
                  </button>
                )
              })}
            </div>

            <div className="flex justify-between">
              <button onClick={() => setStep(1)} className="flex items-center gap-2 text-gray-500 px-4 py-2.5 rounded-lg text-sm hover:bg-gray-50">
                <ArrowLeft className="w-4 h-4" /> Back
              </button>
              <button
                onClick={finishOnboarding}
                disabled={saving || jurisdictions.length === 0}
                className="flex items-center gap-2 bg-emerald-500 text-white px-6 py-2.5 rounded-lg text-sm font-medium hover:bg-emerald-600 disabled:opacity-50"
              >
                {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                Complete Setup <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}

        {/* Step 3: Done */}
        {step === 3 && (
          <div className="bg-white rounded-2xl border border-gray-200 p-6 sm:p-12 text-center">
            <div className="w-16 h-16 bg-emerald-100 rounded-full flex items-center justify-center mx-auto mb-6">
              <CheckCircle className="w-8 h-8 text-emerald-500" />
            </div>
            <h2 className="text-2xl font-bold text-gray-900 mb-2">You're all set!</h2>
            <p className="text-sm text-gray-500 mb-8 max-w-md mx-auto">
              FairCancel is now monitoring your cancellation compliance across {jurisdictions.length} jurisdictions.
              Your first cancellation will generate a full compliance audit trail.
            </p>
            <button
              onClick={() => navigate('/dashboard')}
              className="inline-flex items-center gap-2 bg-emerald-500 text-white px-8 py-3 rounded-xl font-medium hover:bg-emerald-600"
            >
              Go to Dashboard <ArrowRight className="w-5 h-5" />
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
