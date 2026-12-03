# 03 — Media Pipeline

## 1. Ba giai đoạn

```
CAPTURE  →  ENCODE  →  TRANSPORT  →  DECODE  →  RENDER
```

Remio dùng libwebrtc cho `TRANSPORT` (RTP/RTCP/SRTP/pacing/FEC). Bốn giai đoạn còn lại là code riêng.

---

## 2. Capture

### macOS — ScreenCaptureKit

```
SCShareableContent      (lấy danh sách display/window)
SCContentFilter         (chọn cái gì capture)
SCStream                (stream)
```
Đếm trong binary Host: `SCStream` ×25, `SCShareableContent` ×19, `ScreenCaptureKit` ×14, `SCContentFilter` ×2.

Fallback khi ScreenCaptureKit không dùng được:
```
Using CGDisplay (reliable in headless mode)
```
Nghĩa là có đường `CGDisplayStream`/`CGDisplayCreateImage` cho headless Mac (Mac mini không màn hình).

**Virtual display** — điểm khác biệt lớn: khi client yêu cầu độ phân giải mà host không có màn hình phù hợp, host tạo **virtual display** đúng kích thước client:

```
Remio_Config_VirtualDisplayCreateRequest
Remio_Config_VirtualDisplayUpdateRequest
Remio_Config_VirtualDisplayRemoveRequest
Remio_Config_VirtualDisplayIssue
VirtualDisplayConfiguration
VirtualDisplayCapabilities
VirtualDisplayCoexistProbe     ← kiểm tra có chạy song song được không
```
Cấu hình từ Android models:
```
VirtualDisplayPreset  { Standard, Custom, Dynamic }
DisplayResolutionPolicy
DisplayPlacement
DisplayAspect
```
Loại display: `Remio_Config_DisplayKind` — physical / virtual / tile.

Điều này cho phép Mac mini không màn hình vẫn stream desktop đúng tỷ lệ client. Đây là thứ **khó clone nhất trên Windows** (Windows cần IddCx driver hoặc `DXGI` trên virtual adapter).

### Windows — DXGI Desktop Duplication
```
IDXGIOutputDuplication::AcquireNextFrame
```
Hardware encoder chọn tự động:
- NVIDIA → NVENC
- AMD → AMF
- Intel → Quick Sync (QSV)

Windows Host là native Win32 (không .NET), nên có thể inject vào cửa sổ elevated mà không cần Windows Authentication — điều mà nhiều tool khác không làm được.

### Linux — PipeWire + KMS dma-buf

Hai đường:

| Đường | Cơ chế | Quyền |
|---|---|---|
| Session user | PipeWire screencast portal | user |
| Sign-in screen / private desktop | `remio-kms-helper` → dma-buf scanout fb | `CAP_SYS_ADMIN` |

Helper KHÔNG capture — nó chỉ **hand off dma-buf handle** của scanout framebuffer. Toàn bộ encode xảy ra ở process host không privilege.

```
/run/remio/kms.sock   (SOCK_SEQPACKET, mode 0666)
```
"Anyone may connect; the helper decides per request, against logind at that moment, who may see the screen. A connection is not a permission." — comment trong unit file.

Encoder Linux: VAAPI (`vaapi` ×9, `VAAPI` ×12 trong strings). Có fallback phần mềm? Không thấy x264/x265 — nghĩa là **Linux host yêu cầu GPU VAAPI**, khớp với spec: "VAAPI-capable GPU for hardware encoding".

---

## 3. Encode

### Pluggable encoder layer

```
remio::stream::engine
├── ExternalVideoEncoder           ← encoder ngoài (Windows Media Foundation, Android MediaCodec)
├── ExternalVideoEncoderFactory
├── VideoToolboxEncoder            ← macOS/iOS
├── VideoToolboxEncoderFactory
├── ForwardingVideoEncoderFactory  ← wrap/decorate
├── NoVideoEncoderFactory          ← client-only build
├── PassthroughVideoDecoder       ← Android: decode do MediaCodec làm, passthrough
├── PassthroughDecoderFactory
└── DummyVideoTrackSource         ← không capture, chỉ giữ track
```

Cấu trúc này cho phép cùng một engine chạy cả host lẫn client: host dùng encoder, client dùng decoder, và `NoVideoEncoderFactory` loại bỏ encoder khỏi build client.

### Tham số encode (từ `Native()` tunables)

```
sharpBitsPerPixel        ← target bits/pixel cho "sharp" mode
sharpRateBps             ← bitrate cho sharp mode
defaultEncodePixelCeiling
encodeDimensions  / encodePixels
encoderTargetBps
rateBitrateKbps  / rateFps
governorLadder           ← ladder các bậc chất lượng
governorFps  / governorMinPixelFraction  / governorScale
governorSmoothRung  / governorStepBelow  / governorStepAbove
keyframeIntervalSec
keyframeRetryRungs  / keyframeRetryRungMs  / keyframeRetryVerdict
maxFps  / minFps
defaultFps = 60
```

`governorLadder` + `governorSmoothRung` = **quality ladder tự động**, tương tự cơ chế degradation của WebRTC nhưng riêng. `keyframeRetryRungs` = retry request keyframe theo bậc (nếu 1 lần không được thì escalate).

### Quality preset (từ client defaults)

```json
"qualityPreset": "latency",
"qualityPresets": {
  "latency": { "degradationPreference": "maintainFramerate" },
  "balance": { "degradationPreference": "balanced" },
  "quality": { "degradationPreference": "maintainResolution" }
}
```
Ba preset map thẳng vào WebRTC `degradationPreference`. Đơn giản và đúng.

### Codec & bitrate

```json
"video": {
  "maxBitrateKbps": 100000,      // 100 Mbps
  "minBitrateKbps": 1000,        // 1 Mbps
  "maxFPS": 60,
  "autoDetectFPS": true,
  "videoCodec": "h265",
  "enableRTX": true,             // RTX = retransmission
  "enableFEC": false,            // FEC TẮT
  "enableNACK": true,            // NACK BẬT
  "keyFrameInterval": 2          // giây
}
```

Chọn `enableNACK=true, enableFEC=false` là quyết định quan trọng: FEC tốn bandwidth liên tục, NACK chỉ tốn khi mất gói. Với LAN/localhost, NACK thắng. Với WAN mất gói nhiều (di động), FEC thường tốt hơn — Remio chọn NACK + `keyframeRetry` thay vì FEC, khác nhiều tool khác.

### Field trials thực tế

Đây là cấu hình libwebrtc mà Remio ship (đọc nguyên văn từ binary):

```
WebRTC-ForcePlayoutDelay/min_ms:0,max_ms:0/
WebRTC-Bwe-MinAllocAsLowerBound/Enabled/
WebRTC-Audio-Sync/Disabled/
WebRTC-Pacer-FastRetransmissions/Enabled/
WebRTC-Pacer-Margin/Enabled/
WebRTC-SpsPpsIdrIsH264Keyframe/Enabled/
WebRTC-Video-MinimumPlayoutDelay/min_ms:0/
WebRTC-JitterEstimatorConfig/num_stddev_delay_clamp:0.2,num_stddev_delay_outlier:0.5,num_stddev_size_outlier:0.5/
WebRTC-Bwe-InjectedCongestionController/Enabled/
Remio-NackGiveUp/floor_ms:200,rtt_mult:3/
WebRTC-ProbingScreenshareBwe/1.0,300,80,40,-60,3/
WebRTC-Bwe-ProbingConfiguration/skip_if_est_larger_than_fraction_of_max:0.9,probe_max_allocation_without_alr:false/
WebRTC-SendBufferSizeBytes/4194304/
```

Diễn giải từng cái:

| Trial | Tác dụng | Vì sao cho remote desktop |
|---|---|---|
| `ForcePlayoutDelay min:0,max:0` | tắt hoàn toàn playout delay | giảm latency; mất frame thì thôi |
| `Video-MinimumPlayoutDelay min:0` | floor = 0 | không có sàn, không đợi |
| `Audio-Sync Disabled` | tắt A/V sync | video ưu tiên, audio trễ hơn chút cũng được |
| `Bwe-MinAllocAsLowerBound` | dùng min alloc làm sàn | tránh BWE tụt về 0 |
| `Pacer-FastRetransmissions` | retransmit ngay lập tức | NACK sống nhờ pacing nhanh |
| `Pacer-Margin` | có margin | tránh gửi dồn gây burst loss |
| `SpsPpsIdrIsH264Keyframe` | coi SPS+PPS+IDR là 1 keyframe | keyframe detection chính xác |
| `JitterEstimatorConfig` clamp 0.2 | outlier clamp chặt | mạng LAN ít jitter, clamp chặt ổn định hơn |
| `Bwe-InjectedCongestionController` | inject congestion controller | có thể họ dùng controller riêng |
| `Remio-NackGiveUp floor:200 rtt_mult:3` | **bỏ NACK sau 200ms hoặc 3×RTT** | nếu gói không về kịp, xin keyframe thay vì đợi |
| `ProbingScreenshareBwe 1.0,300,80,40,-60,3` | probing riêng cho screencast | screenshare traffic pattern khác video call |
| `SendBufferSizeBytes 4MB` | buffer UDP 4 MB | chịu được burst @ 100 Mbps |

`Remio-NackGiveUp` là trial **tự thêm** — tiền tố `Remio-` chứng minh họ patch libwebrtc.

---

## 4. Transport

### ICE configuration

```json
"ice": {
  "stunServers": [
    "stun:stun.cloudflare.com:3478",
    "stun:stun.l.google.com:19302"
  ],
  "candidatePoolSize": 2,
  "tcpCandidatePolicy": "disabled",
  "transportPolicy": "all",
  "enableDSCP": true
}
```

- **TCP candidates disabled** — chỉ UDP. TURN TCP không dùng.
- `enableDSCP: true` — đánh dấu DSCP để router ưu tiên. Hiếm tool nào làm.
- `candidatePoolSize: 2` — chỉ gather 2 candidate, giữ signaling gọn.

### Port punch (riêng của Remio)

```
remio::stream::engine::punch::kTag          ← tag nhận dạng packet punch
remio::stream::engine::PortPunchRun::drive(PathClass, …)
remio-punch                                  ← dấu trong log/diag
minPinnablePort
fixedPortTag  /  hostSetPinnedUdpPort
```
Đây là **UDP hole punching riêng**, chạy song song/trước ICE, để tạo đường xuyên NAT mà không cần TURN. `kTag` = magic bytes để phân biệt packet punch với traffic khác trên cùng port.

### Router port mapping (opt-in)

```
routerPortMappingSwitch        ← global flag
portMapGatewaySetByApp         ← app set gateway
maybeOpenPinhole()             ← mở pinhole qua UPnP/NAT-PMP/PCP
platformPinholeOpener()
PortMapResult  /  Mapping
routerPortMappingSwitch
```
Mặc định tắt (`portMapGatewaySetByApp` cho thấy chỉ bật khi app set). Log `portMap` trong session report.

### PathClass & TailnetSwitch

```
PathClass  = LAN | WAN | Relay
TailnetSwitch           ← chọn route
TailnetRoute
PathPacingController(Factory)
GatedNetworkManager
AppleNetworkMonitor(Factory)
```
Mỗi path có băng thông, RTT, loss riêng. `PathPacingController` điều tiết theo path. `AppleNetworkMonitor` theo dõi thay đổi interface (Wi-Fi ↔ Ethernet ↔ 5G).

---

## 5. Decode & Render

### macOS/iOS
```
VideoToolboxDecoder / VideoToolboxDecoderFactory
CVPixelBufferFrame          ← zero-copy wrap
DecodedFrameSink
VideoBridgeCoordinator      (Swift, từ symbol `RemioStreaming.VideoBridgeCoordinator`)
```
`VideoBridgeCoordinator` theo dõi `lastReportedSize`, `sizeChangeCount`, `attachTimestamp` — tức là nó phát hiện **kích thước frame thay đổi** để resize view. Đây là chi tiết cho hiệu ứng "the picture no longer waits" trong changelog 4.0.

### Android
```
PassthroughVideoDecoder / PassthroughDecoderFactory
remio-mediacodec-out
MediaCodec surface
```
Passthrough = engine không decode, nó chuyển encoded frame cho `MediaCodec` qua Surface, và nhận lại `CVPixelBuffer`-tương đương. Lý do: MediaCodec hardware decode nhanh hơn mọi software decoder trong NDK.

`decoderMemoryPlan` / `decoderMemoryRemember` trong JNI = Android allocator bị giới hạn, phải nhớ đã cấp bao nhiêu byte cho decoder.

### Render
- Metal (Apple), D3D11 (Windows), OpenGL ES (Android).
- Chính sách: **latest-frame-wins**, không queue. Nếu frame mới đến khi frame cũ chưa render xong, frame cũ bị bỏ.
- `remio-still` data channel = still image (khi màn hình không đổi, gửi ảnh tĩnh thay vì video).

### Stall detection (rất riêng)

```
captureAliveButIdle            ← capture chạy nhưng không có frame
captureTargetLooksMisbound     ← capture nhầm cửa sổ
stallGateStallSeconds
stallTier1AfterS / stallTier2AfterS
stallWindowFps
stallCaptureAliveButIdle
stallCaptureTargetLooksMisbound
stallGateCreate/Destroy/Level/Reset/Tick
```
Đây là **stall state machine 2 tầng**: sau `T1` giây không có frame thì cảnh báo, sau `T2` thì escalate (restart capture / xin keyframe / báo client). `captureTargetLooksMisbound` là heuristic phát hiện capture đang bám sai cửa sổ — thứ chỉ có khi bạn ship cho hàng nghìn user thật.

---

## 6. Audio

```json
"audio": {
  "enabled": true,
  "volume": 1.0,
  "bitrate": 128,
  "channels": "stereo",
  "sampleRate": 48000,
  "enableDTX": true,
  "codec": "opus",
  "opusComplexity": 8,
  "opusFrameDuration": "10ms"
}
```

WebRTC mặc định dùng **20 ms** Opus frame. Remio dùng **10 ms** → latency thấp hơn 10 ms, đổi lại overhead cao hơn. Đây là lựa chọn hợp lý cho remote desktop.

`enableDTX` (Discontinuous Transmission) = khi im lặng thì gửi gần như không gì. Đúng cho audio màn hình (phần lớn thời gian không có tiếng).

### Multi-channel Opus

```
remio::stream::audio::kMultiOpus51     ← 5.1
remio::stream::audio::kMultiOpus71     ← 7.1
RemioAudioDeviceModule
audioAttach
```
Đây là tính năng **không có trong libwebrtc upstream**. Phải patch Opus + ADM + SDP negotiation. Spec công khai không nhắc tới, nhưng binary có.

Có `audio.volume`, `audioBitrate must be 16-510 kbps` (assert trong code) — biên hợp lệ của bitrate audio.

### System audio (macOS)

```
/Library/Audio/Plug-Ins/HAL/RemioAudio.driver
```
HAL plugin tạo một **virtual audio device**. Host capture từ device này để lấy system audio mà không cần loopback kext. Đây là cách sạch nhất trên macOS hiện đại.

Changelog 4.0.1: "Fixed a macOS notice saying Remio Host pasted from another app appearing on the Mac's screen every time a device connected" — nghĩa là clipboard sync dùng `NSPasteboard` và macOS 26 hiện banner "pasted from X" mỗi lần. Họ phải fix bằng cách tránh paste thật.

---

## 7. Bảng tóm tắt tuning

| Tham số | Giá trị | Nguồn |
|---|---|---|
| Video max bitrate | 100 Mbps | client defaults |
| Video min bitrate | 1 Mbps | client defaults |
| Audio bitrate | 128 kbps (16–510 hợp lệ) | client defaults + assert |
| Audio frame | 10 ms | client defaults |
| Keyframe interval | 2 s | client defaults |
| ICE gathering | 20 s | client defaults |
| First frame timeout | 12 s | client defaults |
| Video track timeout | 30 s | client defaults |
| ICE disconnect grace | 2 s | client defaults |
| Host left grace | 5 s | client defaults |
| Reconnect | 15 lần, 1.0→4.0 s | client defaults |
| Ping | 30 s, pong deadline 90 s | client defaults |
| Data backpressure | 65536 byte | client defaults |
| UDP send buffer | 4 MB | field trial |
| NACK give-up | 200 ms hoặc 3×RTT | field trial |
