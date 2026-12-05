"""Rules: what to do with a class when a prog loads. Assembly configuration, not space data.

Classes are tags on nodes (``cell.set_classes``): what a cell is. A rule
says what to do with one, keyed by selector::

    rules = {".web": web_proxy, ".gpu": on_a_gpu}

A rule is ``rule(term, cell, env) -> term``: the loaded program in, the
program to run out, given the :class:`~nuspace.places.Cell` it runs as and
the run's env (``Run.env``, a plain dict). It reads its own namespace of
the env (``env["web"]``); a missing one means no wrap, so the same cell
runs headless from ``/.init``, an agent or a test.

**Selectors.** v1 takes the exact single class only, ``.<class>``; keys are
written in selector syntax from day one (``".web"``, never a bare
``"web"``, which names a cell in the full grammar). Any other form raises.

**Order.** Devices contribute their own rules (the web device's ``.web``),
applied first, innermost; the assembly's rules go on top, in declared
order. :func:`rule_list` puts them in that order once, and :class:`Rules`
holds the result, bound in the kernel's process and in every carrier's
(:func:`bound`), so ``load`` applies them wherever a prog loads. The kernel
gets the full list at start, from every device type the assembly knows,
even one running elsewhere: starting a device later needs no kernel restart.

Rules cross into carriers inside their context, so each must pickle: a
class instance or a module level function, never a closure.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING

import nu
from nu.context import Fabric, FabricRef


if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from nuspace.places import Cell


__all__ = ["Rule", "Rules", "RulesRef", "bound", "class_of", "rule_list", "ruled"]


#: ``rule(term, cell, env) -> term``: the loaded program, rewritten or wrapped.
Rule = Callable[["nu.Nu", "Cell", Mapping[str, object]], "nu.Nu"]

#: A class name: what ``.<class>`` may hold in v1.
_CLASS = re.compile(r"[A-Za-z0-9_-]+")


def class_of(selector: str) -> str:
    """The class a v1 selector names: ``".web"`` -> ``"web"``.

    Raises:
        ValueError: Any other form: a bare name, an id, a compound or
            descendant selector. The full grammar comes later.
    """
    if not isinstance(selector, str) or not selector.startswith("."):
        msg = f"Rule selector {selector!r}: v1 takes one class only, eg '.web'"
        raise ValueError(msg)
    name = selector[1:]
    if not _CLASS.fullmatch(name):
        msg = f"Rule selector {selector!r}: v1 takes one class only, eg '.web'"
        raise ValueError(msg)
    return name


def rule_list(
    devices: Iterable[Mapping[str, Rule]] = (), rules: Mapping[str, Rule] | None = None
) -> tuple[tuple[str, Rule], ...]:
    """Every rule in the order ``load`` applies them: devices' first, then the assembly's.

    Args:
        devices: Each device type's own rules, as it declares them.
        rules: The assembly's, applied on top in declared order.

    Returns:
        ``(class, rule)`` pairs, innermost first.

    Raises:
        ValueError: A selector v1 does not take.
        TypeError: A rule that is not callable.
    """
    ordered: list[tuple[str, Rule]] = []
    for held in (*devices, rules or {}):
        for selector, rule in held.items():
            if not callable(rule):
                msg = f"Rule {selector!r} is not callable: {rule!r}"
                raise TypeError(msg)
            ordered.append((class_of(selector), rule))
    return tuple(ordered)


class Rules(Fabric):
    """The rules ``load`` applies, in order, bound on the context of every process a prog loads in.

    Args:
        ordered: ``(class, rule)`` pairs, innermost first, as
            :func:`rule_list` gives them.
    """

    def __init__(self, ordered: Sequence[tuple[str, Rule]] = ()) -> None:
        self.ordered: tuple[tuple[str, Rule], ...] = tuple((str(c), r) for c, r in ordered)

    def matching(self, classes: Iterable[str]) -> list[Rule]:
        """The rules a node with ``classes`` gets, in order."""
        held = set(classes)
        return [rule for cls, rule in self.ordered if cls in held]

    def apply(
        self, term: nu.Nu, cell: Cell, env: Mapping[str, object], classes: Iterable[str]
    ) -> nu.Nu:
        """``term`` through every matching rule, the first innermost."""
        for rule in self.matching(classes):
            term = rule(term, cell, env)
        return term


class RulesRef(FabricRef):
    """The :class:`Rules` bound on the context. NULL when none is."""

    fabric = Rules


def bound(ordered: Sequence[tuple[str, Rule]] | nu.Nu = ()) -> nu.Provide:
    """:class:`Rules` bound for the body: around the kernel, and in every carrier's context.

    Args:
        ordered: The pairs :func:`rule_list` gives, or a term yielding them
            where the bracket opens.
    """
    return nu.Provide(Rules, kwargs={"ordered": nu.Tuple(ordered)})


def _ruled(
    rules: object, program: nu.Nu, classes: Iterable[str], chain: Iterable[str], env: object
) -> nu.Nu:
    if not isinstance(rules, Rules):
        return program
    from nuspace.places import Cell  # places imports the ops, which import the kernel

    held = dict(env) if isinstance(env, Mapping) else {}
    return rules.apply(program, Cell(tuple(chain)), held, list(classes or []))


#: Applies Python rule objects to a program: host, as nu cannot call them itself.
_Ruled = nu.host(_ruled, name="Ruled")


def ruled(program: nu.Nu, classes: nu.ListArg, chain: nu.ListArg, env: nu.Nu) -> nu.Nu:
    """A loaded program through the rules bound here matching its node's classes, first innermost.

    None bound, the program as it came. A rule that raises fails the body
    loading it.

    Args:
        program: The loaded program, a term.
        classes: The node's classes.
        chain: The chain it runs as, root first.
        env: The run's env, a dict.
    """
    return _Ruled(RulesRef(), program, classes, chain, env)
