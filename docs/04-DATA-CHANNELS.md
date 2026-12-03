# 04 — Data Channels

## 1. Nguyên tắc: pre-negotiated

Tất cả data channel được mở **đồng thời ở cả hai đầu với id cố định**, không dùng `onDataChannel` callback.

Bằng chứng trong binary (log literal):
```
[WebRTC-Client] OnDataChannel (unexpected, all channels are pre-negotiated):
```
Và trong Android JNI: `Java_com_remio_stream_ConnectorNative_channelIsOpen`, `channelBufferedAmount` — tức là bên gọi **biết trước** channel nào tồn tại và chỉ hỏi trạng thái, không chờ callback.

Constructor libwebrtc có tham số `bool negotiated` + `uint16_t id` — Remio dùng chế độ này (`hostCreatePeerConnection` nhận `negotiated` params).

**Vì sao đúng:** với remote desktop, tập channel là cố định. Pre-negotiate loại bỏ hoàn toàn race "bên kia chưa mở channel mà tôi đã gửi". Đây là quyết định clone nên copy.

## 2. Danh sách channel — ĐÃ DECODE CHÍNH XÁC

Symbol `remio::stream::kDataChannels` tại vaddr `0x102ab6648`, section `__const`, file offset **44787272**.
Mỗi entry **16 byte**: `{ uint64 rebase_ptr_to_label, uint32 channel_id, uint32 flags }`.
Flags: byte thấp = `ordered`, byte kế = `reliable`.

Bảng thật — 12 entry:

| id | Label | ordered | reliable | Vai trò |
|---|---|---|---|---|
| **0** | `input` | ✗ | ✗ | pointer move, scroll, touch, gesture — **bỏ được khi nghẽn** |
| **1** | `input-reliable` | ✓ | ✓ | mouse button, key down/up, text |
| **2** | `keyboard` | ✓ | ✓ | keyboard riêng (modifier, shortcut, IME) |
| **3** | `cursor` | ✗ | ✗ | `CursorImageMessage` — ảnh con trỏ |
| **4** | `dock` | ✓ | ✓ | dock apps, app icons, launch/quit |
| **5** | `config` | ✓ | ✓ | toàn bộ `Remio_Config_*` (103 message) |
| **6** | `clipboard` | ✓ | ✓ | clipboard text/image/files |
| **7** | `gamepad` | ✓ | ✓ | gamepad reports + rumble + battery |
| **8** | `filetransfer` | ✓ | ✓ | `FileTransferEngine` |
| **9** | `audio` | — | — | flags `0x01000000` — **marker**, audio data đi qua RTP |
| **10** | `usb` | ✓ | ✓ | USB passthrough (URB, HID, serial) |
| **99** | `debug-logs` | ✓ | ✓ | debug log batch + log tail |

**Nghĩa là toàn bộ protocol nằm trong 11 channel thật + 1 marker.** Không có channel `terminal`, `camera`, `stats`, `ping` riêng — những thứ đó đi trên `config` hoặc qua message type trong channel có sẵn:

- Terminal (PTY) → `control`-class message trên `config`.
- Camera/microphone (remote camera) → RTP track, không phải DC.
- Stats → message trên `config`.
- Ping/Pong → WebSocket ping + `Remio_DataChannel_PingEvent` trên `input` hoặc `config`.

`id=99` là **escape hatch**: id bất thường để không bao giờ đụng với channel WebRTC tự cấp (0–65534, thường dùng thấp). Đây là chi tiết đáng copy.

Đọc lại được bằng script (xem `notes/`):

```python
import struct
d=open("Remio Host",'rb').read(); fo=44787272
for i in range(12):
    e=d[fo+i*16: fo+(i+1)*16]
    tgt=struct.unpack("<Q", e[0:8])[0] & 0xFFFFFFFFF
    cid=struct.unpack("<I", e[8:12])[0]
    flags=struct.unpack("<I", e[12:16])[0]
    print(cid, bool(flags & 0xFF), bool(flags & 0xFF00),
          d[tgt:tgt+24].split(b'\0')[0])
```

Ngoài ra có các "tag" nội bộ (không phải DC, là thread/queue name):
```
remio-stream, remio-stream-connector, remio-stream-engine, remio-stream-lan,
remio-stream-signaling, remio-lan, remio-cable, remio-punch, remio-video,
remio-audio, remio-camera, remio-mic, remio-system-audio, remio-client-stats,
remio-rtp-stats, remio-mediacodec-out, remio-playout, remio-diag,
remio-decode-delivery, remio-still, remio-disconnect-grace,
remio-adm-pump, remio-adm-speaker, remio-trigger-pump, remio-usblink,
remio.portmap
```

Việc `ping` là channel riêng (không phải WebSocket ping) cho phép đo RTT **qua đường data**, không qua signaling — chính xác hơn vì nó đi cùng path với media.

## 3. Message format

Mỗi channel dùng **FlatBuffers**, root type khác nhau. Từ symbol trong binary:

### Input — `PointerEventBatch`

```
Remio_DataChannel_PointerEventBatch
├── events : [PointerEventPacket]
PointerEventPacket
├── type   : PointerEventType
├── x, y   : float / int
└── payload: PointerEventPayload
PointerEventPayload (union theo type)
├── MoveEvent
├── MoveRelativeEvent
├── ButtonDownEvent   { button: PointerButton }
├── ButtonUpEvent     { button: PointerButton }
├── ScrollEvent       { dx, dy, phase: ScrollPhase }
├── DragEvent
├── TapEvent
├── PinchEvent
├── GesturePhase
└── TouchFrameEvent  { contacts: [TouchContact], phase: TouchPhase }
```

**Batch** là chi tiết quan trọng: nhiều pointer event gộp vào một DC message. Trackpad di chuyển nhanh sinh hàng trăm event/giây; gộp lại giảm overhead SCTP đáng kể.

`MoveRelativeEvent` riêng với `MoveEvent` — vì trackpad gửi delta, chuột tuyệt đối gửi toạ độ. Không tách thì không giữ được cảm giác trackpad.

### Input — `KeyboardEventPacket`

```
KeyboardEventPacket
├── events : [KeyboardEventPayload]
KeyboardEventPayload
├── type : KeyboardEventType
└── union payload
├── KeyDownEvent { keyCode, modifiers, ... }
├── KeyUpEvent
├── CharacterEvent { text }
├── SpecialKeyEvent
├── ShortcutEvent
├── ModifierChangeEvent { flags: KeyboardModifierFlags }
├── LockKeysEvent
├── HardwareKeyboardStatusEvent
└── TextFieldFocusedEvent
```

`TextFieldFocusedEvent` — host báo client biết text field nào đang focus. Cần thiết cho IME trên iOS/Android (bàn phím ảo cần biết gõ tiếng Việt/Trung/Nhật vào đâu).

`KeyboardRules` là symbol riêng (`remio::stream::keyboard::kRules`) — bảng map keycode giữa các OS. Đây là thứ **rất tốn công** khi clone: macOS keycode ≠ Windows VK ≠ Linux evdev ≠ Android keycode.

### Clipboard

```
ClipboardMessage
├── type       : ... (text / image / files)
├── contentType: ClipboardContentType
├── text?
├── imageFormat: ClipboardImageFormat
├── files      : [ClipboardFileEntry]
└── status     : ClipboardStatus
```

Android models cho thấy UI states:
```
ClipboardNoticeUi: Failed, FilesDoNotTravel, ImageReceived, ImageSent,
                   PasteDropped, Received, Sent, TextCut
ClipboardFailure
ClipboardHostBlock        ← host chặn clipboard (setting)
ClipboardDirection
ClipboardPeerKind
ClipboardTyping$Step: Text, Return, Tab
```

`ClipboardTyping` = **gõ lại clipboard thay vì paste**. Đây là fallback khi paste bị OS chặn (macOS 26 banner, hoặc app không nhận paste). Cực kỳ thực dụng.

`FilesDoNotTravel` — file không đi qua clipboard, phải dùng `files` channel riêng. Một quyết định thiết kế đúng: nhét file vào clipboard sẽ làm treo UI.

### File transfer

```
FileTransferMessage
├── type    : FileTransferMessageType
└── payload : FileTransferPayload (union)
├── FileTransferRequest   { name, size, ... }
├── FileTransferResponse  { accept/reject, reason }
├── FileTransferControl   { action: FileTransferControlAction }
├── FileChunk             { offset, data[] }
├── FileTransferProgress
├── FileTransferComplete
└── FileTransferStatus
```

Từ `remio::filetransfer::FileTransferEngine`:
```
send(vector<string> paths)
schedulePump(TransferID, deadline)
scheduleTick()
cancelQueued()
sessionDidEnd()
```
Có `StagedFile` — file được staging ra đĩa trước, không buffer trong RAM. Bắt buộc cho file vài GB.

`ITransferClock` / `ITransferPolicy` — inject được, tức là test được.

### USB passthrough

Đây là subsystem lớn nhất về số message (36 type). Đáng kinh ngạc cho một remote desktop.

```
UsbMessage → UsbMessagePayload (union)
├── UsbHostHello
├── UsbDeviceList      { devices: [UsbDeviceInfo] }
├── UsbAttachRequest   → UsbAttachResult / UsbAttachOutcome / UsbAttachState / UsbAttachPhase
├── UsbDetach          { reason: UsbDetachReason }
├── UsbPullRequest
├── UsbUrbSubmit  /  UsbUrbComplete  /  UsbUrbCancel      ← URB = USB Request Block
├── UsbHidReport  /  UsbHidGetReport / UsbHidGetReportReply
├── UsbSerialConfig / UsbSerialData / UsbSerialParity / UsbSerialSignals
├── UsbPortControl / UsbPortAction
├── UsbLane
└── UsbExportBlocker
```

`UsbUrbSubmit/Complete/Cancel` = **USB/IP protocol reimplemented trên data channel**. `UsbDeviceClass`, `UsbTransferType` = USB descriptor fields. `UsbHidReport` = HID device (bàn phím, chuột, YubiKey).

Có USB serial (`UsbSerialConfig`, parity, signals RTS/CTS/DTR) → hỗ trợ device serial (Arduino, thiết bị công nghiệp).

`UsbExportBlocker` — chặn export thiết bị nhạy cảm (smartcard, HSM).

Đây là tính năng **cạnh tranh trực tiếp với Parsec/AnyDesk ở mức doanh nghiệp**, và rất tốn công clone.

### Terminal

```
TerminalMessage → TerminalMessagePayload
├── PtyStart   { shell, cols, rows }
├── PtyInput   { data[] }
├── PtyOutput  { data[] }
├── PtyResize  { cols, rows }
└── PtyExit    { code }
```
PTY thật, không phải shell giả. Clone cần `posix_openpt`/`forkpty` trên Unix và ConPTY (`CreatePseudoConsole`) trên Windows.

### Gamepad

```
GamepadEventPacket → GamepadEventPayload
├── GamepadConnectedEvent / GamepadDisconnectedEvent
├── GamepadStateUpdate     { axes[], buttons[], triggers[] }
├── GamepadMotionEvent     { type: GamepadMotionType }   ← gyro/accel
├── GamepadTouchpadEvent
├── GamepadRumbleEvent  /  GamepadRumbleTriggersEvent
├── GamepadSetLedEvent
├── GamepadSetMotionStateEvent
├── GamepadSlotConfigEvent / GamepadSlotStatusEvent / GamepadSlotFailure
├── GamepadBatteryEvent    { state: GamepadBatteryState }
├── GamepadInputAckEvent
├── GamepadLivenessEvent
└── GamepadEmulation       { type: GamepadType }
```

`GamepadEmulation` + `GamepadSlot` = host **giả lập gamepad ảo**. Trên Linux dùng `/dev/uhid` (đã thấy trong udev rule, DS4 cụ thể); trên Windows chắc dùng ViGEmBus-like hoặc driver riêng.

`GamepadInputAckEvent` = client xác nhận host đã nhận input → chống input loss khi chuyển path.

### Dock / App launch

```
DockMessage → DockMessagePayload
├── RequestDockAppsMessage  →  DockAppsResponseMessage { apps: [DockApp] }
├── RequestAppIconMessage   →  AppIconResponseMessage
├── LaunchAppMessage
├── QuitAppMessage
└── SwitchToFullscreenMessage
```
Cho phép client hiển thị dock của host và launch app từ xa. `DockApp` chứa icon (nếu cache miss thì `RequestAppIconMessage`).

### Cursor

```
CursorImageMessage
```
Host gửi **ảnh cursor** thay vì để client vẽ. Bắt buộc vì cursor của host có thể là custom cursor của app (ví dụ cursor text, resize, brush size trong Photoshop).

### Config over data channel

Ngoài `Remio_Signaling_*`, có `Remio_Config_*` (103 type) đi qua `control` channel:

```
ConfigMessage → ConfigPayload (union)
├── ConfigQuery / ConfigRequest / ConfigResponse / ConfigSync
├── ConfigConstraints       { int ranges, float ranges }
├── LiveParams              { bitrate, fps, codec, … }
├── SessionParams
├── SessionReady
├── SessionAuthority
├── SessionParticipant / ParticipantList / ParticipantPermission*
├── DisplayInfo / DisplayKind / DisplayTile / DisplayThumbnail
├── DisplayThumbnailsSubscribe
├── DisplayWorkspaceCapabilities
├── VirtualDisplayCreate/Update/RemoveRequest
├── StreamingMode / StreamingConfig
├── VideoCodec / VideoColorRange / VideoColorspace / PixelFormat
├── AudioParams / AudioChannels / AudioCodec / AudioSampleRate / AudioOutputInfo
├── CaptureParams / CaptureStatus / CaptureFailReason / CaptureStatusState
├── HostCapabilities / HostHealthFacts / HostHealthReport / HostHealthWatch
├── HostStatsReport / HostStatsSubscribe
├── HostLockStatus / LockHostRequest
├── HostInputStatus / InputBlockedReason
├── HostDisk
├── RequiredAction
├── RestartHostRequest / RestartHostResult
├── RunScriptRequest / RunScriptResult
├── EndProcessRequest / EndProcessResult / EndProcessMode / EndProcessOutcome
├── ProcessEntry / ProcessSort    ← task manager!
├── ThermalPressure
├── NetworkParams / NetworkPriority / IceTransportPolicy
├── LanTrust
├── FixedPortStatus
├── WakeReadiness
├── UsbCableStatus / UsbImportPolicy / UsbImportState
├── FollowScreenSubscribe / FollowScreenReport / FollowSource
├── ForegroundAppSubscribe / ForegroundAppChanged
├── PointerGrabSubscribe / PointerGrabReport
├── PointerPositionSubscribe / PointerPositionReport
├── OpenDisplaySettings
└── ModeChanged
```

Điểm đáng chú ý:
- `ProcessEntry` + `ProcessSort` + `EndProcessRequest` = **task manager từ xa**. Không có trong spec công khai.
- `RunScriptRequest` — chạy script trên host. Có permission gate (`SessionAuthority`, `ParticipantPermissionBits`).
- `ThermalPressure` — host báo nhiệt độ, client giảm chất lượng. Rất thực dụng cho MacBook.
- `RestartHostRequest` — restart host từ xa (đã thấy `NSAppleEventsUsageDescription` về restart).
- `FollowScreen` — client theo dõi screen nào host đang focus.
- `PointerGrab` / `PointerPosition` — cho chế độ chuột bị grab (game).

## 4. Message ordering & backpressure

```json
"dataChannels": { "backpressureThreshold": 65536 }
```

64 KB ngưỡng backpressure. Khi `channelBufferedAmount` vượt ngưỡng, sender phải dừng hoặc drop.

JNI: `channelBufferedAmount(long h, String label)`, `clientChannelBufferedAmount`, `hostChannelBufferedAmount`.

Chiến lược theo channel:
- `input` (unreliable): drop frame cũ, giữ frame mới.
- `input-reliable` (reliable): chặn, nhưng coalesce key events.
- `files`: chặn có kiểm soát, dùng `schedulePump` với deadline.
- `stats`: drop nếu nghẽn.

## 5. Ping/Pong application level

```
PingEvent  /  PongEvent
```
Trên channel `ping`, unreliable. Khác WebSocket ping ở chỗ nó đi cùng đường với media, đo được RTT thật của data path, không phải RTT của signaling path. Khi signaling đi qua Cloudflare còn media đi P2P, hai RTT này khác nhau hoàn toàn.

JNI: `clientSetRttMs`, `clientRttMs`, `iceCandidateSummary` — tất cả số liệu này hiển thị trong stats overlay (`StatsOverlayCorner`, `stats_overlay`).

## 6. Điều chưa chốt

1. **ID chính xác** của từng channel (0..14) — suy ra từ thứ tự string nhưng chưa xác nhận. Cần đọc `kDataChannels` data section hoặc hook `DataChannelInterface`.
2. **Ai mở channel nào** — trong pre-negotiated mode cả hai bên `CreateDataChannel` với cùng id, nhưng cần xác nhận bên nào set `negotiated=true`.
3. **Thứ tự field** trong mỗi FlatBuffer table.
4. **Bit layout** `ParticipantPermissionBits`, `GuestPermissionBits`.
