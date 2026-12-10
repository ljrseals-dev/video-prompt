# Google Integrations: Dependencies, OAuth Consent and Data Handling

Status: integration foundation and deployment checklist. Google Cloud projects, OAuth clients,
verification, billing, legal policy publication, and live API operations are NOT configured
by this repository. No credentials are included. Google services are optional; the local
rendering pipeline remains usable without them.

## Supported integration families

| Feature | Python dependencies | Authentication | Default |
|---|---|---|---|
| Gemini Developer API | `google-genai` | API key in `GEMINI_API_KEY` | Off |
| Gemini on Vertex AI | `google-genai`, `google-cloud-aiplatform`, `google-auth` | Application Default Credentials (ADC), IAM | Off |
| YouTube Data API | `google-api-python-client`, `google-auth-oauthlib`, `google-auth-httplib2` | User OAuth 2.0 | Off |
| Google Drive API | same Google API/OAuth packages | User OAuth 2.0 | Off |
| Cloud Storage | `google-cloud-storage`, `google-auth` | ADC / IAM | Off |

Install by feature:

    pip install -e '.[gemini]'
    pip install -e '.[vertex]'
    pip install -e '.[youtube]'
    pip install -e '.[gdrive]'
    pip install -e '.[gcs]'
    pip install -e '.[google]'

Or install the optional set from the repository root:

    python -m pip install -r requirements-google.txt

These are minimum-version constraints, not a fully resolved lockfile. Validate a compatible
environment and generate a hash-pinned lock/constraints file for deployment. PyTorch must still
be installed separately for the target CPU/CUDA/ROCm platform.

## Consent gate in the application

The code exposes `pxl2000.google_consent`. Every provider adapter must call
`require_consent(feature_key)` before contacting Google or accessing user data. Consent is
disabled unless the corresponding local opt-in environment variable is explicitly true:

| Feature key | Local opt-in |
|---|---|
| `gemini_api` | `PXL_CONSENT_GEMINI_API=true` |
| `vertex_gemini` | `PXL_CONSENT_VERTEX_GEMINI=true` |
| `youtube_upload` | `PXL_CONSENT_YOUTUBE_UPLOAD=true` |
| `youtube_readonly` | `PXL_CONSENT_YOUTUBE_READONLY=true` |
| `drive_file` | `PXL_CONSENT_DRIVE_FILE=true` |
| `drive_metadata` | `PXL_CONSENT_DRIVE_METADATA=true` |
| `cloud_storage` | `PXL_CONSENT_CLOUD_STORAGE=true` |

This environment gate is an operator opt-in, not a substitute for the end-user Google OAuth
consent screen. Consent must be specific, informed, revocable and recorded for the actual user
and action. Do not infer consent from installation, login, a checkbox preselected by default,
or acceptance of unrelated terms. Ask again when introducing a materially new purpose/scope.

Example:

    from pxl2000.google_consent import require_consent
    require_consent("youtube_upload")  # raises until explicit opt-in is configured

## Google Cloud project setup

1. Create or select a Google Cloud project controlled by the deploying organization.
2. Enable only the APIs used: Vertex AI API, YouTube Data API v3, Drive API and/or Cloud Storage.
3. Configure billing where the selected service requires it. Vertex AI and Cloud Storage usage
   can incur charges; set budgets, quotas and alerts before production.
4. For Gemini Developer API, create an API key in Google AI Studio, restrict it as supported,
   and store it in a secret manager or process environment. Never put it in source control,
   logs, prompt files, generated sidecars or client-visible JavaScript.
5. For Vertex AI and Cloud Storage, prefer workload identity / attached service accounts or
   user ADC. Grant only the minimum IAM roles on the target project, bucket or resource.
   Avoid downloaded service-account keys where workload identity is available.
6. For YouTube and Drive user data, configure an OAuth consent screen and an OAuth client
   matching the application type. Keep client secrets and refresh tokens server-side or in
   OS credential storage. Never accept Google passwords directly.

## OAuth consent screen and verification checklist

Before external users authorize the application:

- Choose Internal only when the app is genuinely restricted to one Google Workspace
  organization; otherwise configure External.
- Provide the app name, support email, developer contact, logo if used, application home page,
  public privacy policy and terms of service URLs. Use domains the publisher owns and verify
  authorized domains as required.
- Set Publishing status deliberately. Testing mode may require test-user allowlisting and can
  impose user/token limits; it is not a public launch state.
- Declare every scope in the Cloud Console and request only the scopes actually needed at the
  moment the feature is used.
- Complete brand verification and sensitive/restricted scope verification when required.
  Supply scope-by-scope justification, a working demonstration, and any requested evidence.
- Restricted-scope use may trigger an independent security assessment, particularly when
  restricted data is stored or transmitted by a server.
- Re-submit verification when scope use changes. Monitor Google policy updates and review
  status; approval is Google’s decision, not something this code can grant.

### Recommended narrow scopes

- YouTube upload: `https://www.googleapis.com/auth/youtube.upload`. Request only when the user
  invokes upload. Do not request broad YouTube account management scope for upload-only.
- YouTube read-only: `https://www.googleapis.com/auth/youtube.readonly` only for an implemented
  channel/account read feature.
- Drive file selection: `https://www.googleapis.com/auth/drive.file` for files created by the
  app or explicitly opened/shared with it. Prefer Google Picker for user-selected files.
- Drive metadata: `https://www.googleapis.com/auth/drive.metadata.readonly` only when a
  metadata listing feature genuinely needs it; review its sensitivity classification before
  deployment. Do not add broad `drive` or `drive.readonly` scopes by default.
- Cloud Storage: use ADC/IAM with bucket-scoped permissions. The library's OAuth scope is not
  a replacement for IAM. Prefer bucket-specific roles and avoid project-wide owner/editor.
- Vertex AI: `cloud-platform` is broad; constrain the service identity with least-privilege IAM
  and project boundaries. Do not use end-user Drive scopes for model calls.

Scope classifications and verification requirements can change. Confirm the current status in
Google Cloud Console and the official scope directory before submission.

## Service-specific behavior and safeguards

### Gemini Developer API
- Use the current `google-genai` SDK and a dedicated API key.
- Show a clear disclosure before sending a prompt, storyboard, image, audio or video to Google.
- Send only the selected content; strip unrelated local paths, secrets and private metadata.
- Display model, region/service, cost/usage warning and output provenance where available.
- Gemini API key authentication is not OAuth user-data consent. Obtain product-level consent
  for sending user content and provide a way to disable the integration.

### Vertex AI
- Use `google-genai` for Gemini platform features; use `google-cloud-aiplatform` for supported
  Vertex platform workflows that require that SDK.
- Authenticate with ADC/workload identity and IAM. Record project and region configuration.
- Disclose that prompts/assets are sent to Google Cloud and identify the configured project.
- Apply quotas, budget alerts, logging controls, retention controls and region requirements.

### YouTube Data API
- Public metadata reads may use an API key; private account access and uploads require OAuth.
- Upload uses only the `youtube.upload` scope and a user-initiated action.
- Show the destination channel, title, description, visibility (private/unlisted/public) and
  final confirmation immediately before upload. Never auto-publish from render completion.
- Use resumable uploads, retry transient errors safely, and show the resulting video URL/ID.
- Respect YouTube API Services Developer Policies, quota limits, attribution and user-data rules.

### Google Drive
- Use `drive.file` and a picker/explicit file selection instead of broad Drive access.
- Show the exact file(s), direction (import/export), and destination before each transfer.
- Do not index or crawl the user's entire Drive. Do not reuse imported files for model training
  or unrelated purposes.
- Offer disconnect/revoke and local cache deletion controls.

### Google Cloud Storage
- Require an explicit configured bucket and object prefix; no implicit bucket discovery.
- Use bucket-scoped IAM and ADC. Display object names and transfer direction before writes.
- Do not make buckets public by default. Use uniform bucket-level access and public access
  prevention unless the operator deliberately configures otherwise.
- Apply lifecycle/retention and encryption settings appropriate to the deployment.

## Data handling and user-facing disclosures

Before the first cloud operation, show:
1. Which Google service and Google Cloud project/account will receive the request.
2. What data is sent or accessed (prompt, selected media, output, metadata, account data).
3. The purpose and the specific action (generate, import, export, upload, list).
4. Whether data may be retained by Google under the applicable service terms and account tier.
5. Any expected billable usage or quota impact.
6. The requested scopes/permissions and how to revoke them.
7. A separate confirmation for public YouTube publishing or overwriting/deleting cloud objects.

Do not claim that Google never retains or uses data; terms differ by product, account tier and
configuration. Link to the applicable Google product terms and data-use disclosures in the UI.
Default behavior should be local-only. Never silently fall back from local inference to cloud.

## Token, secret and log handling

- Never commit OAuth client secrets, API keys, service-account JSON, access tokens or refresh
  tokens. Add credential paths to local ignore rules and keep them outside output directories.
- Store refresh tokens in OS keychain/secret manager or encrypted server-side storage; restrict
  file permissions if a local file is unavoidable.
- Never log authorization headers, tokens, client secrets, prompt bodies, file contents or
  private channel/Drive metadata.
- Support disconnect: revoke tokens where possible, delete local credentials/cache and stop
  scheduled jobs. Explain that Google-side copies and legal retention are governed by Google.
- Rotate compromised credentials immediately; review access grants in the Google Account
  security page and Cloud IAM.

## Privacy policy and terms content to publish

The following is a publication checklist/template, not legal advice or a claim that a policy
already exists. Replace bracketed fields, have counsel review it, host it on a domain you own,
and ensure the live product matches it.

### Google API data-use disclosure template

PXL Director is an optional video-planning and production application. Google integrations are
disabled by default. If you enable a Google integration, the application accesses only the
Google data and files needed for the feature you select and the permissions you grant.

Depending on the enabled feature, data may include prompts and selected media sent to Gemini
or Vertex AI; selected Drive files and file metadata; YouTube channel information and videos
you explicitly choose to upload; and Cloud Storage objects in a configured bucket. We use this
data only to provide the requested generation, import, export, or publishing operation. We do
not sell Google user data, use it for advertising, or use it to train generalized models.

The application does not request Google account passwords. OAuth tokens are used to call the
Google APIs you authorize. Tokens are protected using [describe actual storage controls].
You can disconnect an integration and revoke its access in your Google Account permissions.
Local cached copies can be removed using [describe actual deletion control]. Data retained by
Google is subject to the applicable Google product terms and your account configuration.

Contact: [publisher legal name and support email].
Effective date: [date]. Privacy policy URL: [owned-domain URL].

IMPORTANT: The statements above are proposed commitments. Publish them only after verifying
that the shipped implementation, vendors, logs, backups, model training behavior, retention,
and deletion controls actually satisfy them. In particular, do not publish a "not used for
training" promise until the exact Google service, account tier and contractual terms have been
confirmed.

### Terms of service checklist
- Publisher legal identity, contact details, jurisdiction and effective date.
- Eligibility, account security and user responsibility for rights to uploaded content.
- Google service dependency, third-party terms, availability, quotas and charges.
- User authorization, revocation, acceptable use and prohibited unlawful content.
- Ownership/licensing of input media and generated output, with platform-specific caveats.
- No guarantee of model accuracy, copyright clearance, platform acceptance or uninterrupted
  service; appropriate warranty/liability provisions reviewed by counsel.
- Termination, data export/deletion, dispute resolution and policy-change notice.

## Release gate

Do not advertise Google integration as production-ready until:
- provider adapters exist and call the consent gate;
- OAuth flows, redirect URI validation, CSRF/state and PKCE where applicable are tested;
- tokens are encrypted and revocation/deletion are implemented;
- privacy policy and terms are published on verified owned domains;
- scope review and Google verification are complete where required;
- data flow, retention, deletion, security, quota and billing tests pass;
- YouTube uploads require final per-video confirmation;
- no secret or personal data leaks into logs, sidecars, prompts or CI artifacts.

## Official Google references

- Gemini API setup and SDK: https://ai.google.dev/gemini-api/docs/get-started
- Google Gen AI library guidance: https://docs.cloud.google.com/gemini/platform/models/start/libraries
- Vertex AI Python SDK: https://docs.cloud.google.com/python/docs/reference/aiplatform/latest
- YouTube authorization: https://developers.google.com/youtube/data/guides/authentication
- YouTube upload: https://developers.google.com/youtube/data/guides/uploading_a_video
- YouTube API developer policies: https://developers.google.com/youtube/terms/developer-policies
- Drive scope selection: https://developers.google.com/workspace/drive/api/guides/api-specific-auth
- OAuth verification overview: https://developers.google.com/identity/protocols/oauth2/production-readiness/overview
- Sensitive scope verification: https://developers.google.com/identity/protocols/oauth2/production-readiness/sensitive-scope-verification
- Restricted scope verification: https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification
- Cloud Storage authentication: https://cloud.google.com/storage/docs/authentication
