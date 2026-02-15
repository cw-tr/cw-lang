"""
CW Language Optimizer — Phase 6
Part of the CyberWorld (CW) compiler pipeline.

Pipeline: Lexer → Parser → Semantic → TypeSystem → IR → **Optimizer** → Backend

The Optimizer takes an IRModule (from Phase 5) and returns a new, optimized
IRModule.  It runs a sequence of passes, each implementing a single
optimization strategy.

Passes (in order):
    1. ConstantFolding    — evaluate compile-time expressions
    2. DeadCodeElimination — remove unreachable / unused code
    3. ConstantPropagation — inline const values at use sites
    4. ShadowOptimization  — alias or split shadow references
    5. BitPacking          — minimize alloc sizes via BitHesaplama

Design:
    - Pass-based: each pass is an independent class extending OptimizationPass
    - Immutable pipeline: each pass returns a *new* module (deep-copy)
    - OCP compliant: adding a new pass never modifies existing passes
    - Layer-aware: @metal IR skips heap-related optimizations

Author: Mukan Erkin TÖRÜK / cw.tr
License: CyberWorld Core License (CCL) v1.0
"""

from __future__ import annotations
from typing import Optional, Any, cast, Type, List, Dict
from copy import deepcopy

from compiler.ir import (
    IRModule, IRFunction, BasicBlock, Instr,
    BinOp, UnOp, Assign, LoadConst, Call, Ret,
    Label, Jump, Branch, Phi,
    Alloc, Load, Store, BitSlice, Cast, AsmInstr,
    Operand, OpKind, temp, const,
)
from compiler.type_system import KAYIT, BitHesaplama


# ---------------------------------------------------------------------------
# Abstract Base — OptimizationPass
# ---------------------------------------------------------------------------

class OptimizationPass:
    """
    Abstract base for all optimization passes.
    Every pass takes an IRModule and returns an optimized IRModule.
    """

    name: str = "BasePass"

    def run(self, module: IRModule) -> IRModule:
        """Apply this optimization pass to the module."""
        raise NotImplementedError(f"{self.__class__.__name__}.run() not implemented")

    def _all_instrs(self, fn: IRFunction) -> List[Instr]:
        """Flatten all instructions from all blocks in a function."""
        result = []
        for blk in fn.blocks:
            result.extend(blk.instrs)
        return result


# ---------------------------------------------------------------------------
# Pass 1: Constant Folding
# ---------------------------------------------------------------------------

class ConstantFolding(OptimizationPass):
    """
    Evaluate constant expressions at compile time.

    Before:  %0 = add number 3, 5
    After:   %0 = const number 8

    Also handles: sub, mul, div, mod, eq, neq, lt, gt, lte, gte, neg, not.
    String folding for concatenation (add on alpha types).
    """

    name = "ConstantFolding"

    # Arithmetic operators
    _int_ops = {
        "add": lambda a, b: a + b,
        "sub": lambda a, b: a - b,
        "mul": lambda a, b: a * b,
        "div": lambda a, b: a // b if b != 0 else None,
        "mod": lambda a, b: a % b if b != 0 else None,
    }

    # Comparison operators
    _cmp_ops = {
        "eq":  lambda a, b: a == b,
        "neq": lambda a, b: a != b,
        "lt":  lambda a, b: a < b,
        "gt":  lambda a, b: a > b,
        "lte": lambda a, b: a <= b,
        "gte": lambda a, b: a >= b,
    }

    # Bitwise operators
    _bit_ops = {
        "band": lambda a, b: a & b,
        "bor":  lambda a, b: a | b,
        "xor":  lambda a, b: a ^ b,
        "shl":  lambda a, b: a << b,
        "shr":  lambda a, b: a >> b,
    }

    def run(self, module: IRModule) -> IRModule:
        m = deepcopy(module)
        for fn in m.functions:
            for blk in fn.blocks:
                blk.instrs = [self._fold(i) for i in blk.instrs]
        return m

    def _fold(self, instr: Instr) -> Instr:
        if isinstance(instr, BinOp):
            return self._fold_binop(instr)
        if isinstance(instr, UnOp):
            return self._fold_unop(instr)
        return instr

    def _fold_binop(self, instr: BinOp) -> Instr:
        # Both operands must be constants
        if not (instr.left.is_const() and instr.right.is_const()):
            return instr

        lv = instr.left.name
        rv = instr.right.name

        # String concatenation: "hello" + " world"
        if instr.op == "add" and lv.startswith('"') and rv.startswith('"'):
            result = lv.strip('"') + rv.strip('"')
            return LoadConst(dest=instr.dest, value=f'"{result}"')

        # Try numeric folding
        li = self._parse_number(lv)
        ri = self._parse_number(rv)
        if li is None or ri is None:
            return instr

        # Arithmetic
        if instr.op in self._int_ops:
            op_fn = self._int_ops[instr.op]
            res = op_fn(li, ri) # type: ignore
            if res is None:
                return instr  # division by zero — keep as-is
            return LoadConst(dest=instr.dest, value=str(res))

        # Comparison
        if instr.op in self._cmp_ops:
            op_fn = self._cmp_ops[instr.op]
            res = op_fn(li, ri) # type: ignore
            return LoadConst(dest=instr.dest, value="true" if res else "false")

        # Bitwise
        if instr.op in self._bit_ops:
            op_fn = self._bit_ops[instr.op]
            res = op_fn(int(li), int(ri))
            return LoadConst(dest=instr.dest, value=str(res))

        return instr

    def _fold_unop(self, instr: UnOp) -> Instr:
        if not instr.src.is_const():
            return instr

        sv = instr.src.name

        if instr.op == "neg":
            n = self._parse_number(sv)
            if n is not None:
                return LoadConst(dest=instr.dest, value=str(-n))

        if instr.op == "not":
            if sv == "true":
                return LoadConst(dest=instr.dest, value="false")
            if sv == "false":
                return LoadConst(dest=instr.dest, value="true")

        if instr.op == "bnot":
            n = self._parse_number(sv)
            if n is not None:
                return LoadConst(dest=instr.dest, value=str(~int(n)))

        return instr

    @staticmethod
    def _parse_number(s: str) -> Optional[float | int]:
        """Try to parse a string as a number."""
        try:
            if "." in s:
                return float(s)
            # Handle hex
            if s.startswith("0x") or s.startswith("0X"):
                return int(s, 16)
            return int(s)
        except (ValueError, TypeError):
            return None


# ---------------------------------------------------------------------------
# Pass 2: Dead Code Elimination (DCE)
# ---------------------------------------------------------------------------

class DeadCodeElimination(OptimizationPass):
    """
    Remove unreachable and unused code.

    1. Instructions after a terminator (ret/jump/branch) are unreachable
    2. Basic blocks with no predecessors (except entry) are dead
    3. Variables that are alloc'd + stored but never loaded are unused
    """

    name = "DeadCodeElimination"

    def run(self, module: IRModule) -> IRModule:
        m = deepcopy(module)
        for fn in m.functions:
            self._remove_after_terminator(fn)
            self._remove_dead_blocks(fn)
            self._remove_unused_vars(fn)
        return m

    def _remove_after_terminator(self, fn: IRFunction):
        """Remove instructions that appear after a terminator in any block."""
        for blk in fn.blocks:
            new_instrs = []
            terminated = False
            for instr in blk.instrs:
                if terminated:
                    continue  # skip everything after terminator
                new_instrs.append(instr)
                if isinstance(instr, (Ret, Jump, Branch)):
                    terminated = True
            blk.instrs = new_instrs

    def _remove_dead_blocks(self, fn: IRFunction):
        """Remove blocks that no other block jumps to (except entry)."""
        if not fn.blocks:
            return

        # Collect all referenced labels
        referenced = {fn.blocks[0].label}  # entry is always live
        for blk in fn.blocks:
            for instr in blk.instrs:
                if isinstance(instr, Jump):
                    referenced.add(instr.target)
                elif isinstance(instr, Branch):
                    referenced.add(instr.true_label)
                    referenced.add(instr.false_label)

        fn.blocks = [blk for blk in fn.blocks if blk.label in referenced]

    def _remove_unused_vars(self, fn: IRFunction):
        """
        Remove alloc + store pairs where the variable is never loaded.
        Tracks which temps are used as load sources vs only stored to.
        """
        all_instrs = self._all_instrs(fn)

        # Find all temps that are loaded (actually read)
        loaded_temps = set()
        for instr in all_instrs:
            if isinstance(instr, Load):
                loaded_temps.add(instr.ptr.name)
            # Also: any temp used in BinOp, UnOp, Call args, Ret, Branch, Store value
            if isinstance(instr, BinOp):
                loaded_temps.add(instr.left.name)
                loaded_temps.add(instr.right.name)
            elif isinstance(instr, UnOp):
                loaded_temps.add(instr.src.name)
            elif isinstance(instr, Ret) and instr.value:
                loaded_temps.add(instr.value.name)
            elif isinstance(instr, Branch):
                loaded_temps.add(instr.cond.name)
            elif isinstance(instr, Call):
                for a in instr.args:
                    loaded_temps.add(a.name)
            elif isinstance(instr, Store):
                loaded_temps.add(instr.value.name)

        # Find alloc'd temps that are NEVER in loaded_temps
        alloc_only = set()
        for instr in all_instrs:
            if isinstance(instr, Alloc):
                if instr.dest.name not in loaded_temps:
                    alloc_only.add(instr.dest.name)

        if not alloc_only:
            return

        # Remove alloc and store instructions for unused vars
        for blk in fn.blocks:
            blk.instrs = [
                i for i in blk.instrs
                if not (isinstance(i, Alloc) and i.dest.name in alloc_only)
                and not (isinstance(i, Store) and i.ptr.name in alloc_only)
            ]


# ---------------------------------------------------------------------------
# Pass 3: Constant Propagation
# ---------------------------------------------------------------------------

class ConstantPropagation(OptimizationPass):
    """
    Replace uses of a constant-valued variable with its literal value.

    Before:  %0 = const number 42
             %1 = add number %0, %2
    After:   %0 = const number 42
             %1 = add number 42, %2

    Also performs copy propagation:
    Before:  %1 = copy number %0
             %2 = add number %1, %3
    After:   %1 = copy number %0
             %2 = add number %0, %3
    """

    name = "ConstantPropagation"

    def run(self, module: IRModule) -> IRModule:
        m = deepcopy(module)
        for fn in m.functions:
            env = self._build_const_map(fn)
            if env:
                self._substitute(fn, env)
        return m

    def _build_const_map(self, fn: IRFunction) -> Dict[str, Operand]:
        """
        Build a map: temp_name → constant Operand.
        Includes LoadConst results and Assign (copy) sources.
        """
        env: Dict[str, Operand] = {}
        for blk in fn.blocks:
            for instr in blk.instrs:
                if isinstance(instr, LoadConst):
                    # %0 = const number 42  →  env["%0"] = Operand(CONST,"42","number")
                    env[instr.dest.name] = Operand(
                        OpKind.CONST, instr.value, instr.dest.cw_type
                    )
                elif isinstance(instr, Assign):
                    # %1 = copy %0  → if %0 is const, propagate
                    if instr.src.is_const():
                        env[instr.dest.name] = instr.src
                    elif instr.src.name in env:
                        env[instr.dest.name] = env[instr.src.name]
        return env

    def _substitute(self, fn: IRFunction, env: Dict[str, Operand]):
        """Replace operand references with their constant values."""
        for blk in fn.blocks:
            for instr in blk.instrs:
                if isinstance(instr, BinOp):
                    instr.left  = self._resolve(instr.left, env)
                    instr.right = self._resolve(instr.right, env)
                elif isinstance(instr, UnOp):
                    instr.src = self._resolve(instr.src, env)
                elif isinstance(instr, Ret) and instr.value:
                    instr.value = self._resolve(instr.value, env)
                elif isinstance(instr, Branch):
                    instr.cond = self._resolve(instr.cond, env)
                elif isinstance(instr, Call):
                    instr.args = [self._resolve(a, env) for a in instr.args]
                elif isinstance(instr, Store):
                    instr.value = self._resolve(instr.value, env)

    @staticmethod
    def _resolve(op: Operand, env: Dict[str, Operand]) -> Operand:
        """If op is a known constant, return the constant operand."""
        if op.name in env:
            return env[op.name]
        return op


# ---------------------------------------------------------------------------
# Pass 4: Shadow Reference Optimization
# ---------------------------------------------------------------------------

class ShadowOptimization(OptimizationPass):
    """
    Optimize shadow references (var b: a).

    In CW, a shadow starts as a read-only alias to its source.
    If the shadow is NEVER written to, we can replace all loads
    from the shadow with loads from the source (alias elimination).

    If the shadow IS written to, it becomes independent — no optimization
    possible (the IR already handles this with copy semantics).

    Detection:
        Assign(dest="%X_shadow", src="%Y")  → shadow binding
        If no Store targets "%X_shadow"     → alias: redirect loads
    """

    name = "ShadowOptimization"

    def run(self, module: IRModule) -> IRModule:
        m = deepcopy(module)
        for fn in m.functions:
            self._optimize_shadows(fn)
        return m

    def _optimize_shadows(self, fn: IRFunction):
        all_instrs = self._all_instrs(fn)

        # Step 1: Find shadow bindings
        # Assign where dest name contains "_shadow"
        shadows: Dict[str, str] = {}   # shadow_name → source_name
        for instr in all_instrs:
            if isinstance(instr, Assign) and "_shadow" in instr.dest.name:
                shadows[instr.dest.name] = instr.src.name

        if not shadows:
            return

        # Step 2: Check which shadows are written to (Store with ptr = shadow)
        written_shadows = set()
        for instr in all_instrs:
            if isinstance(instr, Store) and instr.ptr.name in shadows:
                written_shadows.add(instr.ptr.name)

        # Step 3: For unwritten shadows, replace loads from shadow → source
        alias_map = {
            s: src for s, src in shadows.items()
            if s not in written_shadows
        }

        if not alias_map:
            return

        # Step 4: Redirect — replace shadow references with source
        for blk in fn.blocks:
            for i, instr in enumerate(blk.instrs):
                if isinstance(instr, Load) and instr.ptr.name in alias_map:
                    instr.ptr.name = alias_map[instr.ptr.name]


# ---------------------------------------------------------------------------
# Pass 5: Bit Packing
# ---------------------------------------------------------------------------

class BitPacking(OptimizationPass):
    """
    Minimize allocation sizes using BitHesaplama.

    Scans all LoadConst values assigned to each alloc'd variable,
    then recalculates the minimum bit size needed.

    Before:  %0 = alloc number 32bit stack   (default)
    After:   %0 = alloc number 8bit stack    (if max value ≤ 255)

    This is CW's "bit surgery" — every bit counts.
    """

    name = "BitPacking"

    def run(self, module: IRModule) -> IRModule:
        m = deepcopy(module)
        for fn in m.functions:
            self._pack(fn)
        return m

    def _pack(self, fn: IRFunction):
        all_instrs = self._all_instrs(fn)

        # Step 1: Find all Alloc instructions and their dest names
        allocs: Dict[str, Alloc] = {}
        for instr in all_instrs:
            if isinstance(instr, Alloc):
                allocs[instr.dest.name] = instr

        if not allocs:
            return

        # Step 2: Collect all constant values stored into each alloc'd var
        values: Dict[str, List] = {name: [] for name in allocs}
        for instr in all_instrs:
            if isinstance(instr, Store) and instr.ptr.name in values:
                # If the value being stored is a constant, record it
                if instr.value.is_const():
                    parsed = self._parse_value(instr.value.name)
                    if parsed is not None:
                        values[instr.ptr.name].append(parsed)

        # Step 3: Recalculate minimum bits and update Alloc instructions
        for name, vals in values.items():
            if not vals:
                continue
            alloc = allocs[name]
            # Use BitHesaplama to find minimum
            min_bits = BitHesaplama.minimum_bit(vals)
            if min_bits < alloc.size:
                alloc.size = min_bits  # shrink!

    @staticmethod
    def _parse_value(s: str) -> Optional[float | int]:
        """Parse constant operand value to a numeric value."""
        # Strip quotes for strings (not numeric)
        if s.startswith('"') or s.startswith("'"):
            return None
        if s in ("true", "false"):
            return 1 if s == "true" else 0
        try:
            if "." in s:
                return float(s)
            if s.startswith("0x") or s.startswith("0X"):
                return int(s, 16)
            return int(s)
        except (ValueError, TypeError):
            return None


# ---------------------------------------------------------------------------
# Optimizer — Main entry point
# ---------------------------------------------------------------------------

class Optimizer:
    """
    Runs all optimization passes in sequence on an IRModule.

    Usage:
        optimized = Optimizer().optimize(module)
        optimized = Optimizer(level=1).optimize(module)  # basic only

    Levels:
        0 — no optimization (pass-through)
        1 — basic: constant folding only
        2 — standard: folding + DCE + propagation
        3 — full: all passes including bit packing (default)
    """

    _levels: Dict[int, List[Type[OptimizationPass]]] = {
        0: [],
        1: [ConstantFolding],
        2: [ConstantFolding, DeadCodeElimination, ConstantPropagation],
        3: [ConstantFolding, DeadCodeElimination, ConstantPropagation,
            ShadowOptimization, BitPacking],
    }

    def __init__(self, level: int = 3, profile=None):
        """
        profile: CompilerProfile (opsiyonel)
        profile verilirse level profile.optimizer'dan çıkarılır.
        """
        if profile is not None:
            from compiler.profile import OptLevel
            level_map = {
                OptLevel.NONE:  0,
                OptLevel.DEBUG: 0,
                OptLevel.SIZE:  2,
                OptLevel.FULL:  3,
                OptLevel.SPEED: 3,
            }
            level = level_map.get(profile.optimizer.level, 3)
            # Profile'daki geçit bayraklarını da uygula
            self._profile = profile
        else:
            self._profile = None
        self.level = max(0, min(level, 3))
        # Profil varsa geçitleri bayraklara göre filtrele
        if self._profile:
            base_passes = list(self._levels[self.level])
            if not self._profile.optimizer.constant_folding:
                base_passes = [p for p in base_passes if p.__name__ != "ConstantFolding"]
            if not self._profile.optimizer.dead_code_elim:
                base_passes = [p for p in base_passes if p.__name__ != "DeadCodeElimination"]
            if not self._profile.optimizer.bit_packing:
                base_passes = [p for p in base_passes if p.__name__ != "BitPacking"]
            self.passes: List[OptimizationPass] = [P() for P in base_passes]
        else:
            self.passes: List[OptimizationPass] = [
                P() for P in self._levels[self.level]
            ]
        self.stats: Dict[str, int] = {}  # pass_name → changes made

    def optimize(self, module: IRModule) -> IRModule:
        """Run all passes and return the optimized module."""
        result = module
        for p in self.passes:
            result = p.run(result)
        return result

    def optimize_fn(self, fn: IRFunction) -> IRFunction:
        """Optimize a single function (convenience method)."""
        dummy = IRModule(name="__opt__", layer=fn.layer, functions=[fn])
        result = self.optimize(dummy)
        return result.functions[0] if result.functions else fn
