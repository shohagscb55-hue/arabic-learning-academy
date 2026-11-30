# Subscriptions

**Off by default** (`SUBSCRIPTIONS_ENABLED=0`). While it is off every learner has every entitlement and the
site behaves exactly as before; the AI teacher keeps its free / premium tiers by role. Switching it on is an
owner decision: plans, prices, which courses are premium (`Course.is_free`), and payment providers.

## Pieces

| | |
|---|---|
| `Plan` | code, Bengali name, price (informational), currency, interval, entitlements, Google Play product id |
| `Subscription` | learner, plan, provider (`google_play`, `manual`), purchase token, status, period end, auto-renew, test flag |
| `PaymentEvent` | every provider notification, deduplicated by message id |
| entitlements | `premium_content` (lessons and exercises of non-free courses), `ai_plus` (premium AI allowance) |

Statuses `active`, `grace` and `canceled` keep access until the period ends; `on_hold`, `paused`,
`expired`, `pending` and `revoked` (refund) do not. Content roles and the `premium_student` role (e.g. a
scholarship granted by an admin) always have every entitlement. Admins can also add a manual subscription in
the Django admin.

When on and a learner lacks `premium_content`: lesson detail and answer checking return `403 premium_required`,
premium exercises are hidden, and the public lesson page shows only the title (`premium_locked: true`, no body).
Course outlines stay visible.

## Google Play Billing

1. Play Console: create the subscription products; put their ids in the plans (`google_play_product_id`).
2. Google Cloud: a service account with access to the Play Developer API, invited in the Play Console
   (financial data + orders). `GOOGLE_PLAY_SERVICE_ACCOUNT_FILE=/path/key.json`, `GOOGLE_PLAY_PACKAGE`.
3. The app starts a purchase with `obfuscatedAccountId` = the value from `GET /api/v1/subscriptions/me/`,
   then sends the token: `POST /api/v1/subscriptions/google-play/verify/ {purchase_token}`.
   The server reads the purchase from Google (`purchases.subscriptionsv2.get`), refuses tokens that belong to
   another account, stores the state and acknowledges new purchases (Google refunds unacknowledged purchases
   after three days).
4. Real-time developer notifications: a Pub/Sub topic in the Play Console and a push subscription to
   `https://<domain>/api/v1/subscriptions/google-play/rtdn/?token=<GOOGLE_PLAY_RTDN_TOKEN>`. Each
   notification makes the server re-read the purchase; duplicates are ignored; a revocation (refund) removes
   access at once; upgrades follow `linkedPurchaseToken`.

## Not done yet

- No plans or prices exist; nothing has been tested against a real Play Console (needs the developer
  account, products and a service account). Verified with tests that replay Google's documented responses.
- No purchase screen in the Android app (it needs the Play products and a billing library build), no web
  payments (the provider for Saudi riyal / Bangladeshi taka payments is an owner decision), no paywall pages
  on the website beyond the locked public lesson.
- Free-plan ElevenLabs audio is non-commercial: before charging money, move to a paid ElevenLabs plan or
  regenerate the audio (see docs/AI_AUDIO.md).
