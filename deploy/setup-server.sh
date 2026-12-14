#!/usr/bin/env bash
# One-time setup of a fresh Ubuntu 24.04 server (Oracle Cloud Ampere A1, Arm).
# Run as the default "ubuntu" user:  bash setup-server.sh
# It installs Docker, Nginx, a firewall and automatic security updates. It asks
# for nothing secret: secrets go into ~/seamline/.env afterwards, by you.
set -euo pipefail

sudo apt-get update
sudo apt-get -y upgrade
sudo apt-get install -y ca-certificates curl git nginx ufw unattended-upgrades fail2ban

# Automatic security updates (reboot at 4 AM server time if a kernel update needs it)
sudo dpkg-reconfigure -f noninteractive unattended-upgrades
echo 'Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-Time "04:00";' | sudo tee /etc/apt/apt.conf.d/52seamline-reboot >/dev/null

# Docker from Docker's own repository
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker "$USER"

# Firewall: SSH, HTTP, HTTPS only. Oracle images also ship iptables rules: open 80/443 there too.
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save || true

# Swap file: PDF generation of long CVs can spike memory
if [ ! -f /swapfile ]; then
  sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

sudo mkdir -p /etc/ssl/cloudflare
echo
echo "Done. Log out and back in (for Docker), then follow docs/deploy.md from 'Get the code'."
