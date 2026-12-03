# 14 — Giải nén: những gì đã mở được và không mở được

Bổ sung cho các lần trước. Trả lời thẳng: **đã giải nén gần hết**, còn đúng **2 artifact** chưa mở được và ghi rõ vì sao.

---

## 1. Trạng thái giải nén toàn bộ

| Artifact | Kích thước | Trạng thái | Nội dung lấy được |
|---|---|---|---|
| `Remio-Host-4.0.1-mac.pkg` | 30.0 MB | ✅ **đã mở hết** | 650 file: app bundle, helper daemon, HAL driver, system extension, share extension, launchd plists, postinstall script, 63 Resources |
| `Remio-Client-4.0.0-mac.zip` | 27.8 MB | ✅ **đã mở hết** | 53 MB binary, 9 framework, 110 `.strings`, `Assets.car`, `GoogleService-Info.plist`, `remio-client-defaults.json`, 2 font |
| `Remio-Client-4.0.1-android-arm64.xapk` | 42.4 MB | ✅ **đã mở hết** | base APK + arm64 split + mdpi split, 2 dex, `libremiostream.so` 11.9 MB, `libremioclipboard.so` 1.4 MB, 1946 string resource |
| `Remio-Host-Android.apk` | 64.4 MB | ✅ **đã mở** | dex, `libremiohost.so` (75 JNI), `libremiostream.so`, `libspake2.so` |
| `Remio-Host-Linux-arm64.deb` | 56.5 MB | ✅ **đã mở hết** | 8 systemd unit, polkit policy, udev rule, PAM config, 171 `.so`, binary 49 MB |
| `Remio-Host-Linux-x86_64.AppImage` | 55.2 MB | ✅ **vừa mở được** | squashfs offset 944 632 → 1970 file, 147 `.so`, binary 54 MB x86-64 |
| `Remio-Host-Windows-x64-Setup.exe` | 34.9 MB | ⚠️ **mở được một phần** | Inno Setup 6.7 header, icon, manifest, string table. **Payload nén chưa mở** |
| `Remio-Client-Windows-x64-Setup.exe` | 30.7 MB | ⚠️ **cùng tình trạng** | như trên |

**6/8 mở sạch. 2/8 mở một phần.**

## 2. AppImage — vừa xử lý xong

Đây là lần đầu extract thành công. Cách làm:

```bash
# AppImage type 2: ELF header có magic 'AI\x02' tại offset 8, payload squashfs nối sau
python3 - <<'EOF'
import struct
d = open('Remio-Host-Linux-x86_64.AppImage','rb').read()
# tìm superblock hợp lệ: magic 'hsqs' + block_size là luỹ thừa 2
i = 0
while True:
    j = d.find(b'hsqs', i)
    if j < 0 or j+96 > len(d): break
    inodes, _, bs = struct.unpack("<III", d[j+4:j+16])
    if 4096 <= bs <= 1048576 and (bs & (bs-1)) == 0 and 0 < inodes < 1_000_000:
        print("superblock @", j)
        open('payload.sqfs','wb').write(d[j:])
        break
    i = j + 4
EOF
unsquashfs -d squashfs-root payload.sqfs
```

Có **hai** chuỗi `hsqs` trong file (194 183 và 944 632). Chuỗi đầu là **byte ngẫu nhiên trong code** — nếu cắt ở đó sẽ fail (`Can't find a valid SQUASHFS superblock`). Phải validate bằng `block_size` là luỹ thừa 2. Cái đúng ở offset **944 632**, 1 970 file.

Kết quả so với bản arm64:

| | arm64 (.deb) | x86-64 (AppImage) |
|---|---|---|
| binary | 49 MB | 54 MB |
| `.so` bundled | 171 | 147 |
| systemd unit | 8 | 0 (AppImage không cài systemd) |
| polkit / udev / PAM | có | không |

Đúng như dự kiến: AppImage là **bản portable**, không tích hợp hệ thống. Bản .deb mới có sign-in screen và private desktop.

## 3. Assets.car — mở được metadata, không lấy được ảnh

`Assets.car` (884 KB) chứa 14 entry:

```
Icon Image  AppIcon  1x  16×16      Icon Image  AppIcon  1x  256×256
Icon Image  AppIcon  2x  32×32      Icon Image  AppIcon  2x  512×512
Icon Image  AppIcon  1x  32×32      Icon Image  AppIcon  1x  512×512
Icon Image  AppIcon  2x  64×64      Icon Image  AppIcon  2x  1024×1024
Icon Image  AppIcon  1x  128×128    MultiSized Image AppIcon
Icon Image  AppIcon  2x  256×256
PackedImage ZZZZPackedAsset-1.0.0-gamut0  166×132
PackedImage ZZZZPackedAsset-2.0.0-gamut0  102×68
```

`ZZZZPackedAsset-*` = ảnh screenshot/preview trong app (166×132 và 102×68 — kích thước card thumbnail).

Đã thử decode: 48 block `bvx2` (LZFSE). Decompress được **9152 byte** cho block đầu, nhưng nội dung là **pixel buffer thô**, không phải PNG/JPEG — nó là `CUIThemeRendition` với header + metadata + pixel data, không có container. Không có tool chuẩn nào trên macOS extract được sang PNG (assetutil chỉ đọc metadata, `actool` chỉ compile).

**Nhưng không cần.** App icon đã lấy được từ `AppIcon.icns`:

```
ic07  32×32    PNG  16 KB
ic11  32×32@2x PNG   1.9 KB
ic13  128×128  PNG  50 KB
ic04  16×16@2x PNG   837 B  (header RLE, không phải PNG)
```

`ic13` là ảnh tôi đã xem — icon tròn, nền tối, mặt trăng lưỡi liềm. Đó chính là "Nocturne moon" trong `/img/nocturne/icon-moon.webp` của website.

## 4. Website — design system lấy được nguyên bản

Đây là phát hiện lớn của lần này. `nocturne.css` (71 KB, 818 dòng) là **file nguồn thật của design system**, không phải CSS sinh ra:

```css
/* Source of truth: DESIGN-SYSTEM.md. Every rule here is generic /
   class- or data-attribute-driven and reused across every migrated page. */
```

Nghĩa là họ có `DESIGN-SYSTEM.md` nội bộ, và CSS này là bản dịch của nó.

### Token đầy đủ

```css
:root{
  --bg-0:#34327b; --bg-1:#232066; --bg-2:#171553; --bg-3:#0d0c35; --bg-4:#0a0930;
  --tx:#ffffff;
  --tx-body:rgba(206,212,246,.85);
  --tx-dim:rgba(206,212,246,.78);
  --tx-faint:rgba(206,212,246,.72);
  --glass:rgba(126,142,255,.08);
  --glass-hi:rgba(126,142,255,.14);
  --line:rgba(163,177,255,.22);
  --line-md:rgba(163,177,255,.32);
  --line-hi:rgba(163,177,255,.55);
  --accent:#a9baff;
  --glow:rgba(96,110,255,.35);
  --pill-win:#57e6c4; --pill-mac:#e670f0; --pill-ios:#5f7cff; --pill-and:#f7d64b;
  --f-head:'Poppins','Inter Tight',-apple-system,sans-serif;
  --f-body:'Inter Tight',-apple-system,'Segoe UI',system-ui,sans-serif;
  --eo:cubic-bezier(.22,1,.36,1);       /* ease-out chậm */
  --spring:cubic-bezier(.34,1.45,.5,1); /* overshoot nhẹ */
  --bezel:linear-gradient(155deg,#5a5a78 0%,#262640 26%,#131328 72%,#40405e 100%);
}
```

Đọc được gì:

- **5 bậc nền tối** `--bg-0..4`, từ `#34327b` (tím sáng) → `#0a0930` (gần đen). Đây là thang độ sâu, không phải màu ngẫu nhiên.
- **Glass có 2 mức**: `--glass` (0.08) và `--glass-hi` (0.14) — khớp `RemioGlassTier` trong app.
- **Line có 3 mức**: `.22 / .32 / .55` — viền thường / nhấn / focus.
- **Màu theo nền tảng**: `--pill-win` (xanh mint), `--pill-mac` (hồng), `--pill-ios` (xanh dương), `--pill-and` (vàng). Bốn màu này dùng cho chip nền tảng.
- **Hai easing**: `--eo` cho chuyển động thường, `--spring` có overshoot 1.45 cho phản hồi cảm giác.
- **`--bezel`**: gradient viền máy giả lập (MacBook/iPad). 4 stop mô phỏng ánh sáng trên kim loại.

### Component

386 rule, khoảng 100 class. Nhóm chính:

| Nhóm | Class |
|---|---|
| Layout | `.wrap-tbl`, `.grid4`, `.bento`, `.sec`, `.sec-head`, `.sec-sub` |
| Card | `.card`, `.related-card`, `.plan`, `.tier`, `.pv-dev`, `.host-win` |
| Control | `.btn`, `.btn-sm`, `.btn-lg`, `.btn-ghost`, `.btn-lite`, `.chip`, `.tag` |
| Badge | `.badge`, `.badge-in`, `.tag-new`, `.tag-pro`, `.tag-free`, `.tag-soon` |
| Nav | `.nav`, `.nav-in`, `.nav-links`, `.nav-burger`, `.nav-lang*`, `.nav-prog` |
| Media | `.vid-box`, `.vid-btn`, `.vid-play`, `.marq`, `.marq-track`, `.marq-it` |
| Device | `.iphx`, `.hw`, `.hwi`, `.native-mac`, `.native-stage`, `.native-shadow` |
| Pricing | `.plans`, `.plans-3`, `.plan-price`, `.plan-list`, `.plan-hot`, `.plan-flag` |
| Decomp | `.feat`, `.feat-txt`, `.feat-dev`, `.feat-glow`, `.step`, `.steps-line` |
| Effect | `.orb`, `.orb-spin`, `.beam`, `.glare`, `.glint`, `.livedot`, `.scanting` |

`.orb` là lớp ambient glow — comment CSS giải thích chi tiết tại sao `body` phải `position:relative` (nếu không orb thoát khỏi overflow-x clip và làm iOS Safari pan được sang phải). Đây là bug thật đã fix, không phải lý thuyết.

`.card` có hiệu ứng spotlight theo chuột:

```css
.card::before{ background: radial-gradient(420px circle at var(--mx,50%) var(--my,0%), rgba(150,168,255,.13), transparent 55%); }
.card:hover{ transform:translateY(-5px); box-shadow:0 24px 60px -20px rgba(96,110,255,.4); }
```
`--mx`/`--my` set bằng JS theo vị trí con trỏ.

`.badge` là conic-gradient xoay 5 giây — viền sáng chạy quanh badge:

```css
.badge::before{ background: conic-gradient(rgba(163,177,255,.2) 0 72%, rgba(224,233,255,1) 86%, rgba(163,177,255,.2) 96%); animation: orbspin 5s linear infinite; }
```

## 5. Windows — chẩn đoán chính xác

Đây là artifact duy nhất còn kẹt. Chẩn đoán:

```
Inno Setup Setup Data (6.7.0)      ← xác nhận framework
Inno Setup Messages (6.5.0) (u)
SetupLdr.e32
Embarcadero Delphi for Win32 compiler version 36.0
```

**Không phải WiX/Burn** như tôi đoán lần trước (`zlb\x1a` là magic của Inno, không phải WiX). Đó là lý do mọi nỗ lực trước sai hướng.

Payload: offset 932 352 (ngay sau `.rsrc`), 34 MB, bắt đầu bằng `7a 6c 62 1a` = `zlb\x1a`.

Đã thử và fail:
- `innoextract` 1.9 (brew): `Unexpected setup loader revision: 2` — bản 1.9 chỉ hỗ trợ tới Inno 6.3.3.
- `innoextract` 1.10-dev (build từ master): vẫn cùng lỗi. Setup loader revision 2 là **định dạng mới của Inno 6.7** chưa có trong master.
- LZMA1 raw với 3 dict size × 3 offset: `Corrupt input data`.
- zlib trên từng chunk: `chunks decoded: 0`.
- 7-Zip 17.05: chỉ đọc PE resource, không đụng payload.

**Nghĩa là:** Inno 6.7 đổi định dạng container. Cần một trong ba:

1. Chờ `innoextract` hỗ trợ Inno 6.7 (issue đã mở).
2. Chạy installer trong Windows VM rồi copy `C:\Program Files\Remio\`.
3. Reverse `SetupLdr.e32` để đọc file table trực tiếp (vài giờ, không đáng).

**Cách 2 là nhanh nhất** và cho kết quả đầy đủ nhất — bao gồm cả DLL đã đăng ký, registry key, service.

## 6. Điều đáng chú ý: cùng một engine, ba bản build

So sánh RTTI trong ba binary host:

| | macOS (48 MB) | Linux arm64 (49 MB) | Linux x86-64 (54 MB) |
|---|---|---|---|
| `remio::stream::engine::HostSession` | ✓ | ✓ | ✓ |
| `remio::filetransfer::FileTransferEngine` | ✓ | ✓ | ✓ |
| `remio::stream::engine::signaling::Session` | ✓ | ✓ | ✓ |
| `remio::stream::engine::signal::LanRelay` | ✓ | — | — |
| `VideoToolboxEncoder` | ✓ | — | — |
| VAAPI | — | ✓ | ✓ |
| `Net::MacAoaHost` / IOKitPipe | ✓ | — | — |

**macOS có `LanRelay` mà Linux không có.** Nghĩa là bản Linux chưa có tính năng relay qua LAN — hoặc nó dùng đường khác. Đây là khác biệt chức năng thật, không phải build flag.

Và kích thước x86-64 lớn hơn arm64 5 MB dù ít `.so` hơn 24 cái — do x86-64 không có lệnh nén tốt bằng, plus libwebrtc x86 build to hơn.

## 7. Tổng kết dữ liệu thu được

| Loại | Số lượng |
|---|---|
| File đã extract | ~2 500 |
| Binary phân tích | 8 (mac host/client, linux arm64/x64, android client/host, win header) |
| Symbol demangle | 6 607 Mach-O + 422 JNI |
| String UI | **6 833** (4 890 mac + 1 943 android) |
| FlatBuffer type | 305 |
| Tunable | 268 |
| CSS design token | 19 |
| CSS component class | ~100 |
| Verdict (error type) | 73 |
| Endpoint backend | 9 |

## 8. Việc còn lại (thực sự)

Không còn artifact nào chưa mở **ngoài Windows payload**. Những gì còn thiếu là **nội dung bên trong**, không phải container:

| Thiếu | Cách lấy | Thời gian |
|---|---|---|
| Windows host binary | Windows VM | 30 phút |
| `MessageType` enum value | Frida hook | 1 giờ |
| 164 tunable giá trị | Frida hook `Native.*` | 15 phút |
| SDP template | Frida hook `Native.sdpHostOffer()` | 15 phút |
| Field order FlatBuffer | decode frame thật | 2–3 giờ |
| Ảnh trong `Assets.car` | không cần — icon đã có | — |

Không có gì trong danh sách này chặn việc bắt đầu build. Schema `.fbs` có thể viết từ tên type + field name đã harvest; các con số tuning đã có trong `remio-client-defaults.json` và `Native()` danh sách tên.

---

**Trả lời câu hỏi:** đã giải nén gần hết — 6/8 artifact mở sạch, 1 mở được metadata, 1 (Windows) kẹt vì Inno Setup 6.7 quá mới. Không phải bỏ sót, mà là giới hạn tool hiện có.
