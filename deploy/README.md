# Deployment (AWS EC2 + Docker + Caddy)

Provisioned in **us-east-1**:

| Resource | Value |
|---|---|
| Instance | `i-0d040f0b28dd1bcf9` (t3.small, Ubuntu 24.04, 20 GB gp3) |
| Elastic IP | `54.204.51.25` |
| Security group | `boxd-sg` (inbound 22 / 80 / 443) |
| IAM role | `boxd-ec2` (reads `ssm:GetParameter` for the TMDB key) |
| SSM parameter | `/boxd/tmdb_api_key` (SecureString) |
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

## Notes

- The SQLite cache lives on the `cache` Docker volume (`/data/cache.sqlite3`).
- Rotate the TMDB key later with `aws ssm put-parameter --name /boxd/tmdb_api_key --type SecureString --value NEW --overwrite`, then rerun the bootstrap (or update `/opt/boxd/.env` and `docker compose up -d`).
- SSH is currently open to `0.0.0.0/0`; restrict the security group to your IP for tighter security.
- Keep `.deploy-key.pem` private.