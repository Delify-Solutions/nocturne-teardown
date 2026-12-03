# 01 — Kiến trúc

## 1. Mô hình tổng thể

Remio là **two-role WebRTC system**, không phải client-server.

```
HOST (máy bị điều khiển)                    CLIENT (máy điều khiển)
├── Remio Host.app                          ├── Remio.app / Remio Client.apk
│   ├── HostScreens (multi-display)         │   ├── ClientSession
│   ├── HostSession (per-peer)              │   ├── RemoteDisplay
│   ├── capture: ScreenCaptureKit           │   ├── decode: VideoToolbox
│   ├── encode: VideoToolbox / NVENC        │   ├── render: Metal
│   ├── input injection                     │   └── input capture
│   └── signaling Session                   │
└── LAN listener (_remio._tcp)              └── LAN browser
```

**Không có server trung tâm xử lý media.** `relay.remio.net` chỉ làm hai việc:
1. **Signaling relay** (WebSocket) — chuyển tiếp SDP/ICE giữa hai peer.
2. **TURN relay** — chỉ khi P2P thất bại, và chỉ chuyển byte đã mã hoá.

## 2. Process model

### macOS Host — 3 process

Từ `Library/LaunchAgents` + `LaunchDaemons`:

| Process | Label | Quyền | Vai trò |
|---|---|---|---|
| `Remio Host` | `com.remio.server.supervisor` | user Aqua | UI, capture, encode, session |
| `RemioHostHelper` | `com.remio.server.helper` | **root daemon** | privileged ops qua Mach service |
| `RemioCamera` | `com.remio.server.camera.systemextension` | system ext | camera passthrough |

Helper daemon có caller requirement chặt:

```
LIDLESS_CALLER_REQUIREMENT = identifier "com.remio.server"
    and anchor apple generic
    and certificate leaf[subject.OU] = "7LK5U3KGAC"
```

Nghĩa là **chỉ binary do team Remio ký (Team ID `7LK5U3KGAC`) mới gọi được helper**. Đây là mô hình đúng để chống privilege escalation, và cũng là thứ một clone nên copy nguyên.

Audio driver là HAL plugin:
```
/Library/Audio/Plug-Ins/HAL/RemioAudio.driver   ← từ Contents/Library/Audio/RemioAudio.driver
```
Cài bởi `postinstall`, verify code signature với cùng team ID, rồi `killall coreaudiod`.

### Linux Host — systemd, 8 unit

Từ `data/usr/lib/systemd/`:

| Unit | Vai trò |
|---|---|
| `remio-host-signin.service` | Host chạy ở **sign-in screen**, user `remio`, `--sign-in-screen` |
| `remio-desktop@<uid>.service` | **Private desktop** ẩn của từng account (X server riêng) |
| `remio-desktop-keeper.service` | giữ private desktop sống khi account không đăng nhập |
| `remio-desktop-request.{service,path}` | kích hoạt theo path `/run/remio-desktop` |
| `remio-kms-helper.{socket,service}` | **cái duy nhất có quyền** — đưa dma-buf scanout framebuffer |
| `remio-host.service` (user) | host trong session người dùng |

`remio-kms-helper` bị sandbox cực chặt:
```ini
CapabilityBoundingSet=CAP_SYS_ADMIN
DevicePolicy=closed
DeviceAllow=char-drm rw
PrivateNetwork=yes
RestrictAddressFamilies=AF_UNIX
ProtectSystem=strict
ProtectHome=yes
```
Chỉ `CAP_SYS_ADMIN` để lấy DRM framebuffer handle, không network, không file, không DRM master. Socket `/run/remio/kms.sock` mode 0666 nhưng "connection is not a permission" — helper tự hỏi logind mỗi request.

Input injection không cần root nhờ udev rule:
```
KERNEL=="uinput", GROUP="input", MODE="0660"
KERNEL=="uhid",   GROUP="input", MODE="0660"   ← cho virtual DualShock 4
```

### Android Host — root via ADB

`com.remio.host.server.Server` chạy qua `app_process`, test thấy trong dex:
```
7 app_process / com.remio.host.server.Server mode=mirror
%Remio%
```
Đây là lý do Android Host phải bật **Wireless debugging** — nó dùng ADB shell để chạy process có quyền `shell` (đọc screen, inject input qua `input` command), không cần root thật.

## 3. Thành phần engine (namespace `remio::stream`)

Từ RTTI trong binary macOS Host (59 class, đã lọc GLOBAL):

```
remio::stream::engine
├── HostSession::Impl          — một session cho một peer
│   ├── CameraSink             — nhận frame từ camera
│   ├── createFactory()        — PeerConnectionFactory
│   ├── createTracks()         — video/audio track
│   ├── createOffer()
│   ├── setupDataChannels()    — mở đúng bộ channel đã pre-negotiate
│   └── startRtpStatsPoller()  — poll RTP stats mỗi tick
├── HostScreens                — quản nhiều screen/display
│   ├── openOn(OpenedScreen&, PeerJoin&)
│   ├── closeIfIdle(uid)
│   ├── onPeerJoined / onPeerLeft
│   └── endAll(EndCause, optional<RejectNotice>)
├── ClientSession::Impl        — phía client (trong binary client)
├── HostClient                 — abstraction một peer đang kết nối
├── signaling::Session         — signaling state machine
│   ├── createRoom / handleDrop / sendOffer / sendAnswer
│   ├── armHeartbeat / armWatchdog / armAckCheck / armPing
│   ├── setIdentity(DeviceIdentity)
│   ├── setSleeping(bool)
│   └── blockForVersion()
├── signaling::LanRelay        — relay qua LAN (không qua internet)
├── signaling::Session::LocalRelay
├── net::LanConnection         — LAN transport
├── net::LanPairingConnection
├── net::ServerConn / PairingConn / SocketStream
├── net::NearbyQuestion        — Bonjour query
├── net::LanIdentity
├── net::MdnsResponder::advertise
├── cable::Hub / CableSocket    — USB link (Android AOA)
├── punch::kTag                — UDP hole punching
├── PortPunchRun::drive(PathClass, ...)
├── PathPacingController       — điều tiết theo path
├── TailnetSwitch              — chọn route (LAN/WAN/relay)
├── GatedNetworkManager
├── AppleNetworkMonitor
└── diag
    ├── turnOutageReported
    ├── portMapGatewaySetByApp
    └── routerPortMappingSwitch
```

### Encoder/decoder pluggable

```
ExternalVideoEncoder / ExternalVideoEncoderFactory    ← cho Windows/Android encoder ngoài
VideoToolboxEncoder  / VideoToolboxEncoderFactory
VideoToolboxDecoder  / VideoToolboxDecoderFactory
PassthroughVideoDecoder / PassthroughDecoderFactory
ForwardingVideoEncoderFactory
DummyVideoTrackSource      ← khi không capture
PushVideoTrackSource       ← push frame từ ngoài vào
SizeOnlyFrameBuffer        ← tối ưu: chỉ cần biết kích thước
CVPixelBufferFrame         ← zero-copy iOS/macOS
ApplePlayoutBackend / CallbackPlayoutBackend / PlayoutBackend
RemioAudioDeviceModule     ← ADM tuỳ biến, hỗ trợ multi-channel Opus
```

Có `RemioAudioDeviceModule` riêng nghĩa là họ thay ADM mặc định của libwebrtc — cần thiết để hỗ trợ **multi-channel Opus** (`kMultiOpus51` = 5.1, `kMultiOpus71` = 7.1), thứ libwebrtc không có sẵn.

## 4. File transfer engine — namespace riêng

```
remio::filetransfer
├── IFileStore / DirectoryFileStore
├── IFileSource / IReadableFile / IWritableFile
├── StagedFile
├── ITransferClock / ITransferPolicy
├── ITransferChannel
├── FileTransferEngine
│   ├── send(vector<string>)
│   ├── schedulePump(TransferID, deadline)
│   ├── scheduleTick()
│   ├── cancelQueued()
│   ├── sessionDidEnd()
│   └── updatePeerName()
└── TransferEvent
```

Đây là **separate engine trên data channel**, không phải kéo thả file của OS. Có clock riêng, policy riêng, và state machine riêng (`TransferPhase`: Negotiating → Queued → Active → Finalizing → Completed/Failed/Suspended, từ Android models).

Lỗi được phân loại rõ (từ `TransferFailure`):
```
CorruptOnArrival, FileNameRejected, FileUnreadable, PeerUnresponsive,
ReceiveRequiresUpgrade, ReceiverBusy, ReceiverCannotSave,
ReceiverOutOfSpace, RelayTransferRequiresUpgrade
```
Hai lỗi cuối cho thấy **file transfer bị giới hạn bởi gói Pro** khi đi qua relay — đây là monetization gate nằm trong protocol, không phải UI.

## 5. Signaling server

Từ `/health` live:
```json
{
  "commit_failures": 0,
  "current_connections": 3375,
  "eventlog_state": "ok",
  "events_dropped": 1,
  "goroutine_count": 6768,
  "memory_mb": 119.7,
  "onlineDevices": 3133,
  "panics_recovered": 0,
  "rooms": 3063,
  "status": "ok",
  "subscribers": 243,
  "totalDevices": 5314,
  "total_connections": 754125,
  "uptime": "94h59m18.810550482s",
  "uptime_seconds": 341958,
  "version": "3.2"
}
```

Suy ra:
- Viết bằng **Go** (`goroutine_count`, `panics_recovered`, thời gian dạng `94h59m18.81…s` = `time.Duration.String()`).
- **1 WebSocket connection / device**, không phải / session — 3375 conn nhưng 3063 room, gần 1:1.
- `subscribers: 243` = số peer đang subscribe presence (device list realtime).
- `events_dropped: 1` — có event log ring buffer, drop khi đầy.
- Tỷ lệ room/device ≈ 0.58 → phần lớn device online không trong session.

Version `3.2` là server protocol version, không phải app version. Client có `CFG_VERSION_RECHECK` để check lại khi bị block.

## 6. Đường đi một frame video

```
[Host]
  ScreenCaptureKit  →  CMSampleBuffer (IOSurface, zero-copy)
    ↓
  CVPixelBufferFrame (wrap, không copy)
    ↓
  VideoToolboxEncoder (H.265 hardware, 4:4:4 nếu bật)
    ↓
  RTP packetize (libwebrtc)
    ↓
  PacedSender — pacing theo PathPacingController
    ↓
  SRTP encrypt (AES-128-CM)
    ↓
  UDP hoặc TURN

[Client]
  SRTP decrypt
    ↓
  Jitter buffer (min playout delay = 0, "WebRTC-ForcePlayoutDelay/min_ms:0,max_ms:0")
    ↓
  NACK nếu mất gói còn kịp  (Remio-NackGiveUp/floor_ms:200,rtt_mult:3)
    ↓
  VideoToolboxDecoder
    ↓
  CVPixelBufferFrame → Metal render (latest-frame-wins)
```

**Không có frame buffer queue.** Triết lý ghi trong spec: "zero buffering, skip lost frames, render the latest frame only". Cấu hình chứng minh:
```
WebRTC-ForcePlayoutDelay/min_ms:0,max_ms:0        ← tắt playout delay hoàn toàn
WebRTC-JitterEstimatorConfig/num_stddev_delay_clamp:0.2
WebRTC-Pacer-FastRetransmissions
WebRTC-SpsPpsIdrIsH264Keyframe/Enabled
Remio-NackGiveUp/floor_ms:200,rtt_mult:3          ← bỏ NACK sau 200ms hoặc 3×RTT
```

`kMaxDataSizeBytes`, `nan` — không liên quan.

## 7. Tại sao dùng H.265 primary

- H.265 cho cùng chất lượng ở ~50% bitrate so với H.264 → quan trọng cho 6K@120.
- Hardware decode có mặt trên mọi thiết bị đích (Apple silicon, Snapdragon, Intel Gen9+).
- `WebRTC-H265-QualityScaling` field trial — họ bật quality scaling riêng cho H.265.
- H.264 fallback cho thiết bị cũ; `isVideoCodecH265()` là một hàm public trong JNI.

Chroma: 4:4:4 chỉ khi host là Apple silicon hoặc Windows NVIDIA/Intel mới, client là Mac/Windows/iPhone/iPad. Mọi cặp khác 4:2:0.

## 8. Điểm khác biệt so với WebRTC vanilla

| Khác biệt | Bằng chứng |
|---|---|
| Multi-channel Opus (5.1/7.1) | `kMultiOpus51`, `kMultiOpus71`, `RemioAudioDeviceModule` |
| Pre-negotiated data channels | log literal "all channels are pre-negotiated" |
| Signaling dùng FlatBuffers, không JSON | schema `Remio::Signaling::*` |
| SDP nén (deflate) tuỳ chọn | `CFG_CAPS_DEFLATE`, `signaling_sdp_inflate_failed` |
| ACK layer trên signaling | `CFG_CAPS_ACKS`, `AckMessage`, `AckState`, `armAckCheck` |
| Session resume sau mất socket | `CFG_CAPS_PENDING_SESSION`, `PendingGuest`, "resume window" |
| Multi-active (nhiều client cùng lúc) | `CFG_CAPS_MULTI_ACTIVE` |
| ICE restart ladder tự động | `CFG_CAPS_ICE_RESTART`, `hostRestartIce`, "ICE-restart ladder keeps its clock" |
| Port punch (UDP hole punch riêng) | `punch::kTag`, `PortPunchRun`, `remio-punch` |
| Router port mapping tuỳ chọn | `routerPortMappingSwitch`, `portMapGatewaySetByApp`, `maybeOpenPinhole` |
| USB link (Android AOA) | `usblink::AoaHost`, `cable::Hub` |
| Tailnet routing | `TailnetSwitch`, `TailnetRoute` |
