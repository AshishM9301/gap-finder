"""T-047: the quote locator — a real PDF's text is wrapped, and its dashes are not hyphens.

The tolerance is deliberate and narrow: whitespace and dash characters. Everything else — a word
the document does not contain — is still rejected with the same fixed sentence, and every offset
points at the **original** text (the report shows the span).
"""

import pytest

from app.chains.support import (
    EMPLOYER_TRIGGER,
    NEGATION_TRIGGER,
    TITLE_TRIGGER,
    Ambiguous,
    EvidenceError,
    Page,
    ambiguity_trigger,
    ambiguous_span,
    resolve_evidence,
    sentence_bounds,
)

TEXT = (
    "Fictional resume for the locator check.\n\n"
    "Application Developer at Web Spiders \u2014 Kolkata (2019-2024).\n"
    "Built mobile apps with React Native - dependencies (custom SDKs,\n"
    "deep-link customisation) shipped to both stores.\n"
    "Stack: Postgres, K8s, JS, and Underwater Origami.\n"
)


def _pages(text: str = TEXT) -> list[Page]:
    return [Page(text=text, start=0, end=len(text), source="cv.pdf", number=1)]


def test_a_quote_that_spans_a_wrapped_line_resolves_to_the_original_span() -> None:
    """A PDF's text layer breaks the line; the model reproduces the sentence on one line."""
    quote = "dependencies (custom SDKs, deep-link customisation)"

    evidence = resolve_evidence(quote, _pages(), TEXT)
    span = TEXT[evidence.char_start : evidence.char_end]

    assert span == "dependencies (custom SDKs,\ndeep-link customisation)"
    assert "\n" in span
    assert evidence.char_start == TEXT.index("dependencies")
    assert evidence.span == f"chars {evidence.char_start}-{evidence.char_end}"
    assert evidence.artifact == "cv.pdf"
    assert evidence.page == 1


def test_an_em_dash_in_the_document_and_a_hyphen_in_the_quote_are_the_same_quote() -> None:
    evidence = resolve_evidence("Web Spiders - Kolkata", _pages(), TEXT)
    span = TEXT[evidence.char_start : evidence.char_end]

    assert span == "Web Spiders \u2014 Kolkata"
    assert "\u2014" in span


def test_a_hyphen_in_the_document_and_an_em_dash_in_the_quote_are_the_same_quote() -> None:
    evidence = resolve_evidence("React Native \u2014 dependencies", _pages(), TEXT)

    assert TEXT[evidence.char_start : evidence.char_end] == "React Native - dependencies"


def test_extra_whitespace_in_the_quote_still_resolves() -> None:
    evidence = resolve_evidence("Stack:  Postgres, K8s, JS", _pages(), TEXT)

    assert TEXT[evidence.char_start : evidence.char_end] == "Stack: Postgres, K8s, JS"


def test_a_case_difference_resolves_at_the_original_offsets() -> None:
    evidence = resolve_evidence("postgres, k8s, js", _pages(), TEXT)

    assert evidence.char_start == TEXT.index("Postgres")
    assert TEXT[evidence.char_start : evidence.char_end] == "Postgres, K8s, JS"


def test_the_page_is_the_one_the_mapped_span_lands_on() -> None:
    first = "Fictional resume for the locator check."
    second = "Application Developer at Web Spiders \u2014 Kolkata (2019-2024)."
    full = f"{first}\n\n{second}"
    pages = [
        Page(text=first, start=0, end=len(first), source="cv.pdf", number=1),
        Page(
            text=second,
            start=len(first) + 2,
            end=len(full),
            source="cv.pdf",
            number=2,
        ),
    ]

    evidence = resolve_evidence("Web Spiders - Kolkata", pages, full)

    assert evidence.page == 2
    assert full[evidence.char_start : evidence.char_end] == "Web Spiders \u2014 Kolkata"


def test_a_quote_that_is_not_in_the_document_is_still_rejected() -> None:
    """The tolerance must not become "accept anything"."""
    with pytest.raises(EvidenceError) as caught:
        resolve_evidence("Web Spiders \u2014 Mumbai", _pages(), TEXT)

    assert str(caught.value) == "The model cited evidence that is not in the document."


def test_a_quote_with_a_different_word_is_rejected() -> None:
    with pytest.raises(EvidenceError):
        resolve_evidence("Kubernetes and Helm", _pages(), TEXT)


def test_a_quote_from_another_document_is_rejected() -> None:
    with pytest.raises(EvidenceError):
        resolve_evidence("Application Developer at Web Spiders", _pages(), "Fiction only.")


# --- T-050: the line break with no separator, and a letter-spaced heading ----------------------

RESUME_RUNS = (
    "Fictional resume for the squeezed comparison.\n"
    "School of Mechanical Engineering, KIIT\n"
    "Jul 2017 \u2013 Jun 2021\n"
    "Bachelor of Technology, Mechanical Engineering\n"
    "A B O U T  M E\n"
    "Full-stack and mobile developer with 5+ years of experience.\n"
    "deep-\n"
    "link customisation shipped to both stores.\n"
)


def test_a_quote_that_joins_the_line_breaks_without_a_separator_resolves() -> None:
    """The model reproduces the runs as one string: `KIITJul 2017` with no space at all."""
    quote = (
        "School of Mechanical Engineering, KIITJul 2017 \u2013 Jun 2021"
        "Bachelor of Technology, Mechanical Engineering"
    )

    evidence = resolve_evidence(quote, _pages(RESUME_RUNS), RESUME_RUNS)
    span = RESUME_RUNS[evidence.char_start : evidence.char_end]

    assert evidence.char_start == RESUME_RUNS.index("School")
    assert span.startswith("School of Mechanical Engineering, KIIT\n")
    assert "\n" in span
    assert span.endswith("Mechanical Engineering")


def test_a_letter_spaced_heading_resolves_to_the_spaced_run() -> None:
    evidence = resolve_evidence("ABOUT ME", _pages(RESUME_RUNS), RESUME_RUNS)

    assert RESUME_RUNS[evidence.char_start : evidence.char_end] == "A B O U T  M E"


def test_a_word_hyphenated_across_a_line_break_resolves() -> None:
    """`deep-\\nlink` is one word to the model and two runs to the text layer."""
    evidence = resolve_evidence("deeplink customisation", _pages(RESUME_RUNS), RESUME_RUNS)

    assert RESUME_RUNS[evidence.char_start : evidence.char_end] == ("deep-\nlink customisation")


def test_the_squeezed_comparison_does_not_match_inside_a_longer_word() -> None:
    """`ABOUT ME` squeezes to `aboutme`, a prefix of `ABOUT MEANING` — the edges refuse it."""
    text = "Fictional resume.\nABOUT\nMEANING\n"

    with pytest.raises(EvidenceError):
        resolve_evidence("ABOUT ME", _pages(text), text)


def test_a_squeezed_quote_with_a_different_word_is_still_rejected() -> None:
    with pytest.raises(EvidenceError):
        resolve_evidence(
            "School of Mechanical Engineering, KIITJul 2017 - Jun 2022",
            _pages(RESUME_RUNS),
            RESUME_RUNS,
        )


# --- T-066: the deterministic triage — three triggers, and its false friends ---------------------


def _span(text: str, needle: str) -> tuple[int, int]:
    start = text.index(needle)
    return start, start + len(needle)


def test_a_negation_near_the_span_marks_it_ambiguous() -> None:
    text = "I have never worked with Kubernetes."

    found = ambiguous_span(text, *_span(text, "Kubernetes"))

    assert found is not None
    assert found.trigger == NEGATION_TRIGGER
    assert found.sentence == text


def test_an_employer_name_marks_the_span_ambiguous() -> None:
    text = "React Native Studio (my employer) shipped the app."

    found = ambiguous_span(text, *_span(text, "React Native"))

    assert found is not None
    assert found.trigger == EMPLOYER_TRIGGER


def test_a_title_level_word_marks_the_span_ambiguous() -> None:
    text = "Senior engineer who used Kubernetes daily."

    found = ambiguous_span(text, *_span(text, "Kubernetes"))

    assert found is not None
    assert found.trigger == TITLE_TRIGGER


def test_an_ordinary_sentence_is_not_ambiguous() -> None:
    text = "Built services with Kubernetes and Helm."

    assert ambiguous_span(text, *_span(text, "Kubernetes")) is None


def test_a_negation_false_friend_is_not_a_denial() -> None:
    """`not only`, `not just` and `not sure` carry a negation word but deny nothing (T-066)."""
    for sentence in (
        "Kubernetes, not only Docker, was used.",
        "Kubernetes is not just a tool, it is a platform.",
        "Kubernetes is notable for its scheduler.",
    ):
        assert ambiguity_trigger(sentence) is None, sentence


def test_lower_case_ordinary_words_are_not_employers() -> None:
    text = "Built systems and solutions for the group with Kubernetes."

    assert ambiguous_span(text, *_span(text, "Kubernetes")) is None


def test_the_sentence_bounds_are_the_documents_own_offsets() -> None:
    text = "Built with Kubernetes.\nThen moved on."

    begin, stop = sentence_bounds(text, *_span(text, "Kubernetes"))

    assert text[begin:stop] == "Built with Kubernetes."
    assert begin == 0


def test_the_triage_is_deterministic() -> None:
    text = "I have never worked with Kubernetes."

    first = ambiguous_span(text, *_span(text, "Kubernetes"))
    second = ambiguous_span(text, *_span(text, "Kubernetes"))

    assert first == second
    assert isinstance(first, Ambiguous)


def test_a_sentence_with_no_terminator_is_capped_around_the_span() -> None:
    """A text layer can run for a page without a full stop; the prompt must stay small."""
    text = "I have never used Kubernetes and " + ("more context " * 500)
    start, end = _span(text, "Kubernetes")

    found = ambiguous_span(text, start, end, max_context_chars=200)

    assert found is not None
    assert "Kubernetes" in found.sentence
    assert "never" in found.sentence
    assert len(found.sentence) <= 200
