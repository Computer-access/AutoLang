# Copyright (C) 2026 Dr. Narayan B Raikar
# This file is covered by the GNU General Public License.
# See the file COPYING.txt for more details.

"""Says how much is selected: "Selected 25 characters", "Selected 3 items", "Selected 2 objects", when "Announce how
much is selected" is checked in the AutoLang settings.

Text: NVDA reads the text that was just selected and adds "selected" ("hello selected"). While AutoLang announces the
selection, NVDA reads the text without that word and AutoLang adds how much is selected in all, so nothing is said
twice. This works wherever NVDA itself notices a selection: edit boxes, documents and web pages.

Items and objects (files, list items, tree items, table cells, shapes): NVDA says nothing about their number. After a
key that selects (Shift with an arrow, Control+Space, Control+A...) AutoLang asks the list how many are selected.
"""

import re
import unicodedata
import weakref

import addonHandler
from logHandler import log

addonHandler.initTranslation()

VK_SHIFT, VK_CONTROL = 0x10, 0x11
VK_SPACE, VK_A = 0x20, 0x41
# Page up, page down, end, home, left, up, right, down
VK_MOVES = frozenset(range(0x21, 0x29))
# Wait a little, so that the program has changed the selection and NVDA has read the item
ITEMS_DELAY = 180  # milliseconds
MAX_ITEMS = 5000
# NVDA reads a selected text up to this length; of a longer one it tells only the number of characters
LONG_TEXT = 512

TEXT, ITEMS, OBJECTS, CELLS = "text", "items", "objects", "cells"

_driverRef = None
_replaced = []           # (module, name, original, replacement)
_change = None           # the _Change being spoken now
_lastText = None         # (weak reference to the object, selection, number of characters)
_lastItems = (None, 0)   # (what identifies the list, number of items)
_itemsToken = 0


# ----------------------------------------------------------------------
# Counting and wording
# ----------------------------------------------------------------------

# Signs of Indian scripts that join the next letter to the one before (ಕ + ್ + ಷ = ಕ್ಷ, one letter). Not in Tamil
_VIRAMAS = "\u094d\u09cd\u0a4d\u0acd\u0b4d\u0c4d\u0ccd\u0d4d"
_ZWJ = "\u200d"
_marksPattern = None
_joinPattern = re.compile(f"[{_VIRAMAS}]{_ZWJ}?(?=[\u0904-\u0939\u0958-\u0961\u0985-\u0a39\u0a85-\u0b39\u0c05-\u0c39\u0c85-\u0cb9\u0cde\u0d05-\u0d3a])"
                          f"|(?<=[\u2190-\U0001faff\ufe0f]){_ZWJ}(?=[\u2190-\U0001faff])")


def countCharacters(text):
	"""The number of characters as a reader counts them: a letter with its vowel signs is one, so is a conjunct, and
	so is a line end"""
	global _marksPattern
	text = text.replace("\r\n", "\n")
	if not text or text.isascii():
		return len(text)
	if _marksPattern is None:
		marks = [chr(c) for c in (*range(0x300, 0x3100), *range(0xFE00, 0xFE30), 0x200C, 0x200D)
		         if c in (0x200C, 0x200D) or unicodedata.category(chr(c)) in ("Mn", "Mc", "Me")]
		_marksPattern = re.compile("[" + "".join(marks) + "]")
	return max(1, len(text) - len(_marksPattern.findall(text)) - len(_joinPattern.findall(text)))


def message(kind, count):
	if kind == TEXT:
		if count == 1:
			# Translators: Spoken when one character of text is selected
			return _("Selected 1 character")
		# Translators: Spoken after text was selected. {count} is the number of all selected characters
		return _("Selected {count} characters").format(count=count)
	if kind == CELLS:
		if count == 1:
			# Translators: Spoken when one cell of a table or worksheet is selected
			return _("Selected 1 cell")
		# Translators: Spoken after cells of a worksheet were selected. {count} is the number of selected cells
		return _("Selected {count} cells").format(count=count)
	if kind == OBJECTS:
		if count == 1:
			# Translators: Spoken when one object (such as a shape or a picture) is selected
			return _("Selected 1 object")
		# Translators: Spoken after objects (such as shapes or pictures) were selected. {count} is their number
		return _("Selected {count} objects").format(count=count)
	if count == 1:
		# Translators: Spoken when one item of a list (such as a file) is selected
		return _("Selected 1 item")
	# Translators: Spoken after items of a list (such as files) were selected. {count} is their number
	return _("Selected {count} items").format(count=count)


# ----------------------------------------------------------------------
# Starting and stopping
# ----------------------------------------------------------------------

def _driver():
	"""The driver, if the selection has to be announced now"""
	driver = _driverRef() if _driverRef is not None else None
	if driver is None or getattr(driver, "_terminated", True) or not getattr(driver, "announceSelection", False):
		return None
	return driver


def register(driver):
	"""Starts announcing the selection for this driver (main thread)"""
	global _driverRef
	_driverRef = weakref.ref(driver)
	if _replaced:
		return
	try:
		import speech
		import speech.speech as speechModule
		original = speechModule.speakSelectionChange
		changed = _makeSpeakSelectionChange(original)
		for module in (speechModule, speech):
			if getattr(module, "speakSelectionChange", None) is original:
				module.speakSelectionChange = changed
				_replaced.append((module, "speakSelectionChange", original, changed))
		selected = speechModule.speakTextSelected
		replacement = _makeSpeakTextSelected(selected)
		speechModule.speakTextSelected = replacement
		_replaced.append((speechModule, "speakTextSelected", selected, replacement))
	except Exception:
		log.error("AutoLang: unable to announce the selection", exc_info=True)


def unregister():
	global _driverRef, _lastText, _itemsToken
	_driverRef = None
	_lastText = None
	_itemsToken += 1
	for module, name, original, replacement in _replaced:
		if getattr(module, name, None) is replacement:
			setattr(module, name, original)
	_replaced.clear()


# ----------------------------------------------------------------------
# Text
# ----------------------------------------------------------------------

class _Change:
	"""One change of the selection: what NVDA said about it"""

	def __init__(self):
		self.added = 0


def _makeSpeakTextSelected(original):
	def speakTextSelected(text, *args, **kwargs):
		change = _change
		if change is None or not text:
			return original(text, *args, **kwargs)
		# a single character comes as a list with its name
		change.added += countCharacters(text) if isinstance(text, str) else 1
		if isinstance(text, str) and len(text) >= LONG_TEXT:
			return None                                   # NVDA would tell only its length
		import speech.speech as speechModule
		return speechModule.speakSelectionMessage("%s", text, *args, **kwargs)
	speakTextSelected._autoLang = True
	return speakTextSelected


def _makeSpeakSelectionChange(original):
	def speakSelectionChange(oldInfo, newInfo, *args, **kwargs):
		global _change
		if _driver() is None or _change is not None:
			return original(oldInfo, newInfo, *args, **kwargs)
		try:
			before = _isCollapsed(oldInfo)
			after = _isCollapsed(newInfo)
			changed = not after and (before or bool(
				newInfo.compareEndPoints(oldInfo, "startToStart") or newInfo.compareEndPoints(oldInfo, "endToEnd")
			))
		except Exception:
			changed = False
		if not changed:
			return original(oldInfo, newInfo, *args, **kwargs)
		_change = change = _Change()
		try:
			result = original(oldInfo, newInfo, *args, **kwargs)
		finally:
			_change = None
		try:
			count = _countSelected(oldInfo, newInfo, before, change)
			if count > 0:
				import speech.speech as speechModule
				speechModule.speakMessage(message(TEXT, count), priority=kwargs.get("priority"))
		except Exception:
			log.debugWarning("AutoLang: unable to tell how much text is selected", exc_info=True)
		return result
	speakSelectionChange._autoLang = True
	return speakSelectionChange


def _isCollapsed(info):
	return bool(info.isCollapsed)


def _countSelected(oldInfo, newInfo, startsNow, change):
	"""The number of selected characters. The whole text is read only when the number is not known otherwise: in a very
	long selection this would delay every key"""
	global _lastText
	count = None
	obj = getattr(newInfo, "obj", None)
	if startsNow and change.added:
		count = change.added                              # NVDA has just read all of it
	elif _lastText is not None:
		try:
			ref, last, lastCount = _lastText
			if (
				ref() is obj and last.compareEndPoints(oldInfo, "startToStart") == 0
				and last.compareEndPoints(oldInfo, "endToEnd") == 0
				and newInfo.compareEndPoints(oldInfo, "startToEnd") < 0 < newInfo.compareEndPoints(oldInfo, "endToStart")
			):
				count = lastCount + _difference(oldInfo, newInfo)
		except Exception:
			log.debug("AutoLang: the selection is counted anew", exc_info=True)
			count = None
	if count is None or count < 1:
		count = countCharacters(newInfo.text or "")
	try:
		_lastText = (weakref.ref(obj), newInfo.copy(), count)
	except Exception:
		_lastText = None
	return count


def _difference(oldInfo, newInfo):
	"""How many characters more (or fewer) newInfo has than oldInfo; the two overlap"""
	difference = 0
	moved = newInfo.compareEndPoints(oldInfo, "startToStart")
	if moved:
		part = (newInfo if moved < 0 else oldInfo).copy()
		part.setEndPoint(oldInfo if moved < 0 else newInfo, "endToStart")
		difference += countCharacters(part.text or "") * (1 if moved < 0 else -1)
	moved = newInfo.compareEndPoints(oldInfo, "endToEnd")
	if moved:
		part = (newInfo if moved > 0 else oldInfo).copy()
		part.setEndPoint(oldInfo if moved > 0 else newInfo, "startToEnd")
		difference += countCharacters(part.text or "") * (1 if moved > 0 else -1)
	return difference


# ----------------------------------------------------------------------
# Items and objects
# ----------------------------------------------------------------------

def isSelectionKey(vkCode, modifiers):
	"""True for the keys that select items. modifiers: a set of virtual key codes, left and right already made one"""
	if modifiers - {VK_SHIFT, VK_CONTROL}:
		return False
	if vkCode in VK_MOVES:
		return VK_SHIFT in modifiers
	if vkCode == VK_SPACE:
		return True
	return vkCode == VK_A and modifiers == {VK_CONTROL}


def keyPressed(vkCode, plain):
	"""Main thread, after a key for which isSelectionKey is true. plain: no modifier was held (Space alone)"""
	global _itemsToken
	if _driver() is None:
		return
	_itemsToken += 1
	import wx
	wx.CallLater(ITEMS_DELAY, _announceItems, _itemsToken, plain)


def _announceItems(token, plain):
	global _lastItems
	if token != _itemsToken or _driver() is None:
		return                                            # another selecting key came after it
	try:
		import api
		focus = api.getFocusObject()
		if focus is None or getattr(focus, "sleepMode", False) or isTextFocus(focus):
			return
		found = selectedItems(focus)
		if found is None:
			return
		kind, count, multiple, identity = found
		last, _lastItems = _lastItems, (identity, count)
		if count < 1 or (count == 1 and not multiple):
			return                                        # nothing, or a list in which only one item can be selected
		if plain and identity[0] != "listbox" and (last[0] != identity or last[1] == count):
			return                                        # Space did something else, such as checking a check box
		import ui
		ui.message(message(kind, count))
	except Exception:
		log.debugWarning("AutoLang: unable to tell how many items are selected", exc_info=True)


def isTextFocus(focus):
	"""True where the keys select text: an edit box or document, or a web page read with NVDA's cursor"""
	import controlTypes
	import editableText
	if isinstance(focus, editableText.EditableText):
		return True
	if getattr(focus, "role", None) in (controlTypes.Role.EDITABLETEXT, controlTypes.Role.TERMINAL):
		return True
	if controlTypes.State.EDITABLE in (getattr(focus, "states", None) or ()):
		return True
	return browseDocument(focus) is not None


def browseDocument(focus):
	"""The web page (or other document) in browse mode whose own selection the keys change, or None"""
	document = getattr(focus, "treeInterceptor", None)
	if document is None or not getattr(document, "isReady", False) or getattr(document, "passThrough", True):
		return None
	if getattr(document, "_nativeAppSelectionMode", False) or not hasattr(document, "script_copyToClipboard"):
		return None
	return document


def selectedItems(focus):
	"""(kind, count, whether several can be selected, identity of the list) or None if the program does not tell"""
	for reader in (_excelCells, _windowsList, _uiaItems, _otherItems):
		try:
			found = reader(focus)
		except Exception:
			log.debug(f"AutoLang: {reader.__name__} cannot read the selection", exc_info=True)
			continue
		if found is not None:
			return found
	return None


def _kind(focus):
	import controlTypes
	Role = controlTypes.Role
	items = {getattr(Role, name, None) for name in (
		"LISTITEM", "TREEVIEWITEM", "TABLEROW", "DATAITEM", "CHECKBOX", "RADIOBUTTON", "ICON", "TAB", "MENUITEM",
		"LIST", "TREEVIEW", "TABLE", "DATAGRID",
	)}
	role = getattr(focus, "role", None)
	if role in (Role.TABLECELL, Role.TABLECOLUMNHEADER, Role.TABLEROWHEADER):
		return CELLS
	return ITEMS if role in items else OBJECTS


def _excelCells(focus):
	cells = getattr(focus, "excelRangeObject", None)
	if cells is None:
		return None
	return CELLS, int(cells.CountLarge), True, ("excel", getattr(focus, "windowHandle", None))


def _windowsList(focus):
	"""The two list controls of Windows itself. They tell the number at once, without reading the items"""
	name = (getattr(focus, "windowClassName", None) or "").lower()
	if getattr(focus, "UIAElement", None) is not None:
		return None
	import watchdog
	hwnd = focus.windowHandle
	if "syslistview32" in name:
		count = watchdog.cancellableSendMessage(hwnd, 0x1032, 0, 0)            # LVM_GETSELECTEDCOUNT
		multiple = not getattr(focus, "windowStyle", 0) & 0x4                  # LVS_SINGLESEL
	elif "listbox" in name:
		count = watchdog.cancellableSendMessage(hwnd, 0x0190, 0, 0)            # LB_GETSELCOUNT
		if count > 0x7FFFFFFF:
			count = -1                                    # LB_ERR: only one item can be selected in this list
		multiple = count >= 0
		return ITEMS, max(0, count), multiple, ("listbox", hwnd)
	else:
		return None
	return ITEMS, max(0, count), multiple, ("listview", hwnd)


def _uiaItems(focus):
	if getattr(focus, "UIAElement", None) is None:
		return None
	import UIAHandler
	pattern = getattr(focus, "UIASelectionItemPattern", None)
	element = pattern.currentSelectionContainer if pattern else None
	if not element:
		element = focus.UIAElement                        # the focus can be on the list itself
	unknown = element.GetCurrentPattern(UIAHandler.UIA_SelectionPatternId)
	if not unknown:
		return None
	selection = unknown.QueryInterface(UIAHandler.IUIAutomationSelectionPattern)
	try:
		# Windows 10 and later: the number alone, without the items
		count = element.GetCurrentPattern(UIAHandler.UIA_SelectionPattern2Id).QueryInterface(
			UIAHandler.IUIAutomationSelectionPattern2).currentItemCount
	except Exception:
		count = selection.GetCurrentSelection().length
	return _kind(focus), count, bool(selection.currentCanSelectMultiple), ("uia", tuple(element.GetRuntimeId()))


def _otherItems(focus):
	container = getattr(focus, "selectionContainer", None) or getattr(focus, "parent", None)
	for obj in (container, focus):
		if obj is None or not hasattr(obj, "getSelectedItemsCount"):
			continue
		count = obj.getSelectedItemsCount(MAX_ITEMS)
		if count < 1:
			continue
		if count > MAX_ITEMS:
			return None
		import controlTypes
		multiple = controlTypes.State.MULTISELECTABLE in (getattr(obj, "states", None) or ())
		return _kind(focus), count, multiple, ("object", getattr(obj, "windowHandle", None), getattr(obj, "IAccessibleChildID", None))
	return None
