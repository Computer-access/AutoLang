# Copyright (C) 2026 Dr. Narayan B Raikar
# This file is covered by the GNU General Public License.
# See the file COPYING.txt for more details.

"""Says "Copied", "Cut", "Pasted", "Undo" or "Redo" after Control+C, Control+X, Control+V, Control+Z, Control+Y and
Control+Shift+Z, when "Announce copy, cut, paste, undo and redo" is checked in the AutoLang settings.

The keys are not taken over: they go to the program exactly as before. AutoLang only listens to them through NVDA's
inputCore.decide_executeGesture, which always answers "yes, run it". That function is called in NVDA's keyboard
thread, so it only looks at the key and leaves the speaking to the main thread.
The keys are recognized by their virtual key codes, so they work with any keyboard layout (Kannada, Hindi...).
"""

import time
import weakref

import addonHandler
from logHandler import log

addonHandler.initTranslation()

VK_SHIFT, VK_CONTROL, VK_MENU = 0x10, 0x11, 0x12
# NVDA's keyboardHandler names the Windows keys "windows" in generalizedModifiers; 0x5B/0x5C are the left/right keys
VK_WIN = "windows"
VK_LWIN, VK_RWIN = 0x5B, 0x5C
VK_C, VK_V, VK_X, VK_Y, VK_Z = 0x43, 0x56, 0x58, 0x59, 0x5A

COPY, CUT, PASTE, UNDO, REDO = "copy", "cut", "paste", "undo", "redo"
# The same message is not repeated when a key is held down or pressed again this quickly
REPEAT_GAP = 0.25  # seconds
# Wait a little, so that the program has done the action and NVDA's own speech about it comes first
DELAY = 120  # milliseconds

_driverRef = None
_registered = False
_last = (None, 0.0)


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
		# Translators: Spoken after Control+C when AutoLang announces copy and paste
		COPY: _("Copied"),
		# Translators: Spoken after Control+X when AutoLang announces copy and paste
		CUT: _("Cut"),
		# Translators: Spoken after Control+V when AutoLang announces copy and paste
		PASTE: _("Pasted"),
		# Translators: Spoken after Control+Z when AutoLang announces copy and paste
		UNDO: _("Undo"),
		# Translators: Spoken after Control+Y or Control+Shift+Z when AutoLang announces copy and paste
		REDO: _("Redo"),
	}.get(action)


def register(driver):
	"""Starts listening to the keys for this driver (main thread)"""
	global _driverRef, _registered
	_driverRef = weakref.ref(driver)
	if _registered:
		return
	try:
		import inputCore
		inputCore.decide_executeGesture.register(_decide)
		_registered = True
	except Exception:
		log.error("AutoLang: unable to listen to the copy and paste keys", exc_info=True)


def unregister():
	global _driverRef, _registered
	_driverRef = None
	if not _registered:
		return
	try:
		import inputCore
		inputCore.decide_executeGesture.unregister(_decide)
	except Exception:
		log.debugWarning("AutoLang: unable to stop listening to the copy and paste keys", exc_info=True)
	_registered = False


def _gestureAction(gesture):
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
	return actionFor(vkCode, [vk for vk, ext in modifiers])


def _decide(gesture=None, **kwargs):
	"""Called in NVDA's keyboard thread for every key. Must be quick and must always return True"""
	try:
		driver = _driverRef() if _driverRef is not None else None
		if driver is None or getattr(driver, "_terminated", True) or not getattr(driver, "announceEdits", False):
			return True
		action = _gestureAction(gesture)
		if action is None:
			return True
		import inputCore
		if getattr(inputCore.manager, "isInputHelpActive", False):
			return True
		import wx
		wx.CallAfter(_announceLater, action)
	except Exception:
		log.debugWarning("AutoLang: unable to check a key for copy and paste", exc_info=True)
	return True


def _announceLater(action):
	import wx
	wx.CallLater(DELAY, _announce, action)


def _announce(action):
	global _last
	try:
		driver = _driverRef() if _driverRef is not None else None
		if driver is None or getattr(driver, "_terminated", True) or not getattr(driver, "announceEdits", False):
			return
		import api
		focus = api.getFocusObject()
		if focus is not None and getattr(focus, "sleepMode", False):
			return                                    # NVDA is asleep in this program
		now = time.monotonic()
		if _last[0] == action and now - _last[1] < REPEAT_GAP:
			return
		_last = (action, now)
		text = message(action)
		if text:
			import ui
			ui.message(text)
	except Exception:
		log.debugWarning("AutoLang: unable to announce copy or paste", exc_info=True)
