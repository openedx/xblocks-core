"""
Tests for the language helpers in video_transcripts_utils.

Ported from openedx-platform cms/djangoapps/contentstore/tests/test_transcripts_utils.py,
which tested the platform's own copies of these helpers (openedx-platform#39467).
"""

import unittest
from contextlib import contextmanager
from unittest.mock import patch

import ddt
from django.test.utils import override_settings

from .. import video_transcripts_utils
from ..exceptions import TranscriptNotFoundError


@ddt.ddt
class TestResolveLanguageCodeToTranscriptCode(unittest.TestCase):
    """Tests for resolve_language_code_to_transcript_code"""

    TEST_OTHER_LANGS = {"ab": 1, "ab-cd": 1, "ab-EF": 1, "cd": 1, "cd-jk": 1}
    TEST_TRANSCRIPTS = {"transcripts": TEST_OTHER_LANGS, "sub": False}

    @ddt.unpack
    @ddt.data(
        ("ab", "ab"),
        ("ab-CD", "ab-cd"),
        ("ab-ef", "ab-EF"),
        ("zx", None),
        ("cd-lmao", "cd"),
    )
    def test_resolve_lang(self, lang, expected):
        """
        Test that resolve_language_code_to_transcript_code will successfully match
        language codes of different cases, and return None if it isn't found
        """
        self.assertEqual(
            video_transcripts_utils.resolve_language_code_to_transcript_code(self.TEST_TRANSCRIPTS, lang), expected
        )


class TestGetEndonymOrLabel(unittest.TestCase):
    """
    tests for the get_endonym_or_label function
    """

    LANG_CODE = "ab-cd"
    GENERIC_CODE = "ab"
    LANG_ENTONYM = "ab language entonym (cd)"
    LANG_LABEL = "ab-cd language english label"
    GENERIC_LABEL = "ab language english label"

    TEST_LANGUAGE_DICT = {LANG_CODE: LANG_ENTONYM}
    TEST_ALL_LANGUAGES = (
        ["aa", "Afar"],
        [GENERIC_CODE, GENERIC_LABEL],
        [LANG_CODE, LANG_LABEL],
        ["ur", "Urdu"],
    )

    @contextmanager
    def mock_django_get_language_info(self, side_effect=None):
        """
        Helper for cleaner mocking
        """
        with patch("xblock_video.video_transcripts_utils.get_language_info") as mock_get:
            if side_effect:
                mock_get.side_effect = side_effect
            yield mock_get

    def test_language_in_languages(self):
        """If language is found in LANGUAGE_DICT that value should be returned"""
        with override_settings(LANGUAGE_DICT=self.TEST_LANGUAGE_DICT):
            self.assertEqual(video_transcripts_utils.get_endonym_or_label(self.LANG_CODE), self.LANG_ENTONYM)

    def test_language_in_django_lang_info(self):
        """
        If language is not found in LANGUAGE_DICT, check get_language_info and return that
        local name if found
        """
        with override_settings(LANGUAGE_DICT={}):
            with self.mock_django_get_language_info() as mock_get_language_info:
                self.assertEqual(
                    video_transcripts_utils.get_endonym_or_label(self.LANG_CODE),
                    mock_get_language_info.return_value["name_local"],
                )

    def test_language_exact_in_all_languages(self):
        """
        If not found in LANGUAGE_DICT or get_language_info, check in
        ALL_LANGUAGES for the English language name
        """
        with override_settings(LANGUAGE_DICT={}):
            with self.mock_django_get_language_info(side_effect=KeyError):
                with override_settings(ALL_LANGUAGES=self.TEST_ALL_LANGUAGES):
                    label = video_transcripts_utils.get_endonym_or_label(self.LANG_CODE)
        self.assertEqual(label, self.LANG_LABEL)

    def test_language_generic_in_all_languages(self):
        """
        If not found in LANGUAGE_DICT or get_language_info, and the exact code
        wasn't found in ALL_LANGUAGES, use the generic code if it is found in ALL_LANGUAGES.
        """
        all_languages = (self.TEST_ALL_LANGUAGES[0], self.TEST_ALL_LANGUAGES[1], self.TEST_ALL_LANGUAGES[3])

        with override_settings(LANGUAGE_DICT={}):
            with self.mock_django_get_language_info(side_effect=KeyError):
                with override_settings(ALL_LANGUAGES=all_languages):
                    label = video_transcripts_utils.get_endonym_or_label(self.LANG_CODE)
        self.assertEqual(label, self.GENERIC_LABEL)

    def test_language_not_found_anywhere(self):
        """
        Raise a TranscriptNotFoundError if the language isn't found anywhere
        """
        all_languages = (self.TEST_ALL_LANGUAGES[0], self.TEST_ALL_LANGUAGES[3])
        with override_settings(LANGUAGE_DICT={}):
            with self.mock_django_get_language_info(side_effect=KeyError):
                with override_settings(ALL_LANGUAGES=all_languages):
                    with self.assertRaises(TranscriptNotFoundError):
                        video_transcripts_utils.get_endonym_or_label(self.LANG_CODE)
