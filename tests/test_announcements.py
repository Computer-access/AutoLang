"""Tests of what is said after Control+C and after a selection."""

import sys
import types
import unittest

import test_driver  # noqa: F401  (loads the driver with the replaced parts of NVDA)
from synthDrivers.AutoLang import editAnnouncements as E, selectionAnnouncements as S


class CopyTest(unittest.TestCase):

	def test_text(self):
		self.assertEqual(E.copyMessage(True, True, isText=True), "Copied selected text")
		self.assertEqual(E.copyMessage(True, None, isText=True), "Copied selected text")

	def test_nothing(self):
		self.assertEqual(E.copyMessage(False, False), "No text selected")
		self.assertEqual(E.copyMessage(False, None), "No text selected")

	def test_other_things(self):
		self.assertEqual(E.copyMessage(True, None, files=1, isText=False), "Copied 1 selected item")
		self.assertEqual(E.copyMessage(True, None, files=3, isText=True), "Copied 3 selected items")
		self.assertEqual(E.copyMessage(True, None), "Copied selected object")

	def test_what_is_not_true_is_not_said(self):
		self.assertEqual(E.copyMessage(True, False, isText=True), "Copied")       # an editor that copies the line
		self.assertEqual(E.copyMessage(False, True), "Not copied")                # a password
		self.assertEqual(E.copyMessage(None, None), "Copied")                     # Windows does not tell


class CountTest(unittest.TestCase):

	def test_characters(self):
		for text, count in (
			("", 0), ("hello", 5), ("a\r\nb", 3), ("ಕನ್ನಡ", 3), ("ಕ್ಷೇತ್ರ", 2), ("हिन्दी", 2), ("தமிழ்", 3),
			("é", 1), ("e\u0301", 1), ("ಕನ್ನಡ text", 8), ("👨\u200d👩\u200d👧", 1),
		):
			self.assertEqual(S.countCharacters(text), count, text)

	def test_messages(self):
		self.assertEqual(S.message(S.TEXT, 1), "Selected 1 character")
		self.assertEqual(S.message(S.TEXT, 25), "Selected 25 characters")
		self.assertEqual(S.message(S.ITEMS, 3), "Selected 3 items")
		self.assertEqual(S.message(S.OBJECTS, 2), "Selected 2 objects")
		self.assertEqual(S.message(S.CELLS, 6), "Selected 6 cells")

	def test_keys(self):
		ctrl, shift, down, space, a = 0x11, 0x10, 0x28, 0x20, 0x41
		self.assertTrue(S.isSelectionKey(down, {shift}))
		self.assertTrue(S.isSelectionKey(down, {shift, ctrl}))
		self.assertTrue(S.isSelectionKey(space, {ctrl}))
		self.assertTrue(S.isSelectionKey(a, {ctrl}))
		self.assertFalse(S.isSelectionKey(down, set()))
		self.assertFalse(S.isSelectionKey(down, {ctrl}))
		self.assertFalse(S.isSelectionKey(a, set()))
		self.assertFalse(S.isSelectionKey(down, {shift, 0x12}))


class Info:
	"""A selection in a text, with the parts of NVDA's TextInfo that are used"""

	def __init__(self, obj, start, end):
		self.obj, self.start, self.end = obj, start, end

	@property
	def text(self):
		self.obj.reads.append(self.end - self.start)
		return self.obj.text[self.start:self.end]

	@property
	def isCollapsed(self):
		return self.start >= self.end

	def copy(self):
		return Info(self.obj, self.start, self.end)

	def compareEndPoints(self, other, which):
		mine, theirs = which.split("To")
		return getattr(self, mine) - getattr(other, theirs.lower())

	def setEndPoint(self, other, which):
		mine, theirs = which.split("To")
		setattr(self, mine, getattr(other, theirs.lower()))


class FakeDriver:
	announceSelection, _terminated = True, False


class Document:
	def __init__(self, text):
		self.text, self.reads = text, []


class TextSelectionTest(unittest.TestCase):
	"""NVDA's own speakSelectionChange is replaced by one with the same way of telling the change"""

	def setUp(self):
		self.said = said = []
		module = types.ModuleType("speech.speech")

		def speakSelectionMessage(message, text, priority=None):
			said.append(message % (text if len(text) < 512 else f"{len(text)} characters"))

		def speakSelectionChange(old, new, generalize=False):
			if old.isCollapsed and new.isCollapsed:
				return
			if old.isCollapsed:
				module.speakTextSelected(new.text)
			elif new.isCollapsed:
				speakSelectionMessage("%s unselected", old.text)
			elif new.end > old.end:
				module.speakTextSelected(new.obj.text[old.end:new.end])
			elif new.end < old.end:
				speakSelectionMessage("%s unselected", new.obj.text[new.end:old.end])
		module.speakSelectionMessage = speakSelectionMessage
		module.speakSelectionChange = speakSelectionChange
		module.speakTextSelected = lambda text, priority=None: speakSelectionMessage("%s selected", text)
		module.speakMessage = lambda text, priority=None: said.append(text)
		self.saved = sys.modules["speech"], sys.modules.get("speech.speech")
		sys.modules["speech"].speech = module
		sys.modules["speech"].speakSelectionChange = speakSelectionChange
		sys.modules["speech.speech"] = module
		self.module, self.driver = module, FakeDriver()
		S.register(self.driver)

	def tearDown(self):
		S.unregister()
		sys.modules["speech.speech"] = self.saved[1]

	def change(self, doc, old, new):
		self.said.clear()
		sys.modules["speech"].speakSelectionChange(Info(doc, *old), Info(doc, *new))
		return list(self.said)

	def test_growing_and_shrinking(self):
		doc = Document("hello big world")
		self.assertEqual(self.change(doc, (0, 0), (0, 5)), ["hello", "Selected 5 characters"])
		self.assertEqual(self.change(doc, (0, 5), (0, 9)), [" big", "Selected 9 characters"])
		self.assertEqual(self.change(doc, (0, 9), (0, 8)), ["g unselected", "Selected 8 characters"])
		self.assertEqual(self.change(doc, (0, 8), (0, 0)), ["hello bi unselected"])

	def test_long_text_is_counted_once(self):
		doc = Document("x" * 5000)
		self.assertEqual(self.change(doc, (0, 0), (0, 5000)), ["Selected 5000 characters"])
		doc.reads.clear()
		self.assertEqual(self.change(doc, (0, 5000), (0, 4999)), ["x unselected", "Selected 4999 characters"])
		self.assertEqual(doc.reads, [1])                       # not the whole text again

	def test_selection_somewhere_else(self):
		doc = Document("hello big world")
		self.change(doc, (0, 0), (0, 5))
		self.assertEqual(self.change(doc, (6, 6), (6, 9)), ["big", "Selected 3 characters"])
		self.assertEqual(self.change(doc, (0, 9), (0, 12))[-1], "Selected 12 characters")

	def test_off(self):
		self.driver.announceSelection = False
		self.assertEqual(self.change(Document("hello"), (0, 0), (0, 5)), ["hello selected"])

	def test_removed(self):
		S.unregister()
		self.assertFalse(hasattr(self.module.speakTextSelected, "_autoLang"))
		self.assertFalse(hasattr(self.module.speakSelectionChange, "_autoLang"))


if __name__ == "__main__":
	unittest.main()
