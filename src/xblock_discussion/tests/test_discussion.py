"""Tests for DiscussionXBLock"""

import datetime
import itertools
import random
import string
from collections import namedtuple
from unittest import TestCase, mock

import ddt
from django.test import override_settings
from lxml import etree
from opaque_keys.edx.locator import BlockUsageLocator, CourseLocator
from xblock.core import XBlockMixin
from xblock.field_data import DictFieldData
from xblock.fields import NO_CACHE_VALUE, UNIQUE_ID, Boolean, Date, Scope, ScopeIds
from xblock.runtime import Mixologist, Runtime

from xblock_discussion import DiscussionXBlock


def attribute_pair_repr(self):
    """
    Custom string representation for the AttributePair namedtuple which is
    consistent between test runs.
    """
    return f"<AttributePair name={self.name}>"


AttributePair = namedtuple("AttributePair", ["name", "value"])
AttributePair.__repr__ = attribute_pair_repr


ID_ATTR_NAMES = ("discussion_id",)
CATEGORY_ATTR_NAMES = ("discussion_category",)
TARGET_ATTR_NAMES = ("discussion_target",)


def _random_string():
    """
    Generates random string
    """
    return "".join(
        random.choice(
            string.ascii_lowercase,
        )
        for _ in range(12)
    )


def _make_attribute_test_cases():
    """
    Builds test cases for attribute-dependent tests
    """
    attribute_names = itertools.product(ID_ATTR_NAMES, CATEGORY_ATTR_NAMES, TARGET_ATTR_NAMES)
    for id_attr, category_attr, target_attr in attribute_names:
        yield (
            AttributePair(id_attr, _random_string()),
            AttributePair(category_attr, _random_string()),
            AttributePair(target_attr, _random_string()),
        )


@ddt.ddt
class DiscussionXBlockImportExportTests(TestCase):
    """
    Import and export tests
    """

    DISCUSSION_XBLOCK_LOCATION = "xblock_discussion.DiscussionXBlock"

    def setUp(self):
        """
        Set up method
        """
        super().setUp()
        self.keys = ScopeIds("any_user", "discussion", "def_id", "usage_id")
        self.runtime_mock = mock.Mock(spec=Runtime)
        self.runtime_mock.construct_xblock_from_class = mock.Mock(side_effect=self._construct_xblock_mock)
        self.runtime_mock.get_policy = mock.Mock(return_value={})

    def _construct_xblock_mock(self, cls, keys):  # pylint: disable=unused-argument
        """
        Builds target xblock instance (DiscussionXBlock)

        Signature-compatible with runtime.construct_xblock_from_class - can be used as a mock side-effect
        """
        return DiscussionXBlock(self.runtime_mock, scope_ids=keys, field_data=DictFieldData({}))

    @mock.patch(DISCUSSION_XBLOCK_LOCATION + ".load_definition_xml")
    @ddt.unpack
    @ddt.data(*list(_make_attribute_test_cases()))
    def test_xblock_export_format(self, id_pair, category_pair, target_pair, patched_load_definition_xml):
        """
        Test that xblock export XML format can be parsed preserving field values
        """
        xblock_xml = f"""
        <discussion
            url_name="82bb87a2d22240b1adac2dfcc1e7e5e4" xblock-family="xblock.v1"
            {id_pair.name}="{id_pair.value}"
            {category_pair.name}="{category_pair.value}"
            {target_pair.name}="{target_pair.value}"
        />
        """
        node = etree.fromstring(xblock_xml)

        patched_load_definition_xml.side_effect = Exception("Irrelevant")

        block = DiscussionXBlock.parse_xml(node, self.runtime_mock, self.keys)
        try:
            assert block.discussion_id == id_pair.value
            assert block.discussion_category == category_pair.value
            assert block.discussion_target == target_pair.value
        except AssertionError:
            print(xblock_xml)
            raise

    @mock.patch(DISCUSSION_XBLOCK_LOCATION + ".load_definition_xml")
    @ddt.unpack
    @ddt.data(*(_make_attribute_test_cases()))
    def test_legacy_export_format(self, id_pair, category_pair, target_pair, patched_load_definition_xml):
        """
        Test that legacy export XML format can be parsed preserving field values
        """
        xblock_xml = """<discussion url_name="82bb87a2d22240b1adac2dfcc1e7e5e4"/>"""
        xblock_definition_xml = f"""
        <discussion
            {id_pair.name}="{id_pair.value}"
            {category_pair.name}="{category_pair.value}"
            {target_pair.name}="{target_pair.value}"
        />"""
        node = etree.fromstring(xblock_xml)
        definition_node = etree.fromstring(xblock_definition_xml)

        patched_load_definition_xml.return_value = (definition_node, "irrelevant")

        block = DiscussionXBlock.parse_xml(node, self.runtime_mock, self.keys)
        try:
            assert block.discussion_id == id_pair.value
            assert block.discussion_category == category_pair.value
            assert block.discussion_target == target_pair.value
        except AssertionError:
            print(xblock_xml, xblock_definition_xml)
            raise

    @mock.patch(DISCUSSION_XBLOCK_LOCATION + ".load_definition_xml")
    def test_legacy_export_format_typed_values(self, patched_load_definition_xml):
        """
        Values from a legacy definition file and policy.json get the type of the field they set.

        Before, a ``start`` attribute stayed a string, so saving the block raised
        "Cannot convert '...' to json" and the course import dropped it.
        """

        class PlatformFieldsMixin(XBlockMixin):
            """Some of the typed fields the platform's runtime adds to every block."""

            start = Date(scope=Scope.settings)
            visible_to_staff_only = Boolean(scope=Scope.settings, default=False)

        mixed_class = Mixologist([PlatformFieldsMixin]).mix(DiscussionXBlock)
        self.runtime_mock.construct_xblock_from_class = mock.Mock(
            side_effect=lambda cls, keys: cls(self.runtime_mock, scope_ids=keys, field_data=DictFieldData({}))
        )
        self.runtime_mock.get_policy = mock.Mock(return_value={"visible_to_staff_only": "true"})
        patched_load_definition_xml.return_value = (
            etree.fromstring('<discussion discussion_id="d1" start="2021-01-01T00:00:00Z"/>'),
            "irrelevant",
        )

        block = mixed_class.parse_xml(etree.fromstring('<discussion url_name="d"/>'), self.runtime_mock, self.keys)

        assert block.discussion_id == "d1"
        assert block.start == datetime.datetime(2021, 1, 1, tzinfo=datetime.UTC)
        assert block.visible_to_staff_only is True
        block.save()

    def test_export_default_discussion_id(self):
        """
        Test that default discussion_id values are not exported.

        Historically, the OLX format allowed omitting discussion ID values; in such case, the IDs are generated
        deterministically based on the course ID and the usage ID. Moreover, Studio does not allow course authors
        to edit discussion_id, so all courses authored in Studio have discussion_id omitted in OLX.

        Forcing Studio to always export discussion_id can cause data loss when switching between an older and newer
        export,  in a course with a course ID different from the one from which the export was created - because the
        discussion ID would be different.
        """
        target_node = etree.Element("dummy")

        block = DiscussionXBlock(self.runtime_mock, scope_ids=self.keys, field_data=DictFieldData({}))
        discussion_id_field = block.fields["discussion_id"]  # pylint: disable=unsubscriptable-object

        # precondition checks - discussion_id does not have a value and uses UNIQUE_ID
        assert discussion_id_field._get_cached_value(block) == NO_CACHE_VALUE  # pylint: disable=W0212
        assert discussion_id_field.default == UNIQUE_ID

        block.add_xml_to_node(target_node)
        assert target_node.tag == "discussion"
        assert "discussion_id" not in target_node.attrib

    @ddt.data("jediwannabe", "iddqd", "itisagooddaytodie")
    def test_export_custom_discussion_id(self, discussion_id):
        """
        Test that custom discussion_id values are exported
        """
        target_node = etree.Element("dummy")

        block = DiscussionXBlock(self.runtime_mock, scope_ids=self.keys, field_data=DictFieldData({}))
        block.discussion_id = discussion_id

        # precondition check
        assert block.discussion_id == discussion_id

        block.add_xml_to_node(target_node)
        assert target_node.tag == "discussion"
        assert target_node.attrib["discussion_id"], discussion_id


@ddt.ddt
class DiscussionXBlockServiceTests(TestCase):
    """
    Tests for how the block uses the ``discussion_config_service``.
    """

    def setUp(self):
        super().setUp()
        self.usage_key = BlockUsageLocator(CourseLocator("org", "course", "run"), "discussion", "test")
        self.keys = ScopeIds("any_user", "discussion", "def_id", self.usage_key)
        self.discussion_config = mock.Mock()
        self.discussion_config.is_discussion_visible.return_value = True
        self.discussion_config.is_discussion_enabled = mock.Mock(return_value=True)
        self.discussion_config.has_permission.return_value = True
        self.services = {
            "discussion_config_service": self.discussion_config,
            "user": mock.Mock(_django_user=mock.Mock(is_authenticated=True)),
        }
        self.runtime_mock = mock.Mock(spec=Runtime)
        self.runtime_mock.service = mock.Mock(side_effect=lambda block, name: self.services.get(name))
        self.block = DiscussionXBlock(self.runtime_mock, scope_ids=self.keys, field_data=DictFieldData({}))

    def _student_view(self):
        """
        Render ``student_view`` and return the fragment and the ``render_to_string`` mock.
        """
        with (
            override_settings(PLATFORM_NAME="Test Platform"),
            mock.patch(
                "xblock_discussion.block.render_to_string", return_value="<div>inline discussion</div>"
            ) as render,
        ):
            fragment = self.block.student_view()
        return fragment, render

    @ddt.data(True, False)
    def test_student_view_respects_is_discussion_enabled(self, enabled):
        """
        The inline discussion renders only when the service's ``is_discussion_enabled()`` returns True.
        """
        self.discussion_config.is_discussion_enabled.return_value = enabled

        fragment, render = self._student_view()

        self.discussion_config.is_discussion_enabled.assert_called_once_with()
        assert render.called is enabled
        assert ("inline discussion" in fragment.content) is enabled

    def test_service_receives_course_key(self):
        """
        The service gets the block's course key, not ``None`` or the usage key.
        """
        course_key = self.usage_key.context_key

        self._student_view()

        self.discussion_config.is_discussion_visible.assert_called_once_with(course_key)
        for call in self.discussion_config.has_permission.call_args_list:
            assert call.args[2] == course_key
        assert self.discussion_config.has_permission.call_count == 3

    def test_without_discussion_config_service(self):
        """
        A runtime without ``discussion_config_service`` hides the block instead of raising.
        """
        del self.services["discussion_config_service"]

        assert self.block.is_visible is False
        assert self.block.is_discussion_enabled is False
        assert self.block.has_permission("create_thread") is False

        fragment, render = self._student_view()
        assert fragment.content == ""
        render.assert_not_called()
