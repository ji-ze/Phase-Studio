"""PS-IMP-01/02 (experimental): Superflip FOM/Score parsing correctness.

Regression tests for parse_superflip_log_metrics after the PS-IMP-01/02
changes in the isolated development copy (PhaseStudio_experimental):

1. PS-IMP-02 - `fom` no longer receives the per-cycle "Score" value.
   Superflip v09/21/20 never prints a numeric FOM in these logs
   ("Current FOM is the best until now." carries no number), so fom must be
   None there, while the Score is reported in the dedicated fields.
2. PS-IMP-01 - the Score of the SAVED attempt is reported separately from
   the final cycle of the last attempt (`score_saved_run` vs `score_final`).
3. "Average cycles per solution : N or more." is parsed (the legacy
   "Mean cycles per convergence(beta):" format matches no local log) and
   flags mean_cycles_uncapped when nothing converged.

Fixtures under tests/fixtures/superflip_logs/:
- real_single_1549066.sflog     real log, single attempt, numeric Score 43.33,
                                no saved-density table, no "Last run from"
- real_single_2241373_d3.sflog  real log, single attempt, saved-density
                                table (1, 17.34, 1.09, 9.11), no numeric
                                Score, FOM notice without value, SR 0.0
- synth_two_attempts.sflog      synthetic multi-attempt log built from the
                                real line formats (format provenance
                                documented in this docstring): the
                                attempt-boundary hypothesis ("Last run from"
                                closes an attempt) is UNVERIFIED against a
                                real multi-attempt log because none exists
                                locally.
"""
from pathlib import Path

import pytest

from phase_studio.app import parse_superflip_log_metrics

FIXTURES = Path(__file__).parent / "fixtures" / "superflip_logs"


@pytest.fixture(scope="module")
def real_1549066():
    return parse_superflip_log_metrics(FIXTURES / "real_single_1549066.sflog")


@pytest.fixture(scope="module")
def real_d3():
    return parse_superflip_log_metrics(FIXTURES / "real_single_2241373_d3.sflog")


@pytest.fixture(scope="module")
def synth_multi():
    return parse_superflip_log_metrics(FIXTURES / "synth_two_attempts.sflog")


class TestRealSingleAttempt1549066:
    def test_saved_density_table_absent(self, real_1549066):
        assert real_1549066.saved_run is None
        assert real_1549066.rvalue is None
        assert real_1549066.peaks is None

    def test_score_reported_in_dedicated_fields(self, real_1549066):
        # Final cycle 165 printed "Score: 43.33".
        assert real_1549066.score_final == pytest.approx(43.33)
        # No attempt table -> no saved-run attribution.
        assert real_1549066.score_saved_run is None

    def test_fom_is_none_not_score(self, real_1549066):
        # The bug being fixed: fom used to carry 43.33 (the Score).
        assert real_1549066.fom is None
        assert real_1549066.fom_explicit is None


class TestRealSingleAttemptD3:
    def test_saved_density_table(self, real_d3):
        assert real_d3.saved_run == 1
        assert real_d3.rvalue == pytest.approx(17.34)
        assert real_d3.peaks == pytest.approx(1.09)
        assert real_d3.symm == pytest.approx(9.11)

    def test_no_numeric_score_in_log(self, real_d3):
        assert real_d3.score_final is None
        assert real_d3.score_saved_run is None

    def test_fom_notice_without_value_yields_none(self, real_d3):
        # "Current FOM is the best until now." - no number on the line.
        assert real_d3.fom is None

    def test_success_rate_parsed(self, real_d3):
        assert real_d3.success_rate == pytest.approx(0.0)

    def test_average_cycles_or_more_sets_uncapped_flag(self, real_d3):
        # "Average cycles per solution : 10001 or more."
        assert real_d3.mean_cycles is None
        assert real_d3.mean_cycles_uncapped is True


class TestSyntheticMultiAttempt:
    """Saved-run score vs last-written score (attempt-boundary logic).

    The "Last run from <n> completed." boundary is a hypothesis documented
    in the fixture header; no real multi-attempt log is available locally.
    """

    def test_saved_run_is_one(self, synth_multi):
        assert synth_multi.saved_run == 1
        assert synth_multi.rvalue == pytest.approx(17.34)

    def test_score_saved_run_differs_from_score_final(self, synth_multi):
        assert synth_multi.score_saved_run == pytest.approx(55.5)
        assert synth_multi.score_final == pytest.approx(61.2)

    def test_fom_remains_none(self, synth_multi):
        assert synth_multi.fom is None
        assert synth_multi.fom_explicit is None

    def test_success_and_uncapped_average(self, synth_multi):
        assert synth_multi.success_rate == pytest.approx(50.0)
        assert synth_multi.mean_cycles is None
        assert synth_multi.mean_cycles_uncapped is True


class TestExplicitFomFormat:
    def test_numeric_fom_line_is_kept_separate_from_score(self, tmp_path):
        # A Superflip version that prints "FOM = 0.98" explicitly: the value
        # must land in fom/fom_explicit and never be clobbered by Score.
        log = tmp_path / "fom.sflog"
        log.write_text(
            "  100  R: 30.0  Charge: 60.0   Peaks: 3.0  Score:  55.5\n"
            "FOM = 0.98\n"
            "Last run from  1 completed.\n",
            encoding="utf-8",
        )
        m = parse_superflip_log_metrics(log)
        assert m.fom == pytest.approx(0.98)
        assert m.fom_explicit == pytest.approx(0.98)
        assert m.score_final == pytest.approx(55.5)
        assert m.score_saved_run is None
