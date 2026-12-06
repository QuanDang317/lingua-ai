import asyncio

from tests.run_all_e2e import run_phase6_production_diagnostics
from tests.test_new_requirements import run_verification
from tests.test_phase1_e2e import run_phase1_verification
from tests.test_phase2_voice_e2e import run_phase2_voice_verification
from tests.test_phase3_skills_fsrs_e2e import run_phase3_verification
from tests.test_phase4_adaptive_e2e import run_phase4_verification
from tests.test_phase5_exams_e2e import run_phase5_verification


def test_phase1_foundation_and_gatekeeper() -> None:
    asyncio.run(run_phase1_verification())


def test_phase2_voice_speaking_practice() -> None:
    asyncio.run(run_phase2_voice_verification())


def test_phase3_skills_and_fsrs() -> None:
    asyncio.run(run_phase3_verification())


def test_phase4_adaptive_remediation() -> None:
    asyncio.run(run_phase4_verification())


def test_phase5_exam_center() -> None:
    asyncio.run(run_phase5_verification())


def test_phase6_diagnostics() -> None:
    asyncio.run(run_phase6_production_diagnostics())


def test_open_roadmap_and_dynamic_generators() -> None:
    asyncio.run(run_verification())
