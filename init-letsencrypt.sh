#!/bin/bash
# FairCancel — Let's Encrypt certificate initialization
# Run this ONCE on the server to issue the initial certificate.
# After running, switch nginx config from nginx-init.conf to nginx-ssl.conf
# and set Cloudflare SSL to "Full (strict)".
#
# Usage: ssh root@95.217.181.133 "cd /root/faircancel && bash init-letsencrypt.sh"

set -euo pipefail

DOMAIN="faircancel.com"
WWW_DOMAIN="www.faircancel.com"
EMAIL="admin@faircancel.com"
COMPOSE="docker compose -f docker-compose.prod.yml"

echo "═══════════════════════════════════════════════════════"
echo "  FairCancel — Let's Encrypt Certificate Setup"
echo "═══════════════════════════════════════════════════════"

# Step 1: Ensure nginx is running with HTTP config (for ACME challenge)
echo ""
echo "[1/5] Ensuring nginx is running with HTTP config..."
if ! ${COMPOSE} ps nginx | grep -q "running"; then
    echo "  Starting nginx..."
    ${COMPOSE} up -d nginx
    sleep 3
fi
echo "  ✓ nginx is up"

# Step 2: Temporarily disable Cloudflare proxy (if needed)
echo ""
echo "[2/5] IMPORTANT: Before proceeding, ensure either:"
echo "  a) Cloudflare proxy is DISABLED (DNS only / gray cloud) for faircancel.com"
echo "  b) OR Cloudflare SSL is set to 'Flexible' (so ACME can reach port 80)"
echo ""
read -p "  Press Enter when ready (or Ctrl+C to abort)..."

# Step 3: Issue certificate via certbot
echo ""
echo "[3/5] Requesting certificate from Let's Encrypt..."
${COMPOSE} run --rm certbot certonly \
    --webroot \
    -w /var/www/certbot \
    -d "${DOMAIN}" \
    -d "${WWW_DOMAIN}" \
    --email "${EMAIL}" \
    --agree-tos \
    --no-eff-email \
    --force-renewal

echo "  ✓ Certificate issued"

# Step 4: Switch nginx to SSL config
echo ""
echo "[4/5] Switching nginx to SSL config..."
cp nginx-ssl.conf nginx-active.conf
# Replace the nginx volume mount to use SSL config
sed -i 's|nginx-init.conf|nginx-ssl.conf|g' docker-compose.prod.yml

# Reload nginx with new config
${COMPOSE} up -d --force-recreate nginx
sleep 3
echo "  ✓ nginx restarted with SSL"

# Step 5: Verify
echo ""
echo "[5/5] Verifying HTTPS..."
sleep 2
HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" "https://localhost" --resolve "${DOMAIN}:443:127.0.0.1" -k 2>/dev/null || echo "000")
if [ "$HTTP_CODE" = "200" ] || [ "$HTTP_CODE" = "301" ] || [ "$HTTP_CODE" = "302" ]; then
    echo "  ✓ HTTPS is responding (HTTP ${HTTP_CODE})"
else
    echo "  ⚠ HTTPS returned HTTP ${HTTP_CODE} — check nginx logs:"
    echo "    docker compose -f docker-compose.prod.yml logs nginx --tail=20"
fi

echo ""
echo "═══════════════════════════════════════════════════════"
echo "  DONE! Next steps:"
echo ""
echo "  1. Go to Cloudflare → SSL/TLS → Overview"
echo "  2. Change mode from 'Flexible' to 'Full (strict)'"
echo "  3. Re-enable Cloudflare proxy (orange cloud) if disabled"
echo ""
echo "  Verify: curl -I https://faircancel.com"
echo "═══════════════════════════════════════════════════════"
