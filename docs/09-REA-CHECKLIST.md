# 09 — REA Checklist

Mỗi mục: **câu hỏi → cách lấy → độ ưu tiên**.

---

## P0 — Chặn toàn bộ (phải xong trước khi code)

### 1. Enum value của `MessageType`

**Câu hỏi:** `Hello` là số mấy trong union discriminant?
**Cách:**
```bash
# FlatBuffers union discriminant nằm trong field type của table.
# Cách rẻ nhất: decode một frame thật.
```
Hoặc static:
```bash
# Tìm string "MessageType" trong __const, đọc mảng enum liền sau
python3 - <<'PY'
d=open("Remio Host",'rb').read()
i=d.find(b'MessageType\x00')
print(hex(i), d[i:i+200])
PY
```
**Vì sao P0:** không biết discriminant thì không encode được frame nào.

**Cách khác chắc chắn hơn:** relay trả lỗi FlatBuffers verifier rất chi tiết:
```
malformed FlatBuffers message: runtime error:
slice bounds out of range [2037654139:16]
```
Fuzz có kiểm soát: gửi frame với discriminant 0..80, đọc error khác nhau → suy ra bảng.

### 2. Thứ tự field trong `HelloMessage` / `WelcomeMessage`

**Câu hỏi:** `HelloMessage` có field gì, thứ tự nào?
**Cách:** đọc FlatBuffers vtable.
```
Frame layout: [root_offset u32][vtable...][table...]
```
Viết decoder nhỏ trong Python để dump vtable. Soi frame thật từ Remio client (cần MITM hoặc chạy client của mình).

**Verify nhanh:** gửi `HelloMessage` với 1 field là version, xem relay trả gì.
- Nếu decode được → đúng.
- Nếu "malformed" → sai.

### 3. Field name/offset của `SignalingMessage` root

**Câu hỏi:** root table có `type` (discriminant), `payload` (union value), còn gì?
**Cách:** như trên.

---

## P1 — Cần cho MVP

### 4. `ProtocolCaps` bit layout

**Câu hỏi:** `CFG_CAPS_HELLO` = index 12, nhưng là **bit 12** trong `uint32`, hay **phần tử 12** trong `double[]`?
**Đã biết:** `configDefaults(int)[D]` — mảng double. Index 0..19 có ý nghĩa.
**Suy luận:** 12..18 là index trong mảng double, giá trị 0.0/1.0.
**Cách verify:** gọi JNI, in mảng ra.
```java
double[] cfg = SignalingNative.configDefaults(SignalingNative.CFG_COUNT);
// in toàn bộ 20 phần tử
```
**Ai làm được:** chỉ cần một Android device + Frida hook `SignalingNative.configDefaults`, hoặc tự build APK wrapper gọi hàm này.

### 5. `Slot` và `SessionSlotDecl` nghĩa là gì

**Câu hỏi:** slot = display index? peer index? session index?
**Đã biết:** có `setLocalPeer(..., slot: int)`, `SessionSlotDecl { slot, peerId }`, `SlotState`.
**Giả thuyết mạnh:** slot = **display slot** trong multi-display. Host có N display, mỗi display là 1 slot, client join slot cụ thể.
**Cách verify:** chạy Remio 2 màn hình, capture signaling frames, xem slot value thay đổi thế nào.

### 6. SDP chính xác

**Câu hỏi:** Remio sinh SDP gì? Có custom attribute không?
**Cách:** MITM qua `relay.remio.net` với cert pinning của mình (chạy Remio trong VM, chặn DNS, cài CA). Hoặc đọc SDP qua JNI `sdpHostOffer` / `sdpClientAnswer` (là **hàm tunable trả string** — không phải hàm runtime!).

Thực ra `Native.sdpHostOffer()` / `sdpClientAnswer()` / `sdpHostRemoteAnswer()` / `sdpClientRemoteOffer()` trả **template SDP** — đọc trực tiếp được:
```java
String offer = Native.sdpHostOffer();     // ← đọc!
```
Đây là đường rẻ nhất. Chạy Frida hook, in 4 hàm này ra.

### 7. `MessageType` cho từng channel

**Câu hỏi:** `input` channel dùng `PointerEventBatch` — còn `cursor` channel dùng gì?
**Đã biết:** `CursorImageMessage` là type duy nhất liên quan cursor.
**Cần:** xác nhận channel → type mapping.

---

## P2 — Cần cho đầy đủ

### 8. `kDataChannels` full struct ✓ (XONG)
Đã decode 12 entry. Không cần nữa.

### 9. Bit layout `ParticipantPermissionBits` / `GuestPermissionBits`

**Cách:** tạo guest với các quyền khác nhau, xem bit thay đổi.

### 10. `EndCause` / `HostLeftReason` / `ErrorCode` enum

**Cách:** cùng kỹ thuật fuzz discriminant.

### 11. Windows payload extract

**Cách:**
```bash
brew install --cask wixtoolset
dark.exe -x out Remio-Host-Windows-x64-Setup.exe
```
Hoặc chạy installer trong Windows VM, dump `C:\Program Files\Remio\`.

### 12. `SessionReportMessage` nội dung

**Đã biết** (từ symbol): `sessionId`, `endReason`, `durationSeconds`, `avgFps`, `encodeMs`, `bitrateKbps`, `rttMs`, `stallCount`, `connectionType`, `displayRestored`, `packetsSent`, `peerReports`, `codec`, `why`, `failTag`, `captureFail`, `portMap`.
**Cần:** field order + kiểu (`SS...` trong symbol name chính là signature):
```
SS9sessionId  S S 9 endReason  Si 15 durationSeconds  Sd 6 avgFps  Sd 0 G 8 EncodeMs ...
```
Chuỗi này là **Swift mangled field descriptor** — đọc được kiểu từng field! `SS` = String, `Si` = Int, `Sd` = Double, `Sb` = Bool.

### 13. `Native()` tunable giá trị thật

**Cách rẻ nhất:** Frida hook toàn bộ `Native.*` static methods, in return value.
```javascript
// frida script
const Native = Java.use('com.remio.stream.Native');
Object.getOwnPropertyNames(Native).forEach(name => {
    if (typeof Native[name] === 'function') {
        Native[name].implementation = function() {
            const r = this[name].apply(this, arguments);
            console.log(name, '=', JSON.stringify(r));
            return r;
        };
    }
});
```

**Đây là cách lấy 164 giá trị tuning trong 5 phút.** Ưu tiên cao — nó cho toàn bộ tham số của engine.

---

## P3 — Tối ưu / verify

### 14. So sánh latency với Remio

**Cách:** chạy Remio và clone cùng lúc trên cùng mạng, cùng nguồn, đo end-to-end bằng photodiode hoặc high-speed camera.

### 15. Relay `Welcome` có version không

**Đã biết:** gửi Hello sai → error. Gửi đúng → ?
**Cách:** sau khi có schema đúng, gửi Hello hợp lệ, đọc Welcome.

### 16. TURN server thật của Remio

**Câu hỏi:** `TurnCredentialsResponse` trả URL gì?
**Cách:** sau khi pair được, gọi `requestTurnCredentials` và log response.
**Đoán:** coturn trên infrastructure riêng, có thể `turn.remio.net:3478`.

---

## Thứ tự thực thi tối ưu

```
Tuần 1:
  1. Frida hook Native.* → lấy 164 tunable    (P2 #13)  ← rẻ nhất, lợi nhiều nhất
  2. Frida hook SignalingNative.configDefaults → caps     (P1 #4)
  3. Frida hook Native.sdpHostOffer/... → SDP templates   (P1 #6)

Tuần 2:
  4. Dump `MessageType` enum qua __const scan              (P0 #1)
  5. Viết .fbs, compile, self-test encode/decode            (P0 #2,3)
  6. Test gửi Hello tới relay thật                          (P0 verify)

Tuần 3:
  7. Hoàn thiện schema từ fuzz response                     (P0 #1)
  8. Bắt đầu relayd                                         (Phase 1)
```

---

## Dụng cụ cần

| Tool | Dùng cho |
|---|---|
| **Frida** | hook JNI, đọc tunable, đọc SDP, đọc configDefaults |
| **Ghidra** / IDA | disasm `signaling::Session`, `HostSession::Impl` |
| **flatc** + Python | encode/decode FlatBuffers thử nghiệm |
| **Wireshark** + sslkeylog | capture relay traffic (nếu có key) |
| **mitmproxy** + CA riêng | MITM relay (Remio có cert pinning? kiểm tra) |
| **Android emulator** + Frida server | chạy client thật, hook |
| **Windows VM** | extract payload, chạy host thật |

---

## Ba câu hỏi quyết định

Nếu chỉ làm được 3 việc, làm 3 việc này:

1. **Frida hook `Native.*`** → có 164 tham số engine. Không có thì clone sẽ đoán mò toàn bộ tuning.
2. **Frida hook `Native.sdpHostOffer()`** → có SDP template chính xác. Không có thì phải tự nghĩ SDP, dễ sai attribute.
3. **Dump `MessageType` enum** → có discriminant. Không có thì không nói chuyện được với relay.

Ba việc này **một buổi chiều** với Frida. Chúng biến toàn bộ dự án từ "đoán" thành "biết".
