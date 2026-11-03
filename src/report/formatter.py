"""Report formatting utilities."""
from __future__ import annotations

import json
from typing import Literal

OutputFormat = Literal["cli", "json", "markdown"]

# Issue key to human-readable message mapping
_ISSUE_MESSAGES = {
    "crawlers_blocked": "Search or user-triggered crawlers are blocked by robots.txt",
    "inverted_crawler_policy": (
        "Training is allowed while search or user-triggered crawlers are blocked"
    ),
    "gemini_grounding_risk": (
        "Training opt-out has no explicit Google-Extended rule "
        "(Gemini Apps grounding, planned 2027)"
    ),
    "content_signal_ai_input": (
        "Content-Signal ai-input=no asks live AI answers not to use this page"
    ),
    "noindex_set": "Page has noindex directive - AI cannot index",
    "no_schema": "No Schema.org structured data found",
    "weak_entry": "Weak narrative entry (missing H1/H2 or meta description)",
    "no_facts": "No enumerable facts (lists/tables) found",
    "low_readability": "Content readability is low",
    "thin_content": "Content is too thin (< 300 words)",
    "weak_opening": "First paragraph could be stronger",
    "unclear_pronouns": "Too many ambiguous pronouns",
    "has_faq_schema": "FAQPage schema detected",
    "has_article_schema": "Article schema detected",
    "has_breadcrumb_schema": "BreadcrumbList schema detected",
    "good_lists": "Good use of lists for content organization",
    "good_definitions": "Good definition density",
    "quotable_content": "Contains quotable sentences",
    "quotable_diversity": "Multiple types of quotable content",
    "qa_structure": "Q&A structure detected",
    "comprehensive_content": "Comprehensive content (1000+ words)",
    "strong_opening": "Strong opening paragraph",
    "clear_pronouns": "Clear pronoun usage",
    "high_citation_potential": "High AI citation potential",
    "entity_rich": "Rich in named entities",
    # Phase 3 signals
    "has_date_signals": "Publication/modification dates present",
    "no_date_signals": "No date signals (datePublished/dateModified)",
    "author_identified": "Content author identified",
    "no_author": "No author information found",
    "good_alt_text": "Good image alt text coverage",
    "poor_alt_text": "Some images missing alt text",
}

# Fix action to human-readable message mapping
_FIX_MESSAGES = {
    "update_robots_txt": "Update robots.txt to allow AI crawlers",
    "remove_noindex": "Remove noindex directive",
    "add_schema": "Add Schema.org structured data (Article, FAQPage, HowTo)",
    "add_h_framing": "Add clear H1/H2 headings and meta description",
    "add_fact_list": "Add lists or tables with enumerable facts",
    "improve_readability": "Simplify sentences and improve readability",
    "expand_content": "Expand content (aim for 500+ words)",
    "improve_first_paragraph": "Strengthen the first paragraph as a summary",
    "reduce_pronouns": "Replace ambiguous pronouns with specific nouns",
    "add_date_metadata": "Add datePublished/dateModified metadata",
    "add_author_info": "Add author info (JSON-LD Author or meta author)",
    "improve_alt_text": "Add descriptive alt text to images",
}


def _preference_lines(ai_access: dict) -> list[str]:
    """Training preference and Content-Signal. Neither changes the GEO score."""
    lines: list[str] = []
    pref = ai_access.get("training_preference") or {}
    if pref:
        status = pref.get("status", "not_expressed")
        lines.append(f"  Training preference (__usage_ai-training): {status}")
        if pref.get("gemini_grounding_risk"):
            lines.append(
                "  No explicit Google-Extended group. Google plans to treat this"
                " opt-out as Google-Extended Disallow in 2027 (Gemini Apps grounding)."
            )
    signals = ai_access.get("content_signals") or {}
    if signals.get("present"):
        parts = (
            f"search={signals.get('search') or '-'}",
            f"ai-input={signals.get('ai_input') or '-'}",
            f"ai-train={signals.get('ai_train') or '-'}",
            f"use={signals.get('use') or '-'}",
        )
        conflict = " (groups disagree)" if signals.get("conflict") else ""
        lines.append("  Content-Signal: " + ", ".join(parts) + conflict)
    if lines:
        lines.insert(0, "")
    return lines


def format_report(results: dict, output: OutputFormat = "cli") -> str:
    """Format analysis results for output.

    Args:
        results: Analysis results dict containing geo, parsed content, etc.
        output: Output format - 'cli', 'json', or 'markdown'

    Returns:
        Formatted string representation of results
    """
    if output == "json":
        return _format_json(results)
    elif output == "markdown":
        return _format_markdown(results)
    else:
        return _format_cli(results)


def _format_json(results: dict) -> str:
    """Format results as JSON."""
    return json.dumps(results, ensure_ascii=False, indent=2)


def _format_cli(results: dict) -> str:
    """Format results for terminal display with Rich-compatible markup."""
    lines = []
    geo = results.get("geo", {})
    score = geo.get("geo_score", {})
    meta = results.get("meta", {})

    # Header
    title = meta.get("title", "Unknown Page")
    if len(title) > 60:
        title = title[:57] + "..."
    lines.append("[bold cyan]GEO Analysis Report[/bold cyan]")
    lines.append(f"[dim]Page:[/dim] {title}")
    lines.append("")

    # Score display
    total = score.get("total", 0)
    grade = score.get("grade", "N/A")
    grade_label = score.get("grade_label", "")

    # Color based on grade
    grade_colors = {"A": "green", "B": "blue", "C": "yellow", "D": "red", "F": "red bold"}
    grade_color = grade_colors.get(grade, "white")

    lines.append(
        f"[bold]GEO Score:[/bold] [{grade_color}]"
        f"{total}/100 ({grade} - {grade_label})[/{grade_color}]"
    )
    lines.append("")

    # Score breakdown
    breakdown = score.get("breakdown", {})
    lines.append("[bold]Score Breakdown:[/bold]")

    for dimension, data in breakdown.items():
        dim_score = data.get("score", 0)
        dim_max = data.get("max", 0)
        percentage = data.get("percentage", 0)

        # Progress bar
        bar_width = 20
        filled = int(bar_width * percentage / 100)
        bar = "█" * filled + "░" * (bar_width - filled)

        # Color based on percentage
        if percentage >= 75:
            bar_color = "green"
        elif percentage >= 50:
            bar_color = "yellow"
        else:
            bar_color = "red"

        lines.append(
            f"  {dimension.capitalize():15} "
            f"[{bar_color}]{bar}[/{bar_color}] "
            f"{dim_score}/{dim_max} ({percentage}%)"
        )

    lines.append("")

    # AI Crawler Access (dynamic — 28 crawlers, 3 categories)
    ai_access = geo.get("ai_crawler_access", {})
    lines.append("[bold]AI Crawler Access:[/bold]")

    crawlers_dict = ai_access.get("crawlers", {})
    if crawlers_dict:
        for _key, info in crawlers_dict.items():
            name = info.get("display", _key)
            status = info.get("status", "unknown")
            vendor = info.get("vendor", "")
            if status == "allow":
                s = "[green]✓ allowed[/green]"
            elif status == "disallow":
                s = "[red]✗ blocked[/red]"
            else:
                s = "[yellow]? not set (usually allowed)[/yellow]"
            label = f"{name} ({vendor})" if vendor else name
            lines.append(f"  {label:30} {s}")
    else:
        # Legacy fallback
        for name, key in [
            ("GPTBot", "gptbot"),
            ("ClaudeBot", "claudebot"),
            ("PerplexityBot", "perplexitybot"),
            ("Google-Extended", "google_extended"),
        ]:
            status = ai_access.get(key, "unknown")
            if status == "allow":
                s = "[green]✓ allowed[/green]"
            elif status == "disallow":
                s = "[red]✗ blocked[/red]"
            else:
                s = "[yellow]? not set (usually allowed)[/yellow]"
            lines.append(f"  {name:18} {s}")

    lines.extend(_preference_lines(ai_access))
    lines.append("")

    # Issues summary
    summary = geo.get("summary", {})
    issues = summary.get("issues", {})

    critical = issues.get("critical", [])
    if critical:
        lines.append("[bold red]Critical Issues:[/bold red]")
        for issue in critical:
            key = issue.get("key", "unknown")
            msg = _ISSUE_MESSAGES.get(key, key)
            if key in {"crawlers_blocked", "inverted_crawler_policy"}:
                crawlers_list = ", ".join(issue.get("crawlers", []))
                msg = f"{msg}: {crawlers_list}"
            lines.append(f"  [red]✗[/red] {msg}")
        lines.append("")

    warnings = issues.get("warning", [])
    if warnings:
        lines.append("[bold yellow]Warnings:[/bold yellow]")
        for issue in warnings:
            key = issue.get("key", "unknown")
            msg = _ISSUE_MESSAGES.get(key, key)
            lines.append(f"  [yellow]![/yellow] {msg}")
        lines.append("")

    good = issues.get("good", [])
    if good:
        lines.append("[bold green]Good Practices:[/bold green]")
        for issue in good:
            key = issue.get("key", "unknown")
            msg = _ISSUE_MESSAGES.get(key, key)
            lines.append(f"  [green]✓[/green] {msg}")
        lines.append("")

    # Priority fixes
    fixes = summary.get("priority_fixes", [])
    if fixes:
        lines.append("[bold]Recommended Fixes:[/bold]")
        for i, fix in enumerate(fixes, 1):
            action = fix.get("action", "unknown")
            priority = fix.get("priority", "suggested")
            impact = fix.get("impact", "low")
            msg = _FIX_MESSAGES.get(action, action)

            pcolors = {
                "critical": "red",
                "recommended": "yellow",
                "suggested": "blue",
            }
            pc = pcolors.get(priority, "white")
            lines.append(
                f"  {i}. [{pc}][{priority}][/{pc}] "
                f"{msg} (impact: {impact})"
            )
        lines.append("")

    # Interpretation type
    interpretation = geo.get("ai_usage_interpretation", {})
    interp_type = interpretation.get("type", "Unknown")
    lines.append(f"[bold]AI Interpretation Type:[/bold] {interp_type}")

    return "\n".join(lines)


def _format_markdown(results: dict) -> str:
    """Format results as Markdown."""
    lines = []
    geo = results.get("geo", {})
    score = geo.get("geo_score", {})
    meta = results.get("meta", {})

    # Header
    title = meta.get("title", "Unknown Page")
    url = results.get("url", "")
    lines.append("# GEO Analysis Report")
    lines.append("")
    lines.append(f"**Page:** {title}")
    if url:
        lines.append(f"**URL:** {url}")
    lines.append("")

    # Score
    total = score.get("total", 0)
    grade = score.get("grade", "N/A")
    grade_label = score.get("grade_label", "")
    lines.append("## GEO Score")
    lines.append("")
    lines.append(f"**{total}/100** ({grade} - {grade_label})")
    lines.append("")

    # Score breakdown table
    lines.append("### Score Breakdown")
    lines.append("")
    lines.append("| Dimension | Score | Max | Percentage |")
    lines.append("|-----------|-------|-----|------------|")

    breakdown = score.get("breakdown", {})
    for dimension, data in breakdown.items():
        dim_score = data.get("score", 0)
        dim_max = data.get("max", 0)
        percentage = data.get("percentage", 0)
        lines.append(f"| {dimension.capitalize()} | {dim_score} | {dim_max} | {percentage}% |")

    lines.append("")

    # AI Crawler Access (dynamic)
    lines.append("## AI Crawler Access")
    lines.append("")
    ai_access = geo.get("ai_crawler_access", {})

    lines.append("| Crawler | Vendor | Purpose | Status |")
    lines.append("|---------|--------|---------|--------|")

    crawlers_dict = ai_access.get("crawlers", {})
    if crawlers_dict:
        for _key, info in crawlers_dict.items():
            name = info.get("display", _key)
            vendor = info.get("vendor", "")
            purpose = info.get("purpose", "")
            status = info.get("status", "unknown")
            e = "✅" if status == "allow" else "❌" if status == "disallow" else "❓"
            lines.append(f"| {name} | {vendor} | {purpose} | {e} {status} |")
    else:
        for name, key in [
            ("GPTBot", "gptbot"),
            ("ClaudeBot", "claudebot"),
            ("PerplexityBot", "perplexitybot"),
            ("Google-Extended", "google_extended"),
        ]:
            status = ai_access.get(key, "unknown")
            e = "✅" if status == "allow" else "❌" if status == "disallow" else "❓"
            lines.append(f"| {name} | — | — | {e} {status} |")

    lines.extend(_preference_lines(ai_access))
    lines.append("")

    # Issues
    summary = geo.get("summary", {})
    issues = summary.get("issues", {})

    critical = issues.get("critical", [])
    warnings = issues.get("warning", [])
    good = issues.get("good", [])

    if critical or warnings or good:
        lines.append("## Issues & Findings")
        lines.append("")

    if critical:
        lines.append("### Critical Issues")
        lines.append("")
        for issue in critical:
            key = issue.get("key", "unknown")
            msg = _ISSUE_MESSAGES.get(key, key)
            if key in {"crawlers_blocked", "inverted_crawler_policy"}:
                crawlers_list = ", ".join(issue.get("crawlers", []))
                msg = f"{msg}: {crawlers_list}"
            lines.append(f"- ❌ {msg}")
        lines.append("")

    if warnings:
        lines.append("### Warnings")
        lines.append("")
        for issue in warnings:
            key = issue.get("key", "unknown")
            msg = _ISSUE_MESSAGES.get(key, key)
            lines.append(f"- ⚠️ {msg}")
        lines.append("")

    if good:
        lines.append("### Good Practices")
        lines.append("")
        for issue in good:
            key = issue.get("key", "unknown")
            msg = _ISSUE_MESSAGES.get(key, key)
            lines.append(f"- ✅ {msg}")
        lines.append("")

    # Priority fixes
    fixes = summary.get("priority_fixes", [])
    if fixes:
        lines.append("## Recommended Fixes")
        lines.append("")
        for i, fix in enumerate(fixes, 1):
            action = fix.get("action", "unknown")
            priority = fix.get("priority", "suggested")
            impact = fix.get("impact", "low")
            msg = _FIX_MESSAGES.get(action, action)
            lines.append(f"{i}. **[{priority.upper()}]** {msg} _(impact: {impact})_")
        lines.append("")

    # Interpretation type
    interpretation = geo.get("ai_usage_interpretation", {})
    interp_type = interpretation.get("type", "Unknown")
    lines.append("## AI Interpretation")
    lines.append("")
    lines.append(f"This page is classified as **{interp_type}**.")
    lines.append("")

    signals = interpretation.get("signals", {})
    if signals:
        lines.append("| Signal | Value |")
        lines.append("|--------|-------|")
        for key, value in signals.items():
            lines.append(f"| {key.replace('_', ' ').title()} | {value} |")

    return "\n".join(lines)
