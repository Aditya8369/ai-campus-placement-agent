# Reverse Proxy, Trusted Headers & Host Validation Guide

Deploying AI Campus Placement Agent behind a reverse proxy (Nginx, Caddy, Cloudflare, or a cloud load balancer) requires explicit configuration so spoofed `Host`, `X-Forwarded-For`, or `X-Forwarded-Proto` headers cannot poison password-reset emails or bypass IP-based rate limits and lockouts (#1142).

## Environment Settings

Configure these variables in `.env` or your deployment environment:

| Variable | Default | Description |
|---|---|---|
| `ALLOWED_HOSTS` | `""` | Comma-separated list of allowed `Host` header values enforced in production (`APP_ENV=production`). Supports exact hostnames (`campus.example.edu`), explicit ports (`localhost:5000`), and leading-dot subdomains (`.example.edu`). Requests with other `Host` headers are rejected with HTTP `400`. |
| `APP_BASE_URL` (alias `BASE_URL`) | `http://localhost:5000` | Canonical public URL (`https://...`) used when building password-reset links, email verification links, email-change notifications, and invitation links. Never derived from request headers. |
| `TRUSTED_PROXY_COUNT` | `0` | Number of trusted reverse proxies sitting in front of Gunicorn/Flask. Setting `0` (default) disables `ProxyFix` and ignores all `X-Forwarded-*` and `X-Real-IP` headers. |
| `TRUSTED_PROXY_FOR` | `TRUSTED_PROXY_COUNT` | Number of hops to trust from the right side of `X-Forwarded-For`. |
| `TRUSTED_PROXY_PROTO` | `TRUSTED_PROXY_COUNT` | Number of proxies forwarding `X-Forwarded-Proto` (`http` / `https`). |
| `TRUSTED_PROXY_HOST` | `0` | Hops to trust for `X-Forwarded-Host` (leave `0` unless strictly required). |
| `TRUSTED_PROXY_PREFIX` | `0` | Hops to trust for `X-Forwarded-Prefix` when mounted under a subpath. |

## How Protections Work

1. **Production `Host` Validation (`routes/__init__.py`, `utils/proxy_security.py`)**:
   - When `APP_ENV=production` (and `TESTING` is off), every incoming request's `Host` header is validated before session or route handling runs.
   - Unknown or malformed `Host` headers (whitespace, credentials `@`, path separators, or unlisted domains) return HTTP `400 Bad Request`.
2. **Explicit Proxy Hop Trust (`Werkzeug ProxyFix` + `get_client_ip`)**:
   - Rate limiting (`utils/rate_limiter.py`), failed-login lockouts (`routes/auth.py`), and admin audit logs (`routes/admin.py`) resolve client IPs through `utils.proxy_security.get_client_ip()`.
   - When `TRUSTED_PROXY_COUNT=0`, forwarded headers are completely ignored and `request.remote_addr` is used.
   - When `TRUSTED_PROXY_COUNT=N` (`N >= 1`), `ProxyFix` reads the rightmost `N` hops rather than blindly taking the client-controlled leftmost `X-Forwarded-For` entry.
3. **Poison-Resistant Email & Reset Links (`build_external_url` / `get_configured_base_url`)**:
   - Password-reset links (`/forgot-password`), verification emails, email-change alerts, and student invitations build URLs strictly from `APP_BASE_URL` / `BASE_URL`, never `request.host_url` or `url_for(..., _external=True)`.

---

## Example Reverse Proxy Configurations

### 1. Single Nginx Reverse Proxy (`TRUSTED_PROXY_COUNT=1`)

`.env`:
```env
APP_ENV=production
ALLOWED_HOSTS=placements.example.edu,www.placements.example.edu
APP_BASE_URL=https://placements.example.edu
TRUSTED_PROXY_COUNT=1
```

`nginx.conf`:
```nginx
server {
    listen 443 ssl http2;
    server_name placements.example.edu www.placements.example.edu;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### 2. Caddy Reverse Proxy (`TRUSTED_PROXY_COUNT=1`)

`.env`:
```env
APP_ENV=production
ALLOWED_HOSTS=placements.example.edu
APP_BASE_URL=https://placements.example.edu
TRUSTED_PROXY_COUNT=1
```

`Caddyfile`:
```caddyfile
placements.example.edu {
    reverse_proxy 127.0.0.1:5000
}
```
*(Caddy automatically sets `Host`, `X-Forwarded-For`, and `X-Forwarded-Proto`.)*

### 3. Cloud Load Balancer / CDN + Nginx (`TRUSTED_PROXY_COUNT=2`)

When traffic traverses **2** trusted hops (for example, AWS ALB or Cloudflare terminating TLS, forwarding to an in-cluster Nginx ingress, forwarding to Gunicorn):

```env
APP_ENV=production
ALLOWED_HOSTS=.example.edu
APP_BASE_URL=https://placements.example.edu
TRUSTED_PROXY_COUNT=2
```
With `TRUSTED_PROXY_COUNT=2`, `ProxyFix` strips the 2 trusted rightmost hops and extracts the true originating client IP even if a client injects a fake leftmost header.
