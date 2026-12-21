"""Offline tests for the field projection strategy (no token / no network)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from axworks_sor.adapters.projection import LabelProjector, ProjectsV2Projector, FieldProjector  # noqa: E402


def test_desired_capability():
    rec = {"type": "capability", "status": "draft", "phase": "bss", "owner_persona": "BA"}
    assert set(LabelProjector().desired(rec)) == {"status:draft", "phase:bss", "owner:BA"}


def test_desired_unit_surfaces_skip_na():
    rec = {"status": "framed", "phase": "eng-spec", "owner_persona": "Architect",
           "lane": "business-change", "surfaces": {"api": "not-started", "ui": "n/a"}}
    d = set(LabelProjector().desired(rec))
    assert "status:framed" in d and "lane:business-change" in d
    assert "surface-api:not-started" in d
    assert "surface-ui:n/a" not in d          # n/a surface not labelled


def test_reconcile_preserves_structural_and_swaps_status():
    current = [{"name": "sortype:capability"}, {"name": "sorid:AMS-C001"},
               {"name": "status:draft"}, {"name": "phase:bss"}]
    rec = {"status": "decomposed", "phase": "bss", "owner_persona": "BA"}
    out = LabelProjector().reconcile_labels(current, rec)
    assert "sortype:capability" in out and "sorid:AMS-C001" in out   # structural kept
    assert "status:decomposed" in out and "status:draft" not in out   # swapped
    assert "phase:bss" in out and "owner:BA" in out


def test_projectsv2_is_a_projector_and_leaves_labels_alone():
    p = ProjectsV2Projector()
    assert isinstance(p, FieldProjector)
    cur = [{"name": "sortype:unit"}, {"name": "status:draft"}]
    assert set(p.reconcile_labels(cur, {"status": "framed"})) == {"sortype:unit", "status:draft"}


if __name__ == "__main__":
    import traceback
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for fn in fns:
        try:
            fn(); print("PASS", fn.__name__)
        except BaseException:  # noqa: BLE001
            failed += 1; print("FAIL", fn.__name__); traceback.print_exc()
    print(f"\n{len(fns) - failed}/{len(fns)} passed")
    sys.exit(1 if failed else 0)
