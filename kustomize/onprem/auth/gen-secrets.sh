#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")"
mkdir -p secrets
cd secrets

if [ -f dex.env ] && [ -f oauth2-proxy.env ] && [ -f admin-password ]; then
  exit 0
fi

client_secret=$(openssl rand -hex 24)
password=$(openssl rand -base64 18 | tr -d '/+=')
hash=$(htpasswd -bnBC 10 "" "$password" | tr -d ':\n' | sed 's/^\$2y/$2a/')

printf '%s\n' "$password" > admin-password
cat > dex.env <<EOF
OAUTH2_PROXY_CLIENT_SECRET=$client_secret
ADMIN_PASSWORD_HASH=$hash
EOF
cat > oauth2-proxy.env <<EOF
OAUTH2_PROXY_CLIENT_SECRET=$client_secret
OAUTH2_PROXY_COOKIE_SECRET=$(openssl rand -hex 16)
EOF
echo "Login: admin@flyte.local / $password (saved in auth/secrets/admin-password)"
