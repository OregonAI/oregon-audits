"""enumerate_audits.py writes what #53 wrote by hand, so a re-run cannot revert it (#59)."""
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import enumerate_audits as ea  # noqa: E402

STREAM = "https://records.sos.state.or.us/ORSOSCMSearch/Search/DocumentStream.ashx?uri=7132832"


def test_every_orms_viewer_shape_fetches_the_stream_under_the_same_id():
    for link in ("https://records.sos.state.or.us/ORSOSWebDrawer/Recordhtml/7132832",
                 "https://records.sos.state.or.us/ORSOSWebDrawer/Record/7132832",
                 "https://records.sos.state.or.us/ORSOSCMSearch/Search/RecordViewer.aspx?uri=7132832"):
        assert ea.fetch_target(link) == (STREAM, "pdf"), link


def test_a_direct_pdf_is_fetched_as_itself():
    for link in ("https://sos.oregon.gov/audits/Documents/2026-19.pdf",
                 "https://sos.oregon.gov/audits/documents/2026-19.PDF"):
        assert ea.fetch_target(link) == (link, "pdf")


def test_an_unknown_shape_is_not_guessed():
    assert ea.fetch_target("https://sos.oregon.gov/audits/Pages/some-report.aspx") is None


def _item(num, url):
    return {"Link": {"Description": f"Report No. {num}", "Url": url}, "Title": "T",
            "Audit_x0020_Type": ["Performance"], "Agency": ["A"], "Year": "2026", "Month": "1"}


def test_source_url_keeps_the_list_link_and_baselines_carry_on_url():
    viewer = "https://records.sos.state.or.us/ORSOSWebDrawer/Recordhtml/7132832"
    direct = "https://sos.oregon.gov/audits/Documents/2026-19.pdf"
    recs, anomalies = ea.build_records(
        [_item("2020-01", viewer), _item("2026-19", direct),
         _item("2026-20", "https://example.org/x.aspx")],
        {STREAM: "a" * 64})
    by = {r["id"]: r for r in recs}
    assert by["2020-01"]["url"] == STREAM and by["2020-01"]["source_url"] == viewer
    assert by["2020-01"]["sha256"] == "a" * 64
    assert "source_url" not in by["2026-19"] and by["2026-19"]["sha256"] == ""
    assert "2026-20" not in by and any("2026-20" in a for a in anomalies)


def test_a_carried_baseline_is_written_double_quoted_like_the_drift_job_writes_it():
    recs, _ = ea.build_records(
        [_item("2020-01", "https://records.sos.state.or.us/ORSOSWebDrawer/Recordhtml/7132832")],
        {STREAM: "b" * 64})
    assert f'sha256: "{"b" * 64}"' in ea.render(recs, [], [])
    assert yaml.safe_load(ea.render(recs, [], []))["sources"][0]["sha256"] == "b" * 64


def _recent(monkeypatch, html):
    monkeypatch.setattr(ea, "_get", lambda url, accept="text/html": html.encode())
    return ea.fetch_recent_numbers()


def test_the_page_clock_is_not_a_report_number(monkeypatch):
    # recent.aspx carries its own time of day. "2026-12-23T..." read as report 2026-12, which
    # exists; from 1 January it reads as 2027-01, which does not, and the run aborts.
    page = ('"fid":0,"serverTime":"2027-01-04T14:00:11.7188268Z","siteClientTag":"3"'
            '<a href="https://sos.oregon.gov/audits/Documents/2026-34.pdf">Report No. 2026-34</a>')
    assert _recent(monkeypatch, page) == {"2026-34"}


def test_the_years_of_an_audit_plan_are_not_a_report_number(monkeypatch):
    # Plans were titled "2025-26 Audit Plan" until 2025 and came out in February, months before
    # the report with that number. Reading the title or the plan's own file name as the report
    # aborts every run until then. The two file names are the ones used in 2023 and 2024.
    for plan in (r'Documents\u002f2027-03.pdf\" target=\"_blank\">2027-03 Oregon Audits Division '
                 r'2027-28 Audit Plan\u200b',
                 '2027-03 <a href="/audits/Documents/2027-28-Audit-Plan.pdf">2027-28 Audit Plan</a>',
                 '2027-03 <a href="/audits/Pages/audit-2027-28-audit-plan.aspx">Annual Audit Plan</a>'):
        assert _recent(monkeypatch, plan) == {"2027-03"}, plan


def test_a_number_that_is_not_two_years_counts_wherever_it_stands(monkeypatch):
    assert _recent(monkeypatch, "Report 2026-28: Title") == {"2026-28"}


def test_a_report_whose_number_looks_like_two_years_counts_where_the_page_labels_it(monkeypatch):
    for page in ('<a href="https://sos.oregon.gov/x">Report No. 2026-27</a>',
                 '<a href="/audits/documents/2026-27.pdf">Medicaid</a>',
                 r'Documents\u002f2026-27.pdf\" target=\"_blank\">2026-27 Medicaid',
                 '<a href="/audits/Pages/audit-2026-27-ODE.aspx">Oregon Department of Education</a>'):
        assert _recent(monkeypatch, page) == {"2026-27"}, page
