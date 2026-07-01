# ShopForge

ShopForge is a Python MVP for generating TikTok Shop affiliate video drafts.

Goal: one product in, one video package out.

## What It Does

The MVP asks for:

- Product name
- Product URL
- Target audience
- Selling angle
- Optional category, price, commission rate, traffic estimates, benefit, pain point, proof, and CTA

Then it creates:

- 3 hooks
- One 30-second TikTok script
- Caption
- Hashtags
- Combined package file
- Review checklist
- Profit score file
- Placeholder voiceover note
- Placeholder video build note
- `tracker.csv` row

Outputs are saved to:

```text
outputs/{product_slug}/
```

## Project Files

- `main.py` - runs the full MVP workflow
- `product_input.py` - collects and cleans product input
- `script_generator.py` - creates hooks and the draft TikTok script
- `captions.py` - creates captions and hashtags
- `voiceover.py` - stub for future TTS generation
- `video_builder.py` - stub for future FFmpeg video rendering
- `tracker.py` - creates and updates `tracker.csv`
- `config.py` - central settings and environment variables
- `requirements.txt` - dependencies

## Setup

Use Python 3.11 or newer.

```bash
python --version
python main.py
```

You can also run it without prompts:

```bash
python main.py --name "TideHammer Braid Reel" --url "https://example.com/tidehammer" --audience "beginner bass anglers" --angle "casting farther without bird nests"
```

With richer product details:

```bash
python main.py --name "TideHammer Braid Reel" --url "https://example.com/tidehammer" --audience "beginner bass anglers" --angle "casting farther without bird nests" --category "outdoor" --price "$89" --commission-rate "12%" --estimated-views "50000" --estimated-ctr "2.5%" --estimated-conversion-rate "3%" --key-benefit "smoother casts" --pain-point "bird nests and short casts" --proof "Sealed bearings and braid-ready spool" --cta "Tap the link and compare it for your setup."
```

## Batch Mode

Create a CSV with these headers:

```csv
name,url,audience,angle,category,price,commission_rate,estimated_views,estimated_ctr,estimated_conversion_rate,key_benefit,pain_point,proof,cta
TideHammer Braid Reel,https://example.com/tidehammer,beginner bass anglers,casting farther without bird nests,outdoor,$89,12%,50000,2.5%,3%,smoother casts,bird nests and short casts,Sealed bearings and braid-ready spool,Tap the link and compare it for your setup.
```

Then run:

```bash
python main.py --csv products.csv
```

## Review And Approval

Show draft status:

```bash
python main.py --status
```

Show a complete campaign view:

```bash
python main.py --campaign medicube-age-r-booster-pro
```

Store Canva design links:

```bash
python main.py --set-canva medicube-age-r-booster-pro --canva-edit-url "https://www.canva.com/d/..." --canva-view-url "https://www.canva.com/d/..."
```

Rank drafts by estimated profit:

```bash
python main.py --rank
```

Approve a draft by product slug:

```bash
python main.py --approve tidehammer-braid-reel
```

Approval updates the newest matching row in `tracker.csv` to `approved`.

Approve and try official TikTok API posting:

```bash
python main.py --approve tidehammer-braid-reel --auto-post
```

Auto-posting requires:

- `outputs/{product_slug}/final_video.mp4`
- `TIKTOK_ACCESS_TOKEN` with `video.publish`
- TikTok developer app approval for Content Posting API Direct Post

If any requirement is missing, ShopForge marks the draft `auto_post_blocked`.

Mark a draft as ready for manual TikTok upload:

```bash
python main.py --ready tidehammer-braid-reel
```

Show the best ready-to-post queue:

```bash
python main.py --queue
```

Build a 30-day follower growth system:

```bash
python main.py --growth-system
```

This creates:

```text
outputs/growth/growth_plan.txt
outputs/growth/hook_bank.txt
outputs/growth/content_calendar.csv
outputs/growth/daily_tracker.csv
```

Build a specific day of post-ready growth content:

```bash
python main.py --growth-day "Day 1"
```

This creates a folder like:

```text
outputs/growth/day_1/
  day_summary.txt
  post_1-...
  post_2-...
  post_3-...
```

Build a mini-series trend video from one growth post folder:

```bash
python main.py --build-trend-voiceover "outputs/growth/beauty-trend-post-1" --voice-provider auto
```

```bash
python main.py --build-trend-canva-brief "outputs/growth/beauty-trend-post-1"
```

```bash
python main.py --build-trend-video "outputs/growth/beauty-trend-post-1"
```

If you want stronger graphics from Canva, export one vertical PNG per page into:

```text
outputs/growth/beauty-trend-post-1/canva_frames/
```

Name them in order like:

```text
01.png
02.png
03.png
04.png
05.png
```

When enough Canva frame exports are present, ShopForge will use those images as the visual base for `posting_video.mp4` instead of the plain text card backgrounds.

Build a simple vertical MP4 for a draft:

Attach a real product image first:

```bash
python main.py --attach-image tidehammer-braid-reel --image "C:\path\to\product.jpg"
```

You can also attach an HTTPS image URL:

```bash
python main.py --attach-image tidehammer-braid-reel --image "https://example.com/product.jpg"
```

```bash
python main.py --build-voiceover tidehammer-braid-reel --voice-provider openai
```

```bash
python main.py --build-video tidehammer-braid-reel
```

This creates:

```text
outputs/tidehammer-braid-reel/voiceover.mp3
outputs/tidehammer-braid-reel/final_video.mp4
```

If you export a stronger version from Canva, place it in the same output folder as:

```text
outputs/{product_slug}/posting_video.mp4
```

ShopForge will prefer `posting_video.mp4` over `final_video.mp4` for ship sheets, campaign summaries, and official auto-posting.

Mark a manually uploaded TikTok as posted:

```bash
python main.py --mark-posted tidehammer-braid-reel --posted-url "https://www.tiktok.com/@shopforgefinds/video/123"
```

Update performance metrics:

```bash
python main.py --update-metrics tidehammer-braid-reel --views 1200 --clicks 35 --sales 2 --commission-earned "$8.40"
```

Example run:

```text
Product name: TideHammer Braid Reel
Product URL: https://example.com/tidehammer
Target audience: beginner bass anglers
Selling angle: casting farther without bird nests
```

ShopForge will create:

```text
outputs/tidehammer-braid-reel/
  hooks.txt
  script.txt
  caption.txt
  hashtags.txt
  package.txt
  profit_score.txt
  review_checklist.txt
  voiceover_stub.txt
  video_stub.txt
```

No API keys are required for the MVP.

By default, ShopForge uses the built-in template generator.

To use the OpenAI API, install dependencies and set your API key as an environment variable:

```bash
pip install -r requirements.txt
```

```bash
OPENAI_API_KEY=your_key_here
```

Then run with `--ai`:

```bash
python main.py --ai --name "TideHammer Braid Reel" --url "https://example.com/tidehammer" --audience "beginner bass anglers" --angle "casting farther without bird nests"
```

Optional environment variables:

```bash
OPENAI_MODEL=gpt-5.5-mini
OPENAI_TTS_MODEL=gpt-4o-mini-tts
OPENAI_TTS_VOICE=cedar
TIKTOK_HANDLE=@shopforgefinds
TIKTOK_ACCESS_TOKEN=your_tiktok_user_access_token
TIKTOK_PRIVACY_LEVEL=SELF_ONLY
TIKTOK_POST_MODE=draft
TIKTOK_DIRECT_INIT_URL=https://open.tiktokapis.com/v2/post/publish/video/init/
TIKTOK_DRAFT_INIT_URL=https://open.tiktokapis.com/v2/post/publish/inbox/video/init/
SHOPFORGE_API_HOST=127.0.0.1
SHOPFORGE_API_PORT=8787
SHOPFORGE_API_TOKEN=replace_me
TTS_API_KEY=your_future_tts_key_here
```

## n8n Automation

ShopForge now includes a small local JSON API so n8n can trigger the project cleanly.

Start the API:

```bash
python shopforge_api.py
```

Then import:

```text
n8n/shopforge_pipeline.json
n8n/shopforge_daily_scheduler.json
n8n/shopforge_growth_video_post.json
```

The included n8n flow can:

- create a draft
- approve it
- auto-post it to TikTok through the official API

ShopForge now defaults to TikTok `draft` upload mode first. Switch to `direct`
only when your TikTok app permissions and posting flow are ready.

The daily scheduler can:

- run every day at 7 AM
- pick the top `ready_to_post` draft
- auto-post it through the official TikTok API

The growth posting flow can:

- post mini-series folders from `outputs/growth/...`
- use each folder's `posting_video.mp4`, `caption.txt`, and `hashtags.txt`
- send `post_mode: "draft"` to upload a TikTok draft first

See `n8n/README.md` for the workflow payload and setup notes.

## Notes

ShopForge does not auto-post anything. It only creates draft files for review.
