# MaxBlogNaija Daily Trend Publisher

This project publishes one new article each day to **MaxBlogNaija** on Blogger.
It runs fully in the cloud with GitHub Actions. Your computer can be off.

- **Blog:** MaxBlogNaija
- **Blog URL:** https://www.maxblognaija.com.ng/
- **Blogger blog ID:** `2434815702764895394`
- **Daily run:** 06:17 Lagos time (05:17 UTC), every day
- **Writing:** Google Gemini API (`gemini-3.6-flash`)
- **Publishing:** Google Blogger API v3

## What each run does

1. Reads the current trending searches for Nigeria from Google Trends.
2. Ranks them, giving a small bonus to stories with a Nigerian angle.
3. Skips topics that were already posted in the last 21 days.
4. Collects related headlines from Google News for context.
5. Asks Gemini to write a 600 to 850 word article in clean HTML.
6. Sanitises the HTML, adds a source list and a short AI disclosure.
7. Creates the post on Blogger (live by default, or draft when requested).
8. Saves the topic to `data/posted.json` and commits that history to GitHub.

If no suitable new topic is available, the run ends successfully without a post.
If one topic fails, it tries the next ranked topic.

## Files

| File | Purpose |
| --- | --- |
| `main.py` | All logic: trends, ranking, Gemini writing, Blogger posting, history. |
| `.github/workflows/daily-post.yml` | Cloud schedule and manual run controls. |
| `data/posted.json` | History of posted topics. Committed after each successful post. |
| `tests/test_main.py` | Unit tests that need no credentials. |
| `.env.example` | List of local settings. |

No third-party Python packages are needed. It uses only the Python standard library.

## GitHub setup

Create a repository (for example `maxblognaija-daily-trends`) and push this project to it.
The workflow must be on the default branch.

Add these **repository secrets** under **Settings → Secrets and variables → Actions → Secrets**:

| Secret | Value |
| --- | --- |
| `GEMINI_API_KEY` | Gemini API key from Google AI Studio |
| `GOOGLE_CLIENT_ID` | OAuth client ID from Google Cloud |
| `GOOGLE_CLIENT_SECRET` | OAuth client secret |
| `GOOGLE_REFRESH_TOKEN` | Refresh token for the Blogger scope |

Optional **repository variables** under the same page, **Variables** tab:

| Variable | Default | Meaning |
| --- | --- | --- |
| `PUBLISH_MODE` | `publish` | `publish` goes live; `draft` creates drafts only. |
| `GEMINI_MODEL` | `gemini-3.6-flash` | Gemini model ID. |
| `TRENDS_GEO` | `NG` | Google Trends country code. |
| `PREFER_LOCAL` | `true` | Give Nigerian-angle stories a ranking bonus. |
| `TOPIC_INCLUDE` | empty | Comma-separated words. Only trends containing one of them are eligible. |
| `TOPIC_EXCLUDE` | empty | Comma-separated words. Trends containing any of them are skipped. |
| `HISTORY_DAYS` | `21` | Do not repeat a topic within this many days. |
| `SHOW_AI_DISCLOSURE` | `true` | Add the automatic-writing note at the end of each post. |
| `BLOGGER_BLOG_ID` | `2434815702764895394` | Change only for another blog. |

For a health-only feed, set `TOPIC_INCLUDE` to words such as:
`health, hospital, doctors, nurses, medicine, drugs, nafdac, disease, malaria, lassa, cholera, mental health, nutrition, fitness, pregnancy, vaccine, outbreak`.
If no trending topic matches, the run skips that day instead of publishing an off-topic post.

## Google Cloud and Blogger authorization

Use Google Auth Platform **Personal** mode for this one-account automation. It avoids
test-user limits and the 7-day refresh-token expiry of External/Testing apps.

1. Open https://console.cloud.google.com/auth/overview/personal and create a
   Personal mode project. Choose **Web application** as the client type when asked.
2. Enable **Blogger API v3** in that project:
   https://console.cloud.google.com/apis/library/blogger.googleapis.com
3. In **Google Auth Platform → Clients**, make sure the OAuth web client has this
   exact Authorized redirect URI:
   `https://developers.google.com/oauthplayground`
4. Copy the client ID and client secret.
5. Open https://developers.google.com/oauthplayground, open the settings (gear),
   select **Use your own OAuth credentials**, and paste the client ID and secret.
   Keep **Access type: Offline** and **Force prompt: Consent Screen**.
6. In Step 1, enter the scope `https://www.googleapis.com/auth/blogger` and click
   **Authorize APIs**. Sign in with the Google account that owns MaxBlogNaija.
7. In Step 2, click **Exchange authorization code for tokens** and copy the
   **refresh token**. Store it as `GOOGLE_REFRESH_TOKEN` in GitHub. Do not commit it.

If the refresh token stops working, repeat steps 5 to 7 and replace the secret.

## Gemini API key

1. Open https://aistudio.google.com/api-keys while signed in to the same Google account.
2. Create an API key and choose the Cloud project if prompted.
3. Store it as `GEMINI_API_KEY` in GitHub. Never put it in a file in this repository.

Gemini 3.6 Flash is listed on the free tier at the time of building. Gemini 3.8 Flash can be busy, so the default is 3.6 Flash for reliable daily runs. Rate limits vary by
project. One job per day uses very little quota.

## Manual runs

In GitHub: **Actions → Daily Blogger post → Run workflow**.

- Leave both boxes empty to publish live.
- Tick **Create a Blogger draft** to test without making the post public.
- Tick **Preview only** to generate the article in the log without posting.
- Enter an optional topic to override automatic selection.

From a terminal with the environment variables set:

```bash
python main.py --list-trends          # Show ranked Nigeria trends; needs no keys
python main.py --dry-run              # Generate and print an article; no posting
python main.py --draft                # Create a Blogger draft
python main.py                        # Publish live
python main.py --topic "topic here"   # Use a chosen topic
python -m unittest discover -s tests -v
```

`--list-trends` is a quick way to see what the system will choose today.

## Safety and limits

- The writer is told to use only the collected headlines for current facts and not to invent quotes, numbers or events.
- Current AI-generated articles can still contain mistakes. Read the first few posts and check the source list.
- The system does not create images. Blogger will show the post without a featured image unless you add one.
- Google Trends has only the 10 newest trends for Nigeria, and some may be about foreign sport or entertainment. `TOPIC_INCLUDE` and `TOPIC_EXCLUDE` let you steer the mix.
- Scheduled GitHub Actions runs can be delayed at busy times. A run may rarely be skipped. Use the manual **Run workflow** button if a day has no run.
- The history commit keeps the repository active. For public repositories, GitHub may disable schedules after 60 days without repository activity.
- Secrets belong only in GitHub Actions secrets. This repository never stores them.
