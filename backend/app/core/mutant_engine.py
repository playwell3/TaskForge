"""Deterministic AST Mutation Engine.

Injects semantic AST mutants (comparison flips, boolean logic inversions,
boundary shifts, and return value erasures) into implementation code
to rigorously evaluate test suite sensitivity.
"""
from __future__ import annotations

import ast
import difflib
from typing import List, Optional, Tuple
import uuid

from app.schemas.verifier import ASTMutant, MutantType


class _MutantTransformer(ast.NodeTransformer):
    """AST visitor applying a single target mutation at a specific line and AST node."""

    def __init__(self, target_node_id: int, mutation_type: MutantType) -> None:
        super().__init__()
        self.target_node_id = target_node_id
        self.mutation_type = mutation_type
        self.current_node_id = 0
        self.applied = False
        self.original_snippet = ""
        self.mutated_snippet = ""
        self.target_line = 1

    def _mark(self, orig_node: ast.AST, mut_node: ast.AST) -> ast.AST:
        self.applied = True
        self.target_line = getattr(orig_node, "lineno", 1)
        try:
            self.original_snippet = ast.unparse(orig_node)
            self.mutated_snippet = ast.unparse(mut_node)
        except Exception:
            self.original_snippet = "original_expr"
            self.mutated_snippet = "mutated_expr"
        return ast.copy_location(mut_node, orig_node)

    def visit_Compare(self, node: ast.Compare) -> ast.AST:
        self.current_node_id += 1
        if self.current_node_id == self.target_node_id and self.mutation_type == MutantType.COMPARISON_INVERT:
            new_ops: List[ast.cmpop] = []
            for op in node.ops:
                if isinstance(op, ast.Lt):
                    new_ops.append(ast.GtE())
                elif isinstance(op, ast.LtE):
                    new_ops.append(ast.Gt())
                elif isinstance(op, ast.Gt):
                    new_ops.append(ast.LtE())
                elif isinstance(op, ast.GtE):
                    new_ops.append(ast.Lt())
                elif isinstance(op, ast.Eq):
                    new_ops.append(ast.NotEq())
                elif isinstance(op, ast.NotEq):
                    new_ops.append(ast.Eq())
                elif isinstance(op, ast.In):
                    new_ops.append(ast.NotIn())
                elif isinstance(op, ast.NotIn):
                    new_ops.append(ast.In())
                elif isinstance(op, ast.Is):
                    new_ops.append(ast.IsNot())
                elif isinstance(op, ast.IsNot):
                    new_ops.append(ast.Is())
                else:
                    new_ops.append(op)

            new_node = ast.Compare(left=node.left, ops=new_ops, comparators=node.comparators)
            return self._mark(node, new_node)
        return self.generic_visit(node)

    def visit_BoolOp(self, node: ast.BoolOp) -> ast.AST:
        self.current_node_id += 1
        if self.current_node_id == self.target_node_id and self.mutation_type == MutantType.BOOLEAN_INVERT:
            new_op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
            new_node = ast.BoolOp(op=new_op, values=node.values)
            return self._mark(node, new_node)
        return self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> ast.AST:
        self.current_node_id += 1
        if self.current_node_id == self.target_node_id and self.mutation_type == MutantType.BOUNDARY_SHIFT:
            val = node.value
            new_val = val
            if isinstance(val, bool):
                new_val = not val
            elif isinstance(val, int):
                new_val = val + 1 if val == 0 else val - 1
            elif isinstance(val, str) and len(val) > 0:
                new_val = f"{val}_mutant"

            new_node = ast.Constant(value=new_val)
            return self._mark(node, new_node)
        return self.generic_visit(node)

    def visit_Return(self, node: ast.Return) -> ast.AST:
        self.current_node_id += 1
        if self.current_node_id == self.target_node_id and self.mutation_type == MutantType.RETURN_NONE:
            if node.value is not None:
                new_node = ast.Return(value=ast.Constant(value=None))
                return self._mark(node, new_node)
        return self.generic_visit(node)


class _CandidateCollector(ast.NodeVisitor):
    """AST visitor discovering mutable candidate nodes in the exact traversal order."""

    def __init__(self) -> None:
        super().__init__()
        self.counter = 0
        self.candidates: List[Tuple[int, MutantType, str]] = []

    def visit_Compare(self, node: ast.Compare) -> None:
        self.counter += 1
        self.candidates.append((
            self.counter,
            MutantType.COMPARISON_INVERT,
            "Invert comparison operator",
        ))
        self.generic_visit(node)

    def visit_BoolOp(self, node: ast.BoolOp) -> None:
        self.counter += 1
        self.candidates.append((
            self.counter,
            MutantType.BOOLEAN_INVERT,
            "Invert boolean logic (and <-> or)",
        ))
        self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> None:
        self.counter += 1
        if isinstance(node.value, (int, bool, str)):
            self.candidates.append((
                self.counter,
                MutantType.BOUNDARY_SHIFT,
                "Shift constant boundary value",
            ))
        self.generic_visit(node)

    def visit_Return(self, node: ast.Return) -> None:
        self.counter += 1
        if node.value is not None:
            self.candidates.append((
                self.counter,
                MutantType.RETURN_NONE,
                "Erase return expression to None",
            ))
        self.generic_visit(node)


class MutantEngine:
    """Generates deterministic AST mutants from target Python code."""

    def generate_mutants(
        self,
        source_code: str,
        base_code: Optional[str] = None,
        file_path: str = "app/main.py",
        target_count: int = 5,
    ) -> List[ASTMutant]:
        """Parse source_code into AST and generate 3 to 5 distinct semantic mutants."""
        try:
            tree = ast.parse(source_code)
        except Exception:
            return []

        # Step 1: Discover mutable candidate locations using identical DFS traversal
        collector = _CandidateCollector()
        collector.visit(tree)
        candidate_targets = collector.candidates

        # Select diverse candidates across different types
        selected: List[Tuple[int, MutantType, str]] = []
        seen_types = set()
        for c in candidate_targets:
            if c[1] not in seen_types:
                selected.append(c)
                seen_types.add(c[1])
            if len(selected) >= target_count:
                break

        # If we need more, add remaining candidates
        for c in candidate_targets:
            if c not in selected:
                selected.append(c)
            if len(selected) >= target_count:
                break

        mutants: List[ASTMutant] = []
        original_lines = (base_code or source_code).splitlines(keepends=True)

        for target_id, m_type, desc in selected:
            # Re-parse fresh AST to isolate mutation
            fresh_tree = ast.parse(source_code)
            transformer = _MutantTransformer(target_id, m_type)
            mutated_tree = transformer.visit(fresh_tree)
            ast.fix_missing_locations(mutated_tree)

            if not transformer.applied:
                continue

            try:
                mutated_code = ast.unparse(mutated_tree)
            except Exception:
                continue

            # Compute unified diff against base_code (or original source_code)
            mutated_lines = mutated_code.splitlines(keepends=True)
            diff = list(
                difflib.unified_diff(
                    original_lines,
                    mutated_lines,
                    fromfile=f"a/{file_path}",
                    tofile=f"b/{file_path}",
                )
            )
            mutated_patch = "".join(diff)

            mutant_id = f"MUT-{uuid.uuid4().hex[:6].upper()}"
            mutants.append(
                ASTMutant(
                    mutant_id=mutant_id,
                    mutant_type=m_type,
                    file_path=file_path,
                    original_code_snippet=transformer.original_snippet,
                    mutated_code_snippet=transformer.mutated_snippet,
                    mutated_source_code=mutated_code,
                    mutated_patch=mutated_patch,
                    line_number=transformer.target_line,
                    description=f"{desc} at line {transformer.target_line}",
                )
            )

        return mutants

    def calculate_kill_rate(self, mutants: List[ASTMutant]) -> Tuple[float, int, int]:
        """Calculate mutant kill rate (killed / total)."""
        if not mutants:
            return 0.0, 0, 0

        total = len(mutants)
        killed = sum(1 for m in mutants if m.killed is True)
        survived = total - killed
        kill_rate = round(killed / total, 2)
        return kill_rate, killed, survived
