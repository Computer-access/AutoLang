# Copyright (C) 2026 Dr. Narayan B Raikar
# This file is covered by the GNU General Public License.
# See the file COPYING.txt for more details.

"""AutoLang commands and the automatic update check.

A synthesizer cannot have keyboard commands of its own, so they live here. All of them are in NVDA's Input gestures
window, category "AutoLang", without a key: the user chooses the keys there. The commands that need AutoLang say so
when another synthesizer is in use.
"""

import wx
import ui
import addonHandler
import globalPluginHandler
import globalVars
from scriptHandler import script
from logHandler import log

addonHandler.initTranslation()

# The automatic update check waits a little after NVDA starts, so that it never slows the start
UPDATE_CHECK_DELAY = 20000  # milliseconds

# Translators: The category of the AutoLang commands in NVDA's Input gestures window
CATEGORY = _("AutoLang")


def _modules():
	"""The settings window and update modules of the synthesizer part of this add-on"""
	from synthDrivers.AutoLang import settingsUi, autoUpdate
	return settingsUi, autoUpdate


def _driverOrMessage():
	try:
		settingsUi, autoUpdate = _modules()
		driver = settingsUi.getActiveDriver()
	except Exception:
		log.error("AutoLang: unable to reach the synthesizer", exc_info=True)
		driver = None
	if driver is None:
		# Translators: Spoken when an AutoLang command is used while another synthesizer is in use
		ui.message(_("AutoLang is not the current synthesizer. Choose it with NVDA+Control+S."))
	return driver


def _reviewLine():
	"""the text of the line at the review cursor ("" if there is none)"""
	try:
		import api
		import textInfos
		info = api.getReviewPosition().copy()
		info.expand(textInfos.UNIT_LINE)
		return info.text or ""
	except Exception:
		log.debugWarning("AutoLang: unable to read the line at the review cursor", exc_info=True)
		return ""


class GlobalPlugin(globalPluginHandler.GlobalPlugin):

	def __init__(self, *args, **kwargs):
		super().__init__(*args, **kwargs)
		self._timer = None
		if getattr(globalVars.appArgs, "secure", False):
			return
		try:
			self._timer = wx.CallLater(UPDATE_CHECK_DELAY, self._checkUpdates)
		except Exception:
			log.debugWarning("AutoLang: unable to plan the update check", exc_info=True)

	def _checkUpdates(self):
		self._timer = None
		try:
			settingsUi, autoUpdate = _modules()
			autoUpdate.checkAutomatically()
		except Exception:
			log.error("AutoLang: the automatic update check could not start", exc_info=True)

	def terminate(self):
		if self._timer is not None:
			try:
				self._timer.Stop()
			except Exception:
				pass
			self._timer = None
		super().terminate()

	@script(
		# Translators: Description of a command in the Input gestures window
		description=_("Opens the AutoLang settings window"),
		category=CATEGORY,
	)
	def script_openSettings(self, gesture):
		if _driverOrMessage() is None:
			return
		settingsUi, autoUpdate = _modules()
		wx.CallAfter(settingsUi.openSettings)

	@script(
		# Translators: Description of a command in the Input gestures window
		description=_("Switches automatic language detection on or off"),
		category=CATEGORY,
	)
	def script_toggleDetection(self, gesture):
		driver = _driverOrMessage()
		if driver is None:
			return
		enabled = not driver.useUnicodeLanguageDetection
		driver.setAutomaticDetection(enabled)
		if enabled:
			# Translators: Spoken when automatic language detection is switched on
			ui.message(_("Automatic language switching on"))
		else:
			# Translators: Spoken when automatic language detection is switched off
			ui.message(_("Automatic language switching off. Everything is read in {language}.").format(language=driver.getLanguageName(driver.voice)))

	@script(
		# Translators: Description of a command in the Input gestures window
		description=_("Changes the default language to the next language that you have set up"),
		category=CATEGORY,
	)
	def script_nextDefaultLanguage(self, gesture):
		driver = _driverOrMessage()
		if driver is None:
			return
		languages = driver.getSetUpLanguages()
		if len(languages) < 2:
			# Translators: Spoken when there is no other language to switch to
			ui.message(_("Only one language is set up. Set up more languages in the AutoLang settings."))
			return
		current = driver.voice
		index = languages.index(current) if current in languages else -1
		lang = languages[(index + 1) % len(languages)]
		driver.setDefaultLanguage(lang)
		# Translators: Spoken after the default language was changed. {language} is its name
		ui.message(_("Default language: {language}").format(language=driver.getLanguageName(lang)))

	@script(
		# Translators: Description of a command in the Input gestures window
		description=_("Tells the default language, whether automatic language switching is on, and the languages that are set up"),
		category=CATEGORY,
	)
	def script_reportStatus(self, gesture):
		driver = _driverOrMessage()
		if driver is None:
			return
		switching = _("on") if driver.useUnicodeLanguageDetection else _("off")
		others = [lang for lang in driver.getSetUpLanguages() if lang != driver.voice]
		parts = [
			# Translators: Part of the AutoLang status. {language} is the default language, {synth} its synthesizer
			_("Default language {language} with {synth}").format(
				language=driver.getLanguageName(driver.voice), synth=driver.getSynthDisplayName(driver.getSynthName(driver.voice)),
			),
			# Translators: Part of the AutoLang status. {state} is "on" or "off"
			_("automatic switching {state}").format(state=switching),
		]
		grouping = dict(driver.getGroupingChoices()).get(driver.numberGrouping, "")
		numberIn = dict(driver.getNumberChoices()).get(driver.numberMode, "")
		# Translators: Part of the AutoLang status. {how}: the number reading style; {where}: the language for numbers
		parts.append(_("numbers: {how}; language: {where}").format(how=grouping, where=numberIn))
		if getattr(driver, "longNumbers", False):
			# Translators: Part of the AutoLang status. {digits} is a number such as 6
			parts.append(_("long numbers ({digits} or more digits) read digit by digit").format(digits=driver.longNumberDigits))
		if driver.languageLevelsActive():
			# Translators: Part of the AutoLang status
			parts.append(_("punctuation level of each language"))
		else:
			# Translators: Part of the AutoLang status
			parts.append(_("NVDA's punctuation level for every language"))
		if others:
			# Translators: Part of the AutoLang status, followed by the list of the languages that are set up
			parts.append(_("also set up: {languages}").format(languages=", ".join(
				f"{driver.getLanguageName(lang)} ({driver.getSynthDisplayName(driver.getSynthName(lang))})" for lang in others
			)))
		ui.message(". ".join(parts))

	@script(
		# Translators: Description of a command in the Input gestures window
		description=_("Tells the languages of the current line (at the review cursor) as AutoLang reads them"),
		category=CATEGORY,
	)
	def script_reportLineLanguages(self, gesture):
		driver = _driverOrMessage()
		if driver is None:
			return
		text = _reviewLine()
		if not text.strip():
			# Translators: Spoken when the line is empty
			ui.message(_("Blank line"))
			return
		names = [driver.getLanguageName(lang) for lang in driver.textLanguages(text)]
		# Translators: Spoken by the command that tells the languages of the line. {languages} is a list of names
		ui.message(_("This line is read in: {languages}").format(languages=", ".join(names)))

	@script(
		# Translators: Description of a command in the Input gestures window
		description=_("Changes the number reading style: whole number, single digits, groups of two or three digits"),
		category=CATEGORY,
	)
	def script_nextNumberGrouping(self, gesture):
		driver = _driverOrMessage()
		if driver is None:
			return
		choices = driver.getGroupingChoices()
		ids = [id for id, name in choices]
		current = ids.index(driver.numberGrouping) if driver.numberGrouping in ids else 0
		new, name = choices[(current + 1) % len(choices)]
		driver.setNumberGrouping(new)
		try:
			driver.saveSettings()
		except Exception:
			log.debugWarning("AutoLang: unable to save the number setting", exc_info=True)
		# Translators: Spoken after the number reading style was changed. {how} is e.g. "Single digits (1 2 3 4 5)"
		ui.message(_("Numbers: {how}").format(how=name))

	@script(
		# Translators: Description of a command in the Input gestures window
		description=_("Turns digit-by-digit reading of long numbers (such as account and mobile numbers) on or off"),
		category=CATEGORY,
	)
	def script_toggleLongNumbers(self, gesture):
		driver = _driverOrMessage()
		if driver is None:
			return
		driver.longNumbers = not driver.longNumbers
		try:
			driver.saveSettings()
		except Exception:
			log.debugWarning("AutoLang: unable to save the number setting", exc_info=True)
		if driver.longNumbers:
			# Translators: Spoken by the command. {digits} is a number such as 6
			ui.message(_("Long numbers read digit by digit ({digits} or more digits)").format(digits=driver.longNumberDigits))
		else:
			# Translators: Spoken by the command
			ui.message(_("Long numbers read as whole numbers"))

	@script(
		# Translators: Description of a command in the Input gestures window
		description=_("Turns the announcement of copy, cut, paste, undo and redo on or off"),
		category=CATEGORY,
	)
	def script_toggleEditAnnouncements(self, gesture):
		driver = _driverOrMessage()
		if driver is None:
			return
		driver.announceEdits = not getattr(driver, "announceEdits", True)
		try:
			driver.saveSettings()
		except Exception:
			log.debugWarning("AutoLang: unable to save the announcement setting", exc_info=True)
		if driver.announceEdits:
			# Translators: Spoken by the command that turns the announcement of copy and paste on
			ui.message(_("Copy, cut, paste, undo and redo announced"))
		else:
			# Translators: Spoken by the command that turns the announcement of copy and paste off
			ui.message(_("Copy, cut, paste, undo and redo not announced"))

	@script(
		# Translators: Description of a command in the Input gestures window
		description=_("Turns the announcement of how much is selected (characters, items, objects) on or off"),
		category=CATEGORY,
	)
	def script_toggleSelectionAnnouncements(self, gesture):
		driver = _driverOrMessage()
		if driver is None:
			return
		driver.announceSelection = not getattr(driver, "announceSelection", True)
		try:
			driver.saveSettings()
		except Exception:
			log.debugWarning("AutoLang: unable to save the announcement setting", exc_info=True)
		if driver.announceSelection:
			# Translators: Spoken by the command that turns the announcement of the selection on
			ui.message(_("How much is selected is announced"))
		else:
			# Translators: Spoken by the command that turns the announcement of the selection off
			ui.message(_("How much is selected is not announced"))

	@script(
		# Translators: Description of a command in the Input gestures window
		description=_("Checks whether a new version of AutoLang is available"),
		category=CATEGORY,
	)
	def script_checkForUpdates(self, gesture):
		if getattr(globalVars.appArgs, "secure", False):
			return
		try:
			settingsUi, autoUpdate = _modules()
		except Exception:
			log.error("AutoLang: unable to load the update check", exc_info=True)
			return
		wx.CallAfter(autoUpdate.checkNow)
