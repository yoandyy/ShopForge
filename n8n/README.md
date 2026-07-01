# ShopForge n8n Flow

This folder gives you a practical bridge between n8n and the local ShopForge project.

## Files

- `shopforge_pipeline.json` - importable webhook flow for draft, approval, and posting
- `shopforge_daily_scheduler.json` - importable scheduled posting flow
- `shopforge_growth_video_post.json` - importable webhook flow for posting growth mini-series folders

## What The Flow Does

The workflow accepts a webhook payload, then:

1. creates a ShopForge draft
2. optionally approves it
3. optionally auto-posts it through the official TikTok Content Posting API

The daily scheduler:

1. runs every day at 7:00 AM
2. asks ShopForge for the best `ready_to_post` draft
3. auto-posts that draft through the official TikTok API

The growth post workflow:

1. accepts a mini-series folder
2. posts that folder's `posting_video.mp4`
3. uses its `caption.txt` and `hashtags.txt`

## Local API Server

Start the ShopForge API in this repo:

```bash
python shopforge_api.py
```

By default it listens on:

```text
http://127.0.0.1:8787
```

## Suggested Environment Variables

Set these in the shell where you run `shopforge_api.py`:

```text
SHOPFORGE_API_TOKEN=replace_me
OPENAI_API_KEY=your_openai_key
TIKTOK_ACCESS_TOKEN=your_tiktok_user_access_token
TIKTOK_PRIVACY_LEVEL=SELF_ONLY
TIKTOK_POST_MODE=draft
```

Set this in n8n as an environment variable for the workflow:

```text
SHOPFORGE_API_TOKEN=replace_me
```

## Import Steps

1. In n8n, import `shopforge_pipeline.json`
2. If you want scheduled posting too, import `shopforge_daily_scheduler.json`
3. If you want growth mini-series posting too, import `shopforge_growth_video_post.json`
4. Keep the HTTP Request nodes pointed at `http://127.0.0.1:8787`
5. If your ShopForge API is running on another machine, replace `127.0.0.1` with that host
6. Add `SHOPFORGE_API_TOKEN` to n8n if you enabled API auth
7. Activate the workflow when you are ready

## Webhook Payload

Send a `POST` request to the n8n webhook with JSON like:

```json
{
  "name": "TideHammer Braid Reel",
  "url": "https://example.com/tidehammer",
  "audience": "beginner bass anglers",
  "angle": "casting farther without bird nests",
  "category": "outdoor",
  "price": "$89",
  "key_benefit": "smoother casts",
  "pain_point": "bird nests and short casts",
  "proof": "Sealed bearings and braid-ready spool",
  "cta": "Tap the link and compare it for your setup.",
  "use_ai": true,
  "approve_now": false,
  "auto_post": false
}
```

## Notes

- `approve_now=false` means the workflow stops after draft creation
- `approve_now=true` and `auto_post=false` means it approves but does not publish
- `approve_now=true` and `auto_post=true` means it tries the official TikTok API flow
- Auto-post still depends on TikTok developer approval and a valid `TIKTOK_ACCESS_TOKEN`
- `post_mode=draft` is the safest first setup for TikTok
- The scheduler picks the highest-profit row currently marked `ready_to_post`
- Change the cron expression in `shopforge_daily_scheduler.json` if you want a different post time
- Growth mini-series posts can be sent by `growth_slug` like `beauty-trend-post-1` or by exact `output_dir`
