# Copyright (C) 2026 Dr. Narayan B Raikar
# This file is covered by the GNU General Public License.
# See the file COPYING.txt for more details.

"""Says what Control+C, Control+X and Control+V really did: "Copied selected text", "Cut selected text", "Pasted" - or
"No text selected", "Not cut", "Not pasted" - and "Undo" or "Redo" after Control+Z, Control+Y and Control+Shift+Z, when
"Announce copy, cut, paste, undo and redo" is checked in the AutoLang settings.

Control+C and Control+X: Windows counts every change of the clipboard (GetClipboardSequenceNumber). The number is noted
when the key is pressed, before the program gets it. If it changes, something was copied; the formats on the clipboard
tell whether it is text, files or something else. If it does not change, nothing was copied.

Control+V: the caret and its line (or the list of files) are read when the Control key goes down and again after the
key; see focusState. If nothing changed, nothing was pasted. Where a program does not tell, only "Paste" is said.

The clipboard itself is not read, except for the number of files, and for the end of the text when a paste cannot be
recognized in another way.

The keys are not taken over: they go to the program exactly as before. AutoLang only listens to them through NVDA's
inputCore.decide_executeGesture, which always answers "yes, run it". That function is called in NVDA's keyboard
thread, so it only looks at the key and leaves the speaking to the main thread.
The keys are recognized by their virtual key codes, so they work with any keyboard layout (Kannada, Hindi...).
"""

import ctypes
import time
import weakref

import addonHandler
from logHandler import log

from . import focusState, selectionAnnouncements

addonHandler.initTranslation()

VK_SHIFT, VK_CONTROL, VK_MENU = 0x10, 0x11, 0x12
# NVDA's keyboardHandler names the Windows keys "windows" in generalizedModifiers; 0x5B/0x5C are the left/right keys
VK_WIN = "windows"
VK_LWIN, VK_RWIN = 0x5B, 0x5C
VK_CONTROLS = (VK_CONTROL, 0xA2, 0xA3)
VK_C, VK_V, VK_X, VK_Y, VK_Z = 0x43, 0x56, 0x58, 0x59, 0x5A

COPY, CUT, PASTE, UNDO, REDO = "copy", "cut", "paste", "undo", "redo"
# The same message is not repeated when a key is held down or pressed again this quickly
REPEAT_GAP = 0.25  # seconds
# Wait a little, so that the program has done the action and NVDA's own speech about it comes first
DELAY = 120  # milliseconds
# Control+C and Control+X: how often the clipboard is looked at, and how long to wait for the program to copy, in seconds: when
# nothing is selected; when NVDA cannot read the selection; when something is selected
COPY_POLL = 50  # milliseconds
COPY_WAIT = {False: 0.25, None: 0.7, True: 1.5}
# Control+X: how long the text may stay selected after it is on the clipboard. If it stays, it was only copied
CUT_WAIT = 0.5
# Control+V: how long to wait for the program to paste, in seconds
PASTE_WAIT = {focusState.TEXT: 1.2, focusState.FILES: 3.0, focusState.NOWHERE: 0.5, focusState.UNKNOWN: 0.6}
# Repeated presses of the Control key held down come quicker than this
KEY_REPEAT = 0.6  # seconds
CF_TEXT, CF_UNICODETEXT, CF_HDROP = 1, 13, 15

_driverRef = None
_registered = False
_last = (None, 0.0)
_copyToken = 0
_before = None                  # focusState.State when the Control key went down
_controlTime = 0.0
_originalBrowseCopy = None      # (class, original function, replacement)


def actionFor(vkCode, modifierVks):
	"""The action of a key press, or None. modifierVks: the virtual key codes of the modifiers held, with left and
	right already made one (VK_CONTROL, VK_SHIFT...). Alt, Windows or the NVDA key held = no action"""
	mods = set(modifierVks)
	if VK_CONTROL not in mods or mods & {VK_MENU, VK_WIN, VK_LWIN, VK_RWIN}:
		return None
	shift = VK_SHIFT in mods
	if mods - {VK_CONTROL, VK_SHIFT}:
		return None
	if vkCode == VK_Z:
		return REDO if shift else UNDO
	if shift:
		return None
	return {VK_C: COPY, VK_X: CUT, VK_V: PASTE, VK_Y: REDO}.get(vkCode)


def message(action):
	return {
		# Translators: Spoken after Control+C when something was copied and nothing more is known about it
		COPY: _("Copied"),
		# Translators: Spoken after Control+X when something was cut and nothing more is known about it
		CUT: _("Cut"),
		# Translators: Spoken after Control+V when something was pasted
		PASTE: _("Pasted"),
		# Translators: Spoken after Control+Z when AutoLang announces copy and paste
		UNDO: _("Undo"),
		# Translators: Spoken after Control+Y or Control+Shift+Z when AutoLang announces copy and paste
		REDO: _("Redo"),
	}.get(action)


def copyMessage(changed, selected, isText=False, files=0):
	"""What is said after Control+C.
	changed: whether the clipboard changed (None: Windows does not tell). selected: whether text is selected (None: it
	cannot be read). isText, files: what is on the clipboard now"""
	if changed:
		if files == 1:
			# Translators: Spoken after Control+C when one file or folder was copied
			return _("Copied 1 selected item")
		if files:
			# Translators: Spoken after Control+C when files or folders were copied. {count} is their number
			return _("Copied {count} selected items").format(count=files)
		if not isText:
			# Translators: Spoken after Control+C when a picture, a shape or another thing without text was copied
			return _("Copied selected object")
		if selected is False:
			# Nothing is selected, yet the program copied something (some editors copy the whole line)
			return message(COPY)
		# Translators: Spoken after Control+C when text was copied
		return _("Copied selected text")
	if selected:
		# Translators: Spoken after Control+C when text is selected but the program did not copy it (a password...)
		return _("Not copied")
	if changed is None and selected is None:
		return message(COPY)
	# Translators: Spoken after Control+C when nothing was copied because nothing is selected
	return _("No text selected")


def cutMessage(changed, selected, isText=False, files=0, stays=False):
	"""What is said after Control+X; see copyMessage. stays: the text is still there, so it was only copied"""
	if changed and stays:
		return copyMessage(changed, selected, isText, files)
	if changed:
		if files == 1:
			# Translators: Spoken after Control+X when one file or folder was cut
			return _("Cut 1 selected item")
		if files:
			# Translators: Spoken after Control+X when files or folders were cut. {count} is their number
			return _("Cut {count} selected items").format(count=files)
		if not isText:
			# Translators: Spoken after Control+X when a picture, a shape or another thing without text was cut
			return _("Cut selected object")
		if selected is False:
			return message(CUT)                       # some editors cut the whole line
		# Translators: Spoken after Control+X when text was cut
		return _("Cut selected text")
	if selected:
		# Translators: Spoken after Control+X when text is selected but the program did not cut it (a password...)
		return _("Not cut")
	if changed is None and selected is None:
		return message(CUT)
	return _("No text selected")


def pasteMessage(changed, kind, isEmpty=False, files=0):
	"""What is said after Control+V.
	changed: whether something changed at the focus (None: it cannot be told). kind: the kind of the focus, see
	focusState. isEmpty: nothing is on the clipboard. files: the number of files on it"""
	if changed:
		if kind == focusState.FILES and files == 1:
			# Translators: Spoken after Control+V when one file or folder was pasted
			return _("Pasted 1 item")
		if kind == focusState.FILES and files > 1:
			# Translators: Spoken after Control+V when files or folders were pasted. {count} is their number
			return _("Pasted {count} items").format(count=files)
		return message(PASTE)
	if kind == focusState.UNKNOWN or (changed is None and kind != focusState.NOWHERE):
		# Translators: Spoken after Control+V when the program does not tell whether something was pasted: only the
		# name of the command, like "Undo"
		return _("Paste")
	if isEmpty:
		# Translators: Spoken after Control+V when the clipboard is empty
		return _("Nothing to paste")
	# Translators: Spoken after Control+V when the program did not paste (a text that cannot be changed, a button...)
	return _("Not pasted")


# ----------------------------------------------------------------------
# The clipboard
# ----------------------------------------------------------------------

def _clipboardNumber():
	"""Changes whenever the clipboard changes. 0 if Windows does not allow it (secure screens). Very quick"""
	try:
		return ctypes.windll.user32.GetClipboardSequenceNumber()
	except Exception:
		return 0


def _clipboardContent():
	"""(whether there is text, number of files) on the clipboard; number -1: files, but they cannot be counted now"""
	user32 = ctypes.windll.user32
	isText = bool(user32.IsClipboardFormatAvailable(CF_UNICODETEXT) or user32.IsClipboardFormatAvailable(CF_TEXT))
	if not user32.IsClipboardFormatAvailable(CF_HDROP):
		return isText, 0
	try:
		import gui
		import winUser
		with winUser.openClipboard(gui.mainFrame.Handle):
			getData = ctypes.WinDLL("user32").GetClipboardData
			getData.restype = ctypes.c_void_p
			getData.argtypes = (ctypes.c_uint,)
			query = ctypes.WinDLL("shell32").DragQueryFileW
			query.restype = ctypes.c_uint
			query.argtypes = (ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint)
			handle = getData(CF_HDROP)
			return isText, query(handle, 0xFFFFFFFF, None, 0) if handle else -1
	except Exception:
		log.debugWarning("AutoLang: unable to count the copied files", exc_info=True)
		return isText, -1


def _isClipboardEmpty():
	try:
		return ctypes.windll.user32.CountClipboardFormats() == 0
	except Exception:
		return False


def _isTextSelected(focus):
	"""True or False; None if this program does not tell"""
	try:
		if not selectionAnnouncements.isTextFocus(focus):
			return None
		import textInfos
		return not focus.makeTextInfo(textInfos.POSITION_SELECTION).isCollapsed
	except Exception:
		return None


# ----------------------------------------------------------------------
# Browse mode: NVDA itself copies the selected text of a web page. It would say "No selection" or "Copied to clipboard"
# ----------------------------------------------------------------------

def _installBrowseCopy():
	global _originalBrowseCopy
	if _originalBrowseCopy is not None:
		return
	import functools
	import cursorManager
	cls = cursorManager.CursorManager
	original = cls.__dict__["script_copyToClipboard"]

	@functools.wraps(original)
	def script_copyToClipboard(self, gesture):
		if _enabledDriver() is None or getattr(self, "_nativeAppSelectionMode", False):
			return original(self, gesture)
		import textInfos
		import ui
		info = self.makeTextInfo(textInfos.POSITION_SELECTION)
		if info.isCollapsed:
			ui.message(copyMessage(False, False))
		elif info.copyToClipboard(notify=False):
			ui.message(copyMessage(True, True, isText=True))
		else:
			ui.message(copyMessage(False, True))

	cls.script_copyToClipboard = script_copyToClipboard
	_originalBrowseCopy = (cls, original, script_copyToClipboard)


def _removeBrowseCopy():
	global _originalBrowseCopy
	if _originalBrowseCopy is None:
		return
	cls, original, replacement = _originalBrowseCopy
	if cls.__dict__.get("script_copyToClipboard") is replacement:
		cls.script_copyToClipboard = original
	_originalBrowseCopy = None


# ----------------------------------------------------------------------
# The keys
# ----------------------------------------------------------------------

def _enabledDriver():
	"""The driver, if the announcements are on"""
	driver = _driverRef() if _driverRef is not None else None
	if driver is None or getattr(driver, "_terminated", True) or not getattr(driver, "announceEdits", False):
		return None
	return driver


def register(driver):
	"""Starts listening to the keys for this driver (main thread)"""
	global _driverRef, _registered
	_driverRef = weakref.ref(driver)
	if _registered:
		return
	try:
		_installBrowseCopy()
	except Exception:
		log.error("AutoLang: unable to announce the copying of web pages", exc_info=True)
	try:
		import inputCore
		inputCore.decide_executeGesture.register(_decide)
		_registered = True
	except Exception:
		log.error("AutoLang: unable to listen to the copy and paste keys", exc_info=True)


def unregister():
	global _driverRef, _registered, _before, _copyToken
	_driverRef = None
	_before = None
	_copyToken += 1
	_removeBrowseCopy()
	if not _registered:
		return
	try:
		import inputCore
		inputCore.decide_executeGesture.unregister(_decide)
	except Exception:
		log.debugWarning("AutoLang: unable to stop listening to the copy and paste keys", exc_info=True)
	_registered = False


def _gestureKey(gesture):
	"""(virtual key code, set of the modifiers' virtual key codes) of a key of the keyboard that is no NVDA command"""
	vkCode = getattr(gesture, "vkCode", None)
	modifiers = getattr(gesture, "generalizedModifiers", None)
	if vkCode is None or modifiers is None:
		return None                                   # not a key of the keyboard
	if getattr(gesture, "isNVDAModifierKey", False):
		return None
	try:
		import keyboardHandler
		if any(keyboardHandler.isNVDAModifierKey(vk, ext) for vk, ext in modifiers):
			return None                               # an NVDA command (NVDA+Control+...)
	except Exception:
		pass
	return vkCode, {vk for vk, ext in modifiers}


def _decide(gesture=None, **kwargs):
	"""Called in NVDA's keyboard thread for every key. Must be quick and must always return True"""
	try:
		driver = _driverRef() if _driverRef is not None else None
		if driver is None or getattr(driver, "_terminated", True):
			return True
		key = _gestureKey(gesture)
		if key is None:
			return True
		if key[0] in VK_CONTROLS:
			_controlPressed(driver)
			return True
		_forgetControl()
		action = actionFor(*key) if getattr(driver, "announceEdits", False) else None
		selects = getattr(driver, "announceSelection", False) and selectionAnnouncements.isSelectionKey(*key)
		if action is None and not selects:
			return True
		import inputCore
		if getattr(inputCore.manager, "isInputHelpActive", False):
			return True
		import wx
		if selects:
			wx.CallAfter(selectionAnnouncements.keyPressed, key[0], not key[1])
		elif action in (COPY, CUT):
			wx.CallAfter(_startCopy, _clipboardNumber(), time.monotonic(), action)
		elif action == PASTE:
			wx.CallAfter(_startPaste, _clipboardNumber(), time.monotonic())
		else:
			wx.CallAfter(_announceLater, action)
	except Exception:
		log.debugWarning("AutoLang: unable to check a key for copy and paste", exc_info=True)
	return True


def _controlPressed(driver):
	"""Keyboard thread: the Control key went down. X or V may follow, so the focus is looked at now"""
	global _controlTime
	now = time.monotonic()
	repeated, _controlTime = now - _controlTime < KEY_REPEAT, now
	if not repeated and getattr(driver, "announceEdits", False):
		import wx
		wx.CallAfter(_noteFocus)


def _forgetControl():
	global _controlTime
	_controlTime = 0.0


def _noteFocus():
	global _before
	_before = None
	try:
		if _enabledDriver() is not None:
			_before = focusState.read()
	except Exception:
		log.debugWarning("AutoLang: unable to look at the focus", exc_info=True)


def _announceLater(action):
	import wx
	wx.CallLater(DELAY, _announce, action)


def _announce(action, text=None):
	global _last
	try:
		if _enabledDriver() is None:
			return
		import api
		focus = api.getFocusObject()
		if focus is not None and getattr(focus, "sleepMode", False):
			return                                    # NVDA is asleep in this program
		now = time.monotonic()
		if _last[0] == action and now - _last[1] < REPEAT_GAP:
			return
		_last = (action, now)
		text = text or message(action)
		if text:
			import ui
			ui.message(text)
	except Exception:
		log.debugWarning("AutoLang: unable to announce copy or paste", exc_info=True)


# ----------------------------------------------------------------------
# Control+C and Control+X
# ----------------------------------------------------------------------

class _Copy:
	"""One press of Control+C or Control+X"""

	def __init__(self, action, token, number, pressed, selected):
		self.action = action
		self.token = token
		self.number = number          # the number of the clipboard when the key was pressed
		self.seen = number            # the number when it was looked at last
		self.pressed = pressed
		self.selected = selected      # whether text was selected; None: not known
		self.before = None            # Control+X: the focusState.State before the key

	def say(self, *args, **kwargs):
		_announce(self.action, (cutMessage if self.action == CUT else copyMessage)(*args, **kwargs))


def _startCopy(number, pressed, action=COPY):
	global _copyToken
	try:
		if _enabledDriver() is None:
			return
		import api
		focus = api.getFocusObject()
		if focus is None:
			return
		if action == COPY and selectionAnnouncements.browseDocument(focus) is not None:
			return                                    # in browse mode NVDA copies: see script_copyToClipboard above
		_copyToken += 1
		if action == COPY:
			copy = _Copy(action, _copyToken, number, pressed, _isTextSelected(focus))
		else:
			before = _stateBefore(pressed)
			selected = before.selected if before is not None else None
			if selected is False and before.time > pressed and _clipboardNumber() != number:
				selected = None                       # read too late: the text was already cut
			copy = _Copy(action, _copyToken, number, pressed, selected)
			copy.before = before
		import wx
		wx.CallLater(COPY_POLL, _checkCopy, copy)
	except Exception:
		log.debugWarning("AutoLang: unable to follow a copy", exc_info=True)


def _stateBefore(pressed):
	"""The state of the focus before the key; if it was not read when the Control key went down, the state now"""
	global _before
	before, _before = _before, None
	if before is not None:
		import api
		if before.focus is api.getFocusObject():
			return before
	return focusState.read()


def _checkCopy(copy):
	"""Looks at the clipboard until it is known what the key did"""
	if copy.token != _copyToken:
		return                                        # one of the keys was pressed again
	try:
		number = _clipboardNumber()
		if number != copy.number:
			if number != copy.seen:
				# a program puts several formats on the clipboard one after the other: wait until it is done
				copy.seen = number
			else:
				stays = copy.action == CUT and _staysSelected(copy)
				if not stays or time.monotonic() - copy.pressed >= CUT_WAIT:
					isText, files = _clipboardContent()
					if files < 0:
						files, isText = 0, False
					copy.say(True, copy.selected, isText, files, **({"stays": True} if stays else {}))
					return
		elif time.monotonic() - copy.pressed >= COPY_WAIT[copy.selected]:
			copy.say(None if number == 0 else False, copy.selected)
			return
		import wx
		wx.CallLater(COPY_POLL, _checkCopy, copy)
	except Exception:
		log.debugWarning("AutoLang: unable to tell what was copied", exc_info=True)


def _staysSelected(copy):
	"""Control+X: whether the text is there and selected as before"""
	if not copy.selected or copy.before is None or copy.before.kind != focusState.TEXT:
		return False
	now = focusState.read()
	return now is not None and bool(now.selected) and now.differs(copy.before) is False


# ----------------------------------------------------------------------
# Control+V
# ----------------------------------------------------------------------

class _Paste:
	"""One press of Control+V"""

	def __init__(self, token, number, pressed, before):
		import winUser
		self.token = token
		self.number = number
		self.pressed = pressed
		self.before = before
		self.window = winUser.getForegroundWindow()
		self.isEmpty = _isClipboardEmpty()
		self.isText, self.files = _clipboardContent()


def _startPaste(number, pressed):
	global _copyToken
	try:
		if _enabledDriver() is None:
			return
		before = _stateBefore(pressed)
		if before is None:
			return
		_copyToken += 1
		import wx
		wx.CallLater(DELAY, _checkPaste, _Paste(_copyToken, number, pressed, before))
	except Exception:
		log.debugWarning("AutoLang: unable to follow a paste", exc_info=True)


def _checkPaste(paste):
	"""Looks at the focus until something has changed there"""
	global _before
	if paste.token != _copyToken:
		return                                        # one of the keys was pressed again
	try:
		import winUser
		if winUser.getForegroundWindow() != paste.window:
			return                                    # the program asks something (replace the file?): NVDA reads that
		before = paste.before
		now = focusState.read()
		if now is None:
			return
		changed = now.differs(before)
		if not changed and before.kind == focusState.FILES and paste.files and _clipboardNumber() != paste.number:
			changed = True                            # files that were cut leave the clipboard when they are pasted
		if not changed and time.monotonic() - paste.pressed < PASTE_WAIT[before.kind]:
			import wx
			wx.CallLater(COPY_POLL, _checkPaste, paste)
			return
		if not changed and before.kind == focusState.TEXT and not before.readOnly:
			changed = _isPastedText(paste, now)
		_before = now                                 # Control may still be held down for the next key
		_announce(PASTE, pasteMessage(changed, before.kind, paste.isEmpty, paste.files))
	except Exception:
		log.debugWarning("AutoLang: unable to tell what was pasted", exc_info=True)


def _isPastedText(paste, now):
	"""The text looks the same as before the key. Was something pasted all the same? True, False or None (not known)"""
	if paste.isEmpty:
		return False
	late = paste.before.time > paste.pressed          # perhaps the state "before" was read after the paste
	if not paste.isText:
		return None if late else False
	if now.empty:
		return None                                   # some programs show NVDA an empty text whatever is in it
	import api
	text = api.getClipData()
	# a text with a line end at its end leaves the caret on a line that looks like the one before
	if (late or now.lineStart or text.endswith("\n")) and focusState.followsText(now.focus, text):
		return True
	return False
