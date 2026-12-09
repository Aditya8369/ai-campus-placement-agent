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

> **Do Not Expose the App Directly:** Always bind Gunicorn/Flask to `127.0.0.1:5000` (or a private container network) and block direct external access to port `5000` in your firewall. All student traffic—especially resume uploads—must pass through the HTTPS reverse proxy.

### Recommended Security Headers & Upload Limits

Set these headers and limits at the reverse proxy layer:

| Header / Setting | Recommended Value | Purpose |
|---|---|---|
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains` | Enforces HTTPS (HSTS) for 1 year so browsers never downgrade to HTTP. |
| `X-Content-Type-Options` | `nosniff` | Prevents MIME-type sniffing on uploaded or static files. |
| `X-Frame-Options` | `DENY` | Prevents clickjacking by blocking the app from loading inside frames. |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | Avoids leaking full internal URLs/tokens in `Referer` headers to external sites. |
| `Content-Security-Policy` | `default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; font-src 'self' https://cdnjs.cloudflare.com data:; img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'` | Starting CSP restricting scripts, styles, fonts, images, and framing while allowing the app's CDN assets. |
| Upload size limit | `10MB` (`10M` in Nginx) | Enforces resume upload size bounds at the proxy before reaching Gunicorn/Flask. |

---

### 1. Caddy Reverse Proxy with Automatic HTTPS (`TRUSTED_PROXY_COUNT=1`)

Caddy automatically obtains and renews Let's Encrypt / ZeroSSL TLS certificates for your domain.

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
    encode gzip

    request_body {
        max_size 10MB
    }

    header {
        Strict-Transport-Security "max-age=31536000; includeSubDomains"
        X-Content-Type-Options "nosniff"
        X-Frame-Options "DENY"
        Referrer-Policy "strict-origin-when-cross-origin"
        Content-Security-Policy "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; font-src 'self' https://cdnjs.cloudflare.com data:; img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        -Server
    }

    reverse_proxy 127.0.0.1:5000
}
```
*(Caddy automatically sets `Host`, `X-Forwarded-For`, and `X-Forwarded-Proto`.)*

---

### 2. Nginx + Certbot Automatic HTTPS (`TRUSTED_PROXY_COUNT=1`)

`.env`:
```env
APP_ENV=production
ALLOWED_HOSTS=placements.example.edu,www.placements.example.edu
APP_BASE_URL=https://placements.example.edu
TRUSTED_PROXY_COUNT=1
```

`/etc/nginx/sites-available/placements`:
```nginx
server {
    listen 80;
    server_name placements.example.edu www.placements.example.edu;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name placements.example.edu www.placements.example.edu;

    # Managed automatically by: sudo certbot --nginx -d placements.example.edu -d www.placements.example.edu
    ssl_certificate /etc/letsencrypt/live/placements.example.edu/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/placements.example.edu/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem;

    # Enforce resume upload size limit at the proxy
    client_max_body_size 10M;

    # Security headers
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "DENY" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Content-Security-Policy "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; font-src 'self' https://cdnjs.cloudflare.com data:; img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'" always;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable automatic certificate renewal with Certbot:
```bash
sudo certbot --nginx -d placements.example.edu -d www.placements.example.edu
sudo certbot renew --dry-run
```

---

### Verifying Headers with `curl`

After starting the proxy, confirm HTTPS and all security headers are returned:
```bash
curl -sSI https://placements.example.edu/healthz
```

Expected response headers include:
```text
HTTP/2 200
strict-transport-security: max-age=31536000; includeSubDomains
x-content-type-options: nosniff
x-frame-options: DENY
referrer-policy: strict-origin-when-cross-origin
content-security-policy: default-src 'self'; ...
```

### 3. Cloud Load Balancer / CDN + Nginx (`TRUSTED_PROXY_COUNT=2`)

When traffic traverses **2** trusted hops (for example, AWS ALB or Cloudflare terminating TLS, forwarding to an in-cluster Nginx ingress, forwarding to Gunicorn):

```env
APP_ENV=production
ALLOWED_HOSTS=.example.edu
APP_BASE_URL=https://placements.example.edu
TRUSTED_PROXY_COUNT=2
```
With `TRUSTED_PROXY_COUNT=2`, `ProxyFix` strips the 2 trusted rightmost hops and extracts the true originating client IP even if a client injects a fake leftmost header.
