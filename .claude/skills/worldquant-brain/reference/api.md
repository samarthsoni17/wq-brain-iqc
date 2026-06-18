# BRAIN REST API — verified request/response shapes

Base URL: `https://api.worldquantbrain.com`. No official public spec exists; everything
below was validated live on 2026-06-17 with account SS82833. Prefer the `brain` toolkit
over raw calls — these shapes are documented so you can debug or extend it.

## Authentication
```
POST /authentication
Authorization: Basic base64(email:password)
→ 201
   body: {"user":{"id":"SS82833"}, "token":{"expiry":14400.0},
          "permissions":["BEFORE_AND_AFTER_PERFORMANCE_V2","TUTORIAL"]}
   Set-Cookie: t=<JWT>   ← carries auth on every subsequent request
```
- Token lasts ~4h (14400s). Re-POST to refresh.
- Use a persistent cookie jar / `requests.Session`. After 201, drop the Basic creds and
  rely on the cookie.
- A `401` with `WWW-Authenticate: persona …` means a biometric/2FA step is required —
  complete once in the browser.
- `permissions` reflects tier. This account is pre-Consultant (no prod-correlation access).

## Run a simulation
```
POST /simulations
{
  "type": "REGULAR",
  "settings": {
    "instrumentType":"EQUITY","region":"USA","universe":"TOP3000","delay":1,
    "decay":6,"neutralization":"SUBINDUSTRY","truncation":0.08,
    "pasteurization":"ON","unitHandling":"VERIFY","nanHandling":"OFF",
    "language":"FASTEXPR","visualization":false
  },
  "regular": "-ts_rank(ts_delta(close, 5), 22)"
}
→ 201, header  Location: https://api.worldquantbrain.com/simulations/{sim_id}
```

## Poll for completion
```
GET /simulations/{sim_id}
→ while running: body has no terminal status; header Retry-After: 5.0  (sleep that long)
→ when done:    {"status":"COMPLETE", "alpha":"{alpha_id}", "settings":{…}, …}
```
Honour `Retry-After`. Back off to a max ~20s. Give up after ~10 min per sim.

## Fetch alpha + metrics
```
GET /alphas/{alpha_id}
→ {
   "id","type","author","settings","regular",
   "grade":"INFERIOR|AVERAGE|GOOD|…", "stage":"IS", "status":"UNSUBMITTED",
   "is": {
      "sharpe":-0.98,"fitness":-0.61,"turnover":0.2325,"returns":-0.0913,
      "drawdown":0.49,"margin":-0.000785,"longCount":1568,"shortCount":1503,
      "checks":[
        {"name":"LOW_SHARPE","result":"FAIL","limit":1.25,"value":-0.98},
        {"name":"LOW_FITNESS","result":"FAIL","limit":1.0,"value":-0.61},
        {"name":"LOW_TURNOVER","result":"PASS","limit":0.01,"value":0.2325},
        {"name":"HIGH_TURNOVER","result":"PASS","limit":0.7,"value":0.2325},
        {"name":"CONCENTRATED_WEIGHT","result":"PASS"},
        {"name":"LOW_SUB_UNIVERSE_SHARPE","result":"FAIL","limit":-0.42,"value":-0.77},
        {"name":"SELF_CORRELATION","result":"PENDING"},
        {"name":"MATCHES_COMPETITION","result":"PASS","competitions":[…]}
      ]
   },
   "os":null,"train":…,"test":…,"prod":…,"competitions":…,"pyramids":…
}
```
The `checks` array is the authoritative submission gate. `SELF_CORRELATION` is `PENDING`
until computed (at submit / via the correlations endpoint).

## Correlations
```
GET /alphas/{alpha_id}/correlations/self  → 200  (your-own-alphas correlation)
GET /alphas/{alpha_id}/correlations/prod  → 403  (Consultant-gated; not available this tier)
```

## Catalogue
```
GET /operators
→ [ {name,category,scope,definition,description,documentation,level}, … ]  (67 here)

GET /data-sets?instrumentType=EQUITY&region=USA&delay=1&universe=TOP3000&limit=50&offset=0
→ {"count":21,"results":[{"id":"pv1","name":"Price Volume Data…","fieldCount":24}, …]}

GET /data-fields?instrumentType=EQUITY&region=USA&delay=1&universe=TOP3000&dataset.id=pv1&limit=50&offset=0
→ {"count":N,"results":[{"id","description","dataset","category","type","coverage",…}, …]}
   Only type=="MATRIX" fields are per-name and directly usable in expressions.
```

## Properties & submission
```
PATCH /alphas/{alpha_id}    {"name":…, "tags":[…], "color":…}     # annotate
POST  /alphas/{alpha_id}/submit                                    # human-approval step
```

## Practical limits
- Concurrency: keep ≤ ~3 simultaneous sims; the backend tolerates up to ~10 but be polite.
- Always honour `Retry-After`; never hot-loop a poll.
- No documented hard rate limit — treat 429/503 as "back off and retry".
- Verify automation is consistent with BRAIN's Terms of Service.
