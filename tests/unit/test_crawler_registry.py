"""Registry tests for the 28-crawler catalog."""
from __future__ import annotations

from src.fetcher.html_fetcher import FetchResult
from src.geo.geo_checker import (
    _AGENT_MAP,
    _CORE_CRAWLERS,
    _ai_crawler_access,
    _detect_qa_structure,
    _generate_summary,
    _score_accessibility,
)
from src.toolkit.robots_generator import generate_robots_txt

_NEW_KEYS = (
    "google-cloudvertexbot",
    "meta-externalfetcher",
    "bingbot",
)


class TestCrawlerRegistry:
    def test_catalog_has_v411_uas(self) -> None:
        for key in _NEW_KEYS:
            assert key in _AGENT_MAP, f"missing {key}"
        assert len(_AGENT_MAP) == 28
        assert "googlebot" in _AGENT_MAP
        assert "applebot" in _AGENT_MAP
        assert "__usage_ai-training" not in _AGENT_MAP

    def test_new_uas_are_extended_not_core(self) -> None:
        for key in _NEW_KEYS:
            assert key not in _CORE_CRAWLERS

    def test_categories(self) -> None:
        assert _AGENT_MAP["google-cloudvertexbot"]["category"] == "search"
        assert _AGENT_MAP["bingbot"]["category"] == "search"
        assert _AGENT_MAP["meta-externalfetcher"]["category"] == "user-triggered"
        assert _AGENT_MAP["googlebot"]["category"] == "search"
        assert _AGENT_MAP["applebot"]["category"] == "search"
        assert "googlebot" in _CORE_CRAWLERS
        assert "applebot" in _CORE_CRAWLERS

    def test_robots_txt_names_new_uas(self) -> None:
        text = generate_robots_txt({}, url="https://example.com/")
        assert "User-agent: Google-CloudVertexBot" in text
        assert "User-agent: Bingbot" in text
        assert "User-agent: Meta-ExternalFetcher" in text

    def test_robots_txt_allows_new_search_and_user_bots(self) -> None:
        text = generate_robots_txt({}, url="https://example.com/")
        # Each new UA is followed by Allow, not Disallow (they are not training).
        for ua in (
            "Google-CloudVertexBot",
            "Bingbot",
            "Meta-ExternalFetcher",
        ):
            idx = text.index(f"User-agent: {ua}")
            snippet = text[idx : idx + 80]
            assert "Allow: /" in snippet
            assert "Disallow: /" not in snippet

    def test_parse_disallow_for_new_uas(self) -> None:
        robots = (
            "User-agent: Bingbot\nDisallow: /\n\n"
            "User-agent: Google-CloudVertexBot\nDisallow: /\n\n"
            "User-agent: Meta-ExternalFetcher\nDisallow: /\n\n"
            "User-agent: *\nAllow: /\n"
        )
        fetch_result = FetchResult(
            html="<html></html>",
            robots_txt=robots,
            robots_txt_found=True,
            final_url="https://example.com/page",
        )
        result = _ai_crawler_access(
            "https://example.com/page",
            "<html></html>",
            fetch_result=fetch_result,
        )
        crawlers = result["crawlers"]
        assert crawlers["bingbot"]["status"] == "disallow"
        assert crawlers["google_cloudvertexbot"]["status"] == "disallow"
        assert crawlers["meta_externalfetcher"]["status"] == "disallow"
        assert crawlers["gptbot"]["status"] == "allow"

    def test_blocking_extended_is_cheaper_than_core(self) -> None:
        base = {
            "crawlers": {
                "gptbot": {"status": "allow", "display": "GPTBot"},
            },
            "meta_robots": {"noindex": False, "nofollow": False},
            "x_robots_tag": {"noindex": False, "nofollow": False},
        }
        blocked_core = {
            **base,
            "crawlers": {
                "perplexitybot": {
                    "status": "disallow",
                    "display": "PerplexityBot",
                    "category": "search",
                },
            },
        }
        blocked_training = {
            **base,
            "crawlers": {
                "gptbot": {
                    "status": "disallow",
                    "display": "GPTBot",
                    "category": "training",
                },
            },
        }
        blocked_bing = {
            **base,
            "crawlers": {
                "gptbot": {"status": "allow", "display": "GPTBot"},
                "bingbot": {"status": "disallow", "display": "Bingbot"},
            },
        }
        score_core = _score_accessibility(blocked_core, [])
        score_bing = _score_accessibility(blocked_bing, [])
        score_training = _score_accessibility(blocked_training, [])
        score_ok = _score_accessibility(base, [])
        assert score_ok - score_core == 5
        assert score_ok - score_bing == 1
        assert score_training == score_ok


def _access(robots: str, path: str = "/page") -> dict:
    fetch_result = FetchResult(
        html="<html></html>",
        robots_txt=robots,
        robots_txt_found=True,
        final_url=f"https://example.com{path}",
    )
    return _ai_crawler_access(
        f"https://example.com{path}",
        "<html></html>",
        fetch_result=fetch_result,
    )


class TestTrainingPreference:
    def test_star_does_not_express_preference(self) -> None:
        result = _access("User-agent: *\nDisallow: /\n")
        pref = result["training_preference"]
        assert pref["status"] == "not_expressed"
        assert pref["gemini_grounding_risk"] is False
        assert result["crawlers"]["gptbot"]["status"] == "disallow"

    def test_opt_out_and_press_kit_exception(self) -> None:
        robots = (
            "User-agent: __usage_ai-training\n"
            "Disallow: /\n"
            "Allow: /press-kit/\n"
        )
        site = _access(robots, "/blog")
        press = _access(robots, "/press-kit/photos")
        assert site["training_preference"]["status"] == "opt_out"
        assert site["training_preference"]["gemini_grounding_risk"] is True
        assert press["training_preference"]["status"] == "opt_in"
        assert press["training_preference"]["gemini_grounding_risk"] is False

    def test_group_without_matching_rule_is_opt_in(self) -> None:
        robots = "User-agent: __usage_ai-training\nDisallow: /private\n"
        result = _access(robots, "/blog")
        assert result["training_preference"]["status"] == "opt_in"
        assert result["training_preference"]["path_access"] == "unspecified"

    def test_explicit_google_extended_clears_grounding_risk(self) -> None:
        robots = (
            "User-agent: __usage_ai-training\nDisallow: /\n\n"
            "User-agent: Google-Extended\nDisallow: /\n"
        )
        result = _access(robots)
        assert result["training_preference"]["status"] == "opt_out"
        assert result["training_preference"]["gemini_grounding_risk"] is False

    def test_content_signal_is_reported_not_scored(self) -> None:
        robots = (
            "User-agent: *\n"
            "Content-Signal: search=yes, ai-train=no, ai-input=no\n"
            "Allow: /\n\n"
            "User-agent: GPTBot\n"
            "Content-Signal: search=no, ai-train=yes\n"
            "Disallow: /\n"
        )
        result = _access(robots)
        signals = result["content_signals"]
        assert signals["present"] is True
        assert signals["search"] == "yes"
        assert signals["ai_train"] == "no"
        assert signals["ai_input"] == "no"
        assert signals["conflict"] is True
        assert result["crawlers"]["gptbot"]["category"] == "training"
        summary = _generate_summary({"grade": "C"}, [], result, {})
        warning_keys = [item["key"] for item in summary["issues"]["warning"]]
        assert "content_signal_ai_input" in warning_keys
        assert "gemini_grounding_risk" not in warning_keys
        scored = _score_accessibility(result, ["no_enumeratable_facts"])
        bare = _score_accessibility(
            {
                "crawlers": {},
                "meta_robots": {"noindex": False, "nofollow": False},
                "x_robots_tag": {"noindex": False, "nofollow": False},
            },
            [],
        )
        assert scored == bare

    def test_inverted_policy_names_citation_crawlers_only(self) -> None:
        robots = (
            "User-agent: GPTBot\nAllow: /\n\n"
            "User-agent: PerplexityBot\nDisallow: /\n"
        )
        result = _access(robots)
        summary = _generate_summary({"grade": "C"}, [], result, {})
        critical = {
            item["key"]: item for item in summary["issues"]["critical"]
        }
        assert "inverted_crawler_policy" in critical
        assert "crawlers_blocked" in critical
        assert critical["crawlers_blocked"]["crawlers"] == ["PerplexityBot"]
        assert "GPTBot" not in critical["crawlers_blocked"]["crawlers"]

    def test_generator_emits_policy_token_and_search_bots(self) -> None:
        text = generate_robots_txt({}, url="https://example.com/")
        assert "User-agent: __usage_ai-training" in text
        assert "draft-kelley-aipref-training-preference-signal-00" in text
        token_at = text.index("User-agent: __usage_ai-training")
        assert "Disallow: /" in text[token_at : token_at + 80]
        for ua in ("Googlebot", "Applebot"):
            idx = text.index(f"User-agent: {ua}\n")
            snippet = text[idx : idx + 80]
            assert "Allow: /" in snippet
            assert "Disallow: /" not in snippet
        allowed = generate_robots_txt({}, allow_training=True)
        token_at = allowed.index("User-agent: __usage_ai-training")
        assert "Allow: /" in allowed[token_at : token_at + 80]

    def test_chinese_question_headings(self) -> None:
        headings = [
            {"text": "什麼是 GEO"},
            {"text": "哪些方案適合"},
            {"text": "產品特色"},
        ]
        found = _detect_qa_structure(headings, [])
        assert found["question_headings"] == 2
        assert found["has_qa_structure"] is True
        skipped = _detect_qa_structure([{"text": "哪天出發"}], [])
        assert skipped["question_headings"] == 0
