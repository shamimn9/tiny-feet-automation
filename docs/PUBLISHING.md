# Publishing setup

## YouTube
Enable YouTube Data API v3 in Google Cloud, create an OAuth Desktop client, save its JSON as `client_secret.json` (never commit it), set `ENABLE_YOUTUBE=true` and initially `YOUTUBE_PRIVACY_STATUS=private`. Run the pipeline and complete OAuth in the browser. Review in YouTube Studio before making public. Docs: https://developers.google.com/youtube/v3/guides/uploading_a_video

## Instagram
Requires an eligible professional account, linked Page, Meta developer app/permissions and a publicly reachable video URL. Implement Reels container creation, processing status polling and publish. The adapter deliberately returns a setup message rather than pretending to publish. Docs: https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/content-publishing/

## TikTok
Requires developer app, Content Posting API, user authorization, scopes and (for public direct posting) app audit. Unaudited direct posts can be private-only. Implement init/upload/status flow only after approval. Docs: https://developers.tiktok.com/docs/en/content-posting-api-overview

Do not automate web logins or store account passwords. Tokens are secrets; do not commit them.
