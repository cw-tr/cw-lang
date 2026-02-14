# CW Language — cw-lang
> Part of the CyberWorld Ecosystem | cw-tr organization

CW is a universal programming language. The same syntax can write a bootloader,
a web API, or an AI model. Three layers, one language.

```
@metal  →  Direct hardware access. No runtime. 1:1 machine code.
@sys    →  OS drivers, system calls, memory management.
@app    →  Web, mobile, AI. Script mode. Full OOP.
```

---

## Licensing

CW uses a two-tier licensing model:

### Core (Compiler + Language Spec) — CCL v1.0
The compiler and language specification are protected under the
**CyberWorld Core License (CCL) v1.0**.

| What you CAN do | What you CANNOT do |
|-----------------|-------------------|
| ✅ Use CW to build any software | ❌ Fork or redistribute the compiler |
| ✅ Sell software built with CW | ❌ Modify the Core and distribute it |
| ✅ Study the source code | ❌ Claim ownership of CW |
| ✅ Submit contributions (PRs) | ❌ Bundle the Core in a commercial product without agreement |

→ See [LICENSE-CORE](./LICENSE-CORE) for full terms.

### SDK (Standard Library + Tools) — CSL v1.0
The standard library and developer tools are open under the
**CyberWorld SDK License (CSL v1.0)** — essentially MIT with attribution.

| What you CAN do |
|-----------------|
| ✅ Use, modify, redistribute freely |
| ✅ Build commercial products |
| ✅ Fork and contribute back |

→ See [LICENSE-SDK](./LICENSE-SDK) for full terms.

### Your Projects — Completely Free
Software you build *with* CW belongs entirely to you.
License it however you want. No royalties. No restrictions.
Just include: `"Built with CyberWorld (CW)"` somewhere visible.

---

## Attribution

CW was created by **Mukan Erkin TÖRÜK**.
Website: [cw.tr](https://cw.tr) | GitHub: [github.com/cw-tr](https://github.com/cw-tr)

---

## Status

| Phase | Module | Status |
|-------|--------|--------|
| 0 | Language Design | ✅ Complete |
| 1 | Lexer | ✅ Complete (11/11 tests) |
| 2 | Parser + AST | ✅ Complete |
| 3 | Semantic Analysis | ✅ Complete |
| 4 | Type System | 🔄 In progress |
| 5 | IR | ⬜ |
| 6 | Optimizer | ⬜ |
| 7 | Backend (x86_64) | ⬜ |

---

*CyberWorld — Rebuilding the DNA of technology.*
