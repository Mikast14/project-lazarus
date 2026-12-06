#!/usr/bin/env bash
# Sets up the Project Lazarus challenge on a fresh Ubuntu Server VM (24.04 LTS), for TryHackMe.
#
# Run it from a clone of the repo, as root, while the VM has internet:
#   git clone https://github.com/Mikast14/project-lazarus.git
#   cd project-lazarus
#   sudo bash deploy/setup-vm.sh
#
# Asks for the three flags (they must match the TryHackMe room exactly), unless FLAG_MILLER,
# FLAG_MANN and FLAG_EDMUNDS are already set. Safe to run again after pulling new code: it keeps the
# flags and keys from the first run, copies the new code and rebuilds the database.
#
# What it sets up:
#   /opt/lazarus/backend    Flask under gunicorn, as the system account 'lazarus' (no login)
#   /opt/lazarus/site       the built frontend, served by nginx on port 80
#   /etc/lazarus/lazarus.env  flags and keys; only root can read it, systemd hands them to gunicorn
# nginx sends /api/ on to gunicorn on 127.0.0.1:5001, so the player only ever talks to port 80.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
APP=/opt/lazarus
ENV_FILE=/etc/lazarus/lazarus.env
SERVICE=lazarus

if [[ $EUID -ne 0 ]]; then
    echo "Run this as root: sudo bash deploy/setup-vm.sh" >&2
    exit 1
fi
step() { echo; echo "==> $*"; }

step "Installing packages"
apt-get update -q
apt-get install -y -q python3 python3-venv nginx curl ca-certificates
# Vite 8 needs Node.js 20.19 or newer; Ubuntu's own package is older, so take Node 22 from NodeSource.
if ! command -v node >/dev/null || [[ $(node -p 'process.versions.node.split(".")[0]') -lt 22 ]]; then
    curl -fsSL https://deb.nodesource.com/setup_22.x | bash -
    apt-get install -y -q nodejs
fi

step "Creating the account 'lazarus' that runs the backend"
id lazarus >/dev/null 2>&1 || useradd --system --home-dir "$APP" --shell /usr/sbin/nologin lazarus

step "Writing flags and keys to $ENV_FILE"
mkdir -p "$(dirname "$ENV_FILE")"
if [[ ! -f $ENV_FILE ]]; then
    for name in FLAG_MILLER FLAG_MANN FLAG_EDMUNDS; do
        if [[ -z ${!name:-} ]]; then read -rp "$name (exactly as in the TryHackMe room): " "${name?}"; fi
        [[ -n ${!name} ]] || { echo "$name may not be empty." >&2; exit 1; }
    done
    umask 077
    cat > "$ENV_FILE" <<EOF
FLAG_MILLER=$FLAG_MILLER
FLAG_MANN=$FLAG_MANN
FLAG_EDMUNDS=$FLAG_EDMUNDS
SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
ADVICE_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
EOF
    umask 022
else
    echo "Already there; keeping it. Delete it and run again to change a flag."
fi
chown root:root "$ENV_FILE"
chmod 600 "$ENV_FILE"

step "Copying the backend to $APP/backend"
systemctl stop "$SERVICE" 2>/dev/null || true
mkdir -p "$APP/backend"
# Only the code: no tests, no local database, no virtualenv from another machine.
find "$APP/backend" -maxdepth 1 -name '*.py' -delete
for file in "$REPO"/backend/*.py "$REPO/backend/requirements.txt"; do
    case $(basename "$file") in test_*) continue ;; esac
    cp "$file" "$APP/backend/"
done
python3 -m venv "$APP/backend/.venv"
"$APP/backend/.venv/bin/pip" install -q -r "$APP/backend/requirements.txt" gunicorn

step "Building the database (seed.py)"
rm -f "$APP/backend/database.db"
chown -R lazarus:lazarus "$APP"
chmod 750 "$APP" "$APP/backend"
# seed.py signs the landing advice with ADVICE_KEY, so it must see the same key as the backend.
ADVICE_KEY=$(grep '^ADVICE_KEY=' "$ENV_FILE" | cut -d= -f2-)
(cd "$APP/backend" && runuser -u lazarus -- env ADVICE_KEY="$ADVICE_KEY" .venv/bin/python seed.py)
chmod 600 "$APP/backend/database.db"

step "Building the frontend"
BUILD=$(mktemp -d)
cp -r "$REPO/frontend/." "$BUILD/"
rm -rf "$BUILD/node_modules" "$BUILD/dist" "$BUILD/public/music.mp3"   # never ship the music file
(cd "$BUILD" && npm ci --no-audit --no-fund && npm run build)
rm -rf "$APP/site"
cp -r "$BUILD/dist" "$APP/site"
rm -rf "$BUILD"
chmod -R a+rX "$APP/site"
chmod 755 "$APP"   # nginx (www-data) must reach $APP/site; the backend folder stays closed

step "Starting the backend as a service"
cat > /etc/systemd/system/$SERVICE.service <<EOF
[Unit]
Description=Project Lazarus backend
After=network.target

[Service]
User=lazarus
Group=lazarus
WorkingDirectory=$APP/backend
EnvironmentFile=$ENV_FILE
ExecStart=$APP/backend/.venv/bin/gunicorn --workers 2 --bind 127.0.0.1:5001 app:app
Restart=always
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now "$SERVICE"

step "Configuring nginx on port 80"
cat > /etc/nginx/sites-available/lazarus <<EOF
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    root $APP/site;
    index index.html;

    location / {
        try_files \$uri \$uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:5001;
        proxy_set_header Host \$host;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
    }
}
EOF
rm -f /etc/nginx/sites-enabled/default
ln -sf /etc/nginx/sites-available/lazarus /etc/nginx/sites-enabled/lazarus
nginx -t
systemctl enable nginx
systemctl reload nginx || systemctl restart nginx

step "Checking"
for _ in $(seq 10); do
    curl -fs http://127.0.0.1/api/status >/dev/null && break
    sleep 1
done
if curl -fs http://127.0.0.1/api/status | grep -q '"online"'; then
    echo "Backend answers through nginx."
else
    echo "The backend does not answer. Look at: journalctl -u $SERVICE -n 50" >&2
    exit 1
fi
echo
echo "Done. Open http://$(hostname -I | awk '{print $1}')/ from another machine on the same network."
echo "Before exporting the VM: play the route once, then run this script again so the database is fresh."
