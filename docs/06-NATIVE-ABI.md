# 06 — Native ABI & Engine Internals

## 1. Ba API surface

| Surface | Dùng ở đâu | Định nghĩa ở đâu |
|---|---|---|
| **JNI** (`Java_com_remio_stream_*`) | Android | `libremiostream.so` — 422 hàm |
| **C ABI** (`rs_*`) | Rust/C++ bridge, cross-module | trong static library, link vào binary |
| **Swift/C++ direct** | macOS/iOS | gọi trực tiếp, không qua C ABI |

## 2. JNI surface — 422 hàm

Từ `nm -D --defined-only libremiostream.so | grep Java_`:

| Class | Số hàm | Vai trò |
|---|---|---|
| `Native` | 164 | **toàn bộ tunable + helper tĩnh** |
| `ConnectorNative` | 84 | session lifecycle, signaling wrapper, media control |
| `EngineNative` | 80 | host + client engine, PeerConnection thao tác trực tiếp |
| `SignalingNative` | 68 | signaling state machine |
| `LanNative` | 24 | LAN discovery + pairing |
| `CableLink` | 2 | USB cable attach/detach |

### `Native` — 164 hàm tĩnh

Không phải runtime API — đây là **bảng điều khiển toàn bộ tham số** dưới dạng hàm trả giá trị. Ví dụ:

```java
static long   iceDisconnectedGraceMs()
static int    iceCandidatePoolSize()
static String[] iceStunServers()
static int    keyframeIntervalSec()
static long   keyframeRetryRungMs()
static int    maxFps() / minFps()
static long   p2pFloorKbps() / lanMaxKbps() / wanMinKbps() / wanMaxKbps()
static long   sharpRateBps() / int sharpBitsPerPixel()
static long   hostLatencyStaleAfterMs() / int hostLatencyTier()
static long   stallGateStallSeconds()
static long   leaveOnResumeWindowMs()
static int    sdpDefaultOpusFrameMs()
...
```

Chúng **trả hằng số biên dịch**, không đọc config. Mục đích: Kotlin/Java cần biết các giá trị này cho UI (hiển thị "keyframe 2s") và cho validation. Đây cũng là lý do ta đọc được nhiều thông tin đến vậy — chúng là `public static native`, đăng ký qua `RegisterNatives` hoặc export trực tiếp.

**Hệ quả cho clone:** nếu build bằng Kotlin/C++ tương tự, phải tách tunable ra khỏi engine thành một `Tuning` singleton có accessor — đừng hard-code rải rác.

### `ConnectorNative` — 84 hàm

Đây là **facade cho toàn bộ session phía client**:

```
Lifecycle
  create / destroy / connect / cancel / retry / phase / phaseName
Signaling
  startSignaling / stopSignaling / signalingState / isSignalingConnected
  transportOpened / transportClosed / transportFailed / transportReceived
  setAuthToken / versionBlocked / blockForVersion
  relayAuthenticated / relaySpeaksGuests / relaySpeaksPower / legacyRelay
  roomId / sessionKey / negotiationId / socketGen
Media
  setVideoSurface / setDecoderConfig / requestKeyframe
  setRemoteAudioMuted / setRemoteAudioVolume / setAudioChannels
  restartAudioOutput / pushMicrophonePcm / pushCameraFrame
  setCameraOn / setMicrophoneOn / hasAudioTrack / isVideoCodecH265
  answeredAudioChannels / decoderMemoryPlan / decoderMemoryRemember
Data
  sendOnDataChannel / channelIsOpen / channelBufferedAmount
Stats
  rttMs / statsNumbers / statsStrings / selectedPath / iceCandidateSummary
  verdictName / hostPeerId
Pairing / guests
  sendPairValidate / sendPairWithdraw / createGuestInvite / redeemGuestCode
  revokeGuestInvite / sendGuestStatus
Power
  sendPowerCommand / sendWakeRelay / requestTurnCredentials
  setTurnServers / turnCredentialsStale
Notes (feedback từ app vào engine)
  noteFrameRendered / noteDecoderRecovering / noteHostIdle
  noteHostCaptureFailed / noteHostCaptureRecovering
  noteInputAuthority / noteLanTrust / noteNetworkChanged
  notifyForeground / notifyNetworkAvailable / notifyNetworkLost / notifyWake
```

`note*` là pattern đáng chú ý: **app báo trạng thái vào engine**, không chỉ engine báo ra app. Ví dụ `noteFrameRendered` cho engine biết frame đã thực sự hiển thị (không chỉ decode xong) — cần cho latency measurement chính xác. `notifyForeground` để engine quyết định có chạy full rate hay tiết kiệm pin.

### `EngineNative` — 80 hàm

Thao tác **trực tiếp trên PeerConnection**, không qua Connector facade. Dùng cho host side và cho các case đặc biệt.

```
Client side
  clientCreate / clientDestroy / clientCreatePeerConnection
  clientSetRemoteOffer / clientAddIceCandidate / clientSetVideoSurface
  clientSendOnDataChannel / clientChannelIsOpen / clientChannelBufferedAmount
  clientRequestImmediateKeyframe
  clientIceState / clientIsConnected / clientSelectedPath
  clientRttMs / clientSetRttMs / clientPacketLossPercent / clientPacketsLost
  clientPacketsReceived / clientVideoFramesReceived / clientJitterMs
  clientJitterBufferDelayMs / clientNackCount / clientDropCount
  clientStatsNumbers / clientStatsStrings
  clientSetDirectOnly / clientSetRemoteAudioMuted / clientSetRemoteAudioVolume
  clientIsVideoCodecH265 / clientHasAudioTrack

Host side
  hostCreate / hostDestroy / hostCreatePeerConnection
  hostGenerateOffer / hostGenerateOffer2
  hostSetRemoteDescription / hostSetRemoteDescription2
  hostAddIceCandidate / hostAddIceCandidate2
  hostSendOnDataChannel / hostSendOnDataChannel2
  hostChannelIsOpen / hostChannelBufferedAmount
  hostSendVideoFrame / hostSendVideoFrameArray
  hostPushPcm / hostPushPcmBytes
  hostSetCapturing / hostSetResolution / hostSetVideoCodec
  hostSetAudioBitrateKbps / hostSetFrameRateCeiling
  hostUpdateVideoBitrateBounds / hostUpdateVideoBitrateLimit / hostSetClientDegradation
  hostRequestKeyframe / hostRestartIce
  hostSetPeerCaps / hostSetAuthorizationLease / hostSetPinnedUdpPort
  hostSetDirectOnly / hostSetDataOnly
  hostIsConnected / hostMediaFlowing / hostHasPeerConnection
  hostUpdateStatsSnapshot / hostCurrentNegotiationId / hostCurrentPcGeneration
  hostCreatePendingPeerConnection / hostHasPendingPeerConnection
  hostPromotePending / hostDropPending / hostPendingSessionKey
  hostCancelPendingDisconnectTimeout

Global
  setDiagnosticSink / setRouterPortMapping
```

**Hai điểm rất đáng chú ý:**

1. **`hostSetAuthorizationLease`** — host nhận một "lease" (thuê) quyền chạy session. Đây là cơ chế **revoke**: khi lease hết hạn hoặc bị thu hồi (host bị xoá khỏi account), session dừng. Cho phép kill session từ xa mà không cần kết nối tới máy.

2. **`hostCurrentPcGeneration`** — PeerConnection có generation counter, giống `socketGen` của signaling. Khi tạo PC mới, generation tăng, mọi callback từ PC cũ bị bỏ. Đây là cách xử lý đúng cho ICE restart: không destroy PC cũ ngay (mất media), mà tạo PC mới song song, promote khi sẵn sàng.

`hostCreatePendingPeerConnection` + `hostPromotePending` + `hostDropPending` = đúng pattern đó.

### `SignalingNative` — 68 hàm

Đã liệt kê đầy đủ trong `02-SIGNALING-PROTOCOL.md`.

### `LanNative` — 24 hàm

Đã liệt kê trong `05-PAIRING-AND-TRUST.md`.

## 3. C ABI — `rs_*`

Xuất hiện trong static lib, link vào binary. Hai nhóm:

### `rs_signaling_*`
```
rs_signaling_s              ← opaque handle
rs_signaling_transport      ← transport vtable
rs_signaling_callbacks      ← callback vtable
rs_sig_identity
rs_sig_peer_join
```

### `rs_engine_*` / `rs_host_*` / `rs_lan_*`
```
rs_engine_set_diagnostic_sink
rs_engine_start_cable_computer
rs_host_create
rs_host_s
rs_host_slot
rs_host_connector_create
rs_host_connector_end_all
rs_host_connector_hooks
rs_lan_host_create
rs_lan_client_create
rs_lan_client_look_up
rs_lan_client_pair
rs_lan_client_info
rs_lan_identity_create
rs_power_helper_candidate
rs_display_screen / rs_display_tile / rs_screen_rect
rs_guest_visit
rs_link_member
```

**`rs_` prefix = "remio stream"**, và kiểu `rs_signaling_s` theo convention C opaque struct (`typedef struct rs_signaling_s rs_signaling_t`). Đây là thiết kế **C ABI ổn định** để các tầng khác (Swift, Kotlin, Rust) link vào mà không phụ thuộc C++ ABI, vốn không ổn định giữa compiler version.

Điều này giải thích tại sao họ dùng `rs_` cho cross-module boundary và C++ trực tiếp trong cùng module.

## 4. Engine internal classes (from RTTI)

Đây là danh sách đầy đủ class có RTTI trong binary macOS Host, **đã lọc các class GLOBAL (anonymous namespace = implementation detail)**:

```
signaling::Session
signaling::Session::LocalRelay
signaling::LanRelay
engine::HostSession::Impl (với nested CameraSink)
engine::ClientSession::Impl
engine::HostScreens::Screen
engine::HostClient
engine::PlayoutBackend (abstract)
engine::ApplePlayoutBackend
engine::CallbackPlayoutBackend
engine::CVPixelBufferFrame
engine::VideoToolboxEncoder / Decoder (+ Factories)
engine::PassthroughVideoDecoder / Factory
engine::ExternalVideoEncoder / Factory
engine::ForwardingVideoEncoderFactory
engine::VideoToolboxEncoderFactory / DecoderFactory
engine::RemioAudioDeviceModule
engine::AppleNetworkMonitor / Factory
engine::AdapterFacts / AdapterFactsProvider
engine::PathPacingController / Factory
engine::GatedNetworkManager
engine::net::LanConnection
engine::net::LanPairingConnection
engine::cable::CableSocket / Factory
usblink::AoaHost / BytePipe
usblink::MacAoaHost / IOKitPipe
native::FieldTrials
```

Và các class anonymous (implementation detail, không nên copy kiến trúc):
```
PcObserver, DcObserver, ClientPcObserver::FirstPacket
CreateSdpObserver, SetSdpObserver
NoOpVideoSink, ForwardingVideoSink, InboundStatsObserver, OutboundStatsObserver
CameraTrackSource, PushVideoTrackSource, DummyVideoTrackSource
SizeOnlyFrameBuffer
ThreadTaskQueueFactory
IceTransportFactory
DataChannelObserverImpl
NoRelayBackupController / Factory
NoVideoEncoderFactory
PassthroughDecoderFactory
AppleNetworkMonitor (anonymous impl)
ServerConn, PairingConn, SocketStream (net)
CableSocketFactory
```

**Danh sách anonymous này quan trọng:** nó cho thấy họ dùng **pimpl / interface + anonymous implementation** xuyên suốt. Mọi thứ có thể thay thế được — `NoRelayBackupController` cho phép tắt relay backup, `NoVideoEncoderFactory` cho client build, `PassthroughDecoderFactory` cho Android. Đây là kiến trúc đáng copy.

## 5. FlatBuffers schema

`Remio::Signaling::TurnServer`, `PresenceEntry`, `SessionSlotDecl` — chỉ 3 symbol hiện trong nm vì chỉ 3 cái được dùng trong template instantiation có export.

Nhưng từ strings ta có 74 type `Remio_Signaling_*` và 128 type `Remio_DataChannel_*` và 103 type `Remio_Config_*`.

**Tổng 305 FlatBuffer table/struct/enum.** Đây là khối lượng schema lớn — clone sẽ cần viết lại `.fbs` tương đương.

### Cách lấy schema thật

Schema `.fbs` không có trong binary (được generate ra code, không embed). Nhưng có thể **tái tạo từ FlatBuffers reflection**:

1. FlatBuffers có thể build kèm `--reflect-types` và `--reflect-names`, sinh ra `reflection.fbs`-compatible schema table. Nếu Remio build với flag đó, schema nằm trong binary.
2. Kiểm tra: tìm `reflection` symbol hoặc `bfbs` (binary flatbuffer schema) trong binary.

```bash
strings -a "Remio Host" | grep -iE "reflection|bfbs|__flatbuffers_reflection"
```
(chưa chạy — nằm trong checklist)

Nếu không có, phải **decode thực nghiệm**: bắt frame thật, phân tích vtable.

## 6. Tunable — 268 key

Xem `notes/tunables.txt` cho danh sách đầy đủ. Nhóm theo chức năng:

| Nhóm | Ví dụ |
|---|---|
| ICE / path | `iceDisconnectedGraceMs`, `iceCandidatePoolSize`, `iceStunServers`, `icePathSettleSeconds`, `icePathDebounceTicks`, `classifyCandidateType` |
| Bitrate controller | `controllerMinKbps`, `controllerMaxKbps`, `controllerFloorPath`, `controllerP2pFloorKbps`, `controllerSeed`, `controllerProberArmed` |
| Governor (quality ladder) | `governorLadder`, `governorFps`, `governorMinPixelFraction`, `governorSmoothRung`, `governorStepAbove/Below` |
| Keyframe | `keyframeIntervalSec`, `keyframeRetryRungs`, `keyframeRetryRungMs`, `keyframeRetryVerdict` |
| Stall | `stallGateStallSeconds`, `stallTier1AfterS`, `stallTier2AfterS`, `stallWindowFps`, `stallCaptureAliveButIdle` |
| Port punch | `punchTag`, `minPinnablePort`, `fixedPortTag`, `p2pFloorCapKbps` |
| View session (multi-display) | `viewSessionAfterSessionMs`, `viewSessionHostServesViews`, `viewSessionLingerMs`, `viewSessionMaxTiles`, `viewSessionOpenDelayMs`, `viewSessionRetryAfterMs`, `viewSessionTileSize` |
| Slow gate | `slowGateCreate/Destroy/Reset/Showing/Update` |
| Slot (frame slot) | `slotCreate/Destroy/Pending/Presented/Put/Received/Replaced/Reset/Take` |
| Mailbox (lock-free) | `mailboxCreate/Destroy/Finished/HasWaiting/InFlight/Offer/Replaced/Reset` |
| Rate | `rateCreate/Destroy/Reset/Update`, `rateBitrateKbps`, `rateFps` |
| Stats timing | `avgCreate`, `avgDestroy`, `avgReset`, `avgUpdate` |
| Misc | `leaveOnResumeWindowMs`, `scrambleLogSecrets`, `policyVersion`, `sdpDefaultOpusFrameMs` |

`slot*` và `mailbox*` = **lock-free single-producer single-consumer** pattern cho frame handoff giữa capture thread và encode thread. `slotPut/slotTake/slotReplaced` là atomic exchange; `mailboxOffer/mailboxTake` là SPSC queue có coalesce.

`scrambleLogSecrets` là tunable! Nghĩa là log đã/không đã được scrub tuỳ flag. Đáng copy.

## 7. Cấu trúc data channel từ `kDataChannels`

```cpp
// symbol: remio::stream::kDataChannels — 16 entries, mỗi entry 32 byte
```

Data tại `__const` → file offset 44787272, mỗi entry 32 byte, pattern:
```
entry = { ptr(8) | ?(8), const char* label, ... }
```

Nhóm 3 field lặp: `{pointer, uint16 flags, uint16 pad, uint64 ?}` — suy ra `struct DataChannelSpec { const char* label; uint16_t id; bool reliable; bool ordered; }`.

Cần đọc chính xác trong checklist (`09`).

## 8. Bản đồ phụ thuộc

```
libremiostream.so (11.9 MB, Android)
├── libwebrtc (static, nhúng)
│   ├── BoringSSL (DTLS, TLS)
│   ├── libsrtp (SRTP)
│   ├── Opus (audio codec)
│   ├── libvpx (VP8/VP9 — có nhưng không dùng chính)
│   └── usrsctp (SCTP cho data channel)
├── FlatBuffers (signaling + data + config)
├── OpenSSL (gRPC dùng)
├── absl (Google base library)
└── code riêng remio

libremioclipboard.so (1.4 MB)
└── clipboard sync trên Android (đọc/ghi clipboard qua JNI)
```

Trên macOS, `Remio Host.app/Contents/Frameworks/` có: FirebaseAnalytics, FirebaseFirestoreInternal, GoogleAppMeasurement, GoogleAppMeasurementIdentitySupport, Sentry, Sparkle, absl, grpc, grpcpp, openssl_grpc. Nhưng mỗi framework chỉ ~52 KB → đây là **umbrella framework** (chỉ chứa headers + reference), code thật đã link vào binary chính (48 MB). Đây là kết quả của SPM/XCFramework build.

**Hệ quả:** muốn RE sâu hơn không thể chỉ extract framework — phải làm trên binary chính.
