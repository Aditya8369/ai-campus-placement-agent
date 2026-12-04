# Optional Google OAuth Sign-In Setup (#994)

Students can optionally sign in using a Google or institutional Google Workspace account alongside standard email/password authentication.

## Security & Privacy Guarantees

- **Minimal Scopes Only:** Requests strictly `openid email profile` (`access_type=online`). No Drive, Gmail, Calendar, or Contacts access is ever requested.
- **No Tokens Persisted:** Short-lived Google OAuth tokens are held in memory only for the immediate `/userinfo` request during login and are **never** written to SQLite, logs, or Flask session cookies.
- **Safe Account Linking:** Linking to an existing password account only succeeds when **both** Google reports `email_verified: true` and the local account's email is already verified (`is_verified = 1`). Existing passwords remain untouched so password sign-in continues working.
- **Institutional Domain Restrictions:** Enforces `ALLOWED_EMAIL_DOMAINS` (when configured) before creating or linking any account.

## Environment Variables

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `GOOGLE_OAUTH_CLIENT_ID` | Yes (to enable) | Empty | OAuth 2.0 Web Client ID from Google Cloud Console |
| `GOOGLE_OAUTH_CLIENT_SECRET` | Yes (to enable) | Empty | OAuth 2.0 Client Secret |
| `GOOGLE_OAUTH_REDIRECT_URI` | No | Auto (`/auth/google/callback`) | Explicit callback URL override behind reverse proxies |
| `GOOGLE_OAUTH_ENABLED` | No | `true` | Set `false` to hide/disable Google Sign-In without removing keys |

## Setup Steps (Google Cloud Console)

1. Open Google Cloud Console -> **APIs & Services -> OAuth consent screen**.
2. Configure the app name and add only non-sensitive scopes: `openid`, `.../auth/userinfo.email`, and `.../auth/userinfo.profile`.
3. Under **Credentials -> Create Credentials -> OAuth client ID (Web application)**, add your authorized redirect URI:
   - Local development: `http://localhost:5000/auth/google/callback`
   - Production deployment: `https://your-campus-domain.edu/auth/google/callback`
4. Copy the Client ID and Client Secret into `.env`:

```bash
GOOGLE_OAUTH_ENABLED=true
GOOGLE_OAUTH_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_OAUTH_CLIENT_SECRET=your-client-secret
```

5. Restart the application. `"Continue with Google"` appears on `/login` and `/register`, while standard email/password login remains fully available.
