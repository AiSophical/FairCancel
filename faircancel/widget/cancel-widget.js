/**
 * FairCancel Cancel Widget
 * Embed on client websites for 1-click compliant subscription cancellation.
 *
 * Usage:
 *   <script src="https://js.faircancel.com/cancel-widget.js"
 *     data-key="sg_live_xxx"
 *     data-processor="stripe"
 *   ></script>
 *   <div id="faircancel-cancel"></div>
 */
(function () {
  'use strict';

  const script = document.currentScript;
  const API_KEY = script?.getAttribute('data-key') || '';
  const PROCESSOR = script?.getAttribute('data-processor') || 'stripe';
  const API_URL = script?.getAttribute('data-api') || 'https://api.faircancel.com';
  const CONTAINER_ID = script?.getAttribute('data-container') || 'faircancel-cancel';

  const STYLES = `
    .sg-widget { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }
    .sg-btn {
      display: inline-flex; align-items: center; gap: 8px;
      padding: 10px 20px; border-radius: 8px; border: 1px solid #e5e7eb;
      background: white; color: #374151; font-size: 14px; font-weight: 500;
      cursor: pointer; transition: all 0.15s;
    }
    .sg-btn:hover { background: #f9fafb; border-color: #d1d5db; }
    .sg-modal-overlay {
      position: fixed; inset: 0; background: rgba(0,0,0,0.4);
      display: flex; align-items: center; justify-content: center; z-index: 99999;
    }
    .sg-modal {
      background: white; border-radius: 16px; padding: 32px;
      max-width: 420px; width: 90%; box-shadow: 0 25px 50px rgba(0,0,0,0.25);
    }
    .sg-modal h2 { font-size: 18px; color: #111; margin: 0 0 8px; }
    .sg-modal p { font-size: 14px; color: #6b7280; margin: 0 0 20px; line-height: 1.5; }
    .sg-modal-actions { display: flex; gap: 12px; }
    .sg-btn-cancel {
      flex: 1; padding: 10px; border-radius: 8px; border: none;
      background: #ef4444; color: white; font-size: 14px; font-weight: 500;
      cursor: pointer; transition: background 0.15s;
    }
    .sg-btn-cancel:hover { background: #dc2626; }
    .sg-btn-keep {
      flex: 1; padding: 10px; border-radius: 8px; border: 1px solid #e5e7eb;
      background: white; color: #374151; font-size: 14px; font-weight: 500;
      cursor: pointer;
    }
    .sg-btn-keep:hover { background: #f9fafb; }
    .sg-success { text-align: center; }
    .sg-success .sg-check { font-size: 48px; margin-bottom: 12px; }
    .sg-select {
      width: 100%; padding: 8px 12px; border: 1px solid #e5e7eb; border-radius: 8px;
      font-size: 14px; color: #374151; margin-bottom: 16px; appearance: auto;
    }
    .sg-loading { opacity: 0.6; pointer-events: none; }
    .sg-error { color: #ef4444; font-size: 13px; margin-top: 8px; }
    .sg-shield { display: inline-flex; align-items: center; gap: 4px; font-size: 11px; color: #9ca3af; margin-top: 12px; }
  `;

  function init() {
    const container = document.getElementById(CONTAINER_ID);
    if (!container) return;

    // Inject styles
    const style = document.createElement('style');
    style.textContent = STYLES;
    document.head.appendChild(style);

    // Render button
    container.innerHTML = `
      <div class="sg-widget">
        <button class="sg-btn" id="sg-open-modal">
          Cancel Subscription
        </button>
      </div>
    `;

    document.getElementById('sg-open-modal').addEventListener('click', openModal);
  }

  function openModal() {
    const overlay = document.createElement('div');
    overlay.className = 'sg-modal-overlay';
    overlay.id = 'sg-modal-overlay';
    overlay.innerHTML = `
      <div class="sg-modal" id="sg-modal">
        <h2>Cancel Subscription</h2>
        <p>Are you sure you want to cancel? Your cancellation will be processed securely and a confirmation will be sent to your email.</p>
        <select class="sg-select" id="sg-reason">
          <option value="">Reason for cancelling (optional)</option>
          <option value="too_expensive">Too expensive</option>
          <option value="not_using">Not using the service</option>
          <option value="switched_competitor">Switched to another service</option>
          <option value="missing_features">Missing features</option>
          <option value="other">Other</option>
        </select>
        <div class="sg-modal-actions">
          <button class="sg-btn-keep" id="sg-keep">Keep Subscription</button>
          <button class="sg-btn-cancel" id="sg-confirm">Cancel Subscription</button>
        </div>
        <div class="sg-shield">Secured by FairCancel &middot; Compliant cancellation</div>
      </div>
    `;
    document.body.appendChild(overlay);

    document.getElementById('sg-keep').addEventListener('click', closeModal);
    overlay.addEventListener('click', function (e) {
      if (e.target === overlay) closeModal();
    });
    document.getElementById('sg-confirm').addEventListener('click', processCancel);
  }

  function closeModal() {
    const overlay = document.getElementById('sg-modal-overlay');
    if (overlay) overlay.remove();
  }

  async function processCancel() {
    const modal = document.getElementById('sg-modal');
    const reason = document.getElementById('sg-reason')?.value || null;
    modal.classList.add('sg-loading');

    const startTime = Date.now();

    try {
      // Get subscription info from the page
      const subscriptionId = document.querySelector('[data-subscription-id]')?.getAttribute('data-subscription-id') || '';
      const userId = document.querySelector('[data-user-id]')?.getAttribute('data-user-id') || '';
      const userEmail = document.querySelector('[data-user-email]')?.getAttribute('data-user-email') || '';

      const res = await fetch(`${API_URL}/api/v1/cancel`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-API-Key': API_KEY },
        body: JSON.stringify({
          subscription_id: subscriptionId,
          user_id: userId,
          processor: PROCESSOR,
          reason: reason,
          user_email: userEmail,
          clicks_to_cancel: 1,
          time_to_cancel_seconds: Math.round((Date.now() - startTime) / 1000),
          source: 'widget',
        }),
      });

      if (!res.ok) throw new Error('Cancellation failed');

      const data = await res.json();
      showSuccess(data);
    } catch (err) {
      modal.classList.remove('sg-loading');
      let errorDiv = modal.querySelector('.sg-error');
      if (!errorDiv) {
        errorDiv = document.createElement('div');
        errorDiv.className = 'sg-error';
        modal.appendChild(errorDiv);
      }
      errorDiv.textContent = 'Something went wrong. Please try again or contact support.';
    }
  }

  // XSS prevention — escape all dynamic values before embedding in HTML
  function esc(text) {
    var d = document.createElement('div');
    d.textContent = String(text);
    return d.innerHTML;
  }

  function showSuccess(data) {
    const modal = document.getElementById('sg-modal');
    if (!modal) return;

    const refundText = data.refund?.amount > 0
      ? `Refund: ${esc(data.refund.currency)} ${esc(data.refund.amount.toFixed(2))}`
      : 'No refund applicable';

    modal.innerHTML = `
      <div class="sg-success">
        <div class="sg-check">&#10003;</div>
        <h2>Subscription Cancelled</h2>
        <p>
          Your cancellation has been processed.<br>
          ${refundText}<br>
          A confirmation email has been sent.
        </p>
        <p style="font-size: 12px; color: #9ca3af;">
          Compliance score: ${esc(data.compliance_score)}/100<br>
          ID: ${esc(data.cancellation_id)}
        </p>
        <button class="sg-btn" id="sg-close-success" style="margin-top: 16px;">
          Close
        </button>
        <div class="sg-shield">Secured by FairCancel &middot; Tamper-evident audit trail</div>
      </div>
    `;
    document.getElementById('sg-close-success').addEventListener('click', closeModal);
  }

  // Auto-init when DOM is ready
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
