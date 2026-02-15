"""
CW Compiler — CLI Entry Point
Usage:
    cw run     program.cws
    cw compile program.cws [-o output] [--target x86_64] [--os linux|windows]
    cw check   program.cws

Author: Mukan Erkin TÖRÜK / cw.tr
License: CyberWorld Core License (CCL) v1.0
"""

import sys, os, argparse

from compiler.lexer     import Lexer
from compiler.parser    import Parser
from compiler.semantic  import SemanticAnalyzer
from compiler.ir        import IRBuilder
from compiler.optimizer import Optimizer
from compiler.binary_emitter import CWEmitter, CWReader
from compiler.backend.archs.x86_64 import X86_64Arch


def _compile_to_ir(source: str):
    """Phase 1-6: source → optimized IRModule."""
    tokens     = Lexer(source).tokenize()
    ast        = Parser(tokens).parse()
    sem        = SemanticAnalyzer()
    sem.analyze(ast)
    if sem.errors:
        for e in sem.errors:
            print(f"  {e}", file=sys.stderr)
        sys.exit(1)
    syms   = dict(sem._global.symbols)
    ir     = IRBuilder(ast.layer).build(ast, syms)
    return Optimizer().optimize(ir)


def cmd_check(source: str):
    """Typecheck only — no output file."""
    _compile_to_ir(source)
    print("✅  No errors found.")


def cmd_compile(source: str, output: str, target: str, os_name: str):
    """Compile to .cw binary or native assembly."""
    ir = _compile_to_ir(source)

    # .cw — platform-independent CW binary (CW_BINARY_SPEC v1.0)
    if output.endswith(".cw"):
        data = CWEmitter(layer=ir.layer).emit(ir)
        with open(output, "wb") as f:
            f.write(data)
        r = CWReader(data)
        n_blocks = r.n_blocks if r.valid else "?"
        body_bytes = len(data) - 12 - (r.n_blocks * 10) - 8 if r.valid else 0
        print(f"✅  {output}  [{len(data)} bytes, {n_blocks} blocks, "
              f"{body_bytes} body bytes]")
        return

    # .asm / .cwc / .exe / ELF — native via x86_64 backend
    if target == "x86_64":
        arch = X86_64Arch()
        asm  = arch.emit_assembly(ir)
        with open(output, "w", encoding="utf-8") as f:
            f.write(asm)
        print(f"✅  {output}  [x86_64 assembly, {os_name}]")
    else:
        print(f"❌  Unknown target: {target}", file=sys.stderr)
        sys.exit(1)


def cmd_run(source: str):
    """Interpret: compile to IR + print a summary (full interpreter is Phase 10)."""
    ir = _compile_to_ir(source)
    print(f"[cw run]  layer={ir.layer or 'none'}  "
          f"fns={len(ir.functions)}  globals={len(ir.globals)}")
    for fn in ir.functions:
        n_instr = sum(len(b.instrs) for b in fn.blocks)
        print(f"  fn {fn.name}() → {fn.return_type}  [{n_instr} instrs]")


def main():
    ap = argparse.ArgumentParser(prog="cw",
                                 description="CyberWorld (CW) Compiler v0.9")
    ap.add_argument("command", choices=["run", "compile", "check"])
    ap.add_argument("file",    help="Source file (.cws)")
    ap.add_argument("-o", "--output", help="Output file (default: <file>.cw)")
    ap.add_argument("--target", default="x86_64",
                    help="Target architecture (default: x86_64)")
    ap.add_argument("--os", default="linux",
                    help="Target OS: linux | windows (default: linux)")
    args = ap.parse_args()

    if not os.path.exists(args.file):
        print(f"❌  File not found: {args.file}", file=sys.stderr)
        sys.exit(1)

    source = open(args.file, encoding="utf-8").read()

    try:
        if args.command == "check":
            cmd_check(source)

        elif args.command == "run":
            cmd_run(source)

        elif args.command == "compile":
            out = args.output or (os.path.splitext(args.file)[0] + ".cw")
            cmd_compile(source, out, args.target, args.os)

    except SystemExit:
        raise
    except Exception as e:
        print(f"❌  Compiler error: {e}", file=sys.stderr)
        raise


if __name__ == "__main__":
    main()
