import { useState, useEffect } from 'react'
import { Key, Globe, Bell, Code, Copy, Check, Save, Loader2 } from 'lucide-react'
import { fetchMe, saveOnboarding, saveNotifications } from '../lib/api'

const JURISDICTIONS = [
  { id: 'US', label: 'US Federal (ROSCA, FTC)' },
  { id: 'US-CA', label: 'California (ARL)' },
  { id: 'US-NY', label: 'New York (GBL 29-BB)' },
  { id: 'EU', label: 'EU (DSA, GDPR)' },
  { id: 'UK', label: 'UK (DMCCA)' },
  { id: 'VISA', label: 'Visa Subscription Rules' },
  { id: 'MC', label: 'Mastercard Subscription Rules' },
]

export default function Settings() {
  const [apiKey, setApiKey] = useState('')
  const [copied, setCopied] = useState(false)
  const [selectedJurisdictions, setSelectedJurisdictions] = useState(['US', 'US-CA', 'VISA'])
  const [processor, setProcessor] = useState('stripe')
  const [saving, setSaving] = useState(false)
  const [saveMsg, setSaveMsg] = useState(null)
  const [notifications, setNotifications] = useState({
    email_confirmation: true,
    daily_digest: true,
    compliance_alerts: true,
  })
  const [loadingSettings, setLoadingSettings] = useState(true)

  useEffect(() => {
    fetchMe().then((me) => {
      if (me) {
        setApiKey(me.api_key || '')
        setProcessor(me.processor || 'stripe')
        if (me.jurisdictions?.length) setSelectedJurisdictions(me.jurisdictions)
        if (me.notification_settings) setNotifications(me.notification_settings)
      }
    }).finally(() => setLoadingSettings(false))
  }, [])

  const copyKey = () => {
    navigator.clipboard.writeText(apiKey)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const toggleJurisdiction = (id) => {
    setSelectedJurisdictions((prev) =>
      prev.includes(id) ? prev.filter((j) => j !== id) : [...prev, id]
    )
  }

  const toggleNotification = (key) => {
    setNotifications((prev) => ({ ...prev, [key]: !prev[key] }))
  }

  const saveSettings = async () => {
    try {
      setSaving(true)
      setSaveMsg(null)
      await Promise.all([
        saveOnboarding(processor, selectedJurisdictions),
        saveNotifications(notifications),
      ])
      setSaveMsg('Settings saved successfully')
      setTimeout(() => setSaveMsg(null), 3000)
    } catch (err) {
      setSaveMsg(err.message)
    } finally {
      setSaving(false)
    }
  }

  if (loadingSettings) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-6 h-6 animate-spin text-gray-400" />
      </div>
    )
  }

  return (
    <div className="p-4 sm:p-8 max-w-3xl">
      <div className="flex flex-col sm:flex-row gap-4 items-start sm:items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 mb-1">Settings</h1>
          <p className="text-sm text-gray-500">Manage your FairCancel integration</p>
        </div>
        <button
          onClick={saveSettings}
          disabled={saving}
          className="flex items-center gap-2 px-4 py-2 bg-emerald-600 text-white rounded-lg text-sm hover:bg-emerald-700 disabled:opacity-50"
        >
          {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
          {saving ? 'Saving...' : 'Save Settings'}
        </button>
      </div>

      {saveMsg && (
        <div className={`mb-4 p-3 rounded-lg text-sm ${saveMsg.includes('success') ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'}`}>
          {saveMsg}
        </div>
      )}

      {/* API Key */}
      <section className="bg-white rounded-xl border border-gray-200 p-4 sm:p-6 mb-6">
        <div className="flex items-center gap-2 mb-4">
          <Key className="w-5 h-5 text-gray-400" />
          <h2 className="text-lg font-semibold text-gray-900">API Key</h2>
        </div>
        <p className="text-sm text-gray-500 mb-4">
          Use this key in the <code className="bg-gray-100 px-1.5 py-0.5 rounded text-xs">X-API-Key</code> header for all API requests.
        </p>
        <div className="flex gap-2">
          <div className="flex-1 bg-gray-50 border border-gray-200 rounded-lg px-4 py-2.5 font-mono text-sm text-gray-600">
            {apiKey}
          </div>
          <button onClick={copyKey} className="flex items-center gap-2 px-4 py-2.5 border border-gray-200 rounded-lg text-sm hover:bg-gray-50">
            {copied ? <Check className="w-4 h-4 text-emerald-500" /> : <Copy className="w-4 h-4" />}
            {copied ? 'Copied' : 'Copy'}
          </button>
        </div>
      </section>

      {/* Processor */}
      <section className="bg-white rounded-xl border border-gray-200 p-4 sm:p-6 mb-6">
        <div className="flex items-center gap-2 mb-4">
          <Code className="w-5 h-5 text-gray-400" />
          <h2 className="text-lg font-semibold text-gray-900">Payment Processor</h2>
        </div>
        <select
          value={processor}
          onChange={(e) => setProcessor(e.target.value)}
          className="w-full border border-gray-200 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500"
        >
          <option value="stripe">Stripe</option>
          <option value="paypal">PayPal</option>
          <option value="adyen">Adyen</option>
          <option value="recurly">Recurly</option>
        </select>
      </section>

      {/* Widget embed code */}
      <section className="bg-white rounded-xl border border-gray-200 p-4 sm:p-6 mb-6">
        <div className="flex items-center gap-2 mb-4">
          <Code className="w-5 h-5 text-gray-400" />
          <h2 className="text-lg font-semibold text-gray-900">Cancel Widget</h2>
        </div>
        <p className="text-sm text-gray-500 mb-4">
          Embed this script on your website to add a compliance-checked 1-click cancel button.
        </p>
        <pre className="bg-gray-900 text-gray-300 rounded-lg p-4 text-xs sm:text-sm overflow-x-auto">
{`<script
  src="https://js.faircancel.com/cancel-widget.js"
  data-key="${apiKey}"
  data-processor="${processor}"
></script>

<!-- Place this where you want the cancel button -->
<div id="faircancel-cancel"></div>`}
        </pre>
      </section>

      {/* Jurisdiction */}
      <section className="bg-white rounded-xl border border-gray-200 p-4 sm:p-6 mb-6">
        <div className="flex items-center gap-2 mb-4">
          <Globe className="w-5 h-5 text-gray-400" />
          <h2 className="text-lg font-semibold text-gray-900">Jurisdictions</h2>
        </div>
        <p className="text-sm text-gray-500 mb-4">
          Select the jurisdictions your business operates in. This determines which compliance rules are active.
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          {JURISDICTIONS.map((j) => (
            <label key={j.id} className="flex items-center gap-3 p-3 border border-gray-200 rounded-lg cursor-pointer hover:bg-gray-50">
              <input
                type="checkbox"
                checked={selectedJurisdictions.includes(j.id)}
                onChange={() => toggleJurisdiction(j.id)}
                className="rounded text-emerald-500 focus:ring-emerald-500"
              />
              <span className="text-sm text-gray-700">{j.label}</span>
            </label>
          ))}
        </div>
      </section>

      {/* Notifications */}
      <section className="bg-white rounded-xl border border-gray-200 p-4 sm:p-6">
        <div className="flex items-center gap-2 mb-4">
          <Bell className="w-5 h-5 text-gray-400" />
          <h2 className="text-lg font-semibold text-gray-900">Notifications</h2>
        </div>
        <div className="space-y-3">
          <label className="flex items-center justify-between p-3 border border-gray-200 rounded-lg">
            <span className="text-sm text-gray-700">Email confirmation to end users</span>
            <input type="checkbox" checked={notifications.email_confirmation} onChange={() => toggleNotification('email_confirmation')} className="rounded text-emerald-500 focus:ring-emerald-500" />
          </label>
          <label className="flex items-center justify-between p-3 border border-gray-200 rounded-lg">
            <span className="text-sm text-gray-700">Daily digest to your team</span>
            <input type="checkbox" checked={notifications.daily_digest} onChange={() => toggleNotification('daily_digest')} className="rounded text-emerald-500 focus:ring-emerald-500" />
          </label>
          <label className="flex items-center justify-between p-3 border border-gray-200 rounded-lg">
            <span className="text-sm text-gray-700">Compliance failure alerts</span>
            <input type="checkbox" checked={notifications.compliance_alerts} onChange={() => toggleNotification('compliance_alerts')} className="rounded text-emerald-500 focus:ring-emerald-500" />
          </label>
        </div>
      </section>
    </div>
  )
}
