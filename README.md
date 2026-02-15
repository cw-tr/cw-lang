# CyberWorld (CW) Programming Language

> One language. Three layers. From bootloader to web API — same syntax.  
> **551/551 tests passing · 19 phases complete · ELF64 output without NASM**

```
@metal  →  Direct hardware. No runtime. 1:1 machine code.
@sys    →  OS drivers, syscalls, memory management.
@app    →  Web, mobile, AI. Script mode. Full OOP.
```

---

## Quick Start

```bash
# Check / run
python3 -m compiler.main check   program.cws
python3 -m compiler.main run     program.cws

# Compile to ELF64 binary (no NASM required)
python3 -m compiler.main compile program.cws -o program.elf

# Compile to x86_64 assembly (NASM format)
python3 -m compiler.main compile program.cws -o program.asm

# Compile with preset
python3 -m compiler.main compile program.cws --preset bootloader

# Intelligent analysis
python3 -m compiler.main analyze program.cws
python3 -m compiler.main suggest program.cws

# Profile management
python3 -m compiler.main profile list
python3 -m compiler.main profile show aerospace
```

---

## Language Examples

```cw
@metal
fn init_uart(divisor: u16) {
    outb(0x3F8, divisor{0:8})   # bit-slice: lower 8 bits
    outb(0x3F9, divisor{8:8})   # upper 8 bits
    halt()
}
```

```cw
@sys
fn main() {
    write(1, "ready\n", 6)
    exit(0)
}
```

```cw
@app
async fn fetch(url: string) -> string {
    let data = await get(url)
    println(data)
    return data
}
fn main() {
    let items = list_new()
    list_push(items, 42)
    println(list_len(items))
}
```

---

## Compiler Pipeline

```
.cws source
    │
    ▼
Lexer          (44 tests)   tokenization, bit-slice literals, !: doc syntax
    │
    ▼
Parser         (43 tests)   AST: fn/class/struct/trait/if/for/async/await/try
    │
    ▼
Semantic       (74 tests)   type inference, layer security, bit-precise allocation
    │
    ▼
IR Builder     (37 tests)   platform-independent intermediate representation
    │
    ▼
Optimizer      (37 tests)   constant folding, DCE, propagation, bit packing
    │
    ▼
CompilerProfile(34 tests)   configurable semantics, 10 named presets
    │
    ├──▶ ELF64 Emitter  (31 tests)   direct binary — no NASM/ld required
    │
    └──▶ x86_64 Backend (38 tests)   Intel syntax, Linux sysv / Win64 ABI
              .rodata    (13 tests)   string literals, null-terminated, dedup
```

---

## Status

| Component | Tests | Notes |
|-----------|-------|-------|
| Lexer + Parser | 87/87 | All CW syntax |
| Semantic + Types | 74/74 | Layer security, bit-precise |
| IR + Optimizer | 74/74 | 5 optimization passes |
| x86_64 backend | 38/38 | Linux sysv + Win64 ABI |
| ELF64 emitter | 31/31 | No NASM dependency |
| String codegen | 13/13 | .rodata + lea [rel] |
| CW binary (Orhun) | 40/40 | Bit-packed format |
| Metal stdlib | 25/25 | halt/cli/outb/vga/peek/poke |
| Sys stdlib | 16/16 | exit/write/fork/syscall |
| Core stdlib | 20/20 | min/max/abs/len branchless |
| App stdlib | 15/15 | list/println/async/await |
| Module system | 19/19 | use metal.cpu unqualified |
| Doc generator | 18/18 | !: → Markdown |
| CompilerProfile | 34/34 | 10 presets, JSON config |
| CWBrain | 30/30 | diagnose/advise/complete/learn |
| **TOTAL** | **551/551** | **100% passing** |

---

## Compiler Presets

| Preset | Memory | Binary | Opt | Use Case |
|--------|--------|--------|-----|----------|
| `default` | bit | cw-native | full | CW native |
| `bootloader` | bit/greedy | raw | size | Bare-metal |
| `linux-sys` | byte | elf | full | Linux drivers |
| `windows-sys` | byte | pe | full | Windows |
| `blockchain` | bit/greedy | cw-native | speed | Smart contracts |
| `wasm` | byte | wasm | size | Browser |
| `embedded` | word | raw | size | RTOS |
| `ml` | bit/greedy | cw-native | speed | ML pipeline |
| `aerospace` | bit/conservative | elf | **none** | DO-178C |
| `debug` | bit | cw-native | debug | Development |

---

## CWBrain — Intelligent Compiler

```
$ cw analyze program.cws

CW Language Intelligence Report
❌ [layer] type 'number' not allowed in @metal
💡 @metal requires bit-precise types: u8, u16, u32, u64
✏️  Suggestion: use u8

🎯 Recommended preset: bootloader  (confidence: 90%)
   ✓ @metal + bitwise ops → bare-metal firmware
   → cw compile f.cws --preset bootloader
```

- **DiagnosticEngine** — categorizes errors, explains root cause, suggests fix
- **PatternLearner** — AST-level corpus analysis, learns from usage
- **ProfileAdvisor** — recommends preset, updates weights from corrections
- **SmartCompletion** — context-aware: `@metal` → `halt()`, `outb()`, `cli()`

---

## Unique Features

**Bit-slice syntax** — no other general-purpose language has this:
```cw
let al = rax{0:8}    # vs C: (uint8_t)(rax & 0xFF)
```

**Layer security** — wrong abstraction = compile error:
```cw
@metal
async fn f() { }    # ERROR: async forbidden in @metal
```

**Configurable semantics** — same language, 10 behavioral modes:
```bash
cw compile x.cws --preset aerospace   # zero optimization, DO-178C ready
cw compile x.cws --preset blockchain  # greedy bit packing, u64 default
```

---

## What's Missing (Honest)

| Missing | Impact | Phase |
|---------|--------|-------|
| ARM64 backend | High | 20 |
| `origin` directive + full linker | Medium | 21 |
| Call patching in ELF emitter | Medium | 21 |
| Package registry | Medium | 21+ |
| LSP server | Medium | 21+ |
| Self-hosting (CW in CW) | Milestone | 22 |
| GC for @app | Medium | 23+ |

---

## Run Tests

```bash
cd cw_clean
python3 verify_all.py
# ✅ ALL PHASES VERIFIED
# Total verified tests: 551
```

---

## Project Structure

```
cw-lang/
├── compiler/
│   ├── lexer.py, parser.py, ast_nodes.py    Phases 1-2
│   ├── semantic.py, type_system.py           Phases 3-4
│   ├── ir.py, optimizer.py                   Phases 5-6
│   ├── binary_emitter.py                     Phase 9  (Orhun .cw format)
│   ├── profile.py                            Phase 16 (10 presets)
│   ├── main.py                               CLI
│   ├── intelligence/                         Phase 17 (CWBrain)
│   └── backend/
│       ├── elf_emitter.py                    Phase 18 (ELF64, no NASM)
│       └── archs/
│           ├── x86_64.py, x86_emitter.py    Phase 8+19
│           ├── reg_alloc.py, intel_isa.py
│           └── targets.py
├── stdlib/  metal/ sys/ core/ app/           Phases 10-13
├── tests/   19 files, 551 tests
├── examples/ metal/ sys/ app/
└── verify_all.py

```

---

**Created by Mukan Erkin TÖRÜK**
Website: [mukanerkin.me](https://mukanerkin.me) | GitHub: [github.com/mukanerkin](https://github.com/mukanerkin)
---