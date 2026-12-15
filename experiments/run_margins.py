"""Navigability-margin sweep on synthetic two-bridge scenes (open loop, nominal current).

Per case:
  joint      full-passage plan (multi-start; optional homotopy), NLP margins, per-start table;
             certificates of the stage-1 (max-margin) and stage-2 (executable) plans: the plan with
             its TV-LQR feedback simulated in the exact model, continuous-time clearance bound
             (certify.py); lower bound m_lo on the max-min clearance m*; open-loop replay of the
             executable plan as a diagnostic of the plan's own prediction (cert2_open).
  outer      kinematic outer bound m_hi >= m* (bounds.py); m_hi < 0 proves infeasibility.
  status     CERTIFIED | PROVEN_INFEASIBLE | NO_CERTIFICATE | SOLVER_FAILURE (experiment.py).
  sequential myopic two-window plan, certified as one rudder schedule.
  blind      current-blind plan: planned margin vs. certificate in the true current (with feedback,
             cert_true; plan alone, cert_true_open).
Usage (see README_EXPERIMENTS.md):
  python experiments/run_margins.py --config experiments/configs/margins.yaml --out results/margins --workers 32
"""
import sys
from pathlib import Path

ROOT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bridgenav.experiment import (build_synthetic, plan_joint, plan_sequential, plan_blind,  # noqa: E402
                                  envelope_for, assess, bound_case, classify, _clean)
from bridgenav import runner  # noqa: E402


def _m_lo(*certs):
    vals = [c.get("m_lo") for c in certs if c and c.get("admissible") and c.get("m_lo") is not None]
    return max(vals) if vals else None


def run_case(c):
    sc, x0, meta = build_synthetic(c)
    jit = bool(c.get("jit", False))
    ds = c.get("ds", 15.0)
    env = envelope_for(sc.vessel, c.get("delta_plan_deg", 20.0), sc=sc)
    pl, b1, plan, info = plan_joint(sc, x0, ds=ds, jit=jit, kinds=tuple(c.get("starts", ("geo", "geo_crab", "sim"))),
                                    continuation=bool(c.get("continuation", False)))
    joint = dict(info)
    joint["cert1"] = assess(pl, b1, env=env)
    joint["cert2"] = assess(pl, plan, env=env) if plan is not b1 else joint["cert1"]
    joint["m_lo"] = _m_lo(joint["cert1"], joint["cert2"])
    joint["cert2_open"] = assess(pl, plan, mode="open")        # diagnostic: plan's own prediction
    if plan is not None:
        joint["max_rudder_deg"] = float(abs(plan.X[:, 5]).max() * 57.2958)
        joint["passage_time"] = float(plan.t[-1])
    out = dict(meta=meta, joint=joint, envelope=env.as_dict())
    m_hi = None
    if c.get("outer_bound", True):
        ob = bound_case(sc, x0, env, **(c.get("bound_kw") or {}))
        out["outer"] = ob
        m_hi = ob.get("m_hi")
    m_lo = joint["m_lo"]
    joint["status"] = classify(m_lo is not None and m_lo > 0, bool(info["nlp_ok"]), m_hi)
    out["gap"] = (m_hi - m_lo) if (m_hi is not None and m_lo is not None) else None
    if c.get("sequential", True):
        sq, splan = plan_sequential(sc, x0, meta, ds=ds, jit=jit)
        sq["cert"] = assess(pl, splan, env=env)
        sq["m_lo"] = _m_lo(sq["cert"])
        sq["certified"] = bool(sq["cert"].get("certified"))
        out["sequential"] = sq
    if c.get("blind", True) and sc.current is not None:
        pb, bb1, bplan, binfo = plan_blind(sc, x0, ds=ds, jit=jit)
        bl = dict(binfo)
        bl["cert_true"] = assess(pb, bplan, current=sc.current, env=env)            # with feedback
        bl["cert_true_open"] = assess(pb, bplan, current=sc.current, mode="open")   # plan alone
        bl["m_lo_true"] = _m_lo(bl["cert_true"])
        bl["certified_true"] = bool(bl["cert_true"].get("certified"))
        out["blind"] = bl
    # consistency checks: (i) no admissible trajectory may beat the outer bound; (ii) Assumption A
    # (kinematic envelope) must hold on every re-simulated trajectory
    certs = [joint["cert1"], joint["cert2"], (out.get("sequential") or {}).get("cert"),
             (out.get("blind") or {}).get("cert_true")]
    if m_hi is not None:
        lows = [cc["m_lo"] for cc in certs if cc and cc.get("m_lo") is not None]
        out["bound_violation"] = bool(lows and max(lows) > m_hi + 1e-6)
    out["envelope_violation"] = any(cc and cc.get("envelope_ok") is False for cc in certs)
    return _clean(out)


def cost(c):
    """Relative expected cost (KVLCC2 and long spacings first)."""
    return (2.5 if c.get("vessel") == "kvlcc2" else 1.0) * (1.0 + c.get("D_L", 3.0) / 6.0) * (1.2 if c.get("Vc", 0) else 1.0)


if __name__ == "__main__":
    runner.main(run_case, __doc__, cost=cost)
