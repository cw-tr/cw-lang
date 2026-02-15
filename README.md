# cw-lang
> CyberWorld (CW) Programming Language Compiler
> Part of the [CyberWorld Ecosystem](https://cw.tr) | [cw-tr](https://github.com/cw-tr)

CW is a universal programming language. The same syntax writes a bootloader,
a web API, or an AI model. One language, three layers.

```
@metal  →  Direct hardware. No runtime. 1:1 machine code.
@sys    →  OS drivers, syscalls, memory management.
@app    →  Web, mobile, AI. Script mode. Full OOP.
```

---

## Compiler Pipeline

```
.cws source
    │
    ▼
 Lexer          Phase 1  ✅  44/44 tests
    │
    ▼
 Parser + AST   Phase 2  ✅  43/43 tests
    │
    ▼
 Semantic       Phase 3  ✅  36/36 tests
    │            — symbol resolution, type inference, layer enforcement
    │            — shadow reference validation, bit value tracking
    ▼
 Type System    Phase 4  ✅  38/38 tests
    │            — abstract Tip base, dogrula(), boyut()
    │            — BitHesaplama: [150] → 8 bit  (vs C's 32 bit)
    │            — user-defined types by extending Tip
    ▼
 IR             Phase 5  ✅  37/37 tests
    ▼
 Optimizer      Phase 6  ✅  37/37 tests
    ▼
 Backend        Phase 7  ✅  17/17 tests
    ▼
 x86_64 Backend Phase 8  ✅  38/38 tests
    │
    ▼
 Binary Emitter Phase 9  ✅  43/43 tests
    │            — .cw (platform independent bit-packed)
    │            — .cwc / .exe / ELF (assembly generation)
    │            — CLI implementation (run, compile, check)
    ▼
 .cw / .cwc / .exe / ELF
```

**Total: 317/317 tests passing**

---

## Quick Start

```bash
git clone https://github.com/cw-tr/cw-lang
cd cw-lang

# Run all verification tests
python3 verify_all.py

# Or run individual phase tests
python3 tests/test_lexer.py
python3 tests/test_parser.py
python3 tests/test_semantic.py
python3 tests/test_type_system.py
python3 tests/test_ir.py
python3 tests/test_optimizer.py
python3 tests/test_backend_infra.py
python3 tests/test_x86_64_backend.py
python3 tests/test_binary_emitter.py
```

---

## Technical Features

**Bit-precise type system** — compiler calculates minimum bits from actual values:
```cw
const MAX_YAS = 150   # compiler allocates 8 bits, not 32
var port: u16 = 0x3F8 # exact — 16 bits
```

**Shadow references** — safe, intuitive alternative to pointers:
```cw
var a = 5
var b: a    # b mirrors a — reads follow a's value
a = 10      # b == 10
b = 20      # b becomes independent — a stays 10
```

**Layer enforcement** — one syntax, three rule sets:
```cw
@metal
fn init(port: u16) {
    outb(port, divisor{0:8})  # bit slicing — @metal only
}

@app
class Kullanici {             # classes — @app only
    async fn indir() { }      # async — @metal forbidden
}
```

**User-defined types:**
```cw
class YasAraligi extends Sayi {
    fn dogrula(d) { d >= 0 && d <= 150 }
    fn boyut()    { return 8 }
}
```

---

## Project Structure

```
cw-lang/
├── compiler/
│   ├── lexer.py          Phase 1 — tokenizer
│   ├── ast_nodes.py      Phase 2 — AST node definitions
│   ├── parser.py         Phase 2 — recursive descent parser
│   ├── semantic.py       Phase 3 — symbol table, type inference, layer rules
│   ├── type_system.py    Phase 4 — Tip hierarchy, BitHesaplama, TipKayit
│   ├── ir.py             Phase 5 — Operand, Instr, BasicBlock, IRBuilder
│   ├── optimizer.py      Phase 6 — DCE, Constant Folding, Bit Packing
│   ├── binary_emitter.py Phase 9 — Bit-packing, .cw format logic
│   ├── main.py           CLI Entry Point (run, compile, check)
│   └── backend/          Phase 7 — Backend Abstraction Layer
│       ├── arch.py       Abstract Base Class for Architectures
│       ├── opcode_set.py Abstract Base Class for Instruction Sets
│       ├── os_target.py  Abstract Base Class for OS Targets
│       └── archs/        Target-specific implementations
│           ├── x86_64.py      x86_64 logic
│           ├── intel_isa.py   Intel ISA templates
│           ├── targets.py     OS targets (Linux/Windows)
│           ├── x86_emitter.py x86 assembly generation
│           └── reg_alloc.py   Greedy allocator
├── stdlib/               Core libraries (Phases 10-13)
├── tests/                Verification suite (317+ tests)
├── examples/             Layered code examples
├── LICENSE-CORE          CyberWorld Core License (CCL) v1.0
└── LICENSE-SDK           CyberWorld SDK License (CSL) v1.0
```

---

## Licensing

| Component | License | Summary |
|-----------|---------|---------|
| Compiler + Language Spec | [CCL v1.0](./LICENSE-CORE) | View & use freely, no forks |
| SDK / Tools | [CSL v1.0](./LICENSE-SDK) | MIT-style, open contributions |
| Your projects built with CW | **Yours entirely** | No restrictions |

Attribution: `"Built with CyberWorld (CW) — https://cw.tr"`

---

## Roadmap

| Phase | Module | Status |
|-------|--------|--------|
| 0 | Language Design | ✅ |
| 1 | Lexer | ✅ |
| 2 | Parser + AST | ✅ |
| 3 | Semantic Analysis | ✅ |
| 4 | Type System | ✅ |
| 5 | IR | ✅ |
| 6 | Optimizer | ✅ |
| 7 | Backend Infra | ✅ |
| 8 | x86_64 Backend | ✅ |
| 9 | Binary Emitter & CLI | ✅ |
| 10 | metal stdlib | 🔄 |
| 11 | sys stdlib | ⬜ |
| 12 | core stdlib | ⬜ |
| 13 | app stdlib + async | ⬜ |
| 14 | Package Manager | ⬜ |

---

**Created by Mukan Erkin TÖRÜK**
Website: [mukanerkin.me](https://mukanerkin.me) | GitHub: [github.com/mukanerkin](https://github.com/mukanerkin)

*Rebuilding the DNA of technology.*
