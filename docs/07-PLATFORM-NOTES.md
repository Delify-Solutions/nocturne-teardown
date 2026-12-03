# 07 — Platform Notes

## macOS Host

**Bundle:** `com.remio.server` v4.0.1 (b2611300844)
**Min OS:** 15.0 (Sequoia), **arm64 only**
**Binary:** 48 MB, Mach-O arm64, hardened runtime
**Team ID:** `7LK5U3KGAC`

### Entitlements & permissions
```
NSCameraUsageDescription
NSMicrophoneUsageDescription
NSLocalNetworkUsageDescription  "connects directly to your computer on the same network"
NSAppleEventsUsageDescription   "asks macOS to restart this Mac..."
NSBonjourServices               ["_remio._tcp"]
LSUIElement                     (kiểm tra: host chạy menu bar?)
```

`NSAppleEventsUsageDescription` = quyền gửi Apple Event → dùng cho restart (`RestartHostRequest`).

### Cấu trúc bundle
```
Remio Host.app/Contents/
├── MacOS/
│   ├── Remio Host            48 MB — app chính
│   └── RemioHostHelper       121 KB — root daemon
├── Frameworks/               Firebase, Sentry, Sparkle, grpc, absl, openssl
├── Library/
│   ├── Audio/RemioAudio.driver/          HAL plugin
│   ├── LaunchAgents/com.remio.server.supervisor.plist
│   ├── LaunchDaemons/com.remio.server.helper.plist
│   └── SystemExtensions/com.remio.server.camera.systemextension/
│       └── MacOS/RemioCamera             camera passthrough
├── PlugIns/RemioShareExtension.appex/    share sheet
├── Resources/                            63 items, 18 ngôn ngữ
├── embedded.provisionprofile
└── Info.plist
```

### Update: Sparkle 2.9
```xml
SUFeedURL  = https://raw.githubusercontent.com/remioapp/releases/main/appcast.xml
SUPublicEDKey = PjwrOTAatv1vSuDjz+mRinSq92WQ4EgiIA3syHymtXk=
SUScheduledCheckInterval = 3600
SUEnableAutomaticChecks = true
```
Feed là GitHub raw — nghĩa là **update không phụ thuộc hạ tầng Remio**, chỉ cần GitHub sống. EdDSA signature trong mỗi enclosure.

### Screen capture
- Primary: `SCStream` / `SCContentFilter` / `SCShareableContent`
- Fallback: `CGDisplay` ("reliable in headless mode")
- Virtual display: tạo display mới đúng kích thước client (Remio Pro cho nhiều virtual display)

### Input injection
- Accessibility API (`AXUIElement`) cho control
- `CGEvent` post cho mouse/keyboard (không thấy symbol trực tiếp nhưng `NSEvent` ×4, `input-check IOHIDSystem keyboard/pointer` log)
- `input_inject_failed`, `input_key_held_long` — diagnostics cho input

Log literal `input-check IOHIDSystem keyboard:` / `pointer:` / `axTrusted=` = họ check cả ba đường (IOHIDSystem, AX trust, post-event access) trước khi inject. Đây là cách đúng để biết mình có quyền inject không, thay vì thử rồi fail im lặng.

### Power
```
IOPMAssertionDeclareUserActivity       ← giữ máy thức
WakeKnock                              ← đánh thức
com.remio.host.alive-beacon            ← heartbeat cho biết host còn sống
com.remio.host.wake
```
Lid-closed streaming = dùng `IOPMAssertion` + tắt sleep. Spec nói "Apple silicon Macs; off by default".

### Helper daemon IPC
```
MachServices: com.remio.server.helper
LIDLESS_CALLER_REQUIREMENT = identifier "com.remio.server"
    and anchor apple generic
    and certificate leaf[subject.OU] = "7LK5U3KGAC"
```
Mach service chỉ chấp nhận caller đúng team ID. Đây là mô hình bảo mật chuẩn cho privileged helper trên macOS.

---

## macOS / iOS Client

**Bundle:** `com.remio.client` v4.0.0 (b2611282133)
**Binary:** 53 MB arm64
**Min OS:** 15.0

### Module Swift (từ string)
```
RemioClientMacApp          app entry
RemioClientMacPackage      package
RemioClientShared          shared model/util
RemioClientNetworking      networking layer  ← có bundle riêng
RemioStreaming             streaming bridge  ← VideoBridgeCoordinator
RemioStreamingMac
RemioCore                  core
RemioBootContext
RemioCrashReporting
RemioDesignKit             design system
RemioClipboard
RemioColors / RemioEasing / RemioEasings / RemioDuration
RemioExternalEncoder
RemioAtmosphere / RemioEncodedBytes
RemioConnectionStatus
RemioFailureFunnel
RemioEvent / RemioEventName
```

Kiến trúc module rõ: **networking tách khỏi streaming tách khỏi UI**. `RemioClientNetworking` có bundle riêng chứa `remio-client-defaults.json`.

### Bundle IDs / Keychain
```
com.remio.client
com.remio.client.session
com.remio.client.lanidentity
com.remio.client.networkReachability
com.remio.deviceId
com.remio.devicekey
com.remio.hostPassword
com.remio.nearby-pair.{knock,listener}
com.remio.stream.network-monitor
com.remio.usblink.aoa
com.remio.activationDate
com.remio.log.{file,maxExportLines}
com.remio.crash-reporting.scope
com.remio.frame.supersedesPending
```

`com.remio.frame.supersedesPending` — user default theo dõi frame bị supersede, dùng cho diagnostics.

### URL schemes
```
remio://                                          deep link
com.googleusercontent.apps.1051565288152-h8j3uf9l0rk4ok98cte2184biv27nj2i   Google Sign-In
```

### Network endpoints (hardcoded)
```
https://relay.remio.net/health
https://relay.remio.net/ws
https://telemetry.remio.net/v1/batch
https://sentry.remio.net/6                      (DSN user fb6aec9f...)
https://www.remio.net/guest
```

### Firebase
```
PROJECT_ID     = remio-ad0b1
GOOGLE_APP_ID  = 1:1051565288152:ios:c3de7d7cbe52fe003305ad
API_KEY        = AIzaSyDpa_YIQ9u-Gmkg10-Scio1mPUDVv4DKrU
STORAGE_BUCKET = remio-ad0b1.firebasestorage.app
```
Firestore collections: `users`, `devices`, `presence`, `subscriptions`, `feedback`.

---

## Windows Host

**Version:** 4.0.4
**Installer:** Burn (WiX 4) bootstrapper, PE32, 34.9 MB
**Payload:** nén trong overlay `[0]`, 34 MB, magic `7a 6c 62 1a` (Burn UX container)

### Capture & encode
- `IDXGIOutputDuplication` (Desktop Duplication API)
- NVENC / AMF / Quick Sync auto-select
- Native Win32 — **không .NET, không Electron** (Remio tự xác nhận trong spec)

### Điểm mạnh riêng
- Input vào cửa sổ elevated (UAC) không cần Windows Authentication
- Windows 10 build 19041+ (Home edition cũng host được, khác RDP)

### Chưa extract được
Payload Burn bundle dùng nén riêng của WiX (không phải CAB/ZIP/7z/GZIP tiêu chuẩn ở offset tìm được). Cần `dark.exe` (WiX toolset) để unpack chính thức:

```bash
brew install --cask wixtoolset   # hoặc tải WiX 4 SDK
dark.exe -x out Remio-Host-Windows-x64-Setup.exe
```

Đây là việc còn lại trong checklist.

---

## Linux Host

**Version:** 4.0.0, amd64 + arm64 + armhf
**Packaging:** .deb / .rpm / .pkg.tar.zst / .AppImage

### Cấu trúc package (đã extract arm64 .deb)
```
/usr/bin/remio-host                       symlink → /opt/remio-host/usr/bin/remio-host
/usr/lib/remio-host/remio-kms-helper      40 KB, CAP_SYS_ADMIN
/opt/remio-host/                          49 MB binary + 171 bundled .so
/usr/lib/systemd/system/                  8 unit
/usr/lib/udev/rules.d/99-remio-uinput.rules
/usr/share/polkit-1/actions/net.remio.host.signin.policy
/usr/lib/pam-configs/remio-desktop
/usr/lib/sysusers.d/remio-host.conf
```

### 171 bundled libraries
Bundle toàn bộ GTK4 stack + codec + crypto:
```
libavcodec.so.58, libavutil.so.56, libaom.so.3
libX11, libXcursor, libXi, libXrandr, libXtst, libXinerama
libwayland-egl, libgtk-4, libgdk-pixbuf
libssh.so.4, libblkid, libudev, libapparmor
```
**Không bundle Qt, không Electron** — UI là GTK4 native.

### systemd units (8)

| Unit | Chạy như | Vai trò |
|---|---|---|
| `remio-host.service` (user) | user | Host trong session |
| `remio-host-signin.service` | user `remio` | Host ở sign-in screen |
| `remio-desktop@.service` | user `%i` | Private desktop ẩn của account |
| `remio-desktop-keeper.service` | root | Giữ private desktop sống |
| `remio-desktop-request.service` + `.path` | root | Kích hoạt qua `/run/remio-desktop` |
| `remio-kms-helper.service` + `.socket` | root | Duy nhất có CAP_SYS_ADMIN |

Sign-in service có sandbox:
```ini
NoNewPrivileges=yes
ProtectSystem=strict
ReadWritePaths=/var/lib/remio
ProtectHome=yes
PrivateTmp=yes
ProtectKernelTunables=yes
```

### Capture: hai đường

**A. PipeWire (session user)**
```
xdg-desktop-portal ScreenCast
pw_stream
```
Cần desktop session thật (không chạy qua SSH).

**B. KMS dma-buf (sign-in / private desktop)**
```
remio-kms-helper  ←  CAP_SYS_ADMIN, DeviceAllow=char-drm rw
  ↓ /run/remio/kms.sock (SOCK_SEQPACKET, 0666)
Remio Host        ←  nhận dma-buf fd, import vào VAAPI
```

Helper sandbox:
```ini
CapabilityBoundingSet=CAP_SYS_ADMIN
DevicePolicy=closed
DeviceAllow=char-drm rw
PrivateNetwork=yes
RestrictAddressFamilies=AF_UNIX
ProtectHome=yes
```
Không network, không file, không DRM master. Chỉ lấy framebuffer handle.

### Input injection (không cần root)
```udev
KERNEL=="uinput", GROUP="input", MODE="0660", OPTIONS+="static_node=uinput"
KERNEL=="uhid",   GROUP="input", MODE="0660", OPTIONS+="static_node=uhid"
```
`/dev/uinput` → mouse/keyboard ảo
`/dev/uhid` → gamepad ảo (DS4 dùng driver `hid-playstation` của kernel, Xbox 360 fallback)

Cần user thuộc group `input` (log out/in sau khi thêm).

### PAM config
```
/usr/lib/pam-configs/remio-desktop
```
Tạo logind session `Class=user, Type=x11` **không có seat** cho private desktop. Đây là cách đúng để chạy X server trong container-like session mà không chiếm màn hình vật lý.

---

## Android Client

**Package:** `com.remio.client` v4.0.1 (versionCode 101)
**minSdk 32 (Android 12), targetSdk 36**
**Split APK:** base + arm64-v8a + mdpi

### Stack
```
UI        : Jetpack Compose
Async     : kotlinx.coroutines + Flow
HTTP      : OkHttp
Serial    : kotlinx.serialization
Firebase  : Auth, Crashlytics, Messaging, Performance
Native    : libremiostream.so (11.9 MB), libremioclipboard.so (1.4 MB)
Barcode   : ML Kit (barcode_ssd_mobilenet_v1, oned_*) cho QR scan
```

### Native libs
```
libremiostream.so      11.9 MB  — engine + libwebrtc + FlatBuffers
libremioclipboard.so    1.4 MB  — clipboard JNI
libbarhopper_v3.so      4.9 MB  — ML Kit barcode
libconscrypt_jni.so             — TLS (Play build)
libcrashlytics*.so
libdatastore_shared_counter.so
```

### PairIP (chống sideload)

```
com.pairip.application.Application
com.pairip.licensecheck.LicenseActivity
com.pairip.licensecheck.TrialClient
com.pairip.licensecheck.TrialStatus
com.pairip.licensecheck.RepeatedCheckMetadata
```

Manifest khai báo `LicenseActivity` non-exported. Khi app start, `com.pairip.application.Application` chạy license check với Play Store qua Billing (`com.android.vending.BILLING`, `CHECK_LICENSE`). Nếu không có license → `System.exit(0)`.

Logcat thật khi sideload:
```
I om.remio.client: System.exit called, status: 0
W ActivityTaskManager: Activity top resumed state loss timeout
   for ... com.remio.client/com.pairip.licensecheck.LicenseActivity
```

**Hệ quả:** bản APK này **phải** cài từ Google Play để chạy. Cài bằng `adb install-multiple` sẽ tự thoát. Đây không phải lỗi file — nó là license enforcement.

Trong JNI có `Java_com_remio_stream_ConnectorNative_blockForVersion` — không liên quan PairIP, đó là signaling version gate.

### Permissions (không có gì nguy hiểm)
```
INTERNET, ACCESS_NETWORK_STATE, CAMERA, RECORD_AUDIO, VIBRATE,
USE_BIOMETRIC, USE_FINGERPRINT, WAKE_LOCK, POST_NOTIFICATIONS,
FOREGROUND_SERVICE (+SPECIAL_USE, +MICROPHONE),
BILLING, CHECK_LICENSE, READ_GSERVICES, C2DM_RECEIVE
```
Không có SMS, không accessibility, không notification-listener — đúng như Remio giải thích trên trang download.

### Classes (350 class `com.remio.*`)
```
com/remio/streaming/models   228  ← toàn bộ protocol model
com/remio/client/gamepad      55
com/remio/client/data         37
com/remio/client/ui           16
com/remio/stream               6  ← JNI bridge
com/remio/clipboard            3
com/remio/usblink              1
```

228 model class trong `streaming/models` = protocol schema dưới dạng Kotlin sealed class. Đây là **nguồn tốt nhất để đọc protocol** vì Kotlin giữ tên field.

---

## Android Host (beta)

**Package:** APK 64 MB, v4.0.0, minSdk 32

### Kiến trúc
```
com/remio/host/server    38 class  (Server, Protocol, Session, DisplayBridge, InputInjector, VideoEncoder…)
com/remio/host/core       2 class  (HostCoreNative wrapper)
com/remio/host/service    2
com/remio/host/ui         2
com/remio/host/webrtc     1
com/remio/host/elevation  1
com/remio/host/boot       1
```

### Native
```
libremiohost.so   1.3 MB  — HostCoreNative (75 JNI function)
libremiostream.so 11.8 MB — engine
libspake2.so      28 KB   — SPAKE2 PAKE
libconscrypt_jni.so
```

### Wire protocol riêng (mirror mode)

`com.remio.host.server.Protocol` — **không phải WebRTC**, đây là protocol TCP thuần để mirror screen qua ADB:

```
MAGIC            4 byte
VERSION          6
TOKEN_LENGTH     32

PACKET_VIDEO        1
PACKET_AUDIO        2
PACKET_STREAM_INFO  3
PACKET_HEARTBEAT    4

FLAG_REPEAT         1
FLAG_KEYFRAME       2
FLAG_CONFIG         16

CODEC_H265          1
CODEC_H264          2

CONTROL_AUDIO        16
CONTROL_LAUNCH       17
CONTROL_TOUCH        18
CONTROL_SESSION_ACTIVE 19
CONTROL_RESIZE       20
CONTROL_TEXT         21
CONTROL_HOME         23
CONTROL_KEY          24
CONTROL_REPEAT_FRAME 25
CONTROL_MOUSE_MOVE   26
CONTROL_MOUSE_BUTTON 27
CONTROL_SCROLL       28
CONTROL_SET_BITRATE  29
CONTROL_GAMEPAD_REPORT 30
CONTROL_GAMEPAD_UNPLUG 31
CONTROL_GAMEPAD_PLUG   32
CONTROL_REQUEST_KEYFRAME 33
```

Có 16-bit/8-bit gap (22 không dùng) — có thể đã bỏ message.

### Cách chạy
```
app_process / com.remio.host.server.Server mode=mirror
```
Qua ADB shell → chạy dưới UID `shell` (2000), có quyền:
- `screencap` / `SurfaceControl` để capture
- `input` command / `injectInputEvent` để inject
- `MediaCodec` để encode
- `app_process` để chạy Java code hệ thống

**Đây là lý do phải bật Wireless debugging.** Không có root, không cần app đặc quyền.

### SPAKE2

`libspake2.so` → `io.github.muntashirakon.crypto.spake2.Spake2Context`.

SPAKE2 = Password-Authenticated Key Exchange. Dùng **PIN** làm password, cả hai bên derive key mà **không truyền PIN qua dây**. Đây là điều đúng: PIN 6 số nếu truyền plaintext thì sniff được; SPAKE2 biến PIN thành shared secret với zero-knowledge.

JNI host-core: `learnLanPin`, `pairWithCode`, `pairNearby`.

### HostCoreNative (75 hàm)
```
Device roster  : rosterJson, rosterFilterThreshold, isPaired, addPendingRemoval,
                 clearPendingRemoval, pendingRemovalIds, removeDevice, setNickname
Trust          : trustViaAccount, recordAccountFacts, recordCapabilities, blockedIds
                 block, unblock, blockForGood, staysBlocked
Pairing        : pairWithCode, pairNearby, lanPairing, learnLanPin, pinRotated
Session        : admission, markConnected, markDisconnected, isSessionResume,
                 classifyPeerLeft, shouldStartPendingSession, shouldRestartPendingOnResume
File transfer  : ftCreate, ftStart, ftSend, ftDeliver, ftCancel, ftCancelQueued,
                 ftSetLocked, ftSessionDidEnd, ftActiveJson, ftHistoryJson,
                 ftHistoryClear, ftHistoryRemove, ftUpdatePeerName
Display        : resolveSurface, displayName
Power          : powerWakeWaitMs
Events         : eventRecord, eventsJson, eventsClear, eventsMarkViewed,
                 eventsHaveUnseenAttention, eventsRecentWarningJson
Capture idle   : captureAliveButIdle, captureIdleStep
Still image    : stillCreate, stillDestroy, stillHoldPeriodMs, stillNextDueUs,
                 stillOnChange, stillOnRepeat, stillOnSubmit
Lease          : leaseMs, leaseRenew, leaseRenewIfLessThanMs, leaseWantsRenewal
Misc           : deviceJson, devicesJson, devicesOpen, devicesImportLegacy,
                 cloudLookupTimeoutMs, linkQuality, routeInbound,
                 pendingConfigBacklogLimit, returnsViaAccount,
                 supersededMemoryMs, recordReport
```

`lease*` = authorization lease, khớp với `hostSetAuthorizationLease` bên engine. Cho phép thu hồi quyền host từ xa.

`still*` = **still image** subsystem: khi màn hình không đổi, gửi một ảnh tĩnh, refresh theo `stillHoldPeriodMs` / `stillOnRepeat`. Tiết kiệm pin cực lớn cho Android host.
