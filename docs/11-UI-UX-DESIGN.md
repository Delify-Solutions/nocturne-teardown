# 11 — UI / UX Design System (dịch ngược từ sản phẩm)

Nguồn: 4 890 key `Localizable.strings` (macOS, đã convert JSON) + 1 943 string resource (Android) + SwiftUI type names + Swift package bundle.
Raw: `notes/l10n/en-mac-full.json`, `notes/l10n/en-android-full.json`.

Đây là **bản thiết kế đầy đủ** đọc được từ sản phẩm — không phải phỏng đoán. String key mang cấu trúc IA; value mang giọng văn; type name mang hệ hình ảnh.

---

## 1. Kiến trúc thông tin: 4 surface

Key luôn có dạng `<surface>.<area>.<kind>.<detail>`:

```
surface ∈ { client, host, common, touchpad }
```

| surface | Số key | Nghĩa |
|---|---|---|
| `client` | 3 209 | app điều khiển (Mac/Win/iOS/Android/tvOS/visionOS) |
| `host` | 1 214 | app bị điều khiển (Mac/Win/Linux/Android) |
| `common` | 392 | dùng chung hai bên |
| `touchpad` | 75 | chế độ trackpad (client cầm điện thoại) |

**Hệ quả thiết kế:** đây **không** phải một app. Đây là **hai app** (Host và Client) dùng chung một design system, cộng một tiện ích thứ ba (touchpad mode). String namespace tách tuyệt đối — không có key nào dùng cả hai bên mà không qua `common`.

## 2. Khu vực (area) — trọng số màn hình

| area | key | % |
|---|---|---|
| `client.stream` | 797 | 16.3% |
| `host.mac` | 368 | 7.5% |
| `client.connection` | 229 | 4.7% |
| `client.gamepad` | 212 | 4.3% |
| `client.android` | 184 | 3.8% |
| `client.ios` | 183 | 3.7% |
| `client.settings` | 179 | 3.7% |
| `client.devices` | 172 | 3.5% |
| `host.devices` | 167 | 3.4% |
| `client.mac` | 163 | 3.3% |
| `client.display` | 148 | 3.0% |
| `host.window` | 133 | 2.7% |
| `host.android` | 129 | 2.6% |
| `host.linux` | 120 | 2.5% |
| `client.pro` | 111 | 2.3% |

**Đọc được gì:** `client.stream` (phiên đang chạy) chiếm 1/6 toàn bộ chữ nghĩa. Đó là màn hình đắt nhất. `connection` đứng thứ ba — tức là **xử lý lỗi kết nối được đầu tư ngang với tính năng**. Đây là bài học lớn: họ không coi error state là phụ.

`gamepad` (212) nhiều hơn `settings` (179) — họ coi gamepad là first-class, không phải phụ kiện.

## 3. Loại (kind) — hệ thống thành phần

| kind | số | Vai trò |
|---|---|---|
| `label` | 987 | nhãn cứng, ngắn |
| `body` | 608 | đoạn giải thích |
| `title` | 292 | tiêu đề |
| `action` | 186 | nút/CTA |
| `stream` | 179 | thuộc phiên |
| `settings` | 154 | |
| `display` | 137 | |
| `duo` | 129 | chế độ laptop |
| `status` | 116 | trạng thái sống |
| `board` | 102 | panel trượt |
| `pair` | 98 | |
| `error` | 95 | |
| `devices` | 93 | |
| `permissions` | 80 | |
| `hint` | 78 | |
| `verdict` | 73 | **phán quyết lỗi có cấu trúc** |
| `alert` | 62 | |
| `window` | 61 | |
| `auth` | 60 | |

**`verdict` là phát hiện quan trọng nhất.** 73 key có tên `verdict` — không phải `error`. Đây là hệ thống chẩn đoán: mỗi verdict có `title` + `body` + đôi khi `step*` hướng dẫn sửa. Xem mục 7.

## 4. Hệ hình ảnh: "Nocturne"

Tên design system đọc được từ symbol: **Nocturne**. Cùng tên với thư mục asset của website (`/img/nocturne/...`) — **một hệ thiết kế dùng chung cho web và app**, không phải hai hệ riêng.

### Component gốc

```swift
Nocturne                    // root
NocturneBackground
NocturneChrome              // khung cửa sổ
NocturnePanelShell          // vỏ panel
NocturnePanelBackground
NocturneInset               // vùng lõm
NocturneDivider
NocturneRow                 // hàng settings
NocturneRowTitleLabel
NocturneSliderRow
NocturneMacRowSwitchStyle   // toggle kiểu macOS
NocturnePillButton          // nút dạng viên
NocturnePillGround
NocturnePillLabel
NocturneChip                // chip chọn nhanh
NocturneEyebrow             // nhãn nhỏ trên tiêu đề
NocturneFootnote            // chú thích chân
NocturneCloseButton
NocturnePopDim              // lớp mờ dưới popover
```

Đây là **design system thực thụ**, không phải style rải rác: có `Eyebrow` (nhãn phân loại trên title — pattern editorial), `Pill`/`Chip` (lựa chọn nhanh), `Inset` (phân cấp không gian), `PopDim` (modal scrim).

### Hệ glass (chất liệu)

```swift
RemioGlass
RemioGlassTier               // 3 bậc độ dày
RemioGlassBackdropModifier
RemioGlassSurfaceModifier
RemioGlassModifier
RemioGlassButtonModifier
RemioGlassActionCard
RemioShadow / RemioShadowLayer / RemioShadowModifier / RemioShadows
```

`RemioGlassTier` = có **bậc** độ dày glass. Đây là chi tiết quan trọng: material không phải một giá trị, mà là thang — panel nổi trên panel cần khác độ dày.

### Typography

```
InterTight.ttf        ← font chính (Inter Tight, geometric sans)
JetBrainsMono.ttf     ← font cho số liệu/code/terminal
```

Hai font, không hơn. `JetBrainsMono` phục vụ stats overlay, terminal, device ID/PIN — nơi số phải đọc được chính xác. Đây là quyết định đúng: PIN cần monospace.

### Icon

SF Symbols qua enum `ToolbarItemType`, mỗi item có **hai** icon:

```kotlin
ToolbarItemType(
    icon = "Outlined.Monitor",        // chưa chọn
    selectedIcon = "Filled.Monitor",  // đang chọn
    shortcutHint = "⌘L",
    deepLinkSlug = "display",
    premiumFeature = …,
    isNewDestination = …,
)
```

Pattern: icon `Outlined` ↔ `Filled` cho trạng thái chọn. Đây là chuẩn Apple (tab bar), nhưng họ áp dụng cho cả toolbar.

### Màu theo thiết bị: Finish

```
Midnight, Starlight, Space Black, Silver, Sky Blue, Blush, Citrus, Indigo
```

Đây là **tên màu của Apple product**. Remio cho client chọn "finish" — tức là app đổi theme theo màu máy bạn đang dùng. Chi tiết nhỏ nhưng tạo cảm giác native sâu.

## 5. Client — màn hình phiên (797 key)

### Toolbar

17 item, có shortcut và deep link:

| Item | Icon | Shortcut | Slug | Ghi chú |
|---|---|---|---|---|
| Keyboard | — | ⌘K | `keyboard` | |
| PiP | `Filled.PictureInPicture` | ⌘P | `pip` | |
| Zoom | `Filled.ZoomIn` | ⌘= | `zoom` | |
| Mode | `Filled.SwapHoriz` | ⌘⇧M | `mode` | |
| Apps | `Filled.Apps` | ⌘⇧A | `apps` | |
| Files | `Filled.Folder` | ⌘F | `files` | |
| Clipboard | `Outlined/Filled.ContentPaste` | — | `clipboard` | |
| Display | `Outlined/Filled.Monitor` | ⌘L | `display` | |
| DynamicResolution | `HighQuality` | ⌘R | `resolution` | |
| Settings | — | ⌘, | `settings` | |
| Info | — | ⌘I | `info` | |
| Help | `AutoMirrored.Filled.Help` | ⌘/ | `help` | |
| Audio | — | — | `audio` | |
| Gamepad | — | — | `gamepad` | |
| DuoDeck | `Filled.Laptop` | — | `duo` | |
| Feedback | — | — | `feedback` | |

Mọi item có `deepLinkSlug` → **mở trực tiếp panel bằng URL** `remio://…/display`. Đây là lý do có `CFBundleURLSchemes: ["remio"]`.

`isNewDestination` = flag đánh dấu item mới → badge "new". Cách họ ship tính năng mà user phát hiện được.

### Stats overlay — telemetry hiển thị cho user

Không giấu số. 30+ field hiện được:

```
Latency (§) · RTT · Jitter · Jitter Buffer · Packet Loss · Loss Feedback
Frame drops · FPS · Avg FPS · Bitrate · Audio Bitrate · Codec · Video Codec
Decode (Hardware/Software) · Decode Time · Frames decoded · Host processing
Latency breakdown · Total · Data received · Total Data · Total Setup
UDP %@ · Video restored · Current · Sent shortcut %@
```

`Latency breakdown` = tách latency thành chặng: **network transit → decode → render**. Có cả `Host processing` riêng. Đây là thiết kế chẩn đoán: user biết chậm ở đâu, không chỉ biết chậm.

`StatsOverlayCorner` = overlay đặt được 4 góc.

### Verdict — hệ chẩn đoán lỗi (73 loại)

Không phải "Error 500". Mỗi lỗi có **title + body + bước sửa**:

| Verdict | Title | Việc user làm |
|---|---|---|
| `hostSilent` | Your computer isn't responding | "It's online, but isn't answering" |
| `noVideoScreenRecording` | Remio Host can't record that Mac's screen | System Settings › Privacy › Screen Recording |
| `noVideoNeedsPermission` | Screen sharing isn't allowed yet | Open Host, allow |
| `lanNotListening` | Remio Host isn't open on that computer | Open it |
| `lanPairNeeded` | Pair once on this network | Pair offline |
| `lanUnreachable` | Couldn't reach the computer on this network | "network may keep devices apart" |
| `lanHostChanged` | This computer has changed | "may have been reinstalled" |
| `pathBlocked` | No connection path could be opened | "network is blocking, even through relay" |
| `relayStuck` | Connection server isn't answering | Wait |
| `noVideoWeakLink` | Connected, but picture can't get through | |
| `noVideoRepeated` | Still no picture from %@ | **multi-step guide** |
| `hostSharingOff` | Sharing is off on that computer | "someone at that computer turned it off" |
| `hostQuit` | Remio Host was quit | Reopen |
| `hostShutDown` | Someone signed out, or it was shut down | |
| `noVideoRemoteDesktop` | The Remote Desktop window is minimized | |
| `noVideoHostCapture` | Your computer couldn't produce a picture | |
| `noVideoEncoder` | That computer couldn't start its video encoder | Restart |
| `noVideoNoDisplay` | That computer has no screen to share | |
| `noVideoNoDesktop` | That computer has no desktop to show | |
| `authRejected.bodyClock` | "Your device's date and time seem wrong" | ← chẩn đoán **nguyên nhân gốc**, không phải symptom |
| `decoderUnavailable` | This device can't play the stream | |
| `cycleCap` | Connecting is taking too long | |
| `answerLost` | The connection setup didn't get through | |
| `renegotiation` | The connection dropped | |
| `hostHasSecondDisplays` | Second display in use | |
| `offlineNotHere` | No internet, and this computer isn't on this network | |

**Đây là thứ đáng copy nhất trong toàn bộ UI.** Họ phân biệt:
- `noVideo` vs `noVideoNeedsPermission` vs `noVideoScreenRecording` vs `noVideoEncoder` vs `noVideoHostCapture` vs `noVideoNoDisplay` — sáu nguyên nhân khác nhau, sáu hướng dẫn khác nhau.
- `lanNotListening` (host app chưa mở) vs `lanUnreachable` (mạng chặn) vs `lanPairNeeded` (chưa pair offline) vs `lanHostChanged` (đã cài lại).
- `authRejected` vs `authRejected.bodyClock` — cùng lỗi, nhưng nếu **đồng hồ máy sai** thì nói đúng nguyên nhân.

Viết sai một cái là user mất 20 phút mò. Đây là chỗ phân biệt sản phẩm trưởng thành với demo.

### Quality preset

Ba preset, mỗi cái map vào WebRTC `degradationPreference`:

```
Low latency · Low latency, adaptive · Ultra-low latency
```

Và label: `Best quality`, `Auto balance`, `Bandwidth efficient`, `Broadest compatibility`, `Balanced`.

## 6. Chế độ Duo — UX đặc trưng nhất

`client.stream.duo.*` = 129 key. Đây là **biến iPhone thành laptop**: nửa dưới màn hình thành bàn phím + trackpad + phím tắt.

### 7 deck mode

```
Auto · Comfort · Game · Studio · iPhone keyboard · Shortcuts · Full
```

### Thành phần

```
a11y.arrows / a11y.pointingStick / a11y.scrollHint   ← accessibility đầy đủ
apps.action.addShortcut / apps.label.readyMade / apps.label.yourOwn
apps.shortcut.lastApp / missionControl / showDesktop / taskView
deck.*  finish.*
game.useTrackpad / game.usingController
hint.fold   "Stand your iPhone half-open on a table to use the lower half"
```

`a11y.pointingStickHint`: "Push in a direction to move the pointer. The farther, the faster." — mô tả **ánh xạ vật lý**, không mô tả nút.

`hint.fold` = họ dạy user **gấp máy đứng trên bàn**. Chi tiết UX rất cụ thể, không ai nghĩ tới nếu không thử với người thật.

## 7. Host — cửa sổ (133 key)

### 5 tab (từ changelog 3.0, xác nhận bằng key)

```
Connect · File sharing · Devices · Permissions · Settings
```

### Trạng thái (13)

```
Off · Paused · Sharing · Not ready · No connection · Retrying
Ready · waiting for a device
Waiting for the first device…
Not accepting new devices for now
Pairing works, but nothing is being shared
Pairing works while you grant the permission
Can't show the screen - retrying
Sharing is off
```

Điểm tinh tế: **"Pairing works, but nothing is being shared"** — họ tách pairing khỏi sharing. Hai trạng thái độc lập. Đây là lý do `host.window.body.pairingUnaffected`: "The QR code and PIN keep working - the current session isn't affected."

### Pairing code

```
PAIR A DEVICE
%1$@ LEFT                    ← đếm ngược
JUST CHANGED · %1$@ LEFT
NEEDS INTERNET               ← khi mất mạng
Each code pairs one device and changes every 5 minutes.
Scan the QR code, or type the Device ID and PIN below.
```

`NEEDS INTERNET` là trạng thái riêng — PIN không sinh được khi offline. Không để user nhìn PIN chết rồi đoán.

### Guest link (49 key)

```
Invite someone to help
Allow control · View only · Allow controller
It works once, for the next %1$lld minutes
They get in once with a code, without pairing. You'll be asked before…
Their mouse and keyboard wait until you answer.
You can also press Esc twice on this computer's keyboard to stop
On this Mac a game controller moves the pointer and presses keys
```

**Host giữ quyền phủ quyết.** Guest không vào được cho tới khi người ngồi trước máy đồng ý. Và có **escape hatch vật lý**: Esc hai lần = dừng. Đây là thiết kế bảo mật đúng — không có đường nào để guest chiếm máy mà người thật không biết.

### Devices page (167 key)

```
Block… · Remove… · Rename · Revoke everyone's access…
Disconnect - access stays
Its access to this computer is revoked right away, and the pairing…
This device got in through the account, so it will be trusted again…
Every computer on %1$@ loses this device, not just this one.
```

`Disconnect - access stays` vs `Block` vs `Remove` — **ba mức thu hồi khác nhau**:
1. Disconnect: ngắt phiên, vẫn tin.
2. Block: thu hồi ngay, cấm cả account.
3. Remove: xoá khỏi danh sách.

Và họ cảnh báo đúng cái bẫy: nếu device vào qua account, block ở máy này **không đủ** — phải xoá khỏi account.

### Permissions (63 key)

```
How to turn it on
System Settings → %1$@ → %2$@
Turn on the switch for Remio Host
Come back here - Remio notices by itself
Not in the list? Click + and pick Remio Host
Reset this permission   "Lets macOS ask from scratch. A last resort, not a shortcut."
Still not working?  "restarting the Mac usually clears…"
Work Mac? Send to IT   → mail.subject: "Please allow Remio Host on my Mac"
```

`Send to IT` sinh email soạn sẵn. Đây là feature cho enterprise mà không cần enterprise plan.

`"A last resort, not a shortcut"` — copy viết đúng: nói rõ hệ quả, không khuyến khích.

### Second display (54 key)

```
Use as Second Display
Extends your computer's desktop onto this device.
Works on the same Wi-Fi, and away from home when your…
Your computer keeps this display for a few seconds while it…
2×: sharp text. 1×: the same size, with softer text
Your computer can't draw this display any smaller, so…
Another device is already this computer's second display. The first…
Display settings are open on your computer.
```

## 8. Settings — 179 key, có phân cấp

```
General · Input & Display · Audio Tuning · Advanced · Debug
```

Mỗi setting có **ba tầng chữ**:
1. `label` — tên.
2. `body` — giải thích hệ quả.
3. `action.whatTheseDo` / `action.whichToChoose` — trợ giúp khi bí.

Ví dụ thật:

```
body.higherValuesMake2  "Higher values make the cursor and scrolling move faster…"
body.inputTrail         "When the connection is slow, a light trail follows your…"
body.requiresFullReconnect  "⚠️ Requires full reconnect. Retransmission re-sends lost…"
body.chroma444DeviceCannot  "This device can't decode 4:4:4 color."
body.hdrScreenCannot        "This screen can't show HDR, so the picture stays in stan…"
body.relayLatencyWarning    "Away from home, Auto usually means a relay - several tim…"
```

**Họ nói thẳng giới hạn.** "This device can't decode 4:4:4" — không giấu, không hứa. Đó là lý do user tin phần còn lại.

`body.requiresFullReconnect` có emoji ⚠️ ngay trong bản dịch — cảnh báo thật sự, không trang trí.

## 9. giọng văn (voice)

Từ 4 890 string, pattern rõ:

| Nguyên tắc | Ví dụ |
|---|---|
| **Nói cái máy làm, không nói cái bạn nên cảm** | "Its screen changes to that device's size" |
| **Không xin lỗi** | không có "Sorry", "Oops", "Unfortunately" |
| **Câu ngắn, chủ ngữ là vật** | "Pairing works, but nothing is being shared" |
| **Hệ quả trước, cách sửa sau** | "It's online, but isn't answering the connection request" |
| **Đặt tên chính xác** | `Finish`, `Deck`, `Verdict`, `Eyebrow` — không có "Item 1" |
| **Để user tự quyết** | "A last resort, not a shortcut" |
| **Thừa nhận giới hạn** | "This computer can't draw this display any smaller" |
| **Không viết hoa giả** | chỉ dùng ALL CAPS cho label trạng thái (`CURRENT SESSION`, `PAIR A DEVICE`) |

Không có một câu nào kiểu "Oops! Something went wrong 😅". Lỗi được đặt tên và giải thích.

## 10. Bản đồ màn hình (dựng lại từ key + view type)

```
HOST (macOS)
├── OOBE
│   ├── Allow screen & control        (2 permission)
│   ├── Keep this Mac ready           (open at login / keep awake)
│   └── Sign in (optional)
├── Main window — 5 tab
│   ├── Connect      → PAIR A DEVICE (QR + PIN + countdown), CURRENT SESSION
│   ├── File sharing → Drop files here, queue, history
│   ├── Devices      → roster, 30-day event log, 3 mức revoke, guest link
│   ├── Permissions  → per-permission guide + "Send to IT"
│   └── Settings     → Quality / Input / Display / Audio / Advanced
├── Menubar (tray)
└── Share extension (Share sheet → gửi file)

CLIENT (macOS)
├── OOBE
│   ├── "On the computer you want to control" (install Host)
│   ├── Scan / Enter code / Sign in
│   └── Pick control style
├── Device list (All computers / Favorites / Search)
├── Session
│   ├── Canvas (video)
│   ├── StreamingToolbar (17 item, ⌘ shortcuts, deep link)
│   ├── Panels: Apps · Files · Clipboard · Display · Gamepad
│   │           Audio · Keyboard · Stats · Info · Feedback
│   ├── StatsOverlay (4 góc)
│   └── ConnectionOverlay (verdict khi lỗi)
├── Settings (5 section)
└── Second display mode

CLIENT (Android)
└── Cùng IA, thay toolbar bằng bottom sheet + floating round button
    ("The round button on the screen opens the keyboard, your computer…")
```

## 11. Những gì đáng copy, những gì đáng bỏ

### Copy

1. **Verdict system** — 73 lỗi đặt tên riêng, mỗi cái có hướng dẫn. Đây là thứ tạo cảm giác "phần mềm này hiểu vấn đề của tôi".
2. **Ba tầng chữ mỗi setting** — label / body / help. Không đoán.
3. **Tách pairing khỏi sharing** — hai trạng thái độc lập, hai thông điệp.
4. **Ba mức revoke** — disconnect / block / remove, mỗi mức nói rõ hệ quả.
5. **Host giữ quyền phủ quyết guest + Esc×2** — bảo mật bằng UX, không bằng cảnh báo.
6. **Stats overlay đầy đủ** — không giấu số, tách latency breakdown.
7. **`Nocturne*` + `RemioGlassTier`** — design system có tên, có bậc material, không phải style rải rác.
8. **Outlined ↔ Filled icon pair** — trạng thái chọn rõ.
9. **Deep link slug cho mọi panel** — mở trực tiếp được, tốt cho automation và support.
10. **`Send to IT` sinh email** — enterprise feature không cần enterprise plan.

### Bỏ

- Duo deck (129 key) — cực đặc thù iPhone, chỉ đáng nếu bạn nhắm thị trường đó.
- Finish theming theo màu máy — đẹp nhưng không bán được.
- 17 toolbar item — quá nhiều cho bản đầu; bắt đầu với 8.
- tvOS/visionOS surface — thị trường quá nhỏ.

## 12. Số liệu để lập kế hoạch

| Hạng mục | Số lượng |
|---|---|
| Tổng string UI (macOS) | 4 890 |
| Tổng string UI (Android) | 1 943 |
| Ngôn ngữ | 18 |
| Surface | 4 |
| Area | 40+ |
| Verdict (loại lỗi) | 73 |
| Toolbar item | 17 |
| Panel | 11 |
| Deck mode | 7 |
| Design component (`Nocturne*`) | 17 |
| Font | 2 |
| Icon trạng thái | Outlined/Filled pair |

**Ước lượng công việc UI:** ~4 000 string × 18 ngôn ngữ là khối lượng dịch lớn, nhưng phần khó là **viết** 73 verdict cho đúng — cần người hiểu sản phẩm, không cần dịch giả.
