import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ShieldCheck, Book, Code, Zap, Terminal, Globe, Key, ChevronRight } from 'lucide-react'

const SECTIONS = [
  { id: 'quickstart', label: 'Quickstart', icon: Zap },
  { id: 'auth', label: 'Authentication', icon: Key },
  { id: 'cancel', label: 'Cancel API', icon: Terminal },
  { id: 'audit', label: 'Audit Trail', icon: Book },
  { id: 'widget', label: 'Cancel Widget', icon: Code },
  { id: 'webhooks', label: 'Webhooks', icon: Globe },
  { id: 'processors', label: 'Processors', icon: Globe },
]

export default function Docs() {
  const [active, setActive] = useState('quickstart')

  return (
    <div className="min-h-screen bg-white">
      {/* Nav */}
      <nav className="fixed top-0 w-full bg-white/80 backdrop-blur-md border-b border-gray-100 z-50">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2">
            <ShieldCheck className="w-6 h-6 text-emerald-500" />
            <span className="text-lg font-bold text-gray-900">FairCancel</span>
            <span className="text-sm text-gray-400 ml-1">Docs</span>
          </Link>
          <Link to="/login" className="text-sm text-gray-600 hover:text-gray-900">Dashboard</Link>
        </div>
      </nav>

      <div className="pt-16 flex max-w-7xl mx-auto">
        {/* Sidebar */}
        <aside className="w-56 shrink-0 border-r border-gray-100 p-6 sticky top-16 h-[calc(100vh-4rem)] overflow-y-auto hidden md:block">
          <p className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-4">API Reference</p>
          <nav className="space-y-1">
            {SECTIONS.map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                onClick={() => setActive(id)}
                className={`w-full flex items-center gap-2 px-3 py-2 rounded-lg text-sm transition-colors text-left ${
                  active === id ? 'bg-emerald-50 text-emerald-700 font-medium' : 'text-gray-600 hover:bg-gray-50'
                }`}
              >
                <Icon className="w-4 h-4" />
                {label}
              </button>
            ))}
          </nav>
        </aside>

        {/* Content */}
        <main className="flex-1 p-4 sm:p-8 md:p-12 max-w-4xl">
          {active === 'quickstart' && <Quickstart />}
          {active === 'auth' && <Auth />}
          {active === 'cancel' && <CancelAPI />}
          {active === 'audit' && <AuditAPI />}
          {active === 'widget' && <Widget />}
          {active === 'webhooks' && <Webhooks />}
          {active === 'processors' && <Processors />}
        </main>
      </div>
    </div>
  )
}

function H1({ children }) { return <h1 className="text-3xl font-bold text-gray-900 mb-6">{children}</h1> }
function H2({ children }) { return <h2 className="text-xl sm:text-2xl font-semibold text-gray-900 mt-10 mb-4">{children}</h2> }
function P({ children }) { return <p className="text-sm text-gray-600 leading-relaxed mb-4">{children}</p> }
function CodeBlock({ title, children }) {
  return (
    <div className="mb-6">
      {title && <p className="text-xs font-medium text-gray-500 mb-1">{title}</p>}
      <pre className="bg-gray-900 text-gray-300 rounded-xl p-3 sm:p-5 text-xs sm:text-sm overflow-x-auto leading-relaxed">
        <code>{children}</code>
      </pre>
    </div>
  )
}
function Badge({ children, color = 'emerald' }) {
  const cls = color === 'emerald' ? 'bg-emerald-100 text-emerald-700' : 'bg-blue-100 text-blue-700'
  return <span className={`inline-block text-xs font-semibold px-2 py-0.5 rounded ${cls} mr-2`}>{children}</span>
}

function Quickstart() {
  return (
    <div>
      <H1>Quickstart</H1>
      <P>Get compliant cancellations running in 3 steps. Total integration time: under 15 minutes.</P>

      <H2>1. Get your API key</H2>
      <P>Sign up at faircancel.com. Your API key is shown during onboarding and available in Settings.</P>
      <CodeBlock title="Your API key looks like:">
        {`sg_live_dK8xP2mN4rT7wQ9vB3cF6jL1yH0zA5kM8nR2pW4...`}
      </CodeBlock>

      <H2>2. Cancel a subscription</H2>
      <P>Send a POST request with the subscription ID and processor. FairCancel handles compliance checks, refund calculation, processor communication, and audit trail — all in one call.</P>
      <CodeBlock title="cURL">
{`curl -X POST https://api.faircancel.com/api/v1/cancel \\
  -H "Content-Type: application/json" \\
  -H "X-API-Key: sg_live_your_key_here" \\
  -d '{
    "subscription_id": "sub_1MowQVLkdIwHu7ix",
    "user_id": "usr_12345",
    "processor": "stripe",
    "reason": "Too expensive",
    "user_email": "customer@example.com"
  }'`}
      </CodeBlock>
      <CodeBlock title="Python">
{`import requests

resp = requests.post(
    "https://api.faircancel.com/api/v1/cancel",
    headers={"X-API-Key": "sg_live_your_key_here"},
    json={
        "subscription_id": "sub_1MowQVLkdIwHu7ix",
        "user_id": "usr_12345",
        "processor": "stripe",
        "reason": "Too expensive",
        "user_email": "customer@example.com",
    },
)
print(resp.json())
# {
#   "cancellation_id": "CR-A1B2C3D4E5F6...",
#   "status": "completed",
#   "compliance_score": 95,
#   "compliance_passed": true,
#   "audit_hash": "a1b2c3..."
# }`}
      </CodeBlock>

      <H2>3. Or use the cancel widget</H2>
      <P>Drop two lines of HTML. Your customers get a compliance-checked 1-click cancel button.</P>
      <CodeBlock title="HTML">
{`<script src="https://js.faircancel.com/cancel-widget.js"
  data-key="sg_live_your_key" data-processor="stripe"></script>
<div id="faircancel-cancel"></div>`}
      </CodeBlock>

      <H2>What happens on each cancel</H2>
      <P>Every cancellation goes through this pipeline automatically:</P>
      <ol className="text-sm text-gray-600 space-y-2 mb-6 list-decimal list-inside">
        <li>Compliance check against all applicable regulations (ROSCA, state laws, EU CRD, Visa rules)</li>
        <li>Refund calculation based on jurisdiction, billing cycle, and proration</li>
        <li>Subscription cancelled via payment processor (Stripe, PayPal, Adyen, or Recurly)</li>
        <li>Refund issued if applicable</li>
        <li>HMAC-SHA256 tamper-evident audit entry recorded</li>
        <li>Confirmation email sent to customer</li>
        <li>All data persisted with 3-year retention (ROSCA requirement)</li>
      </ol>
    </div>
  )
}

function Auth() {
  return (
    <div>
      <H1>Authentication</H1>
      <P>All API requests require your API key in the <code className="bg-gray-100 px-1.5 py-0.5 rounded text-xs">X-API-Key</code> header.</P>
      <CodeBlock>
{`X-API-Key: sg_live_your_key_here`}
      </CodeBlock>

      <H2>Key format</H2>
      <P>API keys start with <code className="bg-gray-100 px-1.5 py-0.5 rounded text-xs">sg_live_</code> followed by 43 URL-safe characters. Keys are generated during signup and can be viewed in your dashboard Settings page.</P>

      <H2>Security</H2>
      <ul className="text-sm text-gray-600 space-y-2 mb-6 list-disc list-inside">
        <li>Never expose your API key in client-side code (use the widget with <code className="bg-gray-100 px-1.5 py-0.5 rounded text-xs">data-key</code> instead)</li>
        <li>Rotate your key immediately if compromised (contact support)</li>
        <li>API keys are scoped to your company — they cannot access other companies' data</li>
        <li>All requests are rate-limited per API key</li>
      </ul>

      <H2>Error responses</H2>
      <CodeBlock title="401 Unauthorized">
{`{ "detail": "Invalid API key" }`}
      </CodeBlock>
      <CodeBlock title="403 Forbidden">
{`{ "detail": "Account disabled" }`}
      </CodeBlock>
    </div>
  )
}

function CancelAPI() {
  return (
    <div>
      <H1>Cancel API</H1>
      <P>The core endpoint. Processes a subscription cancellation with full compliance checks.</P>

      <div className="flex items-center gap-2 mb-6">
        <Badge>POST</Badge>
        <code className="text-sm text-gray-900 font-semibold">/api/v1/cancel</code>
      </div>

      <H2>Request body</H2>
      <div className="overflow-x-auto border border-gray-200 rounded-xl overflow-hidden mb-6">
        <table className="w-full text-sm">
          <thead className="bg-gray-50">
            <tr><th className="text-left px-4 py-2 text-gray-500">Field</th><th className="text-left px-4 py-2 text-gray-500">Type</th><th className="text-left px-4 py-2 text-gray-500">Required</th><th className="text-left px-4 py-2 text-gray-500">Description</th></tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            <tr><td className="px-4 py-2 font-mono text-xs">subscription_id</td><td className="px-4 py-2">string</td><td className="px-4 py-2">Yes</td><td className="px-4 py-2 text-gray-600">Processor subscription ID (e.g., sub_xxx, I-xxx)</td></tr>
            <tr><td className="px-4 py-2 font-mono text-xs">user_id</td><td className="px-4 py-2">string</td><td className="px-4 py-2">Yes</td><td className="px-4 py-2 text-gray-600">Your internal user ID</td></tr>
            <tr><td className="px-4 py-2 font-mono text-xs">processor</td><td className="px-4 py-2">string</td><td className="px-4 py-2">No</td><td className="px-4 py-2 text-gray-600">stripe (default), paypal, adyen, recurly</td></tr>
            <tr><td className="px-4 py-2 font-mono text-xs">reason</td><td className="px-4 py-2">string</td><td className="px-4 py-2">No</td><td className="px-4 py-2 text-gray-600">Cancellation reason (max 1000 chars)</td></tr>
            <tr><td className="px-4 py-2 font-mono text-xs">user_email</td><td className="px-4 py-2">email</td><td className="px-4 py-2">No</td><td className="px-4 py-2 text-gray-600">Sends confirmation email if provided</td></tr>
            <tr><td className="px-4 py-2 font-mono text-xs">clicks_to_cancel</td><td className="px-4 py-2">int</td><td className="px-4 py-2">No</td><td className="px-4 py-2 text-gray-600">Number of clicks (default 1, for compliance scoring)</td></tr>
            <tr><td className="px-4 py-2 font-mono text-xs">source</td><td className="px-4 py-2">string</td><td className="px-4 py-2">No</td><td className="px-4 py-2 text-gray-600">api, widget, or webhook</td></tr>
          </tbody>
        </table>
      </div>

      <H2>Response</H2>
      <CodeBlock title="200 OK">
{`{
  "cancellation_id": "CR-A1B2C3D4E5F67890ABCDEF12345678",
  "status": "completed",
  "compliance_score": 95,
  "compliance_passed": true,
  "compliance_checks": {
    "rosca": { "passed": true, "message": "ROSCA compliant" },
    "california_arl": { "passed": true, "message": "CA ARL compliant" },
    "visa_subscription": { "passed": true, "message": "Visa rules met" }
  },
  "refund": {
    "refund_type": "cancel_at_period_end",
    "amount": 0,
    "currency": "USD",
    "effective_date": "2026-05-01T00:00:00+00:00",
    "note": "Access continues until period end"
  },
  "audit_hash": "a1b2c3d4e5f6...",
  "message": "Cancellation processed in 245ms"
}`}
      </CodeBlock>

      <H2>Error responses</H2>
      <CodeBlock title="400 Bad Request">
{`{ "detail": "Unsupported processor: braintree. Supported: ['stripe', 'paypal', 'adyen', 'recurly']" }`}
      </CodeBlock>
      <CodeBlock title="404 Not Found">
{`{ "detail": "Subscription sub_invalid not found" }`}
      </CodeBlock>
      <CodeBlock title="502 Bad Gateway">
{`{ "detail": "Processor error: Timeout after 10s" }`}
      </CodeBlock>
    </div>
  )
}

function AuditAPI() {
  return (
    <div>
      <H1>Audit Trail</H1>
      <P>Every cancellation generates a tamper-evident HMAC-SHA256 audit chain. These endpoints retrieve and export that chain for compliance evidence.</P>

      <div className="flex items-center gap-2 mb-4">
        <Badge color="blue">GET</Badge>
        <code className="text-sm text-gray-900 font-semibold">/api/v1/audit/{'{cancellation_id}'}</code>
      </div>
      <P>Returns the full audit trail for a cancellation with chain integrity verification.</P>
      <CodeBlock title="Response">
{`{
  "cancellation_id": "CR-A1B2C3D4...",
  "chain_integrity": "VERIFIED",
  "entries_count": 5,
  "entries": [
    {
      "index": 0,
      "timestamp": 1711987200.123,
      "event_type": "cancel_requested",
      "data": { "subscription_id": "sub_xxx", "processor": "stripe" },
      "hash": "a1b2c3...",
      "prev_hash": "0000000000000000000000000000000000000000000000000000000000000000"
    },
    ...
  ]
}`}
      </CodeBlock>

      <div className="flex items-center gap-2 mb-4 mt-8">
        <Badge color="blue">GET</Badge>
        <code className="text-sm text-gray-900 font-semibold">/api/v1/audit/{'{cancellation_id}'}/export</code>
      </div>
      <P>Export a self-contained JSON document for submission to FTC, state attorneys general, or internal compliance teams. Includes chain integrity status and retention policy metadata.</P>

      <H2>How the chain works</H2>
      <ol className="text-sm text-gray-600 space-y-2 mb-6 list-decimal list-inside">
        <li>Each event is hashed: <code className="bg-gray-100 px-1 rounded text-xs">HMAC-SHA256(index:timestamp:event_type:cancellation_id:data:prev_hash)</code></li>
        <li>Each entry's hash becomes the next entry's <code className="bg-gray-100 px-1 rounded text-xs">prev_hash</code></li>
        <li>Tampering with any entry breaks all subsequent hashes</li>
        <li>Chain integrity is verified on every read</li>
        <li>Data retained for 3 years (ROSCA requirement)</li>
      </ol>
    </div>
  )
}

function Widget() {
  return (
    <div>
      <H1>Cancel Widget</H1>
      <P>A self-contained JavaScript widget that adds a compliant cancel button to your website. Two lines of HTML, zero dependencies.</P>

      <H2>Installation</H2>
      <CodeBlock title="HTML — add to your cancellation page">
{`<script src="https://js.faircancel.com/cancel-widget.js"
  data-key="sg_live_your_key"
  data-processor="stripe"></script>

<!-- Place where you want the cancel button -->
<div id="faircancel-cancel"
  data-subscription-id="sub_1MowQVLkdIwHu7ix"
  data-user-id="usr_12345"
  data-user-email="customer@example.com">
</div>`}
      </CodeBlock>

      <H2>Configuration attributes</H2>
      <div className="overflow-x-auto border border-gray-200 rounded-xl overflow-hidden mb-6">
        <table className="w-full text-sm">
          <thead className="bg-gray-50">
            <tr><th className="text-left px-4 py-2 text-gray-500">Attribute</th><th className="text-left px-4 py-2 text-gray-500">On</th><th className="text-left px-4 py-2 text-gray-500">Description</th></tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            <tr><td className="px-4 py-2 font-mono text-xs">data-key</td><td className="px-4 py-2">script</td><td className="px-4 py-2 text-gray-600">Your FairCancel API key</td></tr>
            <tr><td className="px-4 py-2 font-mono text-xs">data-processor</td><td className="px-4 py-2">script</td><td className="px-4 py-2 text-gray-600">stripe, paypal, adyen, or recurly</td></tr>
            <tr><td className="px-4 py-2 font-mono text-xs">data-subscription-id</td><td className="px-4 py-2">div</td><td className="px-4 py-2 text-gray-600">The subscription to cancel</td></tr>
            <tr><td className="px-4 py-2 font-mono text-xs">data-user-id</td><td className="px-4 py-2">div</td><td className="px-4 py-2 text-gray-600">Your internal user ID</td></tr>
            <tr><td className="px-4 py-2 font-mono text-xs">data-user-email</td><td className="px-4 py-2">div</td><td className="px-4 py-2 text-gray-600">Optional — triggers confirmation email</td></tr>
          </tbody>
        </table>
      </div>

      <H2>What the user sees</H2>
      <ol className="text-sm text-gray-600 space-y-2 mb-6 list-decimal list-inside">
        <li>A "Cancel Subscription" button</li>
        <li>A modal asking for a cancellation reason (optional)</li>
        <li>A success screen showing compliance score and cancellation ID</li>
      </ol>

      <H2>Styling</H2>
      <P>The widget uses Shadow DOM for style isolation. It inherits your page's font-family but otherwise renders independently. No CSS conflicts.</P>
    </div>
  )
}

function Webhooks() {
  return (
    <div>
      <H1>Webhooks</H1>
      <P>FairCancel receives webhooks from payment processors to track subscription lifecycle events. Configure these URLs in your processor dashboard.</P>

      <H2>Webhook URLs</H2>
      <div className="overflow-x-auto border border-gray-200 rounded-xl overflow-hidden mb-6">
        <table className="w-full text-sm">
          <thead className="bg-gray-50">
            <tr><th className="text-left px-4 py-2 text-gray-500">Processor</th><th className="text-left px-4 py-2 text-gray-500">URL</th><th className="text-left px-4 py-2 text-gray-500">Verification</th></tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            <tr><td className="px-4 py-2">Stripe</td><td className="px-4 py-2 font-mono text-xs">/api/v1/webhooks/stripe</td><td className="px-4 py-2 text-gray-600">Stripe signature (stripe-signature header)</td></tr>
            <tr><td className="px-4 py-2">PayPal</td><td className="px-4 py-2 font-mono text-xs">/api/v1/webhooks/paypal</td><td className="px-4 py-2 text-gray-600">POST-back verification to PayPal API</td></tr>
            <tr><td className="px-4 py-2">Adyen</td><td className="px-4 py-2 font-mono text-xs">/api/v1/webhooks/adyen</td><td className="px-4 py-2 text-gray-600">HMAC-SHA256 signature</td></tr>
            <tr><td className="px-4 py-2">Recurly</td><td className="px-4 py-2 font-mono text-xs">/api/v1/webhooks/recurly</td><td className="px-4 py-2 text-gray-600">HMAC signature + IP allowlisting</td></tr>
          </tbody>
        </table>
      </div>

      <H2>Events handled</H2>
      <P><strong>Stripe:</strong> customer.subscription.deleted, customer.subscription.updated</P>
      <P><strong>PayPal:</strong> BILLING.SUBSCRIPTION.CANCELLED, BILLING.SUBSCRIPTION.SUSPENDED, PAYMENT.CAPTURE.REFUNDED</P>
      <P><strong>Adyen:</strong> CANCELLATION, REFUND, DISABLE_RECURRING</P>
      <P><strong>Recurly:</strong> canceled_subscription_notification, expired_subscription_notification</P>

      <H2>Security</H2>
      <P>All webhook signatures are verified cryptographically. In production, unsigned webhooks are rejected. This prevents forged cancellation events.</P>
    </div>
  )
}

function Processors() {
  return (
    <div>
      <H1>Supported Processors</H1>
      <P>FairCancel supports 4 payment processors through a unified API. Use the <code className="bg-gray-100 px-1.5 py-0.5 rounded text-xs">processor</code> field in your cancel request.</P>

      <H2>Stripe</H2>
      <P>Subscription ID format: <code className="bg-gray-100 px-1.5 py-0.5 rounded text-xs">sub_xxx</code>. Supports cancel at period end and immediate cancel. Refunds via charge ID.</P>

      <H2>PayPal</H2>
      <P>Subscription ID format: <code className="bg-gray-100 px-1.5 py-0.5 rounded text-xs">I-xxx</code>. Cancel at period end uses suspend. Legacy accounts (S- prefix, pre-2009) are not supported and will return an error.</P>

      <H2>Adyen</H2>
      <P>Subscription ID format: <code className="bg-gray-100 px-1.5 py-0.5 rounded text-xs">shopperReference:recurringDetailReference</code>. Uses the /Recurring/v68/disable endpoint. Settlement delays up to 40 business days for refunds.</P>

      <H2>Recurly</H2>
      <P>Subscription ID: Recurly UUID. Cancel at period end uses PUT with timeframe=term_end. Immediate cancel uses DELETE (terminate). Supports invoice-based refunds.</P>

      <H2>Health monitoring</H2>
      <CodeBlock title="GET /api/v1/health/processors">
{`{
  "processors": [
    { "processor": "stripe", "status": "healthy", "avg_response_ms": 45.2, "success_rate": 0.998 },
    { "processor": "paypal", "status": "healthy", "avg_response_ms": 1200.5, "success_rate": 0.985 },
    { "processor": "adyen", "status": "healthy", "avg_response_ms": 180.3, "success_rate": 0.995 },
    { "processor": "recurly", "status": "healthy", "avg_response_ms": 220.1, "success_rate": 0.992 }
  ]
}`}
      </CodeBlock>
      <P>Circuit breaker activates after 5 consecutive failures and recovers after 60 seconds. The orchestration layer retries transient errors up to 3 times with exponential backoff.</P>
    </div>
  )
}
