# 08 — Clone Build Plan

## 0. Nguyên tắc

1. **Không viết lại media stack.** libwebrtc có sẵn, đã tối ưu 10 năm.
2. **Viết lại mọi thứ Remio viết.** Đó là: signaling, data protocol, orchestration, capture integration.
3. **Copy các quyết định đã chứng minh** — pre-negotiated channels, id=99 escape, NACK-giveup, latest-frame-wins.
4. **Không copy thứ không cần** — URB passthrough, multi-channel Opus, private desktop Linux là Giai đoạn 4+.

---

## 1. Quyết định kiến trúc (chốt trước khi code)

| Quyết định | Chọn | Lý do |
|---|---|---|
| Media transport | libwebrtc (`webrtc-sdk` hoặc build từ depot_tools) | 8 ms latency LAN đạt được chỉ với WebRTC + tuning này |
| Signaling transport | WebSocket + FlatBuffers | JSON tốn 3–5× băng thông cho SDP+ICE; FlatBuffers zero-copy |
| Signaling server | **Go** (gorilla/websocket + flatbuffers/go) | khớp với Remio, và Go xử lý 3375 conn dễ dàng |
| Schema | FlatBuffers `.fbs`, sinh code cho C++/Go/Kotlin/Swift | một schema, bốn ngôn ngữ |
| Engine core | **C++17**, expose C ABI (`rs_*`) | ổn định giữa compiler; Rust/Swift/Kotlin link được |
| UI macOS | SwiftUI | native, không Electron |
| UI Windows | Win32 + Direct2D | native |
| UI Linux | GTK4 | native |
| UI Android | Jetpack Compose | native |
| Data channels | pre-negotiated, id cố định | loại bỏ race |
| Codec | H.265 primary, H.264 fallback | 50% bitrate |
| Audio | Opus 48k stereo 10ms | latency thấp |
| Audio sync | tắt (`WebRTC-Audio-Sync/Disabled`) | video ưu tiên |
| FEC | tắt | NACK rẻ hơn cho LAN |
| Playout delay | 0 | latest-frame-wins |

---

## 2. Cấu trúc repo

```
remio-clone/
├── schema/
│   ├── signaling.fbs          # Remio_Signaling_*
│   ├── datachannel.fbs        # Remio_DataChannel_*
│   └── config.fbs             # Remio_Config_*
├── engine/                    # C++ core
│   ├── include/remio/
│   │   ├── rs_signaling.h     # C ABI
│   │   ├── rs_engine.h
│   │   ├── rs_lan.h
│   │   └── rs_host.h
│   ├── src/
│   │   ├── signaling/         # Session, LanRelay, LocalRelay
│   │   ├── engine/            # HostSession, ClientSession, HostScreens
│   │   ├── net/               # LanConnection, MdnsResponder, NearbyQuestion
│   │   ├── media/             # encoder/decoder factories per platform
│   │   ├── filetransfer/      # FileTransferEngine
│   │   └── usblink/           # (phase 4)
│   ├── third_party/webrtc/    # submodule
│   └── CMakeLists.txt
├── server/                    # Go signaling
│   ├── cmd/relayd/main.go
│   ├── internal/room/
│   ├── internal/ws/
│   ├── internal/signal/       # flatbuffers dispatch
│   ├── internal/turn/
│   └── internal/presence/
├── apps/
│   ├── macos-host/            # Swift + engine
│   ├── macos-client/
│   ├── windows-host/          # C++ Win32
│   ├── linux-host/            # C++ GTK4
│   ├── android-client/        # Kotlin + JNI
│   └── ios-client/            # Swift + engine
└── tools/
    ├── sdpdump/               # decode SDP, so sánh với Remio
    └── sigprobe/              # test harness cho signaling
```

---

## 3. Phases

### Phase 0 — Nghiên cứu (1–2 tuần)

Mục tiêu: có toàn bộ schema + verify được giả thuyết.

| Việc | Cách |
|---|---|
| Decode enum `MessageType` | hook `DataChannelInterface` / dump vtable FlatBuffers |
| Viết lại `.fbs` | từ 305 type + field name đã harvest |
| Verify bằng cách tự build client | connect tới `relay.remio.net`, phải nhận đúng response |
| Decode SDP thật | capture 1 phiên Remio thật, so với SDP mình sinh |

**Deliverable:** `schema/*.fbs` compile được, sinh code 4 ngôn ngữ.

### Phase 1 — Signaling server (2–3 tuần)

Mục tiêu: server chạy, room lifecycle đúng.

```
relayd
├── ws/handler.go        upgrade, rate limit (10/min/IP, 100/sec/conn)
├── signal/dispatch.go   flatbuffers decode → route theo MessageType
├── room/registry.go     room create/join/leave, TTL, slot
├── presence/hub.go      subscribe/unsubscribe, batch, ký entry
├── turn/creds.go        cấp TURN credential (coturn REST API)
├── auth/jwt.go          verify JWT 24h, device-bound
└── health/metrics.go    /health giống format của Remio
```

Bắt buộc có:
- `socketGen` tương đương: mỗi conn có generation, frame cũ bị drop.
- ACK layer (`CFG_CAPS_ACKS`) — mỗi message có `msgId`, phải ack.
- Deflate SDP (`CFG_CAPS_DEFLATE`) — SDP có thể vài KB, nén đáng kể.
- Version gate: `Hello` chứa version, nếu thấp thì `Error{version_blocked}`.

**Test:** 1000 conn đồng thời, mỗi conn 100 msg/s → phải giữ < 200 MB RSS (Remio: 119 MB @ 3375 conn).

### Phase 2 — Engine + macOS host/client (6–8 tuần)

Mục tiêu: 2 Mac stream được với nhau qua LAN và qua relay.

```
engine/src/
├── signaling/session.cc        state machine, heartbeat, ack, reconnect
├── net/lan_connection.cc       TCP + length-prefix frame
├── net/mdns.cc                 Bonjour advertise/browse
├── engine/host_session.cc      PeerConnection, tracks, data channels
├── engine/client_session.cc
├── engine/host_screens.cc      multi-display, virtual display
├── media/vt_encoder.mm         VideoToolbox H.265
├── media/vt_decoder.mm
└── input/                      CGEvent post, AXUIElement
```

Phải làm đúng thứ tự:
1. Signaling client (connect, Hello/Welcome, room join)
2. SDP offer/answer exchange qua server
3. ICE + media 1 chiều (host → client)
4. Input chiều ngược
5. Clipboard
6. File transfer
7. Reconnect + ICE restart

**Không** làm multi-display ở phase này.

### Phase 3 — Windows host + Linux host (4–6 tuần)

- Windows: DXGI duplication, Media Foundation encoder (NVENC/AMF/QSV qua `MFTEnumEx`).
- Linux: PipeWire (session) + VAAPI encode.
- Cả hai dùng chung `engine` — chỉ khác capture/encode plugin.

### Phase 4 — Android + iOS client (4–6 tuần)

- Android: Kotlin wrapper + JNI tới engine, `MediaCodec` passthrough decode, Compose UI.
- iOS: Swift + engine, VideoToolbox, SwiftUI.

### Phase 5 — Tính năng nâng cao (tuỳ chọn, 8+ tuần)

Theo thứ tự giá trị/chi phí:

| Tính năng | Giá trị | Chi phí |
|---|---|---|
| Multi-display + virtual display | cao | trung |
| Guest invite | trung | thấp |
| Second display (iPad as 2nd monitor) | cao | trung |
| Remote wake (Wake-on-LAN + knock) | trung | thấp |
| Terminal (PTY) | trung | thấp |
| Remote camera | thấp | trung |
| USB passthrough | rất cao (enterprise) | **rất cao** |
| Multi-channel Opus 5.1/7.1 | thấp | cao |
| Gamepad emulation | trung | trung |
| Sign-in screen (Linux) | trung | cao |
| Private desktop (Linux) | thấp | cao |

---

## 4. Những đoạn code phải viết đúng

### 4.1 Pre-negotiated data channels

```cpp
// Host và client đều chạy hàm này, cùng data
struct DcSpec { const char* label; uint16_t id; bool ordered; bool reliable; };

constexpr DcSpec kChannels[] = {
    {"input",          0,  false, false},
    {"input-reliable", 1,  true,  true },
    {"keyboard",       2,  true,  true },
    {"cursor",         3,  false, false},
    {"dock",           4,  true,  true },
    {"config",         5,  true,  true },
    {"clipboard",      6,  true,  true },
    {"gamepad",        7,  true,  true },
    {"filetransfer",   8,  true,  true },
    {"audio",          9,  false, false},   // marker, data qua RTP
    {"usb",            10, true,  true },
    {"debug-logs",     99, true,  true },   // id bất thường = escape
};

for (const auto& s : kChannels) {
    if (s.id == 9) continue;               // audio không mở DC
    webrtc::DataChannelInit init;
    init.id = s.id;
    init.negotiated = true;                // ← điểm mấu chốt
    init.ordered = s.ordered;
    if (!s.reliable) init.maxRetransmits = 0;
    pc->CreateDataChannel(s.label, &init);
}
```

**Không** dùng `onDataChannel` để nhận. Đăng ký observer trên channel mình vừa tạo.

### 4.2 Field trials

```cpp
webrtc::FieldTrialBasedConfig trials;
trials.Set("WebRTC-ForcePlayoutDelay", "min_ms:0,max_ms:0/");
trials.Set("WebRTC-Video-MinimumPlayoutDelay", "min_ms:0/");
trials.Set("WebRTC-Audio-Sync", "Disabled/");
trials.Set("WebRTC-Pacer-FastRetransmissions", "Enabled/");
trials.Set("WebRTC-Pacer-Margin", "Enabled/");
trials.Set("WebRTC-SpsPpsIdrIsH264Keyframe", "Enabled/");
trials.Set("WebRTC-JitterEstimatorConfig",
    "num_stddev_delay_clamp:0.2,num_stddev_delay_outlier:0.5,num_stddev_size_outlier:0.5/");
trials.Set("WebRTC-Bwe-MinAllocAsLowerBound", "Enabled/");
trials.Set("WebRTC-Bwe-InjectedCongestionController", "Enabled/");
trials.Set("WebRTC-ProbingScreenshareBwe", "1.0,300,80,40,-60,3/");
trials.Set("WebRTC-Bwe-ProbingConfiguration",
    "skip_if_est_larger_than_fraction_of_max:0.9,probe_max_allocation_without_alr:false/");
trials.Set("WebRTC-SendBufferSizeBytes", "4194304/");

// trial riêng — phải patch libwebrtc
trials.Set("Remio-NackGiveUp", "floor_ms:200,rtt_mult:3/");
```

**`Remio-NackGiveUp` phải patch libwebrtc**: trong `NackModule::OnReceivedNack`, từ chối retransmit nếu `now - sent_time > max(200ms, 3*smoothed_rtt)`. Không patch thì NACK sẽ cố gửi lại gói đã quá cũ, tốn băng thông vô ích.

### 4.3 Stall state machine

```cpp
enum class StallTier { None, Tier1, Tier2 };

void StallGate::tick(now) {
    if (frames_since_last_tick == 0) {
        stall_seconds += delta;
        if (stall_seconds > t2_seconds && tier_ != Tier2) {
            tier_ = Tier2;
            on_escalate();          // restart capture, xin keyframe, báo client
        } else if (stall_seconds > t1_seconds && tier_ == Tier1) {
            tier_ = Tier1;
            on_warn();
        }
    } else {
        if (tier_ != None) on_recover();
        stall_seconds = 0; tier_ = None;
    }
    frames_since_last_tick = 0;
}
```

### 4.4 ICE restart không mất media

```cpp
// Không destroy PC cũ. Tạo song song, promote khi ICE connected + first packet.
void HostSession::restart_with_continuity() {
    auto pending = create_peer_connection(++pc_generation_);
    // giữ PC cũ chạy, media vẫn đi
    pending->on_ice_connected([this, pending](uint64_t gen) {
        if (gen != pc_generation_) return;      // stale
        if (!pending->first_packet_received()) return;
        promote_pending();                       // switch sang PC mới
        old_pc_->Close();                         // giờ mới đóng
    });
}
```

### 4.5 SDP deflate

```cpp
// Capability CFG_CAPS_DEFLATE. Nếu cả hai bên có, nén SDP.
std::string encode_sdp(const std::string& sdp, bool use_deflate) {
    if (!use_deflate) return sdp;
    return zlib_deflate(sdp);   // raw deflate, không header
}
```
Log đã thấy: `"A deflated SDP from the peer did not inflate; that negotiation is lost"` → fail thì mất negotiation đó, không fallback. Nghĩa là phải **quyết định deflate trước khi gửi**, không thử-và-lùi.

---

## 5. Những gì KHÔNG cần clone ngay

| Thứ | Lý do bỏ |
|---|---|
| USB URB passthrough | cần driver per-OS, 6+ tháng |
| Multi-channel Opus | phải patch Opus + ADM + SDP |
| Android Host (ADB mode) | hẹp, dùng ADB riêng được |
| FreeBSD host | thị trường nhỏ |
| Sign-in screen + private desktop Linux | cần PAM + logind + X nesting |
| PairIP tương đương | bạn không cần chống sideload app của mình |
| Sparkle auto-update | dùng cơ chế đơn giản hơn OK |
| Firebase Firestore đồng bộ device list | dùng API riêng của bạn |

---

## 6. Ước lượng

| Phase | Người | Thời gian |
|---|---|---|
| 0 — Schema + RE | 1 RE + 1 dev | 1–2 tuần |
| 1 — Signaling server | 1 backend | 2–3 tuần |
| 2 — Engine + macOS | 2 C++ + 1 Swift | 6–8 tuần |
| 3 — Windows + Linux host | 2 C++ | 4–6 tuần |
| 4 — Android + iOS client | 1 Kotlin + 1 Swift | 4–6 tuần |
| 5 — Nâng cao | tuỳ | 8+ tuần |

**MVP (LAN + relay, macOS↔macOS, video+input+clipboard): 10–14 tuần với 3 người.**
**Ngang Remio 4.0 (5 nền tảng, đầy đủ tính năng): 12–18 tháng với 8–10 người.**

Remio đã mất khoảng **3 năm** (version 3.0 ra 2026-09, và trước đó có 3.x suốt). Không có đường tắt cho USB passthrough và multi-platform capture.

---

## 7. Rủi ro kỹ thuật

| Rủi ro | Mức | Giảm thiểu |
|---|---|---|
| libwebrtc build phức tạp (depot_tools, 20+ GB) | cao | dùng prebuilt `webrtc-sdk` trước, build lại sau nếu cần patch |
| FlatBuffers schema sai field order | cao | verify bằng cách connect tới relay thật, so response |
| Virtual display trên Windows cần IddCx driver | cao | phase 5, hoặc dùng giải pháp có sẵn |
| macOS ScreenCaptureKit permission flow | trung | copy flow của Remio (System Settings deep link) |
| Windows elevated input | trung | dùng `UIAccess` manifest + signed binary |
| Linux capture phân mảnh (X11/Wayland/KDE) | cao | chỉ hỗ trợ PipeWire + X11 trước |
| TURN credential lifecycle | trung | refresh sớm, có `turnCredentialsStale` check |

---

## 8. Bước tiếp theo ngay

1. Chạy `09-REA-CHECKLIST.md` để chốt schema.
2. Dựng `relayd` tối thiểu: nhận WS, decode FlatBuffers `Hello`, trả `Welcome`.
3. Viết client test bằng Go, connect tới relay thật của Remio, xem có qua được `Hello`→`Welcome` không.
   - Nếu qua → schema `HelloMessage` đúng.
   - Nếu không → đọc error payload (đã thấy format: UTF-8 string trong FlatBuffers).

Đây là **test rẻ nhất và quyết định nhất**: nếu bạn nói được chuyện với relay của Remio, schema của bạn đúng. Nếu không, mọi thứ sau đó đều sai.
