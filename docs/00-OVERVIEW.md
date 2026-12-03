# Remio — Reverse Engineering Analysis (REA)

**Mục tiêu:** hiểu đầy đủ cách Remio hoạt động, để build một sản phẩm tương đương.
**Ngày phân tích:** 2026-12-03
**Phạm vi:** toàn bộ artifact thu được (macOS Host/Client, Windows Host/Client, Linux Host, Android Client/Host).

---

## 1. Artifact inventory

| File | Nền tảng | Version | Kích thước | Trạng thái |
|---|---|---|---|---|
| `Remio-Host-4.0.1-mac.pkg` | macOS Host | 4.0.1 (2611300844) | 30.0 MB | expanded, payload extracted |
| `Remio-Host-Windows-x64-Setup.exe` | Windows Host | 4.0.4 | 34.9 MB | Burn/WiX PE, payload nén |
| `Remio-Host-Linux-x86_64.AppImage` | Linux Host | 4.0.0 | 55.2 MB | chưa extract |
| `Remio-Host-Linux-arm64.deb` | Linux Host (arm64) | 4.0.0 | 56.5 MB | **extracted đầy đủ** |
| `Remio-Client-Windows-x64-Setup.exe` | Windows Client | 4.0.1 | 30.7 MB | Burn/WiX PE |
| `Remio-Client-4.0.0-mac.zip` | macOS Client | 4.0.0 (2611282133) | 27.8 MB | **extracted đầy đủ** |
| `Remio-Client-4.0.1-android-arm64.xapk` | Android Client | 4.0.1 (101) | 42.4 MB | **extracted đầy đủ** |
| `Remio-Host-Android.apk` | Android Host (beta) | 4.0.0 | 64.4 MB | downloaded, native libs extracted |

Chi tiết đường đi: xem `notes/` — harvest thô của strings, symbols, JNI surface.

---

## 2. Kết luận cấp cao — nó là cái gì

Remio **không** phải là VNC, không phải RDP, không phải một codec tự viết. Nó là:

```
WebRTC (libwebrtc, build tĩnh, nhúng trực tiếp vào binary)
  + signaling server riêng (Go, WebSocket, FlatBuffers)
  + engine C++ viết riêng (namespace remio::stream::engine)
  + capture/encode native theo từng OS
  + UI native (SwiftUI trên Apple, Compose trên Android, GTK4 trên Linux)
```

Toàn bộ lớp media là WebRTC chuẩn. Phần tự viết là:
- **signaling protocol** (FlatBuffers schema `Remio::Signaling::*`)
- **data channel protocol** (`Remio_DataChannel_*`, 128 loại message)
- **config protocol** (`Remio_Config_*`, 103 loại message)
- **connection orchestration** (ICE restart ladder, path pacing, punch, TURN credential lifecycle)
- **capture/encode integration** theo từng OS

Đây là tin tốt cho việc clone: 70% khối lượng media đã có sẵn dưới dạng libwebrtc mã nguồn mở.

---

## 3. Ba mặt phẳng (planes)

Remio tách tuyệt đối ba thứ, mỗi thứ một crypto pipe độc lập:

```
┌─────────────┐    TLS 1.3 / WSS      ┌──────────────┐
│   Host      │◄─────────────────────►│ relay.remio  │◄──── Client
│             │   FlatBuffers frames  │   .net:443   │      /ws
└──────┬──────┘                       └──────────────┘
       │
       │  ICE / DTLS 1.2-1.3 / SRTP (AES-128-CM + HMAC-SHA1-80)
       │  hoặc TURN relay (vẫn E2E, server chỉ thấy ciphertext)
       │
┌──────▼──────┐
│   Client    │
└─────────────┘
```

| Plane | Transport | Crypto | Nội dung |
|---|---|---|---|
| **Signaling** | WebSocket (`wss://relay.remio.net/ws`) | TLS 1.3 | SDP, ICE candidates, room state, pairing, presence, TURN credentials, power/wake |
| **Media** | RTP/RTCP qua ICE | DTLS-SRTP, AES-128-CM + HMAC-SHA1-80 | video H.265/H.264, audio Opus 48k |
| **Data** | SCTP over DTLS, pre-negotiated channels | DTLS 1.2+ | input, clipboard, file transfer, USB, terminal, camera, gamepad, stats |

Điểm mấu chốt: **data channels được pre-negotiate hết**, không dùng `OnDataChannel` động. Trong binary có log literal:

```
[WebRTC-Client] OnDataChannel (unexpected, all channels are pre-negotiated):
```

Nghĩa là danh sách channel và id được thoả thuận qua SDP, hai bên mở đúng bộ đó ở cả hai đầu — không có bước "peer mở channel cho tôi". Đây là thiết kế đúng cho clone vì nó loại bỏ race condition.

---

## 4. Stack công nghệ theo nền tảng

| | macOS Host | Windows Host | Linux Host | macOS Client | Android Client |
|---|---|---|---|---|---|
| Ngôn ngữ | C++ + Swift | C++ native | C++ (GTK4) | C++ + Swift | Kotlin + C++ |
| UI | SwiftUI/AppKit | Win32 native | GTK4 | SwiftUI | Jetpack Compose |
| Capture | ScreenCaptureKit | DXGI Desktop Duplication | PipeWire + KMS dma-buf | — | — |
| Encoder | VideoToolbox | NVENC/AMF/QSV | VAAPI | — | — |
| Decoder | — | — | — | VideoToolbox | MediaCodec |
| Engine | `libremio-engine` (static, trong binary) | same | same | same | `libremiostream.so` (11.9 MB) |
| Realtime | — | — | — | — | Firebase Firestore |
| Crash | Sentry | Sentry | Sentry/crashpad | Sentry | Crashlytics |
| Auth | Firebase Auth + Google Sign-In | — | — | Google Sign-In (`1051565288152-h8j3uf9l0rk4ok98cte2184biv27nj2i`) | Firebase |
| Update | Sparkle (EdDSA) | Burn bundle | deb/rpm/AppImage | App Store | Play Store |

**Không có Electron. Không có .NET. Không có Tauri.** Windows là native Win32 thuần (điều này được chính Remio nói trong spec công khai, và khớp với binary).

---

## 5. Con số cần nhớ

| Chỉ số | Giá trị | Nguồn |
|---|---|---|
| Latency LAN (processing) | ~8 ms | spec công khai |
| Max resolution | 6016×3384 (6K) | spec |
| Max FPS | 120 @ 6K, 240 trên Mac/Win client | spec |
| Max bitrate (default config) | 100 000 kbps | `remio-client-defaults.json` |
| Min bitrate | 1 000 kbps | same |
| Video codec | H.265 primary, H.264 fallback | same |
| Keyframe interval | 2 s | same |
| Audio | Opus 48 kHz, stereo, 10 ms frame, 128 kbps, DTX on | same |
| DTX complexity | 8 | same |
| Ping interval (signaling) | 30 s, pong deadline 90 s | same |
| ICE gathering timeout | 20 s | same |
| Pairing PIN rotation | 5 phút, 5 sai → PIN mới ngay | spec + strings |
| JWT expiry | 24 h, device-bound | whitepaper |
| Relay uptime sample | 94h59m, 3375 conn, 3063 rooms | live `/health` |

---

## 6. Những gì đọc được từ binary mà spec không nói

Đây là phần giá trị nhất — spec công khai giấu, binary không giấu.

1. **Engine API là C ABI**, có tiền tố `rs_` (`rs_signaling_*`, `rs_host_*`, `rs_lan_*`, `rs_engine_*`, `rs_power_*`, `rs_display_*`, `rs_guest_*`, `rs_screen_*`, `rs_link_*`, `rs_host_slot`).
2. **268 tunable key** lộ ra toàn bộ tham số điều khiển chất lượng — xem `notes/tunables.txt`.
3. **Capability bit index** lộ ra version negotiation chính xác — xem `02-SIGNALING-PROTOCOL.md`.
4. **Data channel label set** đầy đủ 16 channel — xem `04-DATA-CHANNELS.md`.
5. **WebRTC field trials** — tuning thực tế của họ trên libwebrtc.
6. **SPAKE2** dùng trong Android Host cho LAN pairing.
7. **PairIP** license check trên Android Client (chống sideload).
8. **Android Host có wire protocol riêng** với MAGIC + opcode table — dùng cho mirror mode qua ADB wireless debugging.

---

## 7. Cấu trúc tài liệu

| File | Nội dung |
|---|---|
| `00-OVERVIEW.md` | file này |
| `01-ARCHITECTURE.md` | kiến trúc tổng, module, process model |
| `02-SIGNALING-PROTOCOL.md` | giao thức WebSocket, FlatBuffers, message types, caps |
| `03-MEDIA-PIPELINE.md` | capture → encode → transport → decode, tuning |
| `04-DATA-CHANNELS.md` | 16 channel, message format, input/clipboard/file/USB |
| `05-PAIRING-AND-TRUST.md` | PIN, QR, Bonjour, LAN, identity, guest |
| `06-NATIVE-ABI.md` | rs_ C ABI, JNI surface, engine internals |
| `07-PLATFORM-NOTES.md` | macOS/Windows/Linux/Android chi tiết |
| `08-CLONE-BUILD-PLAN.md` | lộ trình build bản clone, quyết định kiến trúc |
| `09-REA-CHECKLIST.md` | việc còn lại, cách verify từng giả thuyết |
| `10-SCHEMA-REFERENCE.md` | 305 FlatBuffer type đã harvest + Swift struct đã decode |
