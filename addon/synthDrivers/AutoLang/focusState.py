# Copyright (C) 2026 Dr. Narayan B Raikar
# This file is covered by the GNU General Public License.
# See the file COPYING.txt for more details.

"""What the focus looks like: used to tell whether Control+X and Control+V really did something.

The state is read when the Control key goes down, before X or V, and again after the key. If text was pasted, the caret
has moved or its line has changed; if files were pasted, the list has more items or another item has the focus.
Everything here runs in NVDA's main thread.
"""

import time

from logHandler import log

from . import selectionAnnouncements

# TEXT: an edit box or document. FILES: the files of a folder. NOWHERE: a thing that takes no paste, such as a button
# or a web page in browse mode. UNKNOWN: anything else (the cells of a worksheet, the tracks of a music program...)
TEXT, FILES, NOWHERE, UNKNOWN = "text", "files", "nowhere", "unknown"
MAX_LINE = 2000
TAIL = 20

_NOWHERE_ROLES = (
	"BUTTON", "CHECKBOX", "RADIOBUTTON", "TOGGLEBUTTON", "MENUBUTTON", "SPLITBUTTON", "LINK", "MENUITEM", "TAB",
	"SLIDER", "PROGRESSBAR", "STATICTEXT", "HEADING", "COMBOBOX",
)
_FILE_CLASSES = ("UIItem", "UIItemsView")


class State:
	"""The focus at one moment"""

	def __init__(self, focus, kind, signature=None, selected=None, readOnly=False, empty=False, lineStart=False):
		self.focus = focus
		self.kind = kind
		self.signature = signature        # None: this program does not let it be read
		self.selected = selected          # whether text is selected; None: not known
		self.readOnly = readOnly
		self.empty = empty                # a text without any character
		self.lineStart = lineStart        # the caret is at the start of a line
		self.time = time.monotonic()

	def differs(self, other):
		"""True or False; None if it cannot be told"""
		if other.focus is not self.focus and not _equal(other.focus, self.focus):
			return True
		if self.signature is None or other.signature is None:
			return None
		return self.signature != other.signature


def _equal(first, second):
	try:
		return bool(first == second)
	except Exception:
		return False


def read():
	"""The State of the focus now, or None"""
	import api
	focus = api.getFocusObject()
	if focus is None or getattr(focus, "sleepMode", False):
		return None
	try:
		return _read(focus)
	except Exception:
		log.debug("AutoLang: the state of the focus cannot be read", exc_info=True)
		return State(focus, UNKNOWN)


def _read(focus):
	import controlTypes
	states = getattr(focus, "states", None) or ()
	document = selectionAnnouncements.browseDocument(focus)
	if document is not None and controlTypes.State.EDITABLE not in states \
			and getattr(focus, "role", None) != controlTypes.Role.EDITABLETEXT:
		# a web page in browse mode: the selection is NVDA's own, the program knows nothing of it
		import textInfos
		return State(focus, NOWHERE, signature=(), selected=not document.makeTextInfo(textInfos.POSITION_SELECTION).isCollapsed)
	if document is not None or selectionAnnouncements.isTextFocus(focus):
		try:
			signature, selected, empty, lineStart = _text(focus)
		except Exception:
			log.debug("AutoLang: the text cannot be read", exc_info=True)
			return State(focus, UNKNOWN)
		if getattr(focus, "role", None) == controlTypes.Role.TERMINAL:
			return State(focus, UNKNOWN, signature, selected)
		return State(focus, TEXT, signature, selected, controlTypes.State.READONLY in states, empty, lineStart)
	if _isFileList(focus):
		return State(focus, FILES, _item(focus))
	roles = {getattr(controlTypes.Role, name, None) for name in _NOWHERE_ROLES}
	kind = NOWHERE if getattr(focus, "role", None) in roles else UNKNOWN
	return State(focus, kind, _item(focus))


def _text(focus):
	"""(signature, whether text is selected, whether there is no text at all, whether the caret is at the start of a
	line). Reads only the line of the caret"""
	import textInfos
	info = focus.makeTextInfo(textInfos.POSITION_SELECTION)
	collapsed = bool(info.isCollapsed)
	# the place in the whole text, where NVDA has it as numbers: plain edit boxes; rich text and Word
	offsets = getattr(info, "_startOffset", None), getattr(info, "_endOffset", None)
	if offsets[0] is None:
		place = getattr(info, "_rangeObj", None)
		try:
			offsets = int(place.start), int(place.end)
		except Exception:
			offsets = None, None                      # UI Automation has no numbers
	caret = info.copy()
	caret.collapse(end=True)
	line = caret.copy()
	line.expand(textInfos.UNIT_LINE)
	before = line.copy()
	before.setEndPoint(caret, "endToEnd")
	lineText, beforeText = line.text or "", before.text or ""
	empty = False
	if collapsed and not lineText.strip("\r\n"):
		everything = focus.makeTextInfo(textInfos.POSITION_ALL)
		everything.collapse()
		everything.move(textInfos.UNIT_CHARACTER, 1, endPoint="end")
		empty = not (everything.text or "").strip("\r\n")
	return (collapsed, offsets, len(beforeText), lineText[:MAX_LINE], len(lineText)), not collapsed, empty, not beforeText


def _item(focus):
	"""Name, value and place of a list item, cell or other object, and how many items there are"""
	position = getattr(focus, "positionInfo", None) or {}
	return (
		getattr(focus, "role", None), getattr(focus, "name", None), getattr(focus, "value", None),
		position.get("indexInGroup"), position.get("similarItemsInGroup"),
	)


def _isFileList(focus):
	element = getattr(focus, "UIAElement", None)
	if element is not None:
		try:
			if element.cachedClassName in _FILE_CLASSES:
				return True
		except Exception:
			pass
	import controlTypes
	app = getattr(getattr(focus, "appModule", None), "appName", None)
	# the desktop, and the text "This folder is empty", which has the focus in an empty folder
	window = (getattr(focus, "windowClassName", None) or "").lower()
	Role = controlTypes.Role
	return app == "explorer" and (
		("syslistview32" in window and getattr(focus, "role", None) in (Role.LIST, Role.LISTITEM))
		or (window == "directuihwnd" and getattr(focus, "role", None) in (Role.LIST, Role.LISTITEM, Role.STATICTEXT, Role.PANE, Role.GROUPING))
	)


def followsText(focus, text):
	"""Whether the end of this text stands just before the caret, with or without a line end after it"""
	import textInfos
	tail = _oneLineEnd(text).rstrip("\n")[-TAIL:]
	info = focus.makeTextInfo(textInfos.POSITION_SELECTION)
	info.collapse(end=True)
	# a line end can be two characters for the program: take more, compare the end
	info.move(textInfos.UNIT_CHARACTER, -2 * len(tail) - 2, endPoint="start")
	before = _oneLineEnd(info.text or "")
	return before.rstrip("\n").endswith(tail) if tail else bool(text) and before.endswith("\n")


def _oneLineEnd(text):
	return text.replace("\r\n", "\n").replace("\r", "\n")
