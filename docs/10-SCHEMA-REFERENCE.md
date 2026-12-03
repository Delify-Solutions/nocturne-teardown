# Remio — Schema Reference (harvested)

Tất cả type đọc được từ binary macOS Host 4.0.1, đã phân loại.
Đây là **nguyên liệu để viết `.fbs`** — không phải schema hoàn chỉnh (thiếu field order).

Tổng: **305 type** — 74 Signaling + 128 DataChannel + 103 Config.

---

## 1. Signaling (74)

### Messages (union `MessagePayload`)

| Type | Hướng | Ghi chú |
|---|---|---|
| `HelloMessage` | C→S, H→S | frame đầu, mang version + deviceId |
| `WelcomeMessage` | S→C | relay chấp nhận, trả caps của relay |
| `CreateRoomMessage` | H→S | |
| `RoomCreatedMessage` | S→H | chứa `SessionSlotDecl[]` |
| `JoinRoomMessage` | C→S | `JoinIntent` |
| `RoomJoinedMessage` | S→C | |
| `LeaveRoomMessage` | C→S | |
| `PeerLeftMessage` | S→C | `HostLeftReason` |
| `PeerSocketLostMessage` | S→C | socket mất, có thể resume |
| `OfferMessage` | H→C, C→H | chứa `SessionDescription` |
| `AnswerMessage` | C→H, H→C | |
| `IceCandidateMessage` | cả hai | chứa `IceCandidate` |
| `IceRestartRequestMessage` | | khởi động ICE restart |
| `ActiveChangedMessage` | | client nào đang active |
| `ConnectionRejectedMessage` | H→C | `ErrorCode` + reason |
| `TakenOverMessage` | H→C | peer khác chiếm quyền |
| `HeartbeatMessage` | C↔S | app-level heartbeat |
| `PingMessage` / `PongMessage` | C↔S | |
| `PresenceSubscribeMessage` | | `deviceIds[]` |
| `PresenceUnsubscribeMessage` | | `deviceIds[]`, bool |
| `PresenceUpdateMessage` | S→ | một `PresenceEntry` |
| `PresenceBatchMessage` | S→ | `PresenceEntry[]` |
| `PairValidateMessage` | C→H | deviceId + pin |
| `PairConfirmMessage` | H→C | accepted + reason |
| `PairRevokeMessage` | H→C | thu hồi trust |
| `PairWithdrawMessage` | C→H | client huỷ |
| `PairWithdrawResultMessage` | H→C | `PairWithdrawOutcome` |
| `GuestInviteMessage` | H→ | tạo invite code |
| `GuestRedeemMessage` | C→H | dùng invite code |
| `GuestStatusMessage` | H→ | `GuestOutcome` |
| `PowerCommandMessage` | C→H | `PowerAction` |
| `PowerResultMessage` | H→C | `PowerOutcome` |
| `WakeRelayMessage` | C→S→H | relay đánh thức host |
| `WakeRelayResultMessage` | S→C | |
| `TurnCredentialsRequestMessage` | C→S | |
| `TurnCredentialsResponseMessage` | S→C | `TurnServer[]` |
| `TokenRefreshMessage` | C↔S | refresh JWT |
| `LeaseRenewMessage` | C→S | renew authorization lease |
| `DeviceKeyRotateMessage` | C↔S | rotate device key |
| `HostHealthRelayMessage` | H→S | host báo health qua relay |
| `SessionReportMessage` | →S | telemetry cuối phiên |
| `StatusMessage` | S→ | trạng thái chung |
| `ErrorMessage` | S→ | `ErrorCode` |
| `AckMessage` | cả hai | `AckState` |

### Structs / enums

```fbs
enum MessageType        // discriminant
enum ErrorCode
enum PeerRole
enum SlotState
enum JoinIntent
enum PresenceStatus
enum HostLeftReason
enum ReadinessLevel
enum ReadinessReason
enum PowerAction
enum PowerActionBits
enum PowerOutcome
enum GuestOutcome
enum GuestPermissionBits
enum AckState
enum SecondDisplayState
enum PairWithdrawOutcome

struct TurnServer          { url; username; credential }
struct PresenceEntry       { deviceId; status; Signature; Nonce; Expiry }
struct SessionSlotDecl     { slot; peerId; Signature; Nonce; Expiry }
struct PeerInfo
struct PeerCapabilities
struct HostDisplayInfo
struct IceCandidate        { candidate; sdpMid; sdpMLineIndex }
struct SessionDescription  { type; sdp }
struct ControlScreen
struct ProtocolCaps
```

---

## 2. DataChannel (128)

### 41 table (message/payload)

```
ClipboardFileEntry      ClipboardImageFormat   ClipboardMessage
CursorImageMessage      DebugLogEntry           DebugLogBatchMessage
DebugLogTailRequest     DebugLogTailChunk       DebugLogsMessage
DockApp                 DockAppsResponseMessage DockMessage
FileChunk               FileTransferComplete    FileTransferControl
FileTransferProgress    FileTransferRequest     FileTransferResponse
GamepadEmulation        GamepadSlotFailure      GamepadStateUpdate
LaunchAppMessage        PointerButton           PointerEventBatch
PointerEventPacket      PtyExit                 PtyInput
PtyOutput               PtyResize               PtyStart
QuitAppMessage          RequestAppIconMessage   AppIconResponseMessage
RequestDockAppsMessage  ScrollEvent             StreamingConfigMessage
SwitchToFullscreenMessage TerminalMessage       UsbAttachRequest
UsbDetach               UsbDeviceInfo           UsbDeviceList
UsbExportBlocker        UsbHidGetReport         UsbHidGetReportReply
UsbHidReport            UsbHostHello            UsbLane
UsbMessage              UsbPortControl          UsbPullRequest
UsbSerialConfig         UsbSerialData           UsbSerialSignals
UsbUrbCancel            UsbUrbComplete          UsbUrbSubmit
```

### 87 struct / enum

**Input**
```
PointerEventType, PointerEventPayload, MoveEvent, MoveRelativeEvent,
ButtonDownEvent, ButtonUpEvent, DragEvent, DragEvent, TapEvent, PinchEvent,
TouchContact, TouchFrameEvent, TouchPhase, GesturePhase, ScrollPhase
KeyboardEventType, KeyboardEventPayload, KeyboardEventPacket,
KeyDownEvent, KeyUpEvent, CharacterEvent, SpecialKeyEvent, ShortcutEvent,
ModifierChangeEvent, LockKeysEvent, HardwareKeyboardStatusEvent,
TextFieldFocusedEvent
```

**Clipboard**
```
ClipboardContentType, ClipboardStatus
```

**File transfer**
```
FileTransferMessageType, FileTransferPayload, FileTransferControlAction,
FileTransferStatus
```

**Gamepad**
```
GamepadBatteryEvent, GamepadBatteryState, GamepadConnectedEvent,
GamepadDisconnectedEvent, GamepadEventPacket, GamepadEventPayload,
GamepadEventType, GamepadInputAckEvent, GamepadLivenessEvent,
GamepadMotionEvent, GamepadMotionType, GamepadRumbleEvent,
GamepadRumbleTriggersEvent, GamepadSetLedEvent, GamepadSetMotionStateEvent,
GamepadSlotConfigEvent, GamepadSlotState, GamepadSlotStatusEvent,
GamepadTouchpadEvent, GamepadType
```

**Dock**
```
DockMessagePayload, DockMessageType
```

**Terminal**
```
TerminalMessagePayload, TerminalMessage
```

**Debug**
```
DebugLogsMessagePayload, DebugLogsMessageType
```

**USB** (36 type — subsystem lớn nhất)
```
UsbMessagePayload, UsbAttachOutcome, UsbAttachPhase, UsbAttachResult,
UsbAttachState, UsbDetachReason, UsbDeviceClass, UsbHidReportType,
UsbPortAction, UsbSerialParity, UsbTransferType
```

**App control**
```
LaunchAppMessage, QuitAppMessage, SwitchToFullscreenMessage
```

---

## 3. Config (103)

Toàn bộ đi qua channel `config`.

### Session / authority
```
ConfigMessage, ConfigPayload, ConfigQuery, ConfigRequest, ConfigResponse, ConfigSync
SessionParams, SessionReady, SessionAuthority, SessionDoorRequest
SessionParticipant, ParticipantList, ParticipantNotice, ParticipantNoticeKind
ParticipantPermissionBits, ParticipantPermissionRequest, ParticipantPointer,
ParticipantControlAction, ParticipantControlRequest
RequiredAction
```

### Display
```
DisplayInfo, DisplayKind, DisplayTile, DisplayThumbnail,
DisplayThumbnailsSubscribe, DisplayMainRequest, DisplayPlacement,
DisplayResolutionPolicy, DisplayAspect, DisplayWorkspaceCapabilities,
VirtualDisplayCreateRequest, VirtualDisplayUpdateRequest,
VirtualDisplayRemoveRequest, VirtualDisplayIssue,
ScreenRect, ViewRegion, ViewRegionApplied
```

### Video
```
VideoCodec, VideoColorRange, VideoColorspace, PixelFormat,
ResolutionPreset, DisplayResolutionPolicy, StreamingMode,
DegradationPreference
```

### Audio
```
AudioParams, AudioChannels, AudioCodec, AudioSampleRate, AudioOutputInfo,
StreamingConfig
```

### Capture
```
CaptureParams, CaptureStatus, CaptureStatusState, CaptureFailReason,
HostInputStatus, InputBlockedReason
```

### Host health / stats
```
HostCapabilities, HostHealthFacts, HostHealthReport, HostHealthWatch,
HostStatsReport, HostStatsSubscribe, HostDisk, HostLockStatus,
ThermalPressure, WakeReadiness
```

### Power / process / script
```
LockHostRequest, RestartHostRequest, RestartHostResult,
EndProcessRequest, EndProcessResult, EndProcessMode, EndProcessOutcome,
ProcessEntry, ProcessSort, RunScriptRequest, RunScriptResult
```

### Network
```
NetworkParams, NetworkPriority, IceTransportPolicy,
LanTrust, FixedPortStatus
```

### Follow / pointer
```
FollowScreenSubscribe, FollowScreenReport, FollowSource,
ForegroundAppSubscribe, ForegroundAppChanged,
PointerGrabSubscribe, PointerGrabReport,
PointerPositionSubscribe, PointerPositionReport
```

### USB
```
UsbCableStatus, UsbImportPolicy, UsbImportState
```

### Participant UI
```
RemoteDeviceKind, RemoteDeviceState, RemoteDeviceShowMe, RemoteDevicesStatus,
StreamingMode, ModeChanged, OpenDisplaySettings,
ConfigConstraints, LiveParams, IntRange, FloatRange
```

---

## 4. Swift khai báo type (decoded từ field descriptor)

Mac Host/Client dùng Swift struct với field descriptor nhúng trong binary. Đã decode được **chính xác tên + kiểu + thứ tự** cho các struct báo cáo:

### SessionReport — 19 field

```swift
struct SessionReport {
    var sessionId: String
    var endReason: String
    var durationSeconds: Int
    var avgFps: Double
    var EncodeMs: Double
    var BitrateKbps: Int
    var Rtt: Int
    var stallCount: Int
    var connectionType: String
    var displayRestored: Bool
    var packetsSent: Int
    var pli: Int
    var peerReports: Int
    var codec: String
    var Why: String
    var Tag: String
    var fail: String
    var captureFail: String
    var portMap: String
}
```

### PortMapInfo — 11 field

```swift
struct PortMapInfo {
    var sessionId: String
    var room: String
    var connectionType: String
    var codec: String
    var requestedPort: Int
    var portStatus: String
    var bound: Int
    var supports: Bool
    var RetryUsed: Bool
    var purpose: String
    var Tag: String
}
```

### PathInfo — 4 field

```swift
struct PathInfo {
    var sessionId: String
    var connectionType: String
    var selectedFamily: String?
    var hadIpv6Pair: Bool?
}
```

Ba struct này chứng minh: telemetry của Remio đo chính xác những gì họ quan tâm — encode time, RTT, stall count, PLI count, port mapping success, IPv6 availability. Đây là **danh sách metric cần track** khi build clone.

---

## 5. Cách dùng file này

1. Viết `.fbs` với mỗi type ở trên thành `table` hoặc `enum`.
2. Với field chưa biết: dùng `[ubyte]` (opaque) tạm, ghi lại, rồi decode thực nghiệm.
3. `flatc --cpp --go --kotlin --swift` sinh code bốn ngôn ngữ.
4. Test: encode `HelloMessage` với 1 field, gửi tới `relay.remio.net`, đọc response.

Điểm mấu chốt: **FlatBuffers không cần đúng hết field để decode**. Bạn có thể gửi một table thiếu field (verifier chấp nhận), relay sẽ trả lỗi business-logic chứ không phải lỗi parse. Đó là cách dò dần.
