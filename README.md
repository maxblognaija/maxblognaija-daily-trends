# MaxBlogNaija Hourly Trend Publisher

This project publishes trending-topic articles to **MaxBlogNaija** on Blogger.
It runs fully in the cloud with GitHub Actions. Your computer can be off.

- **Blog:** MaxBlogNaija
- **Blog URL:** https://www.maxblognaija.com.ng/
- **Blogger blog ID:** `2434815702764895394`
- **Schedule:** active scan every hour from 06:07 to 00:07 Lagos time (19 runs a day)
- **Writing:** Google Gemini API (`gemini-3.6-flash`)
- **Images:** 2 to 3 images per post: up to 2 images from the post's source articles, plus images generated with Google Nano Banana on the Gemini API
- **Publishing:** Google Blogger API v3, live by default
- **Topics:** any trending topic, including health topics, with a focus on low-coverage "how to" searches.

## What each run does

1. Scans Google Trends for Nigeria, Google News top stories and Google Autocomplete "how to" searches for Nigeria.
2. Removes excluded topics and topics posted in the last 21 days.
3. Checks Google News for each shortlisted topic. Topics with fewer matching news results score higher, because they have less competition. "How to" topics and Nigerian topics get an extra bonus.
4. Fetches related headlines and longer text extracts from the source articles for research. Google News is tried first; Bing News is used when Google News is unavailable. Google News RSS links are resolved to the publisher page so the source page can be read and its images can be collected.
5. Asks Gemini to write a detailed 1200 to 1800 word article with H2 and H3 headings, lists and a practical structure.
6. Builds 2 to 3 images per post and saves them in the repository: up to 2 images from the source articles (one per article), then Google Nano Banana images from the Gemini API to fill the post to 3 images. Every post gets at least 1 AI-generated image, and a post with no source image gets 3 generated images. If fewer than 2 images are ready, the run tries Google Trends, Wikimedia Commons and the MaxBlogNaija fallback image.
7. Builds an automatic table of contents with anchor links, meta tags, NewsArticle schema, BreadcrumbList schema and a visible breadcrumb trail.
8. Publishes the post live on Blogger with all post images. The live post URL is added to the meta tags, schema and breadcrumbs.
9. Saves the topic, image URLs and post details to `data/posted.json` and commits the history and images to GitHub.

If no suitable new topic is available, the run ends successfully without a post.
If one topic fails, it tries the next ranked topic.

## Files

| File | Purpose |
| --- | --- |
| `main.py` | All logic: scanning, ranking, research, writing, images, SEO blocks, Blogger posting, history. |
| `.github/workflows/daily-post.yml` | Cloud schedule (hourly at minute 7) and manual run controls. |
| `data/posted.json` | History of posted topics. Committed after each successful post. |
| `images/` | Saved post images, grouped by year and month. Committed with the history. |
| `assets/fallback.png` | Fallback image used when a story has no usable image. |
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
| `GEMINI_MODEL` | `gemini-3.6-flash` | Gemini text model ID. |
| `GEMINI_IMAGE_MODEL` | `gemini-nano-banana-3` | Gemini image model ID for Google Nano Banana. Falls back to `gemini-nano-banana-2.1` and `gemini-2.5-flash-image` if the model is not available or the quota is exhausted. |
| `TRENDS_GEO` | `NG` | Google Trends country code. |
| `PREFER_LOCAL` | `true` | Give Nigerian-angle topics a ranking bonus. |
| `TOPIC_INCLUDE` | empty | Comma-separated words. Only topics containing one of them are eligible. |
| `TOPIC_EXCLUDE` | empty | Comma-separated words. Topics containing any of them are skipped. |
| `HISTORY_DAYS` | `21` | Do not repeat a topic within this many days. |
| `BLOGGER_BLOG_ID` | `2434815702764895394` | Change only for another blog. |
| `IMAGE_BASE_URL` | raw GitHub main URL with a trailing slash | Public base URL for saved images. |

Scheduled runs always publish live. The manual **draft** input creates a draft instead.

All topics are allowed, including health topics. You can add exclusions with `TOPIC_EXCLUDE`.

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

Gemini 3.6 Flash is listed on the free tier at the time of building. Gemini 3.8 Flash can be
busy, so the default is 3.6 Flash for reliable runs. The hourly schedule uses more quota
than a daily schedule. Check your Gemini plan limits if runs start failing on quota.

## Manual runs

In GitHub: **Actions → Blogger hourly trending post → Run workflow**.

- Leave both boxes empty to publish live.
- Tick **Create a Blogger draft** to test without making the post public.
- Tick **Preview only** to generate the article in the log without posting.
- Enter an optional topic to override automatic selection.

From a terminal with the environment variables set:

```bash
python main.py --list-trends          # Show ranked Nigeria trends; needs no keys
python main.py --dry-run              # Generate and print an article; no posting
python main.py --draft                # Create a Blogger draft
python main.py                        # Scan and publish live
python main.py --topic "how to check bvn"   # Use a chosen topic
python -m unittest discover -s tests -v
```

`--list-trends` is a quick way to see the Google Trends side of the scan.

## How topics are ranked

- Topics with fewer Google News results get a larger bonus. A topic with 0 to 2
  matching news results scores higher than one with 50.
- "How to" searches from Google Autocomplete for Nigeria get an extra bonus.
- Nigerian places, brands and institutions get a small bonus.
- Google Trends traffic adds a small bonus.
- Google Autocomplete is not a Google Trends feed. It shows real popular searches in
  Nigeria, and it is the main source of low-competition "how to" topics.

## Safety and limits

- The writer is told to use only the collected research for current facts and not to invent quotes, numbers, events or steps.
- Current AI-generated articles can still contain mistakes. Read the first few posts and check the source list.
- Google News result counts are a proxy for competition, not a full web search result count. Google does not offer a free public result-count API.
- Each post gets 2 to 3 images: up to 2 from the source articles and 1 to 3 generated with Google Nano Banana on the Gemini API (marked as AI-generated in the image caption). Source images show the source name as credit. If an image credit is not acceptable for your blog, adjust the source or image settings. Image generation uses extra Gemini API quota for every post (up to 3 image requests per post).
- Blogger's API cannot set the per-post Search Description field. The post includes a meta description tag, Open Graph tags, Twitter Card tags, NewsArticle schema, BreadcrumbList schema and a breadcrumb trail in the post HTML. Blogger may strip or keep some tags when it renders the post. Check the first live post's page source.
- Scheduled GitHub Actions runs can be delayed at busy times. A run may rarely be skipped. Use the manual **Run workflow** button if a slot has no run.
- The history commit keeps the repository active. For public repositories, GitHub may disable schedules after 60 days without repository activity.
- Secrets belong only in GitHub Actions secrets. This repository never stores them.
