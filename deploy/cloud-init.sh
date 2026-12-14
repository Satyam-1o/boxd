#!/bin/bash
# EC2 first-boot bootstrap for boxd (Ubuntu 24.04).
# Installs Docker, clones the repo, writes .env (TMDB key from SSM), and starts
# the stack with Caddy. Safe to re-run.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

REPO="https://github.com/Satyam-1o/boxd.git"
APP_DIR="/opt/boxd"
DOMAIN="boxd.satyyam.me"
SSM_PARAM_TMDB="/boxd/tmdb_api_key"
SSM_PARAM_RELAY_URL="/boxd/scraper_relay_url"
SSM_PARAM_RELAY_KEY="/boxd/scraper_relay_key"
REGION="us-east-1"

apt-get update -y
apt-get install -y ca-certificates curl git unzip

# --- AWS CLI v2 (no apt package on Ubuntu 24.04) ---
if ! command -v aws >/dev/null 2>&1; then
  curl -fsSL "https://awscli.amazonaws.com/awscli-exe-linux-$(uname -m).zip" -o /tmp/awscliv2.zip
  unzip -q /tmp/awscliv2.zip -d /tmp
  /tmp/aws/install
fi

# --- Docker ---
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" > /etc/apt/sources.list.d/docker.list
apt-get update -y
apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
systemctl enable --now docker

# --- app ---
mkdir -p /opt
if [ -d "$APP_DIR/.git" ]; then
  cd "$APP_DIR" && git pull --ff-only
else
  git clone "$REPO" "$APP_DIR"
  cd "$APP_DIR"
fi

TMDB_KEY=$(aws ssm get-parameter --name "$SSM_PARAM_TMDB" --with-decryption --region "$REGION" --query Parameter.Value --output text)
RELAY_URL=$(aws ssm get-parameter --name "$SSM_PARAM_RELAY_URL" --region "$REGION" --query Parameter.Value --output text 2>/dev/null || true)
RELAY_KEY=$(aws ssm get-parameter --name "$SSM_PARAM_RELAY_KEY" --with-decryption --region "$REGION" --query Parameter.Value --output text 2>/dev/null || true)

cat > .env <<EOF
TMDB_API_KEY=$TMDB_KEY
PUBLIC_APP_URL=https://$DOMAIN
DOMAIN=$DOMAIN
CORS_ORIGINS=["https://$DOMAIN","http://localhost:5173"]
SCRAPER_RELAY_URL=$RELAY_URL
SCRAPER_RELAY_KEY=$RELAY_KEY
SCRAPER_RELAY_INTERVAL=1.0
EOF

docker compose up -d --build