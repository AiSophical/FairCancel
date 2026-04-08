#!/bin/bash
# FairCancel — Production deployment script for Hetzner CPX22 (Ubuntu 24.04)
# Usage: ssh root@YOUR_SERVER_IP 'bash -s' < deploy.sh
set -euo pipefail

DOMAIN="${1:-app.faircancel.com}"
EMAIL="${2:-admin@faircancel.com}"
DEPLOY_DIR="/opt/faircancel"

echo "=== FairCancel Production Deploy ==="
echo "Domain: $DOMAIN"
echo "Email:  $EMAIL"
echo ""

# ── 1. System updates + Docker ──
echo "[1/7] Installing Docker..."
apt-get update -qq
apt-get install -y -qq ca-certificates curl git ufw

# Docker official repo
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" > /etc/apt/sources.list.d/docker.list
apt-get update -qq
apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-compose-plugin

# ── 2. Firewall ──
echo "[2/7] Configuring firewall..."
ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp    # SSH
ufw allow 80/tcp    # HTTP (for ACME + redirect)
ufw allow 443/tcp   # HTTPS
ufw --force enable

# ── 3. Clone / pull repo ──
echo "[3/7] Setting up project..."
if [ -d "$DEPLOY_DIR" ]; then
    cd "$DEPLOY_DIR"
    git pull
else
    git clone https://github.com/YOUR_ORG/faircancel.git "$DEPLOY_DIR"
    cd "$DEPLOY_DIR"
fi

# ── 4. Environment file ──
echo "[4/7] Checking .env..."
if [ ! -f .env ]; then
    echo "ERROR: .env file not found. Create it first:"
    echo "  scp .env root@SERVER_IP:$DEPLOY_DIR/.env"
    echo ""
    echo "Required vars: DATABASE_URL, POSTGRES_PASSWORD, AUDIT_HMAC_SECRET,"
    echo "  API_SECRET_KEY, STRIPE_BILLING_KEY, ENVIRONMENT=production"
    exit 1
fi

# Generate POSTGRES_PASSWORD if not in .env
if ! grep -q "POSTGRES_PASSWORD" .env; then
    PG_PASS=$(openssl rand -base64 32)
    echo "POSTGRES_PASSWORD=$PG_PASS" >> .env
    echo "  Generated POSTGRES_PASSWORD"
fi

# ── 5. SSL certificate ──
echo "[5/7] Setting up SSL..."
mkdir -p /var/www/certbot

# Start nginx temporarily for ACME challenge (HTTP only)
# Create a minimal nginx config for initial cert
cat > /tmp/nginx-init.conf << 'INITNGINX'
server {
    listen 80;
    server_name _;
    location /.well-known/acme-challenge/ { root /var/www/certbot; }
    location / { return 200 'FairCancel setup in progress'; add_header Content-Type text/plain; }
}
INITNGINX

docker run -d --name nginx-init -p 80:80 \
    -v /tmp/nginx-init.conf:/etc/nginx/conf.d/default.conf:ro \
    -v /var/www/certbot:/var/www/certbot \
    nginx:alpine 2>/dev/null || true

# Request cert
docker run --rm \
    -v faircancel_certbot-conf:/etc/letsencrypt \
    -v /var/www/certbot:/var/www/certbot \
    certbot/certbot certonly --webroot \
    -w /var/www/certbot \
    -d "$DOMAIN" \
    --email "$EMAIL" \
    --agree-tos --non-interactive \
    2>/dev/null && echo "  SSL certificate obtained" || echo "  SSL cert already exists or domain not pointing here yet"

docker stop nginx-init 2>/dev/null || true
docker rm nginx-init 2>/dev/null || true

# Update nginx.conf with actual domain
sed -i "s/server_name _;/server_name $DOMAIN;/g" nginx.conf
sed -i "s|/etc/letsencrypt/live/faircancel/|/etc/letsencrypt/live/$DOMAIN/|g" nginx.conf

# ── 6. Build and start ──
echo "[6/7] Building and starting services..."
docker compose -f docker-compose.prod.yml build --no-cache
docker compose -f docker-compose.prod.yml up -d

# Wait for DB
echo "  Waiting for database..."
sleep 5

# ── 7. Run migrations ──
echo "[7/7] Running database migrations..."
docker compose -f docker-compose.prod.yml exec -T api alembic upgrade head

echo ""
echo "=== FairCancel deployed! ==="
echo "  https://$DOMAIN"
echo "  API: https://$DOMAIN/api/v1/health"
echo ""
echo "Useful commands:"
echo "  docker compose -f docker-compose.prod.yml logs -f api"
echo "  docker compose -f docker-compose.prod.yml exec api alembic upgrade head"
echo "  docker compose -f docker-compose.prod.yml restart api"
