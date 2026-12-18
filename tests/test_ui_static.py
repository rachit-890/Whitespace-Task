"""T4: the server serves the UI at "/" and it is safe, offline and free of unsafe DOM use."""
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parent.parent / "app" / "static"
JS_FILES = sorted((STATIC / "js").glob("*.js"))
ALL_TEXT = {p.name: p.read_text() for p in [STATIC / "index.html", STATIC / "app.css", *JS_FILES]}


class Collect(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def parse_index():
    p = Collect()
    p.feed((STATIC / "index.html").read_text())
    return p.tags


# ------------------------------------------------------------------- serving "/"
def test_root_serves_the_app_shell(client):
    r = client.get("/")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert "<title>Coaching Pathway Tracker</title>" in r.text
    assert 'id="role"' in r.text and 'id="subject"' in r.text and 'id="main"' in r.text


def test_the_shell_holds_no_personal_data(client):
    html = client.get("/").text
    assert not re.search(r"CE\d{2}|Coachee \d|C0\d|Bank (Alpha|Beta)|Private coach note|wellbeing", html)


def test_security_headers_on_the_page_and_its_assets(client):
    for path in ("/", "/static/app.css", "/static/js/main.js"):
        r = client.get(path)
        assert r.status_code == 200, path
        csp = r.headers["content-security-policy"]
        assert "default-src 'none'" in csp and "script-src 'self'" in csp and "style-src 'self'" in csp
        assert "connect-src 'self'" in csp and "frame-ancestors 'none'" in csp
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["x-frame-options"] == "DENY"
        assert r.headers["cache-control"] == "no-store"
        assert r.headers["referrer-policy"] == "no-referrer"


def test_asset_content_types(client):
    assert client.get("/static/app.css").headers["content-type"].startswith("text/css")
    for f in JS_FILES:
        ct = client.get(f"/static/js/{f.name}").headers["content-type"]
        assert "javascript" in ct, (f.name, ct)


def test_static_does_not_expose_anything_else(client):
    for path in ("/static/../main.py", "/static/%2e%2e/main.py", "/static/", "/static/js/", "/static/nope.js",
                 "/static/../../data/toolA_coaching/sessions.csv"):
        assert client.get(path).status_code in (404, 400), path
    assert "session_id" not in client.get("/static/../../data/toolA_coaching/sessions.csv").text


def test_offline_docs_pages_are_off_but_the_api_schema_is_not_needed_for_the_ui(client):
    assert client.get("/docs").status_code == 404  # it would load its assets from a CDN
    assert client.get("/redoc").status_code == 404


def test_api_routes_are_unchanged_by_the_ui(client):
    assert client.get("/api/meta").status_code == 200
    assert client.get("/api/partner/overview").status_code == 401


# --------------------------------------------------------- no external resources
def test_index_loads_only_its_own_files_and_has_no_inline_code():
    tags = parse_index()
    for tag, attrs in tags:
        for key in ("src", "href"):
            value = attrs.get(key, "")
            if tag == "a" and value.startswith("#"):
                continue
            assert value == "" or value.startswith("/static/") or value.startswith("data:"), (tag, key, value)
        assert "style" not in attrs, (tag, attrs)
        assert not any(k.startswith("on") for k in attrs), (tag, attrs)
        if tag == "script":
            assert attrs.get("src") and attrs.get("type") == "module", attrs
    assert not [t for t, a in tags if t == "style"]


def test_no_absolute_urls_anywhere_except_the_svg_namespace():
    for name, text in ALL_TEXT.items():
        for url in re.findall(r"https?://[^\s\"')]+", text):
            assert url == "http://www.w3.org/2000/svg", (name, url)
    assert "@import" not in ALL_TEXT["app.css"] and "url(" not in ALL_TEXT["app.css"]  # no fonts or images pulled in


def test_page_is_marked_for_accessibility_basics():
    html = ALL_TEXT["index.html"]
    assert '<html lang="en" dir="ltr">' in html and 'class="skip"' in html
    assert re.search(r'<label for="role">', html) and re.search(r'<label for="subject"', html)
    assert 'name="viewport"' in html


# --------------------------------------------------------- text-only rendering
@pytest.mark.parametrize("banned", [r"\.innerHTML", r"\.outerHTML", r"insertAdjacentHTML", r"document\.write",
                                    r"\beval\(", r"new Function", r"setAttribute\(\s*[\"']style", r"\.cssText",
                                    r"dangerouslySetInnerHTML", r"srcdoc"])
def test_scripts_never_inject_markup_or_inline_styles(banned):
    for f in JS_FILES:
        assert not re.search(banned, f.read_text()), (f.name, banned)


def test_role_switch_is_fed_by_api_subjects_and_sends_role_headers():
    assert "/api/subjects" in ALL_TEXT["main.js"]
    api = ALL_TEXT["api.js"]
    assert "X-Role" in api and "X-Subject" in api


def test_every_page_uses_the_dom_helper_for_data_text():
    # data always goes through h()/s() (text nodes); only the helper creates elements
    assert "createTextNode" in ALL_TEXT["dom.js"]
    for name in ("pages.js", "goal.js", "main.js"):
        assert "createElement(" not in ALL_TEXT[name], name


# ------------------------------------------------------------ RTL-ready markup
def test_css_uses_logical_properties_only():
    css = re.sub(r"@media[^{]+", "", ALL_TEXT["app.css"])  # media conditions such as (max-width: 56rem) are not properties
    physical = re.findall(r"(?:margin|padding|border)-(?:left|right)\b|(?<![-\w])(?:left|right)\s*:|text-align\s*:\s*(?:left|right)|"
                          r"(?<![-\w])(?:width|height|min-width|max-width|min-height|max-height)\s*:", css)
    assert physical == [], physical


# --------------------------------------------------------- contrast of the tokens
def _lum(hex_):
    r, g, b = [int(hex_.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _ratio(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_colour_tokens_meet_contrast_targets():
    css = ALL_TEXT["app.css"]
    t = {k: v for k, v in re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", css)}
    text_pairs = [("ink", "surface"), ("ink", "ground"), ("ink-2", "surface"), ("muted", "surface"), ("muted", "ground"),
                  ("rail-ink", "rail"), ("rail-ink-2", "rail"), ("band-ink", "b-2"), ("band-ink", "b-1"),
                  ("band-ink", "b0"), ("flag-ink", "flag-bg"), ("alert-ink", "alert"), ("link", "surface"),
                  ("link", "ground"), ("ink", "head")]
    for fg, bg in text_pairs:
        assert _ratio(t[fg], t[bg]) >= 4.5, (fg, bg, _ratio(t[fg], t[bg]))
    for bg in ("b1", "b2"):  # white text sits on the two deepest bands
        assert _ratio("#ffffff", t[bg]) >= 4.5, bg
    assert _ratio(t["control-line"], t["surface"]) >= 3.0  # form control borders (non-text)
    assert _ratio(t["focus"], t["surface"]) >= 3.0 and _ratio(t["rail-focus"], t["rail"]) >= 3.0


# -------------------------------------------------------------- JS unit tests
NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_javascript_unit_tests():
    root = Path(__file__).resolve().parent.parent
    r = subprocess.run([NODE, "--test", "tests/js/*.test.mjs"], cwd=root, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


# ------------------------------------------------------- "No flags", not "None"
def test_the_flags_column_says_no_flags_and_the_ui_never_uses_the_word_none_as_text():
    pages = ALL_TEXT["pages.js"]
    assert 'h("span", { class: "muted" }, "No flags")' in pages
    for name, text in ALL_TEXT.items():
        if name.endswith(".js"):
            assert not re.search(r"""["'`]None["'`]""", text), (name, "the literal 'None' must not be shown")
    assert "None yet" not in ALL_TEXT["goal.js"]


def test_the_ai_status_line_cannot_say_on_without_a_built_feature():
    assert "ai_drafting_built" in ALL_TEXT["main.js"]


def test_brief_is_only_requested_for_the_coach_role():
    pages = ALL_TEXT["pages.js"]
    assert "/brief" in pages
    i = pages.index("/brief")
    assert 'role === "coach"' in pages[max(0, i - 200):i]  # the fetch sits in the coach branch
