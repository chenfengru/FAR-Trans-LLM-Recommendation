"""Fixed H1/H2/H3 rank fusion. No data, labels, inference or fallback."""
from fractions import Fraction


def fuse(cpu_order, llm_top10, *, variant):
    """Requires complete original-asset CPU50 and accepted same-pool LLM10."""
    for values, size in ((cpu_order, 50), (llm_top10, 10)):
        if (type(values) is not list or len(values) != size
                or any(type(a) is not str or not a or a != a.strip() for a in values)
                or len(set(values)) != size):
            raise ValueError("Invalid complete ranking")
    if not set(llm_top10) <= set(cpu_order):
        raise ValueError("LLM ranking outside CPU pool")
    if variant not in ("H1", "H2", "H3"):
        raise ValueError("Unknown frozen fusion variant")
    ranks = {a: i for i, a in enumerate(cpu_order, 1)}
    llm = {a: Fraction(1, 10+i) for i, a in enumerate(llm_top10, 1)}
    weight = Fraction(1, 4) if variant == "H1" else Fraction(1, 2)
    order = sorted(cpu_order, key=lambda a:
                   (-(Fraction(1, 10+ranks[a]) + weight*llm.get(a, 0)), ranks[a], a))
    if variant == "H3":
        protected = cpu_order[:3]
        order = protected + [a for a in order if a not in protected]
    return order[:10]


def changes(cpu_top10, fused_top10):
    """Descriptive attribution; positive weight alone does not prove a change."""
    for row in (cpu_top10, fused_top10):
        if type(row) is not list or len(row) != 10 or len(set(row)) != 10:
            raise ValueError("Expected distinct Top10")
    return {"membership_changed": set(cpu_top10) != set(fused_top10),
            "order_changed": cpu_top10 != fused_top10,
            "new_members": len(set(fused_top10)-set(cpu_top10))}
