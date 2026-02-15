# CW Binary Format Specification
**Versiyon:** 1.0  
**Durum:** Kanonik — tüm implementasyonlar bu spec'e uyar  
**Yazar:** Mukan Erkin TÖRÜK / cw.tr  
**Lisans:** CyberWorld Core License (CCL) v1.0

---

## 1. Felsefe

> "Veri, iletişimin hücresidir."

CW binary formatı tek bir ilkeye dayanır:  
**Body'de bir bit bile overhead yoktur. Sınırlar veriye dokunmaz.**

Klasik formatlar ayırıcıyı veriye gömer — veri kanalı hem veri hem kontrol taşır.  
CW formatı sınırları ayrı bir tabloya çeker — body saf anlam akışıdır.

```
Klasik:   [veri][ayırıcı][veri][ayırıcı][veri]   ← ayırıcı veriyi böler
CW:       [TABLO: sınırlar burada][BODY: sadece veri][CRC]
```

Bu "Escape-Free Framing" — veri akışında hiçbir zaman kaçış karakteri yoktur.

---

## 2. Dosya Uzantıları

| Uzantı | Açıklama |
|--------|----------|
| `.cws` | CW kaynak kod (metin) |
| `.cw`  | CW platform-bağımsız binary (bu spec) |
| `.cwc` | CyberWorldOS native binary |
| `.exe` | Windows native (backend üretir) |
| ELF    | Linux native (backend üretir) |

---

## 3. Genel Yapı

```
┌─────────────────────────────────────────────────┐
│  HEADER          (12 byte, sabit)               │
├─────────────────────────────────────────────────┤
│  BLOCK TABLE     (n_blocks × 10 byte, sabit)    │
├─────────────────────────────────────────────────┤
│  BODY            (saf bit akışı, sıfır overhead)│
├─────────────────────────────────────────────────┤
│  FOOTER          (8 byte, sabit)                │
└─────────────────────────────────────────────────┘
```

Tüm çok-byte tam sayılar **little-endian** olarak saklanır.

---

## 4. HEADER (12 byte)

```
offset  boyut  alan
──────  ─────  ────────────────────────────────────
0       2      magic       → 0x43 0x57  ("CW")
2       1      version     → 0x01
3       1      flags       → bkz. §4.1
4       2      n_blocks    → blok sayısı (uint16)
6       4      entry_bit   → entry point'in body'deki bit ofseti (uint32)
10      2      crc_header  → bu 10 byte'ın CRC16'sı (son 2 byte hariç)
```

### 4.1 Flags Byte

```
bit 7-6:  layer       00=metal  01=sys  10=app  11=reserved
bit 5:    stripe_mode 0=linear  1=stripe (@metal büyük veri için)
bit 4:    compressed  0=ham     1=sıkıştırılmış (ileride)
bit 3:    has_debug   0=yok     1=debug sembol tablosu var (ileride)
bit 2-0:  reserved    000
```

---

## 5. BLOCK TABLE (n_blocks × 10 byte)

Her blok bir fonksiyon, döngü gövdesi veya temel bloktur.  
Sınır bilgisi **yalnızca burada** yaşar — body'ye dokunmaz.

```
offset  boyut  alan
──────  ─────  ────────────────────────────────────────
0       4      bit_offset  → bu bloğun body'deki başlangıç bit pozisyonu
4       4      bit_length  → bu bloğun kaç bit sürdüğü
8       1      block_type  → bkz. §5.1
9       1      reserved    → 0x00
```

### 5.1 Block Type

```
0x01  FUNCTION   → çağrılabilir fonksiyon
0x02  GLOBAL     → global değişken verisi
0x03  CONST      → sabit veri (read-only)
0x04  LOOP       → döngü gövdesi (optimizasyon ipucu)
0x05  BRANCH     → dallanma bloğu
0x06  CATCH      → hata yakalama bloğu
0xFF  ENTRY      → program giriş noktası (main)
```

### 5.2 Neden Bu Tasarım?

Kayma olursa ne olur?

```
Block Table der: "blok 3, bit 892'den başlar, 47 bit sürer"
Body'de bit 500-891 arası bozulsa bile —
blok 3 hâlâ bit 892'den okunur. Kayma bloklar arası sıçramaz.
```

Her blok bağımsız kurtarılabilir. Bozulan blok atlanır, diğerleri sağlam.

---

## 6. BODY (saf bit akışı)

Body'de **hiçbir marker, ayırıcı, uzunluk prefiksi yoktur.**  
Sadece değerler, art arda, sıkıştırılmış:

```
[değer_0 bitler][değer_1 bitler][değer_2 bitler]...
```

Her değerin kaç bit olduğu compiler tarafından bilinir (semantic + tip sistemi).  
Block Table hangi değerin nerede başladığını söyler.

### 6.1 Değer Kodlaması

```
Tam sayı (işaretsiz):  ham ikili, LSB önce
Tam sayı (işaretli):   two's complement, LSB önce
Ondalık (f32/f64):     IEEE 754, LSB önce
Bool:                  1 bit (0=false, 1=true)
Alpha (string):        [uzunluk: 16 bit][UTF-8 bytes]  ← tek istisna
Pointer:               platform word size, LSB önce
```

**Bit genişliği:** Tip sisteminin `boyut()` metodundan gelir.  
`boyut() == -1` → BitHesaplama ile minimize edilmiş değer kullanılır.

### 6.2 Stripe Modu (flags bit 5 == 1)

`@metal` + 16+ değer içeren bloklar için opsiyonel:

```
Linear mod (varsayılan):
  [a: 3 bit][b: 2 bit][c: 4 bit] = 9 bit

Stripe mod:
  şerit_0 (tüm değerlerin bit-0'ı): [a₀][b₀][c₀] = 3 bit
  şerit_1 (tüm değerlerin bit-1'i): [a₁][b₁][c₁] = 3 bit
  şerit_2 (sadece 3+ bit değerler): [a₂][c₂]     = 2 bit
  toplam: 8 bit  (linear ile aynı boyut, ama SIMD dostu)
```

Stripe modda şerit sayısı = max(boyut(değer) for değer in blok).  
Her şerit kendi bit offset'ini Block Table'da saklar.

---

## 7. FOOTER (8 byte)

```
offset  boyut  alan
──────  ─────  ────────────────────────────────────
0       4      crc_body    → body'nin tamamının CRC32'si
4       4      magic_end   → 0x57 0x43 0x0D 0x0A  ("WC\r\n") — tersine magic
```

`magic_end` dosya kesintisini tespit eder: son 4 byte eksikse dosya kırık.

---

## 8. Örnek: `fn topla(a: number, b: number) -> number`

```cw
fn topla(a: number, b: number) -> number {
    return a + b
}
```

`a = 5` (3 bit), `b = 3` (2 bit) ile çağrıldığında:

```
HEADER (12 byte):
  43 57          magic "CW"
  01             version 1
  10             flags: app (10......), linear
  01 00          n_blocks = 1
  00 00 00 00    entry_bit = 0
  XX XX          crc_header

BLOCK TABLE (10 byte, 1 blok):
  00 00 00 00    bit_offset = 0
  05 00 00 00    bit_length = 5  (3 bit + 2 bit)
  01             block_type = FUNCTION
  00             reserved

BODY (5 bit → 1 byte'a yuvarlanan):
  101 11 000     → 0xB8 (padding: 3 sıfır)

FOOTER (8 byte):
  XX XX XX XX    crc_body
  57 43 0D 0A    magic_end "WC\r\n"
```

**Toplam: 25 byte.** Veri: 5 bit.  
Header sabit maliyeti küçük programda baskın — bu kaçınılmaz.  
1000 değer için: `(12 + 10 + 8) byte + ~1000 bit` → **1.03:1 oran.**

---

## 9. Streaming Modu

`.cw` streaming olarak da kullanılabilir (ağ, pipe).  
Tek fark: n_blocks = 0 ve Block Table yoktur.  
Her blok kendi mini-header'ıyla gelir:

```
[4 byte: bu bloğun bit_length'i][BODY: bit_length bit][2 byte: CRC16]
```

Receiver her bloğu bağımsız işler. Kayıp blok atlanır, akış devam eder.

---

## 10. Versiyon Uyumluluğu

| version byte | anlam |
|:---:|---|
| 0x01 | bu spec |
| 0x02 | stripe mod genişletmesi (ileride) |
| 0xFF | deneysel |

Okuyucu bilmediği versiyon görürse: hata değil, "desteklenmiyor" der.

---

## 11. Orhun Mirası

`:` karakteri bu binary formatta **body'de yaşamaz.**  
Orhun abidelerindeki sözcük ayırıcı rolünü Block Table üstlenir:  
sınırlar veriden ayrılır, veri saf akar.

Ruhunu korur, bedenini dönüştürür.

---

*Bu spec CW projesinin bitsel anayasasıdır.*  
*Tüm implementasyonlar — Python bootstrap, gelecekteki self-hosting CW derleyicisi,*  
*ve CW işlemcisinin donanım okuyucusu — bu spec'e uyar.*  
*Versiyon: 1.0 | cw.tr*
