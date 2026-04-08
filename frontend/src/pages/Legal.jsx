import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ShieldCheck } from 'lucide-react'

const TABS = [
  { id: 'terms', label: 'Terms of Service' },
  { id: 'privacy', label: 'Privacy Policy' },
  { id: 'disclaimer', label: 'Legal Disclaimer' },
]

export default function Legal() {
  const [tab, setTab] = useState('terms')

  return (
    <div className="min-h-screen bg-white">
      <nav className="fixed top-0 w-full bg-white/80 backdrop-blur-md border-b border-gray-100 z-50">
        <div className="max-w-4xl mx-auto px-6 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2">
            <ShieldCheck className="w-6 h-6 text-emerald-500" />
            <span className="text-lg font-bold text-gray-900">FairCancel</span>
          </Link>
          <Link to="/" className="text-sm text-gray-600 hover:text-gray-900">Home</Link>
        </div>
      </nav>

      <div className="pt-24 pb-16 max-w-4xl mx-auto px-4 sm:px-6">
        {/* Tabs */}
        <div className="flex gap-1 bg-gray-100 p-1 rounded-lg mb-10 w-full sm:w-fit">
          {TABS.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={`px-2 sm:px-4 py-2 rounded-md text-xs sm:text-sm font-medium transition-colors ${
                tab === t.id ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-500 hover:text-gray-700'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        <div className="prose prose-sm prose-gray max-w-none">
          {tab === 'terms' && <Terms />}
          {tab === 'privacy' && <Privacy />}
          {tab === 'disclaimer' && <Disclaimer />}
        </div>
      </div>
    </div>
  )
}

function H1({ children }) { return <h1 className="text-xl sm:text-2xl font-bold text-gray-900 mb-2">{children}</h1> }
function H2({ children }) { return <h2 className="text-base sm:text-lg font-semibold text-gray-900 mt-8 mb-3">{children}</h2> }
function P({ children }) { return <p className="text-sm text-gray-600 leading-relaxed mb-4">{children}</p> }
function Updated() { return <p className="text-xs text-gray-400 mb-8">Last updated: April 2, 2026</p> }

function Terms() {
  return (
    <div>
      <H1>Terms of Service</H1>
      <Updated />

      <H2>1. Acceptance of Terms</H2>
      <P>By accessing or using FairCancel ("Service"), you agree to be bound by these Terms of Service ("Terms"). If you do not agree, do not use the Service. "You" refers to the company or entity creating an account.</P>

      <H2>2. Description of Service</H2>
      <P>FairCancel is a subscription cancellation compliance automation platform. The Service checks cancellation flows against multiple regulatory frameworks (including ROSCA, FTC Section 5, US state auto-renewal laws, EU Consumer Rights Directive, UK DMCCA, and payment card network rules), processes cancellations via integrated payment processors, calculates refunds, and generates tamper-evident audit trails.</P>

      <H2>3. Not Legal Advice</H2>
      <P>FairCancel is a software tool, not a law firm. The Service implements published regulatory requirements as automated checks but does not constitute legal advice. Compliance scores and reports are informational. You are solely responsible for ensuring your business practices comply with all applicable laws. Always consult qualified legal counsel for jurisdiction-specific guidance.</P>

      <H2>4. Account and API Key</H2>
      <P>You are responsible for maintaining the confidentiality of your API key and account credentials. You are responsible for all activity under your account. Notify us immediately if you suspect unauthorized access.</P>

      <H2>5. Subscription and Billing</H2>
      <P>FairCancel is offered on a monthly subscription basis. Pricing is based on your plan tier (Starter, Growth, Scale, or Enterprise). All plans include a 14-day free trial. Billing is handled via Stripe. You may cancel your FairCancel subscription at any time through the billing portal; access continues until the end of the current billing period.</P>

      <H2>6. Data Processing</H2>
      <P>When you use FairCancel to process cancellations, we act as a data processor on your behalf. We process subscription IDs, user IDs, email addresses, and cancellation metadata solely to provide the Service. Audit trail data is retained for 3 years per ROSCA requirements. See our Privacy Policy for details.</P>

      <H2>7. Payment Processor Integration</H2>
      <P>FairCancel integrates with Stripe, PayPal, Adyen, and Recurly using your credentials. You grant FairCancel permission to make API calls to these processors on your behalf (cancel subscriptions, issue refunds, retrieve subscription details). FairCancel does not store your processor API keys beyond encrypted configuration.</P>

      <H2>8. Service Level</H2>
      <P>We target 99.9% uptime for the API. Enterprise plans include a formal SLA. We are not liable for downtime caused by third-party payment processors, network outages, or force majeure events.</P>

      <H2>9. Limitation of Liability</H2>
      <P>FairCancel's total liability is limited to the fees you paid in the 12 months preceding the claim. FairCancel is not liable for regulatory fines, penalties, or enforcement actions. The compliance engine is a tool to help you comply; ultimate compliance responsibility rests with you.</P>

      <H2>10. Termination</H2>
      <P>Either party may terminate at any time. Upon termination, your API key is deactivated. Audit trail data is retained for the full 3-year retention period per ROSCA requirements, then deleted.</P>

      <H2>11. Modifications</H2>
      <P>We may update these Terms with 30 days' notice. Continued use after the effective date constitutes acceptance.</P>

      <H2>12. Governing Law</H2>
      <P>These Terms are governed by the laws of the State of Delaware, United States.</P>
    </div>
  )
}

function Privacy() {
  return (
    <div>
      <H1>Privacy Policy</H1>
      <Updated />

      <H2>1. Data We Collect</H2>
      <P><strong>Account data:</strong> Company name, email address, password (bcrypt-hashed), selected plan tier, jurisdictions, and primary payment processor.</P>
      <P><strong>Cancellation data:</strong> Subscription IDs, user IDs, cancellation reasons, refund amounts, compliance scores, and processor responses. Email addresses are used only for sending cancellation confirmations and are not stored in audit trails.</P>
      <P><strong>Audit data:</strong> Tamper-evident HMAC-SHA256 chain entries containing event types, timestamps, and cancellation metadata. No PII is stored in audit entries.</P>
      <P><strong>Usage data:</strong> API request counts, processor response times, error rates (for health monitoring and billing).</P>

      <H2>2. How We Use Data</H2>
      <ul className="text-sm text-gray-600 space-y-1 mb-4 list-disc list-inside">
        <li>Process subscription cancellations on your behalf</li>
        <li>Run compliance checks against regulatory frameworks</li>
        <li>Generate compliance reports and audit trails</li>
        <li>Calculate and issue refunds via payment processors</li>
        <li>Send cancellation confirmation emails to your end users</li>
        <li>Monitor processor health and service reliability</li>
      </ul>

      <H2>3. Data Retention</H2>
      <P>Audit trail data is retained for 3 years minimum per ROSCA requirements. Account data is retained while your account is active. After account termination, non-audit data is deleted within 30 days. Audit data is retained for the full 3-year period.</P>

      <H2>4. Data Security</H2>
      <ul className="text-sm text-gray-600 space-y-1 mb-4 list-disc list-inside">
        <li>Passwords hashed with bcrypt (per-user salt, cost factor 12)</li>
        <li>Audit trails secured with HMAC-SHA256 tamper-evident chaining</li>
        <li>TLS encryption for all API communication</li>
        <li>Webhook signatures verified cryptographically (Stripe, PayPal, Adyen, Recurly)</li>
        <li>Cross-company data isolation enforced at the application level</li>
        <li>Security headers (HSTS, CSP, X-Frame-Options) on all responses</li>
      </ul>

      <H2>5. Third-Party Processors</H2>
      <P>We integrate with Stripe (payments and billing), PayPal, Adyen, Recurly (subscription processing), and Resend (transactional email). Each processor has its own privacy policy. We send only the minimum data required for each operation.</P>

      <H2>6. Your Rights</H2>
      <P>You may request export or deletion of your data at any time by contacting support. Note that audit trail data subject to ROSCA retention requirements cannot be deleted before the 3-year retention period expires.</P>

      <H2>7. GDPR</H2>
      <P>For EU customers: FairCancel acts as a data processor. We process data only as instructed by you (the data controller). We support data export (Article 20) and deletion (Article 17, subject to ROSCA retention). Contact us for a Data Processing Agreement (DPA).</P>

      <H2>8. Contact</H2>
      <P>Privacy inquiries: privacy@faircancel.com</P>
    </div>
  )
}

function Disclaimer() {
  return (
    <div>
      <H1>Legal Disclaimer</H1>
      <Updated />

      <div className="bg-amber-50 border border-amber-200 rounded-xl p-6 mb-8">
        <p className="text-sm text-amber-800 font-semibold mb-2">FairCancel is a compliance automation tool, not legal advice.</p>
        <p className="text-sm text-amber-700 leading-relaxed">
          The compliance checks, scores, and reports generated by FairCancel are based on our interpretation
          of published regulatory requirements. They do not constitute legal advice, legal opinions, or
          guarantees of compliance. Regulatory requirements change, and their application varies by
          jurisdiction and specific business circumstances.
        </p>
      </div>

      <H2>Regulatory Coverage</H2>
      <P>FairCancel currently checks against the following regulatory frameworks:</P>
      <ul className="text-sm text-gray-600 space-y-1 mb-4 list-disc list-inside">
        <li><strong>US Federal:</strong> ROSCA (Restore Online Shoppers' Confidence Act), FTC Act Section 5</li>
        <li><strong>US State:</strong> California ARL, New York GBL 29-BB, Colorado HB21-1239, and additional state auto-renewal laws</li>
        <li><strong>European Union:</strong> Consumer Rights Directive (Directive 2023/2673) withdrawal button, GDPR Article 17</li>
        <li><strong>United Kingdom:</strong> Digital Markets, Competition and Consumers Act (DMCCA)</li>
        <li><strong>Card Networks:</strong> Visa Subscription Transaction Rules, Mastercard Recurring Payment Rules</li>
      </ul>

      <H2>Compliance Score</H2>
      <P>The compliance score (0-100) is an internal metric based on our rule engine. A score of 100 does not guarantee legal compliance. A failing score indicates potential issues that warrant review. The score should be used as one input in your compliance process, not as the sole determination.</P>

      <H2>Audit Trail</H2>
      <P>The HMAC-SHA256 tamper-evident audit trail provides evidence of cancellation processing. It is designed to support compliance documentation requirements. However, the existence of an audit trail does not, by itself, establish compliance with any specific regulation.</P>

      <H2>Limitation</H2>
      <P>FairCancel does not guarantee that using the Service will prevent regulatory enforcement actions, fines, or penalties. The regulatory landscape is complex and evolving. You should maintain your own legal compliance program and consult qualified legal counsel.</P>

      <H2>Enforcement Figures</H2>
      <P>Enforcement figures cited on our website (e.g., Amazon $2.5B, Instacart $60M) are based on publicly reported settlements and are provided for informational context only. They do not imply that similar amounts would apply to your business.</P>

      <H2>Updates</H2>
      <P>This disclaimer is updated as our regulatory coverage expands. Last review: April 2, 2026.</P>
    </div>
  )
}
