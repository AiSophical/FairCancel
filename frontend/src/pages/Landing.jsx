import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ShieldCheck, Zap, Globe, CreditCard, CheckCircle, ArrowRight,
  BarChart3, FileText, Clock, AlertTriangle, ChevronDown, ChevronUp, Menu, X,
} from 'lucide-react'

const TIERS = [
  {
    name: 'Starter',
    price: 149,
    subs: 'Up to 1,000',
    features: [
      'Stripe integration',
      'ROSCA + 3 state laws',
      'Tamper-evident audit trail',
      'Cancel widget',
      'Email confirmations',
    ],
    cta: 'Start Free Trial',
    highlight: false,
  },
  {
    name: 'Growth',
    price: 349,
    subs: '1,000 - 10,000',
    features: [
      'All 4 processors (Stripe, PayPal, Adyen, Recurly)',
      'Federal + state + EU compliance',
      'Compliance dashboard',
      'PDF compliance reports',
      'Refund calculator',
      'Priority support',
    ],
    cta: 'Start Free Trial',
    highlight: true,
  },
  {
    name: 'Scale',
    price: 799,
    subs: '10,000 - 50,000',
    features: [
      'Everything in Growth',
      'Card network rules (Visa, Mastercard)',
      'Full audit export',
      'Processor health monitoring',
      'Circuit breaker & retry logic',
      'Dedicated onboarding',
    ],
    cta: 'Start Free Trial',
    highlight: false,
  },
  {
    name: 'Enterprise',
    price: 2499,
    subs: '50,000+',
    features: [
      'Everything in Scale',
      '127 jurisdictions',
      'Custom SLA',
      'Dedicated account manager',
      'White-label option',
      'SOC2 compliance reports',
    ],
    cta: 'Contact Sales',
    highlight: false,
  },
]

const ENFORCEMENT = [
  { company: 'Amazon', fine: '$2.5B', year: '2025' },
  { company: 'Instacart', fine: '$60M', year: '2024' },
  { company: 'Chegg', fine: '$7.5M', year: '2025' },
  { company: 'HelloFresh', fine: '$7.5M', year: '2025' },
]

const FEATURES = [
  {
    icon: ShieldCheck,
    title: '4-Level Compliance',
    desc: 'Federal US, 27 state laws, EU + UK, Visa/Mastercard — all checked simultaneously on every cancellation.',
  },
  {
    icon: Zap,
    title: '1-Click Cancel Widget',
    desc: 'Embeddable widget that handles compliant cancellation. Two lines of code, fully ROSCA-compliant.',
  },
  {
    icon: CreditCard,
    title: '4 Processors, 1 API',
    desc: 'Stripe, PayPal, Adyen, Recurly. Unified API with retry logic, circuit breakers, and health monitoring.',
  },
  {
    icon: FileText,
    title: 'Tamper-Evident Audit Trail',
    desc: 'HMAC-SHA256 chained audit entries. 3-year retention. Export-ready for regulators and legal teams.',
  },
  {
    icon: BarChart3,
    title: 'Compliance Dashboard',
    desc: 'Real-time compliance scores, cancellation feed, processor health, and trend analytics.',
  },
  {
    icon: Globe,
    title: 'Multi-Jurisdiction',
    desc: 'ROSCA, FTC Section 5, California ARL, EU CRD, UK DMCCA, Visa subscription rules — auto-applied by jurisdiction.',
  },
]

const FAQ = [
  {
    q: 'How is FairCancel different from ProsperStack or Churnkey?',
    a: 'They focus on retention ("reduce churn 39%"). We focus on compliance risk ("$53K/day ROSCA exposure"). FairCancel is compliance-first — it monitors your cancellation flow against ROSCA, state laws, EU consumer rights, and card network rules automatically.',
  },
  {
    q: 'What happens if a regulation changes?',
    a: 'Our compliance engine is rule-based. When regulations update (like the EU withdrawal button requirement taking effect June 19, 2026), we update the rules and your score reflects the change automatically.',
  },
  {
    q: 'How long does integration take?',
    a: 'Most teams are live in under an hour. Add your API key, drop in the cancel widget (2 lines of HTML), and configure your jurisdictions. The compliance engine works from day one.',
  },
  {
    q: 'Do you handle refunds?',
    a: 'Yes. FairCancel calculates compliant refunds based on jurisdiction (e.g., UK 14-day cooling-off = full refund), proration, and multi-currency rules. It then issues refunds through your processor.',
  },
  {
    q: 'Is FairCancel legal advice?',
    a: 'No. FairCancel is a compliance automation tool, not a law firm. We implement published regulatory requirements as software rules. Always consult qualified legal counsel for your specific situation.',
  },
  {
    q: 'What about data retention?',
    a: 'Audit trails are retained for 3 years minimum (ROSCA requirement). All data is stored with HMAC-SHA256 tamper-evident hashing and can be exported for regulators at any time.',
  },
]

export default function Landing() {
  return (
    <div className="min-h-screen bg-white">
      <Nav />
      <Hero />
      <EnforcementBanner />
      <Features />
      <HowItWorks />
      <Pricing />
      <FaqSection />
      <Cta />
      <Footer />
    </div>
  )
}

function Nav() {
  const [menuOpen, setMenuOpen] = useState(false)
  return (
    <nav className="fixed top-0 w-full bg-white/80 backdrop-blur-md border-b border-gray-100 z-50">
      <div className="max-w-6xl mx-auto px-6 h-16 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <ShieldCheck className="w-6 h-6 text-emerald-500" />
          <span className="text-lg font-bold text-gray-900">FairCancel</span>
        </div>
        <div className="hidden md:flex items-center gap-8 text-sm text-gray-600">
          <a href="#features" className="hover:text-gray-900 transition-colors">Features</a>
          <a href="#pricing" className="hover:text-gray-900 transition-colors">Pricing</a>
          <Link to="/docs" className="hover:text-gray-900 transition-colors">Docs</Link>
          <a href="#faq" className="hover:text-gray-900 transition-colors">FAQ</a>
        </div>
        <div className="flex items-center gap-3">
          <Link to="/login" className="hidden sm:inline text-sm text-gray-600 hover:text-gray-900 transition-colors">
            Log in
          </Link>
          <Link to="/signup" className="hidden sm:inline text-sm bg-emerald-500 text-white px-4 py-2 rounded-lg hover:bg-emerald-600 transition-colors font-medium">
            Start Free Trial
          </Link>
          <button onClick={() => setMenuOpen(!menuOpen)} className="md:hidden text-gray-600">
            {menuOpen ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
          </button>
        </div>
      </div>
      {/* Mobile dropdown menu */}
      {menuOpen && (
        <div className="md:hidden bg-white border-t border-gray-100 px-6 py-4 space-y-3">
          <a href="#features" onClick={() => setMenuOpen(false)} className="block text-sm text-gray-600 hover:text-gray-900">Features</a>
          <a href="#pricing" onClick={() => setMenuOpen(false)} className="block text-sm text-gray-600 hover:text-gray-900">Pricing</a>
          <Link to="/docs" onClick={() => setMenuOpen(false)} className="block text-sm text-gray-600 hover:text-gray-900">Docs</Link>
          <a href="#faq" onClick={() => setMenuOpen(false)} className="block text-sm text-gray-600 hover:text-gray-900">FAQ</a>
          <div className="pt-3 border-t border-gray-100 space-y-3">
            <Link to="/login" onClick={() => setMenuOpen(false)} className="block text-sm text-gray-600 hover:text-gray-900">Log in</Link>
            <Link to="/signup" onClick={() => setMenuOpen(false)} className="block text-sm bg-emerald-500 text-white px-4 py-2 rounded-lg hover:bg-emerald-600 transition-colors font-medium text-center">
              Start Free Trial
            </Link>
          </div>
        </div>
      )}
    </nav>
  )
}

function Hero() {
  return (
    <section className="pt-32 pb-20 px-6">
      <div className="max-w-4xl mx-auto text-center">
        <div className="inline-flex items-center gap-2 bg-red-50 text-red-700 px-4 py-1.5 rounded-full text-sm font-medium mb-6">
          <AlertTriangle className="w-4 h-4" />
          Visa tightens subscription controls — April 2026
        </div>
        <h1 className="text-5xl md:text-6xl font-bold text-gray-900 leading-tight mb-6">
          Subscription cancellation
          <br />
          <span className="text-emerald-500">compliance monitoring on autopilot</span>
        </h1>
        <p className="text-xl text-gray-500 max-w-2xl mx-auto mb-10 leading-relaxed">
          ROSCA fines are $53,088/violation/day. 27 US states, the EU, and Visa all have
          different cancellation rules. FairCancel checks them all — automatically.
        </p>
        <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
          <Link to="/signup" className="w-full sm:w-auto inline-flex items-center justify-center gap-2 bg-emerald-500 text-white px-8 py-3.5 rounded-xl hover:bg-emerald-600 transition-colors text-lg font-medium shadow-lg shadow-emerald-500/20">
            Start Free Trial
            <ArrowRight className="w-5 h-5" />
          </Link>
          <a href="#features" className="w-full sm:w-auto inline-flex items-center justify-center gap-2 text-gray-600 px-6 py-3.5 rounded-xl border border-gray-200 hover:bg-gray-50 transition-colors text-lg">
            See How It Works
          </a>
        </div>
        <p className="text-sm text-gray-400 mt-4">14-day free trial. No credit card required.</p>
      </div>
    </section>
  )
}

function EnforcementBanner() {
  return (
    <section className="py-12 bg-gray-900">
      <div className="max-w-6xl mx-auto px-6">
        <p className="text-center text-sm text-gray-400 mb-6">Recent enforcement actions against non-compliant cancellation flows</p>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 md:gap-6">
          {ENFORCEMENT.map((e) => (
            <div key={e.company} className="text-center">
              <p className="text-2xl font-bold text-red-400">{e.fine}</p>
              <p className="text-sm text-gray-400">{e.company} ({e.year})</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

function Features() {
  return (
    <section id="features" className="py-24 px-6">
      <div className="max-w-6xl mx-auto">
        <div className="text-center mb-16">
          <h2 className="text-2xl sm:text-3xl font-bold text-gray-900 mb-4">Everything you need for compliant cancellations</h2>
          <p className="text-lg text-gray-500 max-w-2xl mx-auto">
            One API, four compliance levels, four payment processors. Drop in our widget and start monitoring your cancellation flow from day one.
          </p>
        </div>
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4 md:gap-8">
          {FEATURES.map(({ icon: Icon, title, desc }) => (
            <div key={title} className="p-6 rounded-2xl border border-gray-100 hover:border-emerald-100 hover:bg-emerald-50/30 transition-all">
              <div className="w-10 h-10 bg-emerald-50 rounded-xl flex items-center justify-center mb-4">
                <Icon className="w-5 h-5 text-emerald-600" />
              </div>
              <h3 className="text-lg font-semibold text-gray-900 mb-2">{title}</h3>
              <p className="text-sm text-gray-500 leading-relaxed">{desc}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

function HowItWorks() {
  const steps = [
    { num: '1', title: 'Sign up & get API key', desc: 'Create your account, choose your plan, and get your API key in under 2 minutes.' },
    { num: '2', title: 'Add the cancel widget', desc: 'Drop 2 lines of HTML on your site. Or use the REST API directly from your backend.', hasCode: true },
    { num: '3', title: 'Configure jurisdictions', desc: 'Select where your business operates. FairCancel applies the right compliance rules automatically.' },
    { num: '4', title: 'Cancellations are compliant', desc: 'Every cancel is checked against 4 levels of regulation, audited with tamper-evident hashing, and reported.' },
  ]

  return (
    <section className="py-24 px-6 bg-gray-50">
      <div className="max-w-4xl mx-auto">
        <h2 className="text-2xl sm:text-3xl font-bold text-gray-900 text-center mb-16">Live in under an hour</h2>
        <div className="space-y-8">
          {steps.map((s) => (
            <div key={s.num} className="flex gap-6 items-start">
              <div className="w-10 h-10 bg-emerald-500 rounded-full flex items-center justify-center text-white font-bold text-sm shrink-0">
                {s.num}
              </div>
              <div className="flex-1">
                <h3 className="text-lg font-semibold text-gray-900 mb-1">{s.title}</h3>
                <p className="text-sm text-gray-500">{s.desc}</p>
                {s.hasCode && (
                  <pre className="mt-4 bg-gray-900 text-gray-300 rounded-xl p-5 text-sm overflow-x-auto leading-relaxed">
                    <code>{`<script src="https://js.faircancel.com/cancel-widget.js"
  data-key="sg_live_your_key" data-processor="stripe"></script>
<div id="faircancel-cancel"></div>`}</code>
                  </pre>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

function Pricing() {
  return (
    <section id="pricing" className="py-24 px-6">
      <div className="max-w-6xl mx-auto">
        <div className="text-center mb-16">
          <h2 className="text-2xl sm:text-3xl font-bold text-gray-900 mb-4">Simple, transparent pricing</h2>
          <p className="text-lg text-gray-500">Pay less than one day of ROSCA fines to protect your entire business.</p>
        </div>
        <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-6">
          {TIERS.map((tier) => (
            <div
              key={tier.name}
              className={`rounded-2xl p-4 sm:p-6 flex flex-col ${
                tier.highlight
                  ? 'bg-emerald-500 text-white ring-2 ring-emerald-500 ring-offset-2'
                  : 'bg-white border border-gray-200'
              }`}
            >
              <h3 className={`text-lg font-semibold mb-1 ${tier.highlight ? 'text-white' : 'text-gray-900'}`}>
                {tier.name}
              </h3>
              <p className={`text-xs mb-4 ${tier.highlight ? 'text-emerald-100' : 'text-gray-400'}`}>
                {tier.subs} subscriptions
              </p>
              <div className="mb-6">
                <span className={`text-4xl font-bold ${tier.highlight ? 'text-white' : 'text-gray-900'}`}>
                  ${tier.price}
                </span>
                <span className={`text-sm ${tier.highlight ? 'text-emerald-100' : 'text-gray-400'}`}>/mo</span>
              </div>
              <ul className="space-y-2.5 mb-8 flex-1">
                {tier.features.map((f) => (
                  <li key={f} className="flex items-start gap-2 text-sm">
                    <CheckCircle className={`w-4 h-4 mt-0.5 shrink-0 ${tier.highlight ? 'text-emerald-200' : 'text-emerald-500'}`} />
                    <span className={tier.highlight ? 'text-emerald-50' : 'text-gray-600'}>{f}</span>
                  </li>
                ))}
              </ul>
              <Link
                to={tier.name === 'Enterprise' ? '/contact' : '/signup'}
                className={`block text-center py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  tier.highlight
                    ? 'bg-white text-emerald-600 hover:bg-emerald-50'
                    : 'bg-emerald-500 text-white hover:bg-emerald-600'
                }`}
              >
                {tier.cta}
              </Link>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

function FaqSection() {
  const [open, setOpen] = useState(null)
  return (
    <section id="faq" className="py-24 px-6 bg-gray-50">
      <div className="max-w-3xl mx-auto">
        <h2 className="text-2xl sm:text-3xl font-bold text-gray-900 text-center mb-12">Frequently asked questions</h2>
        <div className="space-y-3">
          {FAQ.map((item, i) => (
            <div key={i} className="bg-white rounded-xl border border-gray-200">
              <button
                onClick={() => setOpen(open === i ? null : i)}
                className="w-full flex items-center justify-between p-5 text-left"
              >
                <span className="text-sm font-medium text-gray-900">{item.q}</span>
                {open === i
                  ? <ChevronUp className="w-4 h-4 text-gray-400 shrink-0" />
                  : <ChevronDown className="w-4 h-4 text-gray-400 shrink-0" />
                }
              </button>
              {open === i && (
                <div className="px-5 pb-5 text-sm text-gray-500 leading-relaxed">
                  {item.a}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

function Cta() {
  return (
    <section className="py-24 px-6">
      <div className="max-w-4xl mx-auto text-center">
        <h2 className="text-2xl sm:text-3xl font-bold text-gray-900 mb-4">
          Don't wait for the fine
        </h2>
        <p className="text-lg text-gray-500 mb-8 max-w-xl mx-auto">
          ROSCA is already active. Visa tightened subscription controls in April. EU withdrawal button deadline is June 19.
          Start your free trial and start monitoring today.
        </p>
        <Link to="/signup" className="inline-flex items-center gap-2 bg-emerald-500 text-white px-8 py-3.5 rounded-xl hover:bg-emerald-600 transition-colors text-lg font-medium shadow-lg shadow-emerald-500/20">
          Start 14-Day Free Trial
          <ArrowRight className="w-5 h-5" />
        </Link>
      </div>
    </section>
  )
}

function Footer() {
  return (
    <footer className="py-12 px-6 border-t border-gray-100">
      <div className="max-w-6xl mx-auto">
        <div className="flex flex-col md:flex-row items-start justify-between gap-8 mb-8">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <ShieldCheck className="w-5 h-5 text-emerald-500" />
              <span className="text-sm font-semibold text-gray-900">FairCancel</span>
            </div>
            <p className="text-xs text-gray-400 max-w-xs">
              Multi-jurisdictional subscription cancellation compliance.
              ROSCA, FTC, 27 state laws, EU CRD, UK DMCCA, Visa/Mastercard.
            </p>
          </div>
          <div className="flex gap-6 sm:gap-12">
            <div>
              <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-3">Product</p>
              <div className="space-y-2">
                <Link to="/docs" className="block text-sm text-gray-500 hover:text-gray-900">Documentation</Link>
                <a href="#pricing" className="block text-sm text-gray-500 hover:text-gray-900">Pricing</a>
                <a href="#features" className="block text-sm text-gray-500 hover:text-gray-900">Features</a>
              </div>
            </div>
            <div>
              <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-3">Legal</p>
              <div className="space-y-2">
                <Link to="/legal" className="block text-sm text-gray-500 hover:text-gray-900">Terms of Service</Link>
                <Link to="/legal" className="block text-sm text-gray-500 hover:text-gray-900">Privacy Policy</Link>
                <Link to="/legal" className="block text-sm text-gray-500 hover:text-gray-900">Legal Disclaimer</Link>
              </div>
            </div>
          </div>
        </div>
        <div className="border-t border-gray-100 pt-6 flex flex-col md:flex-row items-center justify-between gap-2">
          <p className="text-xs text-gray-400">
            FairCancel is a compliance automation tool, not legal advice.
            Consult qualified legal counsel for your specific situation.
          </p>
          <p className="text-xs text-gray-400">2026 FairCancel. All rights reserved.</p>
        </div>
      </div>
    </footer>
  )
}
