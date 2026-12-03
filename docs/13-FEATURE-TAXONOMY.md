# 13 — Feature Taxonomy & Naming System

Toàn bộ **tên gọi** của Remio — feature, entity, mode, state, error. Đây là bảng đặt tên để clone dùng cùng ngôn ngữ, hoặc cố ý khác đi.

---

## 1. Hai app, một hệ

| Tên | Nghĩa trong Remio | Ghi chú |
|---|---|---|
| **Remio Host** | app trên máy bị điều khiển | bundle `com.remio.server`, pkg id `com.remio.server` |
| **Remio** (client) | app trên máy điều khiển | bundle `com.remio.client` |
| **Remio Client** | tên cũ, còn trong MAS listing | |
| **Remio Host Helper** | daemon root trên Mac | `com.remio.server.helper` |
| **Remio Camera** | system extension | `com.remio.server.camera.systemextension` |
| **RemioAudio** | HAL audio driver | `/Library/Audio/Plug-Ins/HAL/RemioAudio.driver` |
| **RemioShareExtension** | share sheet macOS | `PlugIns/RemioShareExtension.appex` |
| **remio-kms-helper** | helper Linux có CAP_SYS_ADMIN | |
| **remio-host** | binary Linux | |

Điểm: **mỗi thành phần có tên riêng, có bundle id riêng**. Không có "plugin 1".

## 2. Entity chính

```yaml
Device:      # một máy, có deviceId
  - deviceKey       # khoá identity, rotate được
  - displayName
  - platform        # mac | win | linux | ios | android | tvos | visionos
  - kind            # RemoteDeviceKind
  - status          # DeviceStatus: online/offline/ready/busy

Computer:    # device đóng vai host (cùng entity, khác vai)
  - displayName
  - paired devices  # trust list local
  - sharing state   # on / off / paused / not-ready
  - pairing code    # PIN, rotate 5 phút

Session:     # một phiên stream
  - sessionId
  - roomId
  - peerId / hostPeerId
  - slot            # SessionSlotDecl
  - authority       # SessionAuthority
  - participants[]  # người cùng xem/điều khiển

Display:     # một màn hình
  - kind            # physical | virtual | tile
  - tile            # DisplayTile (khi nhiều display gộp)
  - placement
  - resolutionPolicy

Guest:       # người vào tạm, không pair
  - invite code
  - permissions     # view only / allow control / allow gamepad
  - outcome         # GuestOutcome

Transfer:    # một lần gửi file
  - phase           # Negotiating→Queued→Active→Finalizing→…
  - direction
  - failure         # TransferFailure (9 loại)
```

## 3. Vai (role) — ngôn ngữ chính xác

| Tên | Định nghĩa |
|---|---|
| **host** | bên gửi hình |
| **client** | bên nhận hình |
| **peer** | bên kia, bất kể vai |
| **controller** | bên đang điều khiển (có thể không phải client nếu guest) |
| **controlled** | bên bị điều khiển |
| **guest** | vào qua invite, không pair |
| **participant** | bất kỳ ai trong session (client + guest) |
| **holder** | bên đang giữ quyền (từ `HostClient`, `SecondDisplayHolders`) |
| **owner** | chủ account hoặc chủ máy |
| **waker** | bên gửi wake packet |

`NOT named`: "user", "remote", "server", "target". Họ không dùng những từ đó trong protocol.

## 4. Mode

| Mode | Nghĩa |
|---|---|
| **Streaming mode** | cách stream: view only / control / game |
| **Quality preset** | `latency` / `balance` / `quality` |
| **Quality tier** | Low / Balanced / High / Best |
| **Second Display** | thiết bị thành màn hình phụ |
| **Duo Deck** | iPhone nửa dưới thành bàn phím/trackpad |
| **View only** | chỉ xem, input ở lại máy client |
| **Game mode** | chuột bị grab, input trail tắt |
| **Direct** | P2P |
| **Relay** | qua TURN |
| **LAN** | cùng mạng |
| **Cable** | qua USB |
| **Following** | theo màn hình host đang focus |

`Deck` có 7 chế độ: `Auto · Comfort · Game · Studio · iPhone keyboard · Shortcuts · Full`. Đây là tên **cảm giác sử dụng**, không phải tên kỹ thuật — "Comfort" không nói gì về cấu hình nhưng nói đúng điều user muốn.

## 5. Trạng thái (state) — tên chính xác

**Host:**
```
Off · Not ready · No connection · Paused · Retrying
Ready · waiting for a device
Sharing · Sharing is off
Waiting for the first device…
Not accepting new devices for now
Pairing works, but nothing is being shared
Pairing works while you grant the permission
Can't show the screen - retrying
```

**Connection:**
```
Direct · Direct + relay · Relay server only
Cable · LAN · Wi-Fi · Cellular
Connected · Reconnecting · Reconnected
Connection unstable
```

**Transfer phase:**
```
Negotiating · Queued · Active · Finalizing
Completed · Failed · Cancelled · Suspended
```

**Capture status:**
```
Capturing · Failed · Recovering · Idle
Alive but idle   ← capture chạy nhưng không có frame
Target looks misbound  ← capture bám sai cửa sổ
```

**Readiness:**
```
ReadinessLevel: ready | warming | blocked
ReadinessReason
```

## 6. Hệ lỗi — 73 verdict, đặt tên theo nguyên nhân

Nhóm theo tầng:

| Tầng | Verdict |
|---|---|
| **Network** | `networkUnreachable`, `offlineNotHere`, `pathBlocked`, `relayStuck`, `answerLost`, `cycleCap`, `renegotiation` |
| **LAN** | `lanNotListening`, `lanUnreachable`, `lanPairNeeded`, `lanHostChanged` |
| **Host state** | `hostSilent`, `hostQuit`, `hostShutDown`, `hostSharingOff`, `hostNeedsPermission`, `hostHasSecondDisplays` |
| **Capture** | `noVideo`, `noVideoScreenRecording`, `noVideoScreenSharing`, `noVideoNeedsPermission`, `noVideoHostCapture`, `noVideoNoDisplay`, `noVideoNoDesktop`, `noVideoEncoder`, `noVideoRemoteDesktop` |
| **Link** | `noVideoWeakLink`, `noVideoRepeated` |
| **Local** | `localEngineFailure`, `decoderUnavailable`, `noControl`, `noVideoEncoder` |
| **Auth** | `authRejected`, `authRejected.bodyClock` |

Điểm: mỗi tên nói **ai/cái gì hỏng**, không nói "error occurred". `lanHostChanged` cụ thể hơn "connection failed" gấp nhiều lần.

## 7. Tên khái niệm độc quyền (đáng chú ý)

| Tên | Nghĩa | Vì sao đáng chú ý |
|---|---|---|
| **WakeKnock** | đánh thức host đang sleep | không phải Wake-on-LAN; cần host trả lời được |
| **NearbyPair** | pair qua LAN không cần internet | |
| **Cable** | đường USB (AOA) | tên riêng, không gọi "USB mode" |
| **Punch** | UDP hole punching | `remio-punch`, `punch::kTag` |
| **Pinhole** | mở port qua router (UPnP/NAT-PMP) | `maybeOpenPinhole` |
| **Tailnet** | chọn route LAN/WAN/relay | `TailnetSwitch`, `TailnetRoute` |
| **PathClass** | phân loại đường đi | LAN / WAN / Relay |
| **Still** | ảnh tĩnh khi màn hình không đổi | `remio-still`, `stillOnRepeat` |
| **Duo Deck** | iPhone thành laptop | |
| **Fleet** | nhiều host (từ `MacFleetCard`, `EveryScreenHosts`) | |
| **Every Screen** | xem mọi màn hình cùng lúc | `EveryScreen`, `EveryScreenOffer` |
| **Follow Source** | theo màn hình host focus | |
| **Verdict** | phán quyết lỗi | thay vì "error" |
| **Finish** | màu thiết bị | tên màu Apple |
| **Eyebrow** | nhãn nhỏ trên title | thuật ngữ typography |
| **Tier** (glass tier) | bậc độ dày material | |

## 8. Bảng đối chiếu: tên Remio ↔ tên kỹ thuật chuẩn

| Remio | Chuẩn |
|---|---|
| Session | WebRTC session |
| Room | signaling room |
| Slot | session slot / display slot |
| Peer | WebRTC peer |
| Host / Client | offerer / answerer (không hoàn toàn) |
| Cable | Android Open Accessory |
| Punch | UDP hole punching |
| Pinhole | UPnP / NAT-PMP / PCP port mapping |
| Tailnet | path selection |
| PathClass | ICE candidate type + network class |
| Still | static frame / I-frame only |
| Deck | on-screen keyboard + trackpad overlay |
| Verdict | classified error with remediation |
| GoogPing | RTCP keepalive (từ libwebrtc) |

Họ dùng tên **miền sản phẩm** cho tầng sản phẩm, tên **chuẩn** cho tầng kỹ thuật. Không trộn.

## 9. Nếu clone: dùng tên nào

### Nên dùng cùng

- `Host` / `Client` — chuẩn ngành, user hiểu.
- `Pair` / `Pairing code` / `PIN` — chuẩn.
- `Guest` — chuẩn.
- `Session` — chuẩn.
- `Second Display` — chuẩn.
- `Quality preset` / `Latency` / `Balanced` / `Quality` — chuẩn.
- `Verdict` — **nên dùng**, hay hơn "error".

### Nên đổi

| Remio | Lý do đổi | Gợi ý |
|---|---|---|
| `Duo Deck` | quá gắn iPhone | `Laptop mode` |
| `Tailnet` | trùng Tailscale, gây nhầm | `Path` / `Route` |
| `Cable` | mơ hồ (USB? HDMI?) | `USB link` |
| `Punch` / `Pinhole` | nội bộ, user không thấy | giữ nội bộ |
| `Fleet` | quân sự hoá | `Computers` |
| `Finish` | chỉ có nghĩa với fan Apple | `Appearance` |
| `Still` | khó hiểu | `Idle frame` |

### Nhất định giữ

- `Nocturne` nếu giữ hệ design — hoặc đổi thành tên riêng của bạn, nhưng **phải đặt tên**. Hệ design không tên sẽ phân rã.
- `Verdict` — vì nó buộc bạn phân loại lỗi thay vì ném chung.

## 10. Số liệu

| Hạng mục | Số |
|---|---|
| Entity chính | 8 (Device, Computer, Session, Display, Guest, Transfer, Room, Participant) |
| Vai | 9 |
| Mode | 12 |
| Deck mode | 7 |
| Trạng thái host | 13 |
| Verdict | 73 |
| Transfer phase | 8 |
| Transfer failure | 9 |
| Design component | 17 |
| Tên khái niệm độc quyền | 15 |
