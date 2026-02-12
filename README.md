# EA Daily Briefing

Automated morning briefing email powered by Claude. Pulls data from **Linear**, **Google Calendar**, and **Gmail**, sends it to Claude for analysis, and delivers a prioritized daily plan to your inbox.

Runs on a GitHub Actions cron job. Costs ~$1-2/month.

## What you get

Every morning at 8am PT, an email with:

- **Today's schedule** — meetings, conflicts, prep needed
- **Top 3 priorities** — based on urgency, due dates, project importance
- **Inbox highlights** — emails needing a response today
- **Active issues by project** — grouped Linear issues with blockers
- **Day-type recommendation** — deep work? meetings? admin?

## Setup

### 1. Google Cloud credentials

One-time setup:
1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a project (or use existing)
3. Enable **Google Calendar API** and **Gmail API**
4. Go to Credentials → Create OAuth 2.0 Client → Desktop App
5. Download the JSON file
6. Run: `pip install google-auth-oauthlib && python setup_google_auth.py path/to/client_secret.json`
7. Copy the output JSON

### 2. Resend

1. Sign up at [resend.com](https://resend.com)
2. Add and verify your domain (or use `onboarding@resend.dev` for testing)
3. Create an API key

### 3. GitHub secrets

Add these 6 secrets in repo → Settings → Secrets → Actions:

| Secret | Value |
|--------|-------|
| `LINEAR_API_KEY` | Your Linear API key |
| `ANTHROPIC_API_KEY` | Your Anthropic API key |
| `RESEND_API_KEY` | Your Resend API key |
| `EMAIL_TO` | Your email address |
| `EMAIL_FROM` | Sender address (must match Resend domain) |
| `GOOGLE_CREDENTIALS_JSON` | Output from setup_google_auth.py |

### 4. Test

Go to Actions tab → "Daily EA Briefing" → "Run workflow" → Run.

## Cost

| Service | Cost |
|---------|------|
| GitHub Actions | Free |
| Anthropic API | ~$0.02-0.05/day |
| Resend | Free |
| Google APIs | Free |
| **Total** | **~$1-2/month** |

## Linear project

Tracked in: [Executive Assistant Automation](https://linear.app/justino/project/executive-assistant-automation-c6d09c058f8d)
