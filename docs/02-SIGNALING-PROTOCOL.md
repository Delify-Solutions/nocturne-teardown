# 02 — Signaling Protocol

## 1. Transport

```
wss://relay.remio.net/ws
port 443, TLS 1.3
```

Từ `remio-client-defaults.json`:
```json
"signaling": {
  "host": "relay.remio.net",
  "port": 443,
  "useTLS": true,
  "path": "/ws",
  "connectionTimeout": 10.0,
  "pingInterval": 30.0,
  "pongDeadline": 90.0
}
```

Server trả về khi handshake hợp lệ:
```
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Server: cloudflare
```
Header CORS cho thấy origin `*`, cho phép `Authorization`, `Content-Type`, `X-Requested-With`.

**Không có subprotocol nào được yêu cầu** (`Sec-WebSocket-Protocol` không xuất hiện trong handshake). Nghĩa là protocol version được thoả thuận trong frame đầu tiên, không phải HTTP header.

## 2. Framing

Mỗi WebSocket **binary frame** = **một FlatBuffers message**, root type `Remio::Signaling::SignalingMessage`.

Bằng chứng: gửi một text frame JSON vào relay, nó trả lỗi:
```
"malformed FlatBuffers message: runtime error: slice bounds out of range [...]"
"Failed to decode FlatBuffers message"
```

Đây là **bằng chứng thực nghiệm**, không phải suy đoán từ strings. Server Go dùng thư viện FlatBuffers Go (`google/flatbuffers/go`), decode root table rồi dispatch theo `MessageType`.

### Cấu trúc một message

FlatBuffer table `SignalingMessage` — các field đọc được từ symbol data section:

```
Remio_Signaling_SignalingMessage
├── type      : MessageType (union discriminant)
├── msgId     : string    (dùng cho ACK)
├── ...union payload (một trong 40 message types bên dưới)
└── sig?      (chỉ với message cần relay auth)
```

Union payload — 40+ type:

```
Remio_Signaling_MessagePayload  (union)
├── HelloMessage
├── WelcomeMessage
├── CreateRoomMessage
├── RoomCreatedMessage
├── JoinRoomMessage
├── RoomJoinedMessage
├── LeaveRoomMessage
├── PeerLeftMessage
├── PeerSocketLostMessage
├── OfferMessage
├── AnswerMessage
├── IceCandidateMessage
├── IceRestartRequestMessage
├── ActiveChangedMessage
├── ConnectionRejectedMessage
├── TakenOverMessage (sendTakenOver)
├── HeartbeatMessage
├── PingMessage
├── PongMessage
├── PresenceSubscribeMessage
├── PresenceUnsubscribeMessage
├── PresenceUpdateMessage
├── PresenceBatchMessage
├── PairValidateMessage
├── PairConfirmMessage
├── PairRevokeMessage
├── PairWithdrawMessage
├── PairWithdrawResultMessage
├── GuestInviteMessage
├── GuestRedeemMessage
├── GuestStatusMessage
├── PowerCommandMessage
├── PowerResultMessage
├── WakeRelayMessage
├── WakeRelayResultMessage
├── TurnCredentialsRequestMessage
├── TurnCredentialsResponseMessage
├── TokenRefreshMessage
├── LeaseRenewMessage
├── DeviceKeyRotateMessage
├── HostHealthRelayMessage
├── SessionReportMessage
├── StatusMessage
├── ErrorMessage
└── AckMessage
```

### Các enum phụ trợ

```cpp
Remio_Signaling_MessageType       // discriminant của union
Remio_Signaling_ErrorCode
Remio_Signaling_PeerRole
Remio_Signaling_SlotState
Remio_Signaling_JoinIntent
Remio_Signaling_PresenceStatus
Remio_Signaling_HostLeftReason
Remio_Signaling_ReadinessLevel
Remio_Signaling_ReadinessReason
Remio_Signaling_PowerAction
Remio_Signaling_PowerActionBits
Remio_Signaling_PowerOutcome
Remio_Signaling_GuestOutcome
Remio_Signaling_GuestPermissionBits
Remio_Signaling_AckState
Remio_Signaling_SecondDisplayState
Remio_Signaling_PairWithdrawOutcome
Remio_Signaling_ProtocolCaps
```

Các struct:

```cpp
Remio_Signaling_TurnServer         { url, username, credential }
Remio_Signaling_PresenceEntry      { deviceId, status, ... }
Remio_Signaling_SessionSlotDecl    { slot, peerId, ... }
Remio_Signaling_PeerInfo
Remio_Signaling_PeerCapabilities
Remio_Signaling_HostDisplayInfo
Remio_Signaling_IceCandidate       { candidate, sdpMid, sdpMLineIndex, ... }
Remio_Signaling_SessionDescription { type, sdp }
Remio_Signaling_ControlScreen
Remio_Signaling_DeviceKeyRotateMessage
```

FlatBuffers field name thấy trong binary data section: `Expiry`, `Nonce`, `Signature`, `Slot`, `Version`, `capabilities`, `caps`, `expiry`, `issuedAt`, `nonce`, `peerID`, `peerId`, `presence`, `relayUid`, `roomId`, `roomid`, `signature`, `slot`, `slots`, `turnServers`, `version`.

`Signature` + `issuedAt` + `expiry` + `nonce` trên `SessionSlotDecl` và `PresenceEntry` = **server ký các struct này** để chống giả mạo presence/slot. Đây là chi tiết quan trọng: client không tin presence entry do peer khác gửi thẳng, nó tin chữ ký của relay.

## 3. Capability negotiation

Đây là phần chính xác nhất đọc được — **chỉ số mảng** của `configDefaults(int)[D]`, không phải giá trị:

| Index | Capability | Ý nghĩa |
|---|---|---|
| 0 | `CFG_CONNECTION_TIMEOUT` | timeout kết nối (giây) |
| 1 | `CFG_PING_INTERVAL` | interval ping signaling |
| 2 | `CFG_PONG_DEADLINE` | deadline chờ pong |
| 3 | `CFG_AUTO_RECONNECT` | có tự reconnect không |
| 4 | `CFG_MAX_RECONNECT_ATTEMPTS` | số lần thử tối đa |
| 5 | `CFG_RECONNECT_BASE_DELAY` | delay cơ sở (backoff) |
| 6 | `CFG_RECONNECT_MAX_DELAY` | delay tối đa |
| 7 | `CFG_HEARTBEAT_INTERVAL` | interval heartbeat application-level |
| 8 | `CFG_ROOM_CONFIRM_TIMEOUT` | timeout chờ RoomCreated |
| 9 | `CFG_ROOM_CONFIRM_RETRIES` | số lần retry room confirm |
| 10 | `CFG_PAIRING_TIMEOUT` | timeout pairing |
| 11 | `CFG_VERSION_RECHECK` | interval check lại version khi bị block |
| **12** | `CFG_CAPS_HELLO` | **bit** — hỗ trợ Hello frame |
| **13** | `CFG_CAPS_ACKS` | **bit** — hỗ trợ ACK layer |
| **14** | `CFG_CAPS_DEFLATE` | **bit** — hỗ trợ nén SDP |
| **15** | `CFG_CAPS_ICE_RESTART` | **bit** — hỗ trợ ICE restart |
| **16** | `CFG_CAPS_PENDING_SESSION` | **bit** — hỗ trợ session resume |
| **17** | `CFG_CAPS_MULTI_ACTIVE` | **bit** — nhiều client cùng active |
| **18** | `CFG_CAPS_REJECTION_CODES` | **bit** — có error code chi tiết khi reject |
| 19 | `CFG_COUNT` | số phần tử |

Lưu ý quan trọng: **12–18 là bit, không phải slot giá trị liên tiếp**. Cấu trúc thực tế là:
- `[0..11]` → `double[]` giá trị cấu hình (timeout, delay, count).
- `[12..18]` → bit field của `ProtocolCaps` (mỗi index là 1 bit).
- `[19]` → sentinel `CFG_COUNT`.

Vì `configDefaults` trả `double[]`, capability được mã hoá thành double 0.0 / 1.0 — thô nhưng hiệu quả, và giải thích tại sao `protoCaps` được truyền dưới dạng `[D` (double array) trong `create()`.

### Handshake version gate

```
Hello → Welcome  (nếu relay chấp nhận)
Hello → Error{version_blocked} → blockForVersion()
```

Client có:
```java
boolean versionBlocked(long h)          // JNI
void    blockForVersion(long h)         // JNI, chặn cho tới khi hết hạn
int     state(long h)                   // 0..n state machine
long    socketGen(long h)               // generation counter của socket
```

`socketGen` rất quan trọng: mỗi socket có generation riêng, message mang generation để loại frame đến từ socket cũ. Log literal xác nhận:
```
welcomed (socket_gen ...)
waits for the relay's Welcome
socket(s) in a row that never welcomed
kept for the next welcomed socket (resume window ...)
```

## 4. Session resume / pending window

Ba khái niệm riêng biệt:

| Khái niệm | Cơ chế | Bằng chứng |
|---|---|---|
| **Socket resume** | socket mới, `socketGen` tăng, `Welcome` mới, state khôi phục | "resume window", "kept for the next welcomed socket" |
| **Pending session** | host giữ session slot khi client mất kết nối tạm | `CFG_CAPS_PENDING_SESSION`, `PendingGuest`, `hostCreatePendingPeerConnection`, `hostPromotePending`, `hostDropPending` |
| **Ack layer** | mỗi message có `msgId`, ACK xác nhận đã áp dụng | `CFG_CAPS_ACKS`, `AckMessage`, `AckState`, `armAckCheck`, `reportApplied` |

JNI surface cho resume:
```java
boolean isSessionResume(long h)
boolean hostHasPendingPeerConnection(long h)
boolean hostPromotePending(long h)
boolean hostDropPending(long h)
boolean hostCancelPendingDisconnectTimeout(long h)
long    hostPendingSessionKey(long h)
boolean shouldRestartPendingOnResume(long h)
boolean shouldStartPendingSession(long h)
```

## 5. ICE restart ladder

Đây là cơ chế đáng copy nhất. Log literal trong binary:

```
a pair presumed writable, not a recovery:
    the ICE-restart ladder keeps its clock
ms left for ICE to come back
ICE falls back to the other networks
back to the pair media rides on
```

Cấu hình:
```json
"iceDisconnectGrace": 2.0,
"networkRestoreDebounce": 2.0,
"networkLossDebounce": 2.0,
"networkHealthRetry": 3.0,
"postReconnectDiagnostic": 3.0
```

State: `PathClass` (LAN / WAN / relay) + `PathPacingController` + `PathPacingControllerFactory`. Mỗi path có prober riêng (`proberCreate`, `proberEnable`, `proberTargetKbps`, `proberEvaluationDelayTicks`).

Mục tiêu: khi media đang chạy tốt trên path A mà path B xuất hiện (ví dụ chuyển từ WAN sang LAN), **không** nhảy ngay — chạy prober trên B, chỉ switch khi B chứng minh tốt hơn. Đây là thứ vanilla WebRTC không có.

## 6. TURN credentials

Flow:
```
Client                        Relay                       TURN server
  │ TurnCredentialsRequest ────►│
  │                             │ (xác thực JWT, cấp cred)
  │◄──── TurnCredentialsResponse│
  │   { url, username, credential, expiry }
  │
  │ ICE với TURN credentials
```

JNI:
```java
boolean requestTurnCredentials(long h)
boolean turnCredentialsStale(long h)
String[][] turnServers(long h)     // [n][3] = {url, username, credential}
```

Có `turnCredentialsStale()` nghĩa là credential có TTL và phải renew trước khi hết hạn, không đợi ICE fail. Đây là chi tiết quan trọng: TURN credential hết hạn giữa session = mất relay = mất kết nối, nên phải refresh sớm.

Log: `diag::turnOutageReported` — họ track TURN outage như một sự kiện diagnostics riêng.

## 7. Presence (device list realtime)

```
PresenceSubscribeMessage   { deviceIds[] }
PresenceBatchMessage       { entries[] }     ← trả lời subscribe
PresenceUpdateMessage      { entry }         ← push khi thay đổi
PresenceUnsubscribeMessage { deviceIds[], bool }
```

JNI:
```java
boolean subscribePresence(long h, String[] deviceIds)
boolean unsubscribePresence(long h, String[] deviceIds, boolean z)
void    setPresenceEnabled(long h, boolean z)
void    setPresenceRoom(long h, String roomId)
```

`PresenceEntry` có `Signature` + `Nonce` + `Expiry` → **relay ký presence**, client verify. Nếu không, một peer có thể giả presence của device khác để lừa client kết nối.

Server health cho thấy `subscribers: 243` — nghĩa là presence là opt-in theo room, không phải global broadcast.

## 8. Rate limiting (từ whitepaper, khớp với thực tế)

| Endpoint | Limit | Burst | Scope |
|---|---|---|---|
| HTTP requests | 100/min | 20 | per IP |
| WebSocket connect | 10/min | 3 | per IP |
| Messages | 100/sec | 150 | per connection |
| Room creation | 5/min | 2 | per device |

Điều này giải thích tại sao reconnect phải có backoff: 10 ws connect/phút per IP nghĩa là nếu reconnect liều sẽ bị chặn. `maxAttempts: 15, baseDelay: 1.0, maxDelay: 4.0` nằm đúng trong ngưỡng đó.

## 9. Điều chưa xác định được (cần RE sâu hơn)

Đây là những thứ tài liệu này **không** khẳng định, để tránh clone sai:

1. **Số thứ tự `MessageType`** — union discriminant value. Đọc được *tên* nhưng chưa đọc được *số*. Cần đọc FlatBuffers vtable hoặc dump `MessageType` enum từ RTTI data.
2. **Bit layout của `ProtocolCaps`** — biết index 12..18 nhưng chưa biết bit number trong `uint32`.
3. **Field offset trong mỗi FlatBuffer table** — cần schema `.fbs` hoặc decode thực nghiệm.
4. **Format `RoomCreated` / `RoomJoined`** — có `SessionSlotDecl[]` nhưng chưa rõ slot có ý nghĩa gì (có thể multi-display hoặc multi-peer).
5. **Nội dung `SessionReportMessage`** — có telemetry session, chưa decode.
6. **`TokenRefreshMessage` vs JWT 24h** — refresh theo lịch hay theo yêu cầu?

Cách lấy: xem `09-REA-CHECKLIST.md`.
