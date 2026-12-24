#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")"
mkdir -p certs
cd certs

if [ ! -f ca.key ] || [ ! -f ca.crt ]; then
  cat > ca.cnf <<EOF
[req]
distinguished_name = dn
x509_extensions = ext
prompt = no
[dn]
CN = flyte-onprem local CA
[ext]
basicConstraints = critical,CA:TRUE,pathlen:0
keyUsage = critical,keyCertSign,cRLSign
subjectKeyIdentifier = hash
EOF
  openssl req -x509 -newkey rsa:3072 -sha256 -nodes -days 3650 \
    -config ca.cnf -keyout ca.key -out ca.crt
fi

cat > server.cnf <<EOF
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid
subjectAltName = DNS:localhost,DNS:*.apps.localhost,IP:127.0.0.1
EOF
openssl req -new -newkey rsa:2048 -sha256 -nodes -subj "/CN=flyte-onprem" \
  -keyout tls.key -out server.csr
openssl x509 -req -sha256 -days 825 -in server.csr -CA ca.crt -CAkey ca.key \
  -set_serial "0x$(openssl rand -hex 16)" -extfile server.cnf -out tls.crt

rm -f ca.cnf server.cnf server.csr
for system in /etc/ssl/cert.pem /etc/ssl/certs/ca-certificates.crt; do
  if [ -f "$system" ]; then cat "$system" ca.crt > ca-bundle.pem; break; fi
done
chmod 644 ca.crt ca-bundle.pem
echo "Issued certs/tls.crt for localhost"
