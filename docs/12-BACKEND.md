# 12 — Backend Architecture (dịch ngược)

Nguồn: binary macOS Client/Host, Android dex, live probe `relay.remio.net/health`, security whitepaper, string resource.
Nguyên tắc: chỉ ghi cái **chứng minh được**, đánh dấu rõ cái suy luận.

---

## 1. Toàn cảnh: 6 thành phần backend

```
                        ┌──────────────────────────┐
                        │  Firebase (Google)       │
                        │  project: remio-ad0b1    │
                        │  · Auth (Google/Apple)   │
                        │  · Firestore             │
                        │  · Crashlytics           │
                        │  · Remote Config         │
                        │  · Installations / FCM   │
                        └───────────┬──────────────┘
                                    │
   ┌──────────────┐                 │              ┌────────────────┐
   │ relayd (Go)  │◄────────────────┴─────────────►│  Apps          │
   │ relay.remio  │   JWT verify + Firestore read  │  Host/Client   │
   │ .net:443/ws  │                                 └────────────────┘
   └──────┬───────┘
          │ TURN credentials
   ┌──────▼───────┐   ┌──────────────────┐   ┌────────────────┐
   │ coturn       │   │ telemetry.remio  │   │ sentry.remio   │
   │ (TURN relay) │   │ .net/v1/batch    │   │ .net/6         │
   └──────────────┘   └──────────────────┘   └────────────────┘
```

| Thành phần | Chứng minh | Vai trò |
|---|---|---|
| `relay.remio.net` | probe live, `/health` JSON tiếng Go | signaling WebSocket + TURN credential issuer |
| Firebase project `remio-ad0b1` | `GoogleService-Info.plist` | auth + Firestore + analytics |
| `telemetry.remio.net/v1/batch` | string trong cả 3 binary | batch telemetry riêng |
| `sentry.remio.net/6` | DSN `fb6aec9f9291a9c9ffa51d7da99476a4` | crash reporting self-hosted |
| `coturn` (suy luận) | `TurnServer{url,username,credential}` protocol | media relay khi P2P thất bại |
| `raw.githubusercontent.com/remioapp/releases/main/appcast.xml` | `SUFeedURL` | Sparkle update feed |

**Điểm quan trọng:** Remio **không tự viết auth, không tự viết database, không tự viết crash reporting**. Họ chỉ tự viết **một thứ**: signaling relay. Đó là quyết định kiến trúc lớn nhất, và nó đúng.

## 2. relayd — server Go

### Bằng chứng ngôn ngữ

```json
{
  "goroutine_count": 6768,
  "panics_recovered": 0,
  "uptime": "94h59m18.810550482s",
  "memory_mb": 119.7,
  "commit_failures": 0,
  "events_dropped": 1
}
```

- `goroutine_count` → Go.
- `panics_recovered` → `recover()` trong handler.
- `uptime` format `94h59m18.810550482s` → chính xác `time.Duration.String()`.
- `version: "3.2"` → server protocol version, tách khỏi app version.

### Tải thực tế

| Metric | Giá trị | Suy ra |
|---|---|---|
| `current_connections` | 3 375 | WebSocket đang mở |
| `onlineDevices` | 3 133 | device có ít nhất 1 socket alive |
| `totalDevices` | 5 314 | device đã từng kết nối trong cửa sổ |
| `rooms` | 3 063 | room signaling đang tồn tại |
| `subscribers` | 243 | peer đang subscribe presence |
| `total_connections` | 754 125 | tổng từ lúc khởi động (95h) |
| `memory_mb` | 119.7 | **35 KB / connection** |

35 KB/conn cực thấp — nghĩa là relay **không giữ state nặng**. Nó chuyển tiếp frame, không decode payload. Khớp với whitepaper: "the server cannot parse the relayed content - it is an encrypted binary blob".

Nhưng chờ đã — nếu server không parse được, tại sao nó trả lỗi FlatBuffers verifier? Câu trả lời: **nó verify, không parse**. FlatBuffers có verifier chạy được mà không cần schema đầy đủ. Đó chính xác là điều tôi quan sát được: lỗi `slice bounds out of range` là **verifier** fail, không phải decode business-logic fail.

Nghĩa là relay:
1. Nhận WebSocket binary frame.
2. Chạy FlatBuffers verifier (chống malformed/DoS).
3. Đọc **một field duy nhất**: routing key (roomId / peerId).
4. Chuyển tiếp nguyên byte cho peer đích.

Đây là thiết kế **dumb pipe có validate** — đúng và rẻ.

### Room model

```
rooms: 3 063   connections: 3 375   ratio 1.10
```

Nếu mỗi session = 2 peer trong 1 room, thì 3 063 room cần 6 126 conn. Nhưng chỉ có 3 375. Suy ra:

- Phần lớn room có **1 peer** (host đang chờ, client đã ngắt).
- Hoặc room giữ TTL sau khi peer rời.

Khớp với `CFG_CAPS_PENDING_SESSION`: room không bị xoá ngay, giữ để resume.

### Rate limit (từ whitepaper, khớp với reconnect config)

| Endpoint | Limit | Burst | Scope |
|---|---|---|---|
| HTTP | 100/min | 20 | IP |
| WS connect | 10/min | 3 | IP |
| Messages | 100/sec | 150 | connection |
| Room create | 5/min | 2 | device |

Đối chiếu: client config `maxAttempts: 15, baseDelay: 1.0, maxDelay: 4.0` → 15 lần trong ~30 s = 30 ws connect/phút, **vượt** giới hạn 10/phút. Nhưng backoff làm nó giãn ra: 1+2+3+4+4+4… → 15 lần mất 55 s. Vẫn cao hơn 10/phút nếu tính cửa sổ trượt.

Suy ra: **giới hạn 10/min áp dụng cho *kết nối mới*, không cho reconnect có resume token**. Hoặc IP limit có bucket riêng cho đã-authenticate. Đây là chi tiết cần verify nếu clone.

### TURN credential

Flow đã suy ra từ JNI:
```
Client → TurnCredentialsRequest  (JWT trong hello/welcome context)
Relay  → TurnCredentialsResponse { turnServers: [TurnServer{url,username,credential}] }
Client → ICE với credential đó
```

`turnCredentialsStale()` tồn tại → credential có **TTL** và phải refresh **trước khi** hết hạn, không đợi ICE fail. Đây là chi tiết vận hành quan trọng.

`diag::turnOutageReported` → họ track TURN outage như sự kiện riêng, nghĩa là đã từng bị.

Kiểu credential `{username, credential}` là **coturn REST API** (RFC 5766 long-term credential, `username = timestamp:userid`, `credential = base64(HMAC-SHA1(secret, username))`). Đây là chuẩn phổ biến nhất, gần như chắc chắn.

## 3. Firebase usage

### Auth

```
Google sign-in  : CLIENT_ID 1051565288152-h8j3uf9l0rk4ok98cte2184biv27nj2i
Apple sign-in   : có (string "client_android_auth_title_applesignfailed")
Firebase Auth   : idToken / refreshToken / accessToken (AppAuth + GTMAppAuth)
OIDC discovery  : .well-known/openid-configuration
```

Họ dùng **AppAuth** (chuẩn OAuth 2.0 cho native app) chứ không phải Firebase SDK thuần — nghĩa là flow là authorization code + PKCE, token lưu keychain.

`<%@: %p, accessToken: "%@", accessTokenExpirationDate: %@, ... refreshToken: "%@" ...>` — đây là `describe` của `OIDAuthState`, xác nhận AppAuth.

### Firestore

Collections đọc được (đếm string, không có schema):
```
users      (2)
devices    (456)   ← nhiều nhất, device list sync
presence   (19)
subscriptions (5)
feedback   (30)
```

`devices` xuất hiện 456 lần trong binary → đây là **tính năng nặng nhất** của backend. Device list sync across platforms.

Mô hình suy ra:
```
users/{uid}
  ├── devices: [...]           ← danh sách device của account
  └── ...
devices/{deviceId}
  ├── ownerUid
  ├── name, platform, lastSeen
  └── ...
subscriptions/{uid}
  └── { plan, expiry, provider }
```

Từ JNI host-core: `rosterJson`, `rosterFilterThreshold`, `trustViaAccount`, `recordAccountFacts`, `returnsViaAccount` — xác nhận có sync roster và "return via account" (device quay lại qua account thay vì pairing).

### Remote Config + Rollouts

```
FirebaseRemoteConfig, RolloutsState, RolloutAssignment,
FIRRolloutAssignment, FIRCLSRolloutsPersistenceManager,
_activeRolloutMetadata, _fetchedRolloutMetadata
```

Họ dùng **Firebase Remote Config + A/B rollout** để bật feature dần. Khớp với analytics event `session_start_with_rollout` — mỗi session gắn nhãn rollout đang active.

Nghĩa là: **feature flag là một phần của sản phẩm**, không phải add-on. Khi build clone, cần một hệ flag từ ngày đầu.

### Crashlytics + Sentry

Dùng **cả hai**:
- Crashlytics (Firebase) cho Android + iOS.
- Sentry self-hosted (`sentry.remio.net`) cho desktop + native crash.

`firebase_performance_instrumentation_enabled = false` trong Info.plist — họ tắt Performance, dùng telemetry riêng thay thế.

## 4. Telemetry pipeline

```
telemetry.remio.net/v1/batch
```

Batch endpoint, không phải per-event. Có `telemetryUploadInterval` trong diag settings.

### Hai đường telemetry

| Đường | Transport | Nội dung |
|---|---|---|
| Firebase Analytics | SDK → Google | screen view, funnel, retention |
| `telemetry.remio.net` | HTTP batch | kỹ thuật: session report, port map, path info |

Phân tách này đúng: số liệu **sản phẩm** đi Google, số liệu **kỹ thuật** đi server riêng. Không trộn.

### Event taxonomy (đọc được 40+ tên)

```
Lifecycle     first_open, app_opened, first_connection_started,
              connect_started, connect_failed, connection_failed,
              connection_attempts_succeeded/_failed,
              session_start, session_end, session_start_with_rollout,
              extended_session_ended, call_ended

Media         first_frame_received, frames_received, data_frame_sent,
              encoder_encode_failed, encoder_open_failed,
              decoder_failed, audio_failed, audio_sender_switch_failed,
              capture_failed, format_description_failed, add_track_failed

Data          datachannel_create_failed, channel_send_failed,
              config_message_parse_failed, clip_got_failed,
              clip_sent_failed, clipboard_failed,
              file_transfer_started, file_transfer_failed,
              document_received

Infra         auth_started, auth_failed, account_check_failed,
              account_sync_failed, account_delete_failed,
              device_auto_register_failed, auto_register_failed,
              device_store_write_failed, device_store_decode_failed,
              api_fetch_failed, feedback_submit_failed,
              force_update_check_failed
```

**Đọc được gì từ taxonomy này:**

1. `connection_attempts_succeeded` / `_failed` song song → họ đo **tỷ lệ thành công của từng attempt**, không chỉ tổng. Đây là lý do có `Attempt %1$@ of %2$@` trong UI.
2. `first_frame_received_to_decoded_ms` → họ đo riêng chặng **decode**, không chỉ end-to-end. Khớp với stats overlay "Latency breakdown".
3. `audio_sender_switch_failed` → có đường chuyển audio sender (giữa nhiều device?) và họ track fail.
4. `device_store_decode_failed` → device store có serialization riêng, có version migration.
5. `force_update_check_failed` → forced update là feature, và nó có thể fail.

## 5. Forced update — thiết kế version gate

```
minVersion
onForceUpdateRequired / _onForceUpdateRequired
hostUpdateRequired / updateRequired
client.misc.label.updateRequired      "Update Required"
client.stream.title.hostUpdateRequired "Your computer's Remio Host is out of date"
client.stream.remote.body.updateHost  "Update Remio Host on your Mac to use your microphone…"
client.clipboard.status.hostNeedsUpdate "Update Remio on %1$@ to send images"
client.gamepad.body.hostNeedsUpdate    "Update Remio Host to confirm gamepad support"
client.connection.body.portNeedsHostUpdate "…needs a Remio Host update to use your custom port."
```

**Đây là điểm thiết kế rất đáng copy:** version gate **theo tính năng**, không phải toàn bộ.

- Clipboard image cần Host ≥ X.
- Gamepad cần Host ≥ Y.
- Custom port cần Host ≥ Z.
- Mic/camera cần Host ≥ W.

Mỗi tính năng tự khai báo min version của peer. Nếu peer cũ, chỉ tính năng đó bị chặn, kèm thông điệp riêng. Không có "bạn phải update" chung chung.

Và có `blockForVersion()` ở tầng signaling khi protocol thực sự không tương thích — đó mới là hard block.

## 6. Payment

Từ string + spec:
```
App Store (iPhone, iPad, Mac, Apple TV, Vision Pro)  → StoreKit
Google Play (Android)                                 → Play Billing
Windows                                               → không mua được, kế thừa entitlement
```

`alert.alreadyLinked.title "Already used by another account"` → **entitlement gắn với Remio account**, không phải với device. Mua trên iOS, dùng trên Windows được.

```
benefit.* 14 mục = ranh giới free/pro
```

Cơ chế: purchase → Firebase Auth account → `subscriptions/{uid}` trong Firestore → mọi device đọc. Đây là lý do "Pro requires a free Remio account".

## 7. Điều chưa biết (cần RE thêm)

| Câu hỏi | Cách lấy |
|---|---|
| relayd có verify JWT ở mọi message hay chỉ lúc Hello? | capture frame, thử gửi không token |
| TURN server URL thật? | redeem credential sau khi pair thật, log `turnServers()` |
| Firestore security rules? | không thấy được từ client, cần test |
| Room TTL chính xác? | gửi CreateRoom rồi đo thời gian room biến mất khỏi `/health` |
| `subscribers: 243` có nghĩa presence theo room hay theo account? | thử SubscribePresence, đo delta |
| telemetry batch có schema cố định? | bắt HTTP request thật, decode body |
| relayd có sticky session? | mở 2 socket cùng device, xem cả hai nhận Welcome hay chỉ một |

## 8. Những gì cần build nếu clone

Thứ tự tối thiểu, không có gì thừa:

```
1. relayd (Go)
   ├── WS handler + rate limit
   ├── FlatBuffers verify + route theo roomId/peerId
   ├── room registry (create/join/leave, TTL, resume window)
   ├── presence hub (subscribe/batch/sign)
   ├── TURN credential issuer (coturn REST)
   └── /health + metrics

2. Auth
   └── dùng thẳng Firebase Auth (Google + Apple) — đừng tự viết

3. Device sync
   └── Firestore collection devices/{id} — dùng thẳng

4. Telemetry
   ├── Firebase Analytics (funnel, screen view)
   └── endpoint riêng cho session report / port map

5. Update
   ├── Sparkle (Mac) + appcast.xml trên GitHub raw
   ├── Win: installer + version manifest
   └── feature-level version gate (không chỉ app-level)

6. Flag
   └── Firebase Remote Config + rollout assignment
```

**Không cần build:** auth server, database, crash reporting, CDN, DDoS protection (Cloudflare đã làm), payment (App Store/Play lo).

Ước lượng: relayd MVP ~2–3 tuần (đã ghi trong `08-CLONE-BUILD-PLAN.md`). Phần còn lại chủ yếu là **tích hợp**, không phải viết.
