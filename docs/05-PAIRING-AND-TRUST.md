# 05 — Pairing, Trust, Identity

## 1. Bốn đường pairing

| Đường | Transport | Dùng khi |
|---|---|---|
| **PIN / Device ID** | signaling (relay) | mặc định, cross-network |
| **QR code** | signaling + camera | tiện, cùng phòng |
| **Bonjour `/nearby-pair`** | mDNS + LAN TCP | cùng mạng, không cần internet |
| **USB cable (AOA)** | USB | Android ↔ Host, không mạng |
| **Account trust** | Firestore | đã sign-in cả hai bên |

## 2. PIN pairing

### Cơ chế

Từ spec + binary:

```
1. Host hiển thị Device ID + PIN (6 số)
   - PIN rotate mỗi 5 phút
   - 5 lần sai → PIN mới NGAY (không đợi hết 5 phút)
2. Client gửi PairValidate{ deviceId, pin } qua signaling
3. Host so sánh constant-time, trả PairConfirm{ accepted, reason }
4. Host lưu device vào trust list, cấp deviceKey
```

JNI surface:
```java
String sendPairValidate(long h, String peerId, String pin)   // trả msgId
boolean sendPairConfirm(long h, String peerId, boolean ok, String reason)
boolean sendPairRevoke(long h, String peerId)
String sendPairWithdraw(long h, String peerId)               // client rút yêu cầu
boolean sendPairWithdrawApplied(long h, String peerId)
```

Host-core (Android Host JNI) có thêm:
```
pairWithCode(...)      ← pair bằng PIN
pairNearby(...)        ← pair bằng LAN presence
isPaired(...)
learnLanPin(...)
pinRotated             ← event
```

`learnLanPin` là chi tiết thú vị: sau khi pair qua LAN, host **học PIN** để lần sau reconnect LAN không cần PIN. Đây là trust caching theo path.

### Pairing timeout
```
CFG_PAIRING_TIMEOUT   (index 10)
```
Binary có literal `"Pairing timed out"`. Không có giá trị cụ thể đọc được, nhưng `remio-client-defaults.json` cho `waitingForOffer: 15.0` và spec nói PIN sống 5 phút.

### PairWithdraw — quan trọng

Có **hai chiều** withdraw:
```
Client → Host : PairWithdraw          (client huỷ yêu cầu)
Host → Client : PairWithdrawApplied   (host xác nhận đã huỷ)
Host → Client : PairWithdrawResult    (kết quả cuối)
```
Đây là ba bước để tránh race: nếu client huỷ đúng lúc host đang confirm, phải có trạng thái trung gian. Nhiều tool bỏ qua bước này và sinh "ghost pairing" — device đã pair nhưng user tưởng chưa.

## 3. Device identity

### Cấu trúc

```
DeviceIdentity
├── deviceId      (opaque, không gắn thông tin cá nhân)
├── deviceKey     (X25519? Ed25519?)
└── displayName
```

Từ binary:
```
com.remio.deviceId
com.remio.devicekey
com.remio.host.devicekey
com.remio.client.lanidentity
com.remio.host.lanidentity
KeychainDeviceKeyStore
DeviceKeyStore
Remio_Signaling_DeviceKeyRotateMessage
```

Crypto primitives có mặt: `X25519` ×13, `Ed25519` ×2, `HKDF` ×5, `Sha-256`, `ChaCha20`, `Poly1305`, `AES256`, `HMAC-SHA256`.

Suy luận hợp lý:
- **Ed25519** để ký (identity signing) — 2 lần xuất hiện, ít, có thể chỉ dùng cho một mục đích.
- **X25519** để trao đổi khoá (ECDH) — 13 lần, dùng nhiều chỗ.
- **HKDF** derive key từ shared secret.
- **AES-256** cho at-rest storage (device key trong Keychain).
- **ChaCha20-Poly1305** cho TLS 1.3 cipher suite hoặc file encryption.

`Remio_Signaling_DeviceKeyRotateMessage` = **device key có thể rotate**. Có nghĩa là key không phải vĩnh viễn; nếu bị lộ, rotate mà không mất trust.

### Lưu trữ

| OS | Nơi lưu | Bằng chứng |
|---|---|---|
| macOS | Keychain (`kSecClass` + service `com.remio.devicekey`) | `KeychainDeviceKeyStore`, `KeychainWrapper`, `AuthKeychainServices` |
| iOS | Keychain `kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly` | whitepaper |
| Windows | DPAPI / Credential Manager | (không đọc được từ mac binary) |
| Linux | file private trong `$XDG_DATA_HOME` | systemd `ReadWritePaths=/var/lib/remio` |
| Android | EncryptedSharedPreferences / Keystore | (libconscrypt_jni.so có mặt) |

## 4. LAN discovery — Bonjour

```
NSBonjourServices = ["_remio._tcp"]
```

### Cơ chế

```
Host:  MdnsResponder::advertise(Service)     ← đăng ký _remio._tcp
Client: NearbyHostBrowser                    ← browse
        NearbyPairingListener                ← lắng nghe
        NearbyPairingChannel
        WakeKnock                            ← đánh thức host đang sleep
```

JNI:
```java
String[] hostAd(String serviceName, String deviceId, String displayName)  // tạo TXT record
String[] parseAd(String[] txtRecord, String[] outFields)                  // parse
String   shownAddress(String host, int port)                              // format "192.168.1.5:4711"
long     identityCreate(String deviceId, String pubKey, Object callback)
String   identityFingerprint(long id)                                     // fingerprint công khai
```

TXT record keys đọc được (từ đếm string): `id=`, `name=`, `host=`, `uid=`, `slot=`, `role=`, `cap=`.

Suy ra format advertisement:
```
_remio._tcp
  <instance>._remio._tcp.local
  TXT:
    id=<deviceId>
    name=<displayName>
    host=<hostname>
    uid=<relayUid?>        (chỉ khi đã auth)
    slot=<n>               (slot index)
    role=host|client
    cap=<hex caps bitmap>
  SRV: <port>
  A/AAAA: <ip>
```

### LanIdentity

```
remio::stream::engine::net::LanIdentity
identityFingerprint(long)   → string
```
Host và client trao đổi **fingerprint** qua TXT, rồi dùng fingerprint để xác thực kênh LAN. Đây là **trust out-of-band** cho LAN: nếu fingerprint khớp với cái đã lưu từ lần pair trước, không cần PIN lại.

Log: `checkLanIdentity(uid, vector<lan::Candidate>)` — kiểm tra identity trên tất cả candidate cùng lúc.

### WakeKnock — đánh thức host

```
remio::stream::engine::net::WakeKnock
com.remio.nearby-pair.knock
knock(deviceId:findWithin:connectWithin:)     ← Swift signature
```

Cơ chế: gửi UDP packet có `punch::kTag` (magic) tới broadcast/multicast để đánh thức host đang sleep. Khác Wake-on-LAN vì nó cần host trả lời được (WoL chỉ bật máy, không đảm bảo OS lên và host app chạy).

Có `hostWakeWaitMs` / `powerWakeWaitMs` trong tunables.

## 5. LAN transport

```
remio::stream::engine::net
├── LanConnection           ← kết nối đã pair
├── LanPairingConnection    ← kết nối đang pair
├── ServerConn              ← host side
├── PairingConn             ← host side, pairing
├── SocketStream
├── NearbyQuestion          ← query, có callback trả lời
└── MdnsResponder
```

JNI:
```java
long  hostCreate(long id, long relayH, String deviceId, String name, String pubKey, LanHostDoor door)
void  hostSetEnabled(long h, boolean on)
void  hostAnswer(long h, long conn, boolean accept)
void  hostSetName(long h, String name)
void  hostNetworkChanged(long h)
void  hostDestroy(long h)
long  clientCreate(long id, String deviceId, boolean autoConnect, LanClientSession cb)
boolean lookUp(long c, String deviceId, long timeoutMs)
void  addSighting(long c, String deviceId, String name, String addr, int port, int rttMs, byte[][] addrs, int[] ports)
void  removeSighting(long c, String deviceId)
void  cancelPair(long c)
void  forget(long c, String deviceId)
void  setListVisible(long c, boolean on)
void  networkChanged(long c)
```

`addSighting` nhận **nhiều địa chỉ** cho cùng một device (`byte[][] addrs`, `int[] ports`) — vì một máy có thể có nhiều interface (Wi-Fi + Ethernet + VPN). Client thử song song.

`setListVisible` = chế độ hiển thị: chỉ device đã pair, hay tất cả device thấy được. Đây là setting "Discoverable".

## 6. USB cable pairing (Android AOA)

```
remio::usblink
├── AoaHost                 ← host phía Mac/Windows
├── MacAoaHost              ← IOKit implementation
├── IOKitPipe
└── BytePipe

remio::stream::engine::cable
├── Hub                     ← hub nhiều cable link
└── CableSocket
```

JNI:
```java
void  nativeAttach(long handle, ...)
void  nativeDetach(long handle)
boolean rs_engine_start_cable_computer(...)
```

Cơ chế: AOA = Android Open Accessory. Host đóng vai USB host, Android đóng vai accessory. Nhờ đó Android mở được socket qua USB mà không cần ADB.

`cable::Hub::attach(unique_ptr<usblink::BytePipe>, bool, string, function<void(const usblink::Hello&)>, Events)` — có `usblink::Hello` nghĩa là có handshake riêng trên cable, không phải raw byte stream.

`DownReason` = enum lý do cable down (rút dây, protocol error, version mismatch…).

Dùng khi: cùng máy, muốn latency cực thấp (USB < 1 ms vs Wi-Fi 3-10 ms) hoặc không có mạng.

## 7. Account trust (Firestore)

```
Firestore project: remio-ad0b1
Collections (từ string đếm): devices (456), feedback (30), presence (19), subscriptions (5), users (2)
```

Flow:
```
1. Sign in Google (OAuth) → Firebase Auth ID token
2. Client đọc /users/{uid}/devices        ← device list đồng bộ
3. Host cũng đọc cùng collection
4. Message có trường account proof → host verify
```

JNI host-core:
```java
String[] rosterJson(...)          ← danh sách device từ account
String   rosterFilterThreshold(...)
boolean  trustViaAccount(...)
void     recordAccountFacts(...)
void     recordCapabilities(...)
```

`trustViaAccount` = pair không cần PIN nếu cùng account. Đây là tính năng "auto-pair" trong changelog 3.0: "auto-pair switch for a signed-in account's own devices".

Chú ý mô hình bảo mật: **account trust vẫn phải qua host**. Comment trong systemd unit:
> "a host only accepts connections that present proof of your account's auth"

Nghĩa là account không phải universal key — host vẫn quyết định. Đúng thiết kế.

## 8. Guest access

```
GuestInvite      → GuestRedeem     → GuestStatus
```
JNI:
```java
String  createGuestInvite(long h, String peerId, int perms, long ttlMs)
String  redeemGuestCode(long h, String code)
boolean sendGuestStatus(long h, String[] peerIds, long[] statuses)
boolean revokeGuestInvite(long h, String code, String reason)
void    queueGuest(PendingGuest)     ← host side
```

Enum: `GuestOutcome`, `GuestPermissionBits`.

Flow: host tạo invite code (có TTL + quyền hạn), gửi link `https://remio.net/guest` cho người khác. Người đó mở link, không cần cài app? (có thể web client — `http://remio.net/guest` trong strings). Redeem → join session với quyền giới hạn.

`GuestInControl` / `GuestInView` / `GuestOnWaiting` / `GuestRefused` — guest có thể chỉ xem hoặc điều khiển, và có hàng đợi nếu host đang bận.

## 9. Participant permissions

```
SessionAuthority
ParticipantPermissionBits
ParticipantPermissionRequest
ParticipantList
ParticipantNotice / ParticipantNoticeKind
ParticipantControlAction / ParticipantControlRequest
ParticipantPointer
```

Đây là **multi-participant** — nhiều client cùng xem/điều khiển một host, có phân quyền. Khớp với `CFG_CAPS_MULTI_ACTIVE`.

`sendActiveChanged` + `sendTakenOver` = khi hai client cùng điều khiển, một cái "already_helping", cái kia "taken over". Có hai literal `alreadyhelping` và `already_helping` trong binary.

## 10. Bảng: ai tin ai

| Quan hệ | Xác thực bằng | Có thể revoke |
|---|---|---|
| Device → Relay | JWT 24h, device-bound | có (token hết hạn) |
| Host → Relay | JWT | có |
| Client → Host (lần đầu) | PIN / QR / LAN / account | — |
| Client → Host (sau) | deviceKey đã lưu | có (PairRevoke) |
| Client → Host (LAN) | LanIdentity fingerprint | có (forget) |
| Media | DTLS certificate fingerprint (SDP) | per-session |
| Presence | Relay signature | per-message |

Điểm quan trọng: **Relay không biết device nào trusted**. Trust list nằm hoàn toàn local trên host. Whitepaper nói rõ: "Never transmitted - the server has no knowledge of which devices are trusted." Binary khớp: keychain service `com.remio.devicekey` không có code path gửi nó lên.
