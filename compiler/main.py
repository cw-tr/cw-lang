"""
CW Compiler — CLI Entry Point  v1.0
Usage:
    cw run     program.cws
    cw compile program.cws [-o output] [--preset bootloader] [--profile cw.config]
    cw check   program.cws
    cw profile list
    cw profile show <preset>
    cw profile init [--preset bootloader]   → cw.config oluştur

Author: Mukan Erkin TÖRÜK / cw.tr
License: CyberWorld Core License (CCL) v1.0
"""

import sys, os, argparse, json

from compiler.lexer      import Lexer
from compiler.parser     import Parser
from compiler.semantic   import SemanticAnalyzer
from compiler.ir         import IRBuilder
from compiler.optimizer  import Optimizer
from compiler.profile    import CompilerProfile, PRESETS
from compiler.backend.elf_emitter import ELFEmitter, build_elf64
from compiler.intelligence.brain import CWBrain
from compiler.binary_emitter import CWEmitter, CWReader
from compiler.backend.archs.x86_64 import X86_64Arch


def _load_profile(args) -> CompilerProfile:
    """
    Öncelik sırası:
    1. --profile <dosya>  → dosyadan yükle
    2. --preset <ad>      → named preset
    3. Proje kökünde cw.config varsa → oradan
    4. Hiçbiri → tam CW karakteri (varsayılan)
    """
    if hasattr(args, "profile") and args.profile:
        return CompilerProfile.from_file(args.profile)
    if hasattr(args, "preset") and args.preset and args.preset != "default":
        return CompilerProfile.from_preset(args.preset)
    # Proje kökünde otomatik ara
    for candidate in ["cw.config", ".cw.config"]:
        if os.path.exists(candidate):
            return CompilerProfile.from_file(candidate)
    return CompilerProfile.default()


def _compile_to_ir(source: str, profile: CompilerProfile):
    """Phase 1-6: source → optimized IRModule. Profile'a göre davranış."""
    tokens = Lexer(source).tokenize()
    ast    = Parser(tokens).parse()
    sem    = SemanticAnalyzer()
    sem.analyze(ast)
    if sem.errors:
        for e in sem.errors:
            print(f"  {e}", file=sys.stderr)
        sys.exit(1)
    syms = dict(sem._global.symbols)
    ir   = IRBuilder(ast.layer).build(ast, syms)
    return Optimizer(profile=profile).optimize(ir)


# ── Komutlar ────────────────────────────────────────────────────────────────

def cmd_check(source: str, profile: CompilerProfile):
    _compile_to_ir(source, profile)
    print("✅  No errors found.")
    if not profile.is_default:
        print(f"   Profile: {profile.source}")


def cmd_compile(source: str, output: str, profile: CompilerProfile):
    ir = _compile_to_ir(source, profile)

    # .elf / native ELF64 binary — NASM gerektirmez
    if output.endswith(".elf") or output.endswith("") and not output.endswith(".cw"):
        if output.endswith(".elf"):
            emitter = ELFEmitter()
            data    = emitter.emit(ir)
            with open(output, "wb") as f:
                f.write(data)
            import os; os.chmod(output, 0o755)
            print(f"✅  {output}  [ELF64, {len(data)} bytes, executable]")
            if not profile.is_default:
                print(f"   Profile: {profile.source}")
            return

    # .cw — CW native binary (CW_BINARY_SPEC v1.0)
    if output.endswith(".cw"):
        data = CWEmitter(layer=ir.layer).emit(ir)
        with open(output, "wb") as f:
            f.write(data)
        r = CWReader(data)
        n_blocks   = r.n_blocks if r.valid else "?"
        body_bytes = len(data) - 12 - (r.n_blocks * 10) - 8 if r.valid else 0
        print(f"✅  {output}  [{len(data)} bytes, {n_blocks} blocks, "
              f"{body_bytes} body bytes]")
        if not profile.is_default:
            print(f"   Profile: {profile.source}")
        return

    # .asm / .cwc — native assembly
    arch = X86_64Arch(profile=profile)
    asm  = arch.emit_assembly(ir)
    with open(output, "w", encoding="utf-8") as f:
        f.write(asm)
    os_label = profile.target.os
    print(f"✅  {output}  [{profile.target.arch} assembly, {os_label}]")
    if not profile.is_default:
        print(f"   Profile: {profile.source}")


def cmd_analyze(source: str, filename: str):
    """Brain analizi: hata teşhisi + profil önerisi."""
    brain = CWBrain()
    # Önce semantic analiz
    from compiler.lexer import Lexer
    from compiler.parser import Parser
    from compiler.semantic import SemanticAnalyzer
    try:
        tokens = Lexer(source).tokenize()
        ast    = Parser(tokens).parse()
        sem    = SemanticAnalyzer(); sem.analyze(ast)
        errors = sem.errors
    except Exception as e:
        errors = [str(e)]
    result = brain.analyze(source, errors or None, filename)
    print(result.report())


def cmd_suggest(source: str, line: int | None):
    """Akıllı tamamlama önerileri."""
    brain = CWBrain()
    items = brain.complete(source, line)
    if not items:
        print("💭  Öneri bulunamadı.")
        return
    print(f"\n💡  {len(items)} tamamlama önerisi:\n")
    for item in items[:8]:
        print(f"  [{item.kind:8}] {item.text:40} — {item.description}")
    print()


def cmd_run(source: str, profile: CompilerProfile):
    ir = _compile_to_ir(source, profile)
    print(f"[cw run]  layer={ir.layer or 'none'}  "
          f"fns={len(ir.functions)}  globals={len(ir.globals)}")
    for fn in ir.functions:
        n_instr = sum(len(b.instrs) for b in fn.blocks)
        print(f"  fn {fn.name}() → {fn.return_type}  [{n_instr} instrs]")
    if not profile.is_default:
        print(f"  profile: {profile.source}")


def cmd_profile_list():
    """Tüm mevcut preset'leri listele."""
    print("\nCW Compiler Presets\n" + "─" * 40)
    for name, data in PRESETS.items():
        if name == "default":
            print(f"  {name:15}  → Tam CW karakteri (Mukan)")
        else:
            mem = data.get("memory", {}).get("model", "bit")
            fmt = data.get("binary", {}).get("format", "cw")
            opt = data.get("optimizer", {}).get("level", "full")
            print(f"  {name:15}  mem={mem:8} fmt={fmt:8} opt={opt}")
    print()


def cmd_profile_show(name: str):
    """Preset'in tam profilini göster."""
    try:
        p = CompilerProfile.from_preset(name)
        print()
        print(p.describe())
        print()
    except ValueError as e:
        print(f"❌  {e}", file=sys.stderr)
        sys.exit(1)


def cmd_profile_init(preset: str, output: str = "cw.config"):
    """Proje için config dosyası oluştur."""
    try:
        p = CompilerProfile.from_preset(preset) if preset != "default" else CompilerProfile.default()
        data = p.to_dict()
        # Yorum ekle
        content = json.dumps(data, indent=2, ensure_ascii=False)
        header = f'// CW Compiler Config — preset: {preset}\n// cw profile show {preset} ile detayları gör\n'
        with open(output, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"✅  {output} oluşturuldu (preset: {preset})")
        print(f"   Düzenlemek için: {output}")
    except ValueError as e:
        print(f"❌  {e}", file=sys.stderr)
        sys.exit(1)


# ── CLI ──────────────────────────────────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser(prog="cw",
                                 description="CyberWorld (CW) Compiler v1.0")
    sub = ap.add_subparsers(dest="command")

    # compile
    p_compile = sub.add_parser("compile", help="Kaynak dosyayı derle")
    p_compile.add_argument("file",   help="Kaynak dosya (.cws)")
    p_compile.add_argument("-o",     dest="output", help="Çıktı dosyası")
    p_compile.add_argument("--preset",  default="default",
                           choices=list(PRESETS), help="Derleyici preset'i")
    p_compile.add_argument("--profile", help="Config dosyası (cw.config)")

    # check
    p_check = sub.add_parser("check", help="Tip kontrolü — çıktı üretme")
    p_check.add_argument("file")
    p_check.add_argument("--preset",  default="default", choices=list(PRESETS))
    p_check.add_argument("--profile")

    # run
    p_run = sub.add_parser("run", help="IR özeti — Phase 10+ interpreter")
    p_run.add_argument("file")
    p_run.add_argument("--preset",  default="default", choices=list(PRESETS))
    p_run.add_argument("--profile")

    # analyze
    p_analyze = sub.add_parser("analyze", help="Akıllı kod analizi")
    p_analyze.add_argument("file")

    # suggest
    p_suggest = sub.add_parser("suggest", help="Tamamlama önerileri")
    p_suggest.add_argument("file")
    p_suggest.add_argument("--line", type=int, default=None)

    # profile
    p_prof = sub.add_parser("profile", help="Profil yönetimi")
    prof_sub = p_prof.add_subparsers(dest="prof_cmd")
    prof_sub.add_parser("list", help="Tüm preset'leri listele")
    p_show = prof_sub.add_parser("show", help="Preset detayları")
    p_show.add_argument("name", choices=list(PRESETS))
    p_init = prof_sub.add_parser("init", help="cw.config oluştur")
    p_init.add_argument("--preset", default="default", choices=list(PRESETS))
    p_init.add_argument("-o", dest="output", default="cw.config")

    args = ap.parse_args()

    # ── profile subcommand ───────────────────────────────────────────────
    if args.command == "profile":
        if args.prof_cmd == "list":
            cmd_profile_list()
        elif args.prof_cmd == "show":
            cmd_profile_show(args.name)
        elif args.prof_cmd == "init":
            cmd_profile_init(args.preset, args.output)
        else:
            p_prof.print_help()
        return

    # ── kaynak dosyalı komutlar ──────────────────────────────────────────
    if not args.command:
        ap.print_help()
        return

    if not os.path.exists(args.file):
        print(f"❌  Dosya bulunamadı: {args.file}", file=sys.stderr)
        sys.exit(1)

    source  = open(args.file, encoding="utf-8").read()
    profile = _load_profile(args)

    try:
        if args.command == "analyze":
            cmd_analyze(source, args.file)
        elif args.command == "suggest":
            cmd_suggest(source, getattr(args, "line", None))
        elif args.command == "check":
            cmd_check(source, profile)
        elif args.command == "run":
            cmd_run(source, profile)
        elif args.command == "compile":
            out = args.output or (os.path.splitext(args.file)[0] + ".cw")
            cmd_compile(source, out, profile)

    except SystemExit:
        raise
    except Exception as e:
        print(f"❌  Compiler error: {e}", file=sys.stderr)
        raise


if __name__ == "__main__":
    main()
