"""
Tests for escape_html_characters.

Ported unchanged from openedx-platform xmodule/tests/test_utils_escape_html_characters.py,
which tested the platform copy in xmodule/util/misc.py. That copy is removed with the
built-in HTML XBlock (openedx/openedx-platform#38748, slash-n-burn #37819).
"""

from unittest import TestCase

from xblock_html.block import escape_html_characters


class UtilHtmlEscapeTests(TestCase):
    """
    Tests for escape_html_characters
    """

    final_content = " This is a paragraph. "

    def test_escape_html_comments(self):
        html_content = """
            <!--This is a comment. Comments are not displayed in the browser-->

            This is a paragraph.
            """
        assert escape_html_characters(html_content) == self.final_content

    def test_escape_cdata_comments(self):
        html_content = """
            <![CDATA[
                function matchwo(a,b)
                {
                if (a < b && a < 0) then
                  {
                  return 1;
                  }
                else
                  {
                  return 0;
                  }
                }
            ]]>

            This is a paragraph.
            """
        assert escape_html_characters(html_content) == self.final_content

    def test_escape_non_breaking_space(self):
        html_content = """
            &nbsp;&nbsp;
            &nbsp;
            <![CDATA[
                function matchwo(a,b)
                {
                if (a < b && a < 0) then
                  {
                  return 1;
                  }
                else
                  {
                  return 0;
                  }
                }
            ]]>
            This is a paragraph.&nbsp;
        """
        assert escape_html_characters(html_content) == self.final_content
