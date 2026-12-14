# Deployment (AWS EC2 + Docker + Caddy)

Provisioned in **us-east-1**:

| Resource | Value |
|---|---|
| Instance | `i-0d040f0b28dd1bcf9` (t3.small, Ubuntu 24.04, 20 GB gp3) |
| Elastic IP | `54.204.51.25` |
| Security group | `boxd-sg` (inbound 22 / 80 / 443) |
| IAM role | `boxd-ec2` (reads `ssm:GetParameter` for the TMDB key) |
| SSM parameters | `/boxd/tmdb_api_key` (SecureString), `/boxd/scraper_relay_url` (String), `/boxd/scraper_relay_key` (SecureString) |
| Key pair | `boxd-deploy` — private key at repo root `.deploy-key.pem` (git-ignored) |

The app runs via `docker compose` in `/opt/boxd`; the frontend is served by the
backend on the same origin, and Caddy terminates HTTPS.

## DNS — add this in Namecheap

Namecheap → **Domain List → satyyam.me → Manage → Advanced DNS → Add New Record**:

| Type | Host | Value | TTL |
|---|---|---|---|
| `A Record` | `boxd` | `54.204.51.25` | Automatic |

Save and wait for propagation (usually a few minutes). Caddy retries the
Let's Encrypt challenge every 60s, so once `boxd.satyyam.me` resolves to the
Elastic IP it will obtain a certificate automatically → **https://boxd.satyyam.me**.

> If `satyyam.me` is served by another DNS host, add the same A record there.

## SSH

```bash
ssh -i .deploy-key.pem ubuntu@54.204.51.25
```

## Redeploy after pushing changes

```bash
ssh -i .deploy-key.pem ubuntu@54.204.51.25 \
  'cd /opt/boxd && git pull --ff-only && sudo docker compose up -d --build'
```

## Logs

```bash
cd /opt/boxd
sudo docker compose logs -f app
sudo docker compose logs -f caddy
```

## Username scraping relay (optional, best-effort)

Cloudflare challenges requests from the EC2 IP, so username-only scraping goes
through a Cloudflare Worker at `boxd-relay.satyam312004.workers.dev`. The Worker
fetches Letterboxd from Cloudflare's network; it passes intermittently, so the
scraper paces requests (`SCRAPER_RELAY_INTERVAL`), retries blocked pages, and
falls back to the data-export upload when the relay gives out.

Configure it via SSM (the EC2 role can read `/boxd/*`):

```bash
aws ssm put-parameter --name /boxd/scraper_relay_url --type String \
  --value https://boxd-relay.satyam312004.workers.dev --overwrite
aws ssm put-parameter --name /boxd/scraper_relay_key --type SecureString \
  --value <worker-key> --overwrite
```

Then update `/opt/boxd/.env` (or re-run the bootstrap) and restart:

```bash
cd /opt/boxd && sudo docker compose up -d
```

Export upload remains the guaranteed, full-library path.

## Notes

- The SQLite cache lives on the `cache` Docker volume (`/data/cache.sqlite3`).
- Rotate the TMDB key later with `aws ssm put-parameter --name /boxd/tmdb_api_key --type SecureString --value NEW --overwrite`, then rerun the bootstrap (or update `/opt/boxd/.env` and `docker compose up -d`).
- SSH is currently open to `0.0.0.0/0`; restrict the security group to your IP for tighter security.
- Keep `.deploy-key.pem` private.