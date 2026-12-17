"""References (papers, background, AI web overview, citations, reading lists) and Rubric Builder.

Network and AI are always mocked: requests.get for OpenAlex / Wikipedia, features.ai.call_llm and
features.references.ask_ai_with_web for the AI.
"""

import io
import json
import unittest
import zipfile
from unittest import mock

import requests
from test_saas import Base, app  # noqa: F401  (app: same configured test app)

from features import references_service as svc
from features import rubric as rub


class FakeResp:
    def __init__(self, data, status=200):
        self._data, self.status_code = data, status
        self.text = json.dumps(data)

    def json(self):
        return self._data


WORK = {
    "id": "https://openalex.org/W1",
    "doi": "https://doi.org/10.1000/xyz123",
    "display_name": "Market segmentation: a <i>review</i>",
    "publication_year": 2019,
    "type": "article",
    "cited_by_count": 1234,
    "authorships": [{"author": {"display_name": n}} for n in
                    ["Michel Wedel", "Wagner A. Kamakura", "Jean-Paul van der Berg", "Asha Rao", "Li Wei",
                     "Maria de la Cruz", "John Smith Jr.", "Ravi Kumar"]],
    "primary_location": {"landing_page_url": "https://example.org/a", "pdf_url": None,
                         "source": {"display_name": "Journal of Marketing", "host_organization_name": "SAGE"}},
    "best_oa_location": {"pdf_url": "https://example.org/a.pdf"},
    "open_access": {"is_oa": True, "oa_url": "https://example.org/a.pdf"},
    "biblio": {"volume": "64", "issue": "2", "first_page": "1", "last_page": "17"},
    "abstract_inverted_index": {"Abstract": [0], "Segmentation": [1], "divides": [2], "a": [3], "market.": [4]},
}
WIKI_SEARCH = {"pages": [{"key": "Market_segmentation", "title": "Market segmentation", "excerpt": "In <span>marketing</span>",
                          "description": "Process in marketing", "thumbnail": None}]}
WIKI_SUMMARY = {"type": "standard", "title": "Market segmentation", "description": "Process in marketing",
                "extract": "Market segmentation divides a market into groups.",
                "thumbnail": {"source": "https://upload.wikimedia.org/x.png"},
                "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Market_segmentation"}}}


def fake_get(fail=()):
    calls = []

    def get(url, params=None, headers=None, timeout=None, **kw):
        calls.append((url, dict(params or {}), dict(headers or {})))
        if "openalex" in url:
            if "openalex" in fail:
                raise requests.ConnectionError("down")
            return FakeResp({"meta": {"count": 410934}, "results": [WORK, {"display_name": "", "type": "article"}]})
        if "rest.php/v1/search" in url:
            if "wiki" in fail:
                return FakeResp({}, 500)
            return FakeResp(WIKI_SEARCH)
        if "page/summary" in url:
            return FakeResp(WIKI_SUMMARY)
        if "crossref" in url:
            if "crossref" in fail:
                raise requests.ConnectionError("down")
            return FakeResp({"message": {"total-results": 0, "items": []}})
        raise AssertionError("unexpected URL " + url)

    get.calls = calls
    return get


class ReferencesService(unittest.TestCase):
    def setUp(self):
        svc.clear_cache()

    def test_abstract_and_paper_fields(self):
        get = fake_get()
        with mock.patch("requests.get", get):
            res = svc.search_papers("market segmentation")
        self.assertTrue(res["ok"])
        self.assertEqual(res["total"], 410934)
        self.assertEqual(len(res["papers"]), 1)  # untitled work dropped
        p = res["papers"][0]
        self.assertEqual(p["abstract"], "Segmentation divides a market.")  # "Abstract" heading stripped
        self.assertEqual(p["title"], "Market segmentation: a review")
        self.assertEqual(p["doi"], "10.1000/xyz123")
        self.assertEqual(p["pdf"], "https://example.org/a.pdf")
        self.assertTrue(p["free"])
        self.assertEqual(p["citedBy"], 1234)
        self.assertEqual(len(p["authors"]), 8)
        self.assertEqual(p["venue"], "Journal of Marketing")
        # only the search text and a generic agent go out
        url, params, headers = get.calls[0]
        self.assertEqual(params["search"], "market segmentation")
        self.assertEqual(headers["User-Agent"], "SterlingIQ-FacultyPlatform/1.0")
        self.assertNotIn("filter", params)

    def test_filters_and_sort(self):
        get = fake_get()
        with mock.patch("requests.get", get):
            svc.search_papers("x y", recent=True, free=True, sort="cited")
        params = get.calls[0][1]
        self.assertIn("open_access.is_oa:true", params["filter"])
        self.assertRegex(params["filter"], r"publication_year:>\d{4}")
        self.assertEqual(params["sort"], "cited_by_count:desc")

    def test_reconstruct_abstract_edge_cases(self):
        self.assertEqual(svc.reconstruct_abstract(None), "")
        self.assertEqual(svc.reconstruct_abstract({"b": [1], "a": [0], "c": [3]}), "a b c")

    def test_cache(self):
        get = fake_get()
        with mock.patch("requests.get", get):
            svc.search_papers("cache me")
            svc.search_papers("Cache me")
        self.assertEqual(len(get.calls), 1)

    def test_one_source_failing(self):
        with mock.patch("requests.get", fake_get(fail=("openalex", "crossref"))):
            res = svc.search_all("market segmentation")
        self.assertFalse(res["papers"]["ok"])
        self.assertEqual(res["papers"]["papers"], [])
        self.assertTrue(res["background"]["ok"])
        bg = res["background"]["items"][0]
        self.assertEqual(bg["summary"], "Market segmentation divides a market into groups.")
        self.assertEqual(bg["thumbnail"], "https://upload.wikimedia.org/x.png")
        svc.clear_cache()
        with mock.patch("requests.get", fake_get(fail=("wiki",))):
            res = svc.search_all("market segmentation")
        self.assertTrue(res["papers"]["ok"])
        self.assertFalse(res["background"]["ok"])

    def test_citation_styles(self):
        a = [svc.split_name(n) for n in WORK and ["Michel Wedel", "Wagner A. Kamakura", "Jean-Paul van der Berg"]]
        meta = {"title": "Market segmentation", "authors": a, "year": 2019, "venue": "Journal of Marketing",
                "volume": "64", "issue": "2", "pages": "1-17", "doi": "10.1000/xyz"}
        t = {s: svc.citation_text(svc.cite(meta, s)) for s in svc.STYLES}
        self.assertEqual(t["apa"], "Wedel, M., Kamakura, W. A., & van der Berg, J.-P. (2019). Market segmentation. "
                                   "Journal of Marketing, 64(2), 1–17. https://doi.org/10.1000/xyz")
        self.assertTrue(t["harvard"].startswith("Wedel, M., Kamakura, W.A. and van der Berg, J.-P. (2019) ‘Market segmentation’"))
        self.assertTrue(t["mla"].startswith("Wedel, Michel, et al. “Market segmentation.” Journal of Marketing, vol. 64, no. 2, 2019, pp. 1–17."))
        self.assertTrue(t["ieee"].startswith("M. Wedel, W. A. Kamakura, and J.-P. van der Berg, “Market segmentation,”"))
        self.assertIn("doi: 10.1000/xyz.", t["ieee"])
        # italics: venue and volume in APA
        html = svc.citation_html(svc.cite(meta, "apa"))
        self.assertIn("<i>Journal of Marketing</i>", html)

        eight = dict(meta, authors=[svc.split_name(f"Given{i} Q. Family{i}") for i in range(8)])
        self.assertIn("Family0, G.Q. et al. (2019)", svc.citation_text(svc.cite(eight, "harvard")))
        self.assertIn("G. Q. Family0 et al.,", svc.citation_text(svc.cite(eight, "ieee")))
        self.assertIn("Family6, G. Q., & Family7, G. Q. (2019)", svc.citation_text(svc.cite(eight, "apa")))
        many = dict(meta, authors=[svc.split_name(f"Ann B{i}") for i in range(25)])
        self.assertIn("B18, A., . . . B24, A. (2019)", svc.citation_text(svc.cite(many, "apa")))
        two = dict(meta, authors=a[:2])
        self.assertTrue(svc.citation_text(svc.cite(two, "mla")).startswith("Wedel, Michel, and Wagner A. Kamakura."))

        bare = {"title": "No authors here", "authors": [], "year": "", "venue": ""}
        self.assertEqual(svc.citation_text(svc.cite(bare, "apa")), "No authors here. (n.d.).")
        self.assertEqual(svc.citation_text(svc.cite(bare, "ieee")), "“No authors here,” n.d..".replace("..", "."))
        org = {"title": "Report", "authors": [svc.split_name("World Health Organization")], "year": 2020, "type": "book", "publisher": "WHO"}
        self.assertEqual(svc.citation_text(svc.cite(org, "apa")), "World Health Organization. (2020). Report. WHO.")
        wiki = {"kind": "web", "title": "Market segmentation", "site": "Wikipedia", "url": "https://en.wikipedia.org/wiki/M"}
        self.assertIn("In Wikipedia. Retrieved", svc.citation_text(svc.cite(wiki, "apa")))

    def test_citation_html_is_escaped(self):
        meta = {"title": "<script>alert(1)</script>", "authors": [], "year": 2020, "venue": "A & B"}
        html = svc.citation_html(svc.cite(meta, "apa"))
        self.assertNotIn("<script>", html)
        self.assertIn("A &amp; B", html)


class ReferencesApi(Base):
    def setUp(self):
        super().setUp()
        svc.clear_cache()

    def test_search_records_recent_and_suggest_is_per_user(self):
        a = self.client_for("teacher@alpha.test")
        with mock.patch("requests.get", fake_get()):
            r = self.api(a, "POST", "/api/references/search", json={"query": "market segmentation", "filters": {"free": True}})
        self.assertEqual(r.status_code, 200)
        d = r.get_json()
        self.assertEqual(len(d["papers"]), 1)
        self.assertEqual(len(d["background"]), 1)
        self.assertEqual(d["ok"], {"papers": True, "background": True})
        self.assertIn("apa", d["papers"][0]["cite"])
        # an add-on search is not remembered
        with mock.patch("requests.get", fake_get()):
            self.api(a, "POST", "/api/references/search", json={"query": "secret topic", "remember": False})

        s = a.get("/api/references/suggest?q=mark").get_json()["suggestions"]
        self.assertEqual([x["query"] for x in s if x["kind"] == "recent"], ["market segmentation"])
        self.assertFalse(any("secret" in x["query"] for x in a.get("/api/references/suggest").get_json()["suggestions"]))

        b = self.client_for("teacher@beta.test")
        other = b.get("/api/references/suggest?q=mark").get_json()["suggestions"]
        self.assertEqual([x for x in other if x["kind"] == "recent"], [])
        a2 = self.client_for("admin@alpha.test")  # same college, different teacher
        self.assertEqual([x for x in a2.get("/api/references/suggest").get_json()["suggestions"] if x["kind"] == "recent"], [])

        # forget one
        r = self.api(a, "DELETE", "/api/references/recent", json={"query": "market segmentation"})
        self.assertEqual(r.get_json()["recent"], [])

    def test_suggest_includes_my_syllabus_topics_only(self):
        a = self.client_for("teacher@alpha.test")
        body = {"subject": "Marketing Management", "units": [{"number": 2, "title": "Segmentation",
                                                              "topics": ["Segmentation, targeting and positioning", "Bases of segmentation"]}]}
        r = self.api(a, "POST", "/api/syllabi", json=body)
        if r.status_code == 404:
            self.skipTest("syllabus API not available")
        self.assertIn(r.status_code, (200, 201), r.get_data(as_text=True)[:200])
        s = a.get("/api/references/suggest?q=seg").get_json()["suggestions"]
        labels = [x["label"] for x in s if x["kind"] == "syllabus"]
        self.assertIn("Segmentation, targeting and positioning", labels)
        self.assertTrue(any("Marketing Management" in x["detail"] for x in s if x["kind"] == "syllabus"))
        b = self.client_for("teacher@beta.test")  # other college never sees it
        self.assertEqual([x for x in b.get("/api/references/suggest?q=seg").get_json()["suggestions"] if x["kind"] == "syllabus"], [])

    def test_recent_keeps_last_20(self):
        a = self.client_for("teacher@alpha.test")
        with mock.patch("requests.get", fake_get()):
            for i in range(23):
                self.api(a, "POST", "/api/references/search", json={"query": f"topic {i}"})
        from saas.models import User
        u = User.query.filter_by(email="teacher@alpha.test").first()
        recent = u.preferences["ref_recent"]
        self.assertEqual(len(recent), 20)
        self.assertEqual(recent[0], "topic 22")

    def test_search_needs_query_and_login(self):
        a = self.client_for("teacher@alpha.test")
        self.assertEqual(self.api(a, "POST", "/api/references/search", json={"query": " "}).status_code, 400)
        anon = app.test_client()
        self.assertEqual(anon.get("/api/references/suggest").status_code, 401)

    def test_web_overview_with_ai(self):
        a = self.client_for("teacher@alpha.test")
        fake = mock.Mock(return_value={"reply": "Overview text [link](https://x.org).", "web": True,
                                       "sources": [{"title": "HBR", "url": "https://hbr.org/a"}, {"title": "bad", "url": "javascript:1"}]})
        with mock.patch("features.references.ask_ai_with_web", fake):
            r = self.api(a, "POST", "/api/references/web", json={"query": "segmentation"})
        self.assertEqual(r.status_code, 200)
        d = r.get_json()
        self.assertEqual(d["answer"], "Overview text link.")
        self.assertEqual([s["url"] for s in d["sources"]], ["https://hbr.org/a"])
        self.assertEqual(d["sources"][0]["n"], 1)
        self.assertTrue(d["web"])

    def test_web_overview_without_key(self):
        a = self.client_for("teacher@alpha.test")
        with mock.patch("features.ai.resolve_platform_ai_config", return_value={"provider": None, "api_key": None}):
            r = self.api(a, "POST", "/api/references/web", json={"query": "segmentation"})
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.get_json()["aiStatus"], "not_configured")

    def test_reading_list_exports(self):
        a = self.client_for("teacher@alpha.test")
        items = [
            {"kind": "paper", "title": "Zeta paper", "authors": [{"given": "Asha", "family": "Rao", "name": "Asha Rao"}], "year": 2020,
             "venue": "J", "doi": "10.1/z"},
            {"kind": "paper", "title": "Alpha paper", "authors": ["Bob Adams"], "year": 2018, "venue": "K"},
            {"kind": "web", "title": "Market segmentation", "site": "Wikipedia", "url": "https://en.wikipedia.org/wiki/M"},
            "junk",
        ]
        r = self.api(a, "POST", "/api/references/export", json={"items": items, "style": "apa", "format": "docx", "title": "Reading list: STP"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("wordprocessingml", r.headers["Content-Type"])
        with zipfile.ZipFile(io.BytesIO(r.data)) as z:
            xml = z.read("word/document.xml").decode("utf-8")
        self.assertIn("Reading list: STP", xml)
        self.assertLess(xml.index("Adams"), xml.index("Rao"))  # APA list is alphabetical
        r = self.api(a, "POST", "/api/references/export", json={"items": items, "style": "ieee", "format": "txt"})
        text = r.get_data(as_text=True)
        self.assertIn("[1] A. Rao", text)
        self.assertIn("[2] B. Adams", text)
        self.assertEqual(self.api(a, "POST", "/api/references/export", json={"items": []}).status_code, 400)

    def test_pages_render(self):
        a = self.client_for("teacher@alpha.test")
        r = a.get("/references?q=market")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'id="refQuery"', r.data)
        r = a.get("/rubric-builder")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'id="rubQuery"', r.data)


RUBRIC_JSON = {
    "title": "Marketing plan presentation",
    "levels": ["Excellent", "Good", "Fair", "Poor"],
    "criteria": [
        {"name": "Market analysis", "marks": 8, "descriptors": ["a", "b", "c", "d"]},
        {"name": "Strategy", "marks": 8, "descriptors": ["a", "b", "c"]},  # one short: padded
        {"name": "Delivery", "marks": 4, "descriptors": ["a", "b", "c", "d", "extra"]},  # one long: trimmed
        {"name": "", "marks": 3, "descriptors": []},  # dropped
    ],
}


class Rubric(Base):
    def test_parse_query(self):
        u = rub.parse_query("marketing plan presentation, 20 marks, 4 levels")
        self.assertEqual((u["topic"], u["marks"], u["levels"], u["criteria"]), ("marketing plan presentation", 20, 4, 4))
        u = rub.parse_query("case analysis out of 25 with 5 criteria and three levels")
        self.assertEqual((u["topic"], u["marks"], u["levels"], u["criteria"]), ("case analysis", 25, 3, 5))
        u = rub.parse_query("reflective journal")
        self.assertEqual((u["marks"], u["levels"], u["criteria"]), (20, 4, 4))
        u = rub.parse_query("lab record 10 marks 9 levels 1 criteria")
        self.assertEqual((u["levels"], u["criteria"]), (6, 2))  # clamped

    def test_distribute(self):
        self.assertEqual(sum(rub.distribute([3, 3, 3], 10)), 10)
        self.assertEqual(rub.distribute([0, 0, 0, 0], 20), [5, 5, 5, 5])
        self.assertTrue(all(m >= 1 for m in rub.distribute([100, 1, 1], 5)))

    def test_ai_path_normalises(self):
        a = self.client_for("teacher@alpha.test")
        reply = {"reply": "```json\n" + json.dumps(RUBRIC_JSON) + "\n```"}
        with mock.patch("features.ai.call_llm", return_value=reply) as llm:
            r = self.api(a, "POST", "/api/rubric/generate", json={"query": "marketing plan presentation, 30 marks, 4 levels",
                                                                  "brief": "10 minute pitch"})
        self.assertEqual(r.status_code, 200)
        d = r.get_json()
        self.assertEqual(d["source"], "ai")
        rb = d["rubric"]
        self.assertEqual(len(rb["criteria"]), 3)
        self.assertEqual(sum(c["marks"] for c in rb["criteria"]), 30)
        self.assertEqual(rb["total"], 30)
        self.assertEqual([len(c["descriptors"]) for c in rb["criteria"]], [4, 4, 4])
        self.assertEqual(rb["criteria"][0]["marks"], 12)  # 8/20 of 30
        prompt = llm.call_args[0][1][0]["content"]
        self.assertIn("Total marks: 30", prompt)
        self.assertIn("10 minute pitch", prompt)

    def test_form_numbers_override_query(self):
        a = self.client_for("teacher@alpha.test")
        with mock.patch("features.ai.call_llm", side_effect=ValueError("No AI API key configured")):
            r = self.api(a, "POST", "/api/rubric/generate", json={"query": "essay, 20 marks", "marks": 40, "criteria": 5})
        d = r.get_json()
        self.assertEqual(d["understood"]["marks"], 40)
        self.assertEqual(len(d["rubric"]["criteria"]), 5)
        self.assertEqual(sum(c["marks"] for c in d["rubric"]["criteria"]), 40)

    def test_no_key_gives_starter_rubric(self):
        a = self.client_for("teacher@alpha.test")
        with mock.patch("features.ai.call_llm", side_effect=ValueError("No AI API key configured in .env.")):
            r = self.api(a, "POST", "/api/rubric/generate", json={"query": "group project presentation, 25 marks, 3 levels"})
        self.assertEqual(r.status_code, 200)
        d = r.get_json()
        self.assertEqual(d["source"], "starter")
        self.assertEqual(d["aiStatus"], "not_configured")
        self.assertEqual(d["label"], "Starter rubric, edit to fit")
        rb = d["rubric"]
        self.assertEqual(rb["levels"], ["Excellent", "Satisfactory", "Needs improvement"])
        self.assertEqual(len(rb["criteria"]), 4)
        self.assertEqual(sum(c["marks"] for c in rb["criteria"]), 25)
        self.assertTrue(all(len(c["descriptors"]) == 3 and all(c["descriptors"]) for c in rb["criteria"]))

    def test_bad_key_also_gives_starter(self):
        a = self.client_for("teacher@alpha.test")
        with mock.patch("features.ai.call_llm", side_effect=RuntimeError("API_KEY_INVALID")):
            d = self.api(a, "POST", "/api/rubric/generate", json={"query": "viva"}).get_json()
        self.assertEqual((d["source"], d["aiStatus"]), ("starter", "provider_error"))

    def test_refine(self):
        a = self.client_for("teacher@alpha.test")
        start = rub.normalise(RUBRIC_JSON, 20)
        changed = dict(RUBRIC_JSON, title="Simpler")
        with mock.patch("features.ai.call_llm", return_value={"reply": json.dumps(changed)}):
            d = self.api(a, "POST", "/api/rubric/refine", json={"rubric": start, "instruction": "Simpler language"}).get_json()
        self.assertEqual(d["rubric"]["title"], "Simpler")
        self.assertEqual(sum(c["marks"] for c in d["rubric"]["criteria"]), 20)
        with mock.patch("features.ai.call_llm", side_effect=ValueError("No AI API key configured")):
            r = self.api(a, "POST", "/api/rubric/refine", json={"rubric": start, "instruction": "Simpler language"})
            self.assertEqual(r.status_code, 503)
            self.assertEqual(r.get_json()["aiStatus"], "not_configured")
            # adding a criterion works without AI
            r = self.api(a, "POST", "/api/rubric/refine", json={"rubric": start, "instruction": "Add a criterion for originality"})
        self.assertEqual(r.status_code, 200)
        names = [c["name"] for c in r.get_json()["rubric"]["criteria"]]
        self.assertEqual(names[-1], "Originality")
        self.assertEqual(sum(c["marks"] for c in r.get_json()["rubric"]["criteria"]), 20)

    def test_docx_and_json_export(self):
        a = self.client_for("teacher@alpha.test")
        rb = rub.normalise(RUBRIC_JSON, 20)
        rb["criteria"][0]["marks"] = 9  # teacher's own marks are kept as they are
        r = self.api(a, "POST", "/api/rubric/export", json={"rubric": rb, "format": "docx"})
        self.assertEqual(r.status_code, 200)
        from docx import Document
        doc = Document(io.BytesIO(r.data))
        sec = doc.sections[0]
        self.assertGreater(sec.page_width, sec.page_height)  # landscape
        table = doc.tables[0]
        self.assertEqual(len(table.rows), 4)
        self.assertEqual(len(table.columns), 5)
        self.assertEqual(table.rows[0].cells[1].text, "Excellent")
        self.assertIn("Market analysis", table.rows[1].cells[0].text)
        self.assertIn("9 marks", table.rows[1].cells[0].text)
        d = self.api(a, "POST", "/api/rubric/export", json={"rubric": rb, "format": "json"}).get_json()
        self.assertEqual(d["rubric"]["total"], 21)
        self.assertEqual(self.api(a, "POST", "/api/rubric/export", json={"rubric": {}}).status_code, 400)


if __name__ == "__main__":
    unittest.main()


class CrossrefFallback(unittest.TestCase):
    """When OpenAlex is busy (429), paper search falls back to Crossref instead of showing nothing."""

    class _Resp:
        def __init__(self, status, data):
            self.status_code, self._data = status, data

        def json(self):
            return self._data

    def setUp(self):
        from features import references_service as svc
        self.svc = svc
        svc.clear_cache()

    def _fake_get(self, url, params=None, **kw):
        if "openalex" in url:
            return self._Resp(429, {"error": "Rate limit exceeded"})
        return self._Resp(200, {"message": {"total-results": 2, "items": [
            {"type": "journal-article", "title": ["Segmentation in <i>Indian</i> retail"], "DOI": "10.1000/abc",
             "author": [{"given": "Asha", "family": "Rao"}], "issued": {"date-parts": [[2021, 4]]},
             "container-title": ["Journal of Marketing"], "volume": "12", "page": "10-20", "is-referenced-by-count": 7,
             "abstract": "<jats:p>Abstract: How firms segment.</jats:p>"},
            {"type": "component", "title": ["Figure 1"]},
        ]}})

    def test_openalex_busy_uses_crossref(self):
        from unittest import mock
        with mock.patch.object(self.svc.requests, "get", side_effect=self._fake_get):
            out = self.svc.search_papers("market segmentation")
        self.assertTrue(out["ok"])
        self.assertEqual(len(out["papers"]), 1)  # the figure is skipped
        p = out["papers"][0]
        self.assertEqual(p["title"], "Segmentation in Indian retail")
        self.assertEqual(p["year"], 2021)
        self.assertEqual(p["source"], "Crossref")
        self.assertEqual(p["snippet"], "How firms segment.")
        self.assertIn("Rao, A.", p["cite"]["apa"]["text"])

    def test_free_filter_is_not_faked(self):
        from unittest import mock
        with mock.patch.object(self.svc.requests, "get", side_effect=self._fake_get):
            out = self.svc.search_papers("market segmentation", free=True)
        self.assertFalse(out["ok"])
