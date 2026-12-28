# Copyright (C) 2026 Dr. Narayan B Raikar
# This file is covered by the GNU General Public License.
# See the file COPYING.txt for more details.

"""The AutoLang settings window and the two windows that open from it.

While AutoLang is the synthesizer, NVDA's Tools menu has an "AutoLang settings..." item. It opens a window with:
	* Default language
	* Language to set up (a language that is set up also shows its synthesizer)
	* Synthesizer for this language
	* a button for the voice, rate, pitch and other settings of that language (own window, with Test voice and Reset)
	* a button for the additional language script configuration (own window)
	* Read numbers in
	* Read symbols in
	* Check for updates automatically, and a button to check now

Nothing here changes NVDA's own Speech settings panel, so that panel always matches NVDA's own list of settings.
"""

import time
import wx
import gui
import ui
import addonHandler
import synthDriverHandler
from logHandler import log
from gui import guiHelper, nvdaControls
from gui.settingsDialogs import SettingsDialog

from . import autoUpdate

addonHandler.initTranslation()

_driverClass = None
_menuItem = None


def install(driverClass):
	"""Adds "AutoLang settings..." to NVDA's Tools menu"""
	global _driverClass, _menuItem
	_driverClass = driverClass
	if _menuItem is not None:
		return
	toolsMenu = gui.mainFrame.sysTrayIcon.toolsMenu
	_menuItem = toolsMenu.Append(
		wx.ID_ANY,
		# Translators: A menu item of NVDA's Tools menu, and its help text
		_("AutoLang settings..."),
		_("Choose the synthesizer, voice and other settings that AutoLang uses for each language"),
	)
	gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, _onMenu, _menuItem)


def uninstall():
	global _driverClass, _menuItem
	if _menuItem is not None:
		try:
			gui.mainFrame.sysTrayIcon.Unbind(wx.EVT_MENU, source=_menuItem)
			gui.mainFrame.sysTrayIcon.toolsMenu.Remove(_menuItem)
		except Exception:
			log.debugWarning("AutoLang: unable to remove the item of the Tools menu", exc_info=True)
	_menuItem = None
	_driverClass = None


def getActiveDriver():
	"""The AutoLang driver if it is NVDA's synthesizer now, else None"""
	driver = synthDriverHandler.getSynth()
	if driver is not None and getattr(driver, "name", None) == "AutoLang" and hasattr(driver, "getLanguageChoices"):
		return driver
	return None


def openSettings():
	"""Opens the AutoLang settings window. Returns False if AutoLang is not the synthesizer"""
	driver = getActiveDriver()
	if driver is None:
		return False
	gui.mainFrame.popupSettingsDialog(AutoLangSettingsDialog, driver)
	return True


def _onMenu(evt):
	if not openSettings():
		wx.MessageBox(_("AutoLang is not the current synthesizer."), _("AutoLang"), wx.OK | wx.ICON_ERROR, gui.mainFrame)


def _showError(parent, message):
	wx.MessageBox(message, _("AutoLang"), wx.OK | wx.ICON_ERROR, parent)


class _Busy:
	"""Shows the busy cursor while a synthesizer is being started"""

	def __enter__(self):
		try:
			wx.BeginBusyCursor()
			self.active = True
		except Exception:
			self.active = False

	def __exit__(self, *args):
		if self.active:
			try:
				wx.EndBusyCursor()
			except Exception:
				pass


class AutoLangSettingsDialog(SettingsDialog):
	"""The main AutoLang window"""

	# Translators: Title of the main AutoLang window
	title = _("AutoLang settings")

	def __init__(self, parent, driver, **kwargs):
		self.driver = driver
		super().__init__(parent, **kwargs)

	def makeSettings(self, settingsSizer):
		started = time.perf_counter()
		driver = self.driver
		helper = guiHelper.BoxSizerHelper(self, sizer=settingsSizer)
		# the default language is chosen with the check box after the language list (no list of its own)
		self.defaultLang = driver.voice
		# ONE list of all languages: a check box = AutoLang switches to that language automatically; the selected
		# language is the one that the controls below set up
		self.languageIds = driver.orderedLanguages()          # Indian languages first, then English
		self.languageChoice = helper.addLabeledControl(
			# Translators: Label of the list of languages of the AutoLang settings window
			_("&Languages (check the languages to switch to automatically; the selected language is set up below)"),
			nvdaControls.CustomCheckListBox, choices=[],
		)
		self.languageChoice.Bind(wx.EVT_LISTBOX, self.onLanguage)
		self.languageChoice.Bind(wx.EVT_CHECKLISTBOX, self.onLanguageCheck)
		checkButtons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: A button after the list of languages of the AutoLang settings window: checks every language
		self.checkAllButton = checkButtons.addButton(self, label=_("Check &all languages"))
		self.checkAllButton.Bind(wx.EVT_BUTTON, self.onCheckAll)
		# Translators: A button after the list of languages: clears every check box except the default language
		self.clearChecksButton = checkButtons.addButton(self, label=_("Clear all checks e&xcept the default language"))
		self.clearChecksButton.Bind(wx.EVT_BUTTON, self.onClearChecks)
		helper.addItem(checkButtons)
		# Translators: A check box after the list of languages: the language chosen there becomes the default language
		self.defaultCheck = helper.addItem(wx.CheckBox(self, label=_("Set this as the &default language")))
		self.defaultCheck.Bind(wx.EVT_CHECKBOX, self.onDefaultCheck)
		self._fillLanguages(driver.editLang)

		self.synthIds = []
		self.synthChoice = helper.addLabeledControl(_("Synthesizer for this language"), wx.Choice, choices=[])
		self.synthChoice.Bind(wx.EVT_CHOICE, self.onSynth)
		self.synthChoice.Bind(wx.EVT_SET_FOCUS, self.onSynthFocus)
		self._fillSynths()

		self.settingsButton = helper.addItem(wx.Button(self, label=_("Voice, rate, pitch and other settings...")))
		self.settingsButton.Bind(wx.EVT_BUTTON, self.onSettings)
		# Translators: Button of the AutoLang settings window
		self.scriptsButton = helper.addItem(wx.Button(self, label=_("Language d&etection and scripts...")))
		self.scriptsButton.Bind(wx.EVT_BUTTON, self.onScripts)
		# Translators: Button of the AutoLang settings window
		self.numbersButton = helper.addItem(wx.Button(self, label=_("&Number and symbol processing...")))
		self.numbersButton.Bind(wx.EVT_BUTTON, self.onNumbers)
		# Translators: Button of the AutoLang settings window
		self.textRulesButton = helper.addItem(wx.Button(self, label=_("E&mails, currency, units, dates and times...")))
		self.textRulesButton.Bind(wx.EVT_BUTTON, self.onTextRules)

		# Translators: A check box of the AutoLang settings window
		self.announceEditsCheck = helper.addItem(wx.CheckBox(self, label=_(
			"Announce c&opy, cut, paste, undo and redo (Control+C, X, V, Z, Y)")))
		self.announceEditsCheck.SetValue(bool(getattr(driver, "announceEdits", True)))
		# Translators: A check box of the AutoLang settings window
		self.announceSelectionCheck = helper.addItem(wx.CheckBox(self, label=_(
			"Announce ho&w much is selected (characters, items, objects)")))
		self.announceSelectionCheck.SetValue(bool(getattr(driver, "announceSelection", True)))
		# Translators: A check box of the AutoLang settings window
		self.autoUpdateCheck = helper.addItem(wx.CheckBox(self, label=_("Check for &updates automatically when NVDA starts")))
		self.autoUpdateCheck.SetValue(autoUpdate.isAutomaticCheckEnabled())
		# Translators: A button of the AutoLang settings window
		self.updateButton = helper.addItem(wx.Button(self, label=_("&Check for updates now")))
		self.updateButton.Bind(wx.EVT_BUTTON, self.onCheckUpdates)

		# Find out in the background which languages the other synthesizers speak, if that is not known yet
		driver.ensureProbing()
		elapsed = (time.perf_counter() - started) * 1000
		log.debug(f"AutoLang: the settings window was built in {elapsed:.0f} ms")

	def postInit(self):
		self.languageChoice.SetFocus()

	def _fillLanguages(self, select):
		"""all languages; the ones AutoLang switches to are checked (all of them when no choice was made yet)"""
		chosen = self.driver.switchLanguages or set(self.languageIds)
		self.languageChoice.Set([self._label(id) for id in self.languageIds])
		self.languageChoice.SetCheckedItems([i for i, id in enumerate(self.languageIds) if id in chosen or id == self.defaultLang])
		self._select(self.languageChoice, self.languageIds, select if select in self.languageIds else self.defaultLang)
		self.defaultCheck.SetValue(self.language == self.defaultLang)

	def _checkedLanguages(self):
		return {self.languageIds[i] for i in self.languageChoice.GetCheckedItems()}

	def onLanguageCheck(self, evt):
		"""a language was checked or cleared: it is (not) switched to. The lists of the other windows (numbers,
		symbols) show only the checked languages at once"""
		index = evt.GetInt() if hasattr(evt, "GetInt") else -1
		if 0 <= index < len(self.languageIds) and self.languageIds[index] == self.defaultLang and not self.languageChoice.IsChecked(index):
			# the default language is always used
			self.languageChoice.Check(index, True)
			# Translators: Spoken when the user clears the check box of the default language
			ui.message(_("The default language is always used."))
		self.driver.setSwitchLanguages(self._checkedLanguages(), self.defaultLang)

	def onCheckAll(self, evt):
		self.languageChoice.SetCheckedItems(list(range(len(self.languageIds))))
		self.driver.setSwitchLanguages(self._checkedLanguages(), self.defaultLang)
		# Translators: Spoken after the button that checks every language
		ui.message(_("All languages checked"))

	def onClearChecks(self, evt):
		self.languageChoice.SetCheckedItems([self.languageIds.index(self.defaultLang)] if self.defaultLang in self.languageIds else [])
		self.driver.setSwitchLanguages(self._checkedLanguages(), self.defaultLang)
		# Translators: Spoken after the button that clears every check box except the default language
		ui.message(_("Only the default language is checked. Check the other languages that you use."))

	def _label(self, lang):
		label = self.driver.getLanguageLabel(lang)
		if lang == self.defaultLang:
			# Translators: Added to the language that is the default language in the list of languages
			label = _("{language}, default language").format(language=label)
		return label

	def onDefaultCheck(self, evt):
		lang = self.language
		if self.defaultCheck.GetValue():
			old = self.defaultLang
			self.defaultLang = lang                   # the language checked before is not the default any more
			index = self.languageIds.index(lang)
			if not self.languageChoice.IsChecked(index):
				self.languageChoice.Check(index, True)    # the default language is always switched to
			self.driver.setSwitchLanguages(self._checkedLanguages(), self.defaultLang)
			for l in (old, lang):
				self._updateLanguageLabel(l)
		elif lang == self.defaultLang:
			# there is always a default language: it changes only by checking another language
			self.defaultCheck.SetValue(True)
			# Translators: Spoken when the user tries to clear the default language check box
			ui.message(_("This is the default language. To change it, choose another language and check this box."))

	@staticmethod
	def _select(choice, ids, value):
		choice.SetSelection(ids.index(value) if value in ids else 0)

	@property
	def language(self):
		return self.languageIds[max(self.languageChoice.GetSelection(), 0)]

	def _updateLanguageLabel(self, language):
		"""A language that is set up shows its synthesizer in the list. Keep that up to date"""
		try:
			index = self.languageIds.index(language)
			label = self._label(language)
			if self.languageChoice.GetString(index) != label:
				checked = self.languageChoice.IsChecked(index)
				self.languageChoice.SetString(index, label)
				self.languageChoice.Check(index, checked)
		except Exception:
			log.debugWarning("AutoLang: unable to update the name of a language", exc_info=True)

	def _fillSynths(self):
		"""Shows the synthesizers that can speak the chosen language. This only uses what is known, so it is instant"""
		language = self.language
		choices = self.driver.getSynthChoices(language)
		self.synthIds = [id for id, name in choices]
		self.synthChoice.Set([name for id, name in choices])
		current = self.driver.getSynthName(language)
		if current in self.synthIds:
			self.synthChoice.SetSelection(self.synthIds.index(current))

	def onLanguage(self, evt):
		evt.Skip()
		self.driver.setEditLanguage(self.language)
		self.defaultCheck.SetValue(self.language == self.defaultLang)
		self._fillSynths()

	def onSynthFocus(self, evt):
		# The background check may have found more by now
		try:
			shown = [self.synthChoice.GetString(i) for i in range(self.synthChoice.GetCount())]
			if shown != [name for id, name in self.driver.getSynthChoices(self.language)]:
				self._fillSynths()
		finally:
			evt.Skip()

	def onSynth(self, evt):
		evt.Skip()
		selection = self.synthChoice.GetSelection()
		if 0 <= selection < len(self.synthIds):
			self.driver.selectSynth(self.language, self.synthIds[selection])
			self._updateLanguageLabel(self.language)

	def onSettings(self, evt):
		language = self.language
		self.driver.setEditLanguage(language)
		name = self.driver.getSynthName(language)
		with _Busy():
			started = self.driver.ensureSynthLoaded(name)
		if not started:
			# Translators: {synth} is the name of a synthesizer.
			_showError(self, _("The {synth} synthesizer could not be started. Please check that it is installed.").format(synth=self.driver.getSynthDisplayName(name)))
			return
		dialog = SynthSettingsDialog(self, self.driver, language, multiInstanceAllowed=True)
		dialog.ShowModal()
		self._updateLanguageLabel(language)
		self.settingsButton.SetFocus()

	def onScripts(self, evt):
		dialog = ScriptLanguagesDialog(self, self.driver, multiInstanceAllowed=True)
		dialog.ShowModal()
		self.scriptsButton.SetFocus()

	def onNumbers(self, evt):
		dialog = NumbersSymbolsDialog(self, self.driver, multiInstanceAllowed=True)
		dialog.ShowModal()
		self.numbersButton.SetFocus()

	def onTextRules(self, evt):
		dialog = TextRulesDialog(self, self.driver, multiInstanceAllowed=True)
		dialog.ShowModal()
		self.textRulesButton.SetFocus()

	def onCheckUpdates(self, evt):
		autoUpdate.checkNow()

	def onOk(self, evt):
		try:
			autoUpdate.setAutomaticCheck(self.autoUpdateCheck.GetValue())
			self.driver.announceEdits = bool(self.announceEditsCheck.GetValue())
			self.driver.announceSelection = bool(self.announceSelectionCheck.GetValue())
			self.driver.setDefaultLanguage(self.defaultLang)
			# again now that the new default language is in use: the old default language is kept only if it is checked
			self.driver.setSwitchLanguages(self._checkedLanguages(), self.defaultLang)
			self.driver.saveSettings()
		except Exception:
			log.error("AutoLang: unable to take the values of the settings window", exc_info=True)
		super().onOk(evt)

	def onCancel(self, evt):
		# Leave everything as it was saved
		try:
			self.driver.loadSettings()
		except Exception:
			log.error("AutoLang: unable to restore the settings", exc_info=True)
		super().onCancel(evt)


class _FieldsDialog(SettingsDialog):
	"""A window with a list of settings. Subclasses give the fields and take the values"""

	def __init__(self, parent, driver, **kwargs):
		self.driver = driver
		super().__init__(parent, **kwargs)

	def getFields(self):
		raise NotImplementedError

	def takeValues(self, values):
		raise NotImplementedError

	def makeSettings(self, settingsSizer):
		helper = guiHelper.BoxSizerHelper(self, sizer=settingsSizer)
		self.controls = []
		for field in self.getFields():
			kind = field.get("kind", "choice")
			if kind == "choice":
				if not field["options"]:
					continue
				control = helper.addLabeledControl(field["label"], wx.Choice, choices=[name for id, name in field["options"]])
			elif kind == "slider":
				control = helper.addLabeledControl(field["label"], nvdaControls.EnhancedInputSlider, minValue=field["min"], maxValue=field["max"])
				control.SetLineSize(field["step"])
				control.SetPageSize(field["largeStep"])
			elif kind == "number":
				control = helper.addLabeledControl(field["label"], nvdaControls.SelectOnFocusSpinCtrl, min=field["min"], max=field["max"], initial=field["value"])
			elif kind == "checklist":
				control = helper.addLabeledControl(field["label"], nvdaControls.CustomCheckListBox, choices=[name for id, name in field["options"]])
				if field["options"]: control.SetSelection(0)
			else:
				control = helper.addItem(wx.CheckBox(self, label=field["label"]))
			self.controls.append((field, control))
			self._setControlValue(field, control, field["value"])
		self.makeExtraControls(helper)

	def makeExtraControls(self, helper):
		pass

	@staticmethod
	def _setControlValue(field, control, value):
		kind = field.get("kind", "choice")
		if kind == "choice":
			ids = [id for id, name in field["options"]]
			control.SetSelection(ids.index(value) if value in ids else 0)
		elif kind in ("slider", "number"):
			control.SetValue(value)
		elif kind == "checklist":
			control.SetCheckedItems([i for i, (id, name) in enumerate(field["options"]) if id in value])
		else:
			control.SetValue(bool(value))

	def getValues(self):
		values = {}
		for field, control in self.controls:
			kind = field.get("kind", "choice")
			if kind == "choice":
				selection = control.GetSelection()
				if selection >= 0:
					values[field["id"]] = field["options"][selection][0]
			elif kind == "checklist":
				values[field["id"]] = [field["options"][i][0] for i in control.GetCheckedItems()]
			else:
				values[field["id"]] = control.GetValue()
		return values

	def postInit(self):
		if self.controls:
			self.controls[0][1].SetFocus()

	def onOk(self, evt):
		try:
			self.takeValues(self.getValues())
		except Exception:
			log.error("AutoLang: unable to take the values of the settings window", exc_info=True)
		super().onOk(evt)


class SynthSettingsDialog(_FieldsDialog):
	"""Voice, variant, pitch, rate, volume, punctuation level and the other settings of the synthesizer of one language"""

	def __init__(self, parent, driver, language, **kwargs):
		self.language = language
		self.title = driver.getDialogTitle(language)
		# Kept to undo the test and reset buttons if the user cancels
		self._savedState = driver.getLanguageState(language)
		super().__init__(parent, driver, **kwargs)

	def getFields(self):
		return self.driver.getDialogFields(self.language)

	def takeValues(self, values):
		self.driver.applyDialogValues(self.language, values)

	def makeExtraControls(self, helper):
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: Button that reads a sample sentence with the values shown in the window
		self.testButton = buttons.addButton(self, label=_("&Test voice"))
		self.testButton.Bind(wx.EVT_BUTTON, self.onTest)
		# Translators: Button that sets the voice, rate, pitch and the other values back to the synthesizer's own
		self.resetButton = buttons.addButton(self, label=_("&Reset to the synthesizer's own values"))
		self.resetButton.Bind(wx.EVT_BUTTON, self.onReset)
		helper.addItem(buttons)

	def onTest(self, evt):
		try:
			self.takeValues(self.getValues())
			self.driver.speakSample(self.language)
		except Exception:
			log.error("AutoLang: unable to test the voice", exc_info=True)

	def onReset(self, evt):
		try:
			self.driver.resetLanguage(self.language)
			fresh = {field["id"]: field for field in self.driver.getDialogFields(self.language)}
			for field, control in self.controls:
				if field["id"] in fresh:
					self._setControlValue(field, control, fresh[field["id"]]["value"])
			# Translators: Spoken after the Reset button was pressed
			ui.message(_("The synthesizer's own values are shown. Press OK to keep them."))
		except Exception:
			log.error("AutoLang: unable to reset the language", exc_info=True)

	def onCancel(self, evt):
		try:
			self.driver.setLanguageState(self.language, self._savedState)
		except Exception:
			log.error("AutoLang: unable to restore the settings of the language", exc_info=True)
		super().onCancel(evt)


class ScriptLanguagesDialog(_FieldsDialog):
	"""Automatic language detection and the language used for text in a script that many languages share, such as
	Latin or Devanagari"""

	def __init__(self, parent, driver, **kwargs):
		# Translators: Title of the language detection window
		self.title = _("Language detection and scripts")
		super().__init__(parent, driver, **kwargs)

	def getFields(self):
		return self.driver.getScriptFields()

	def takeValues(self, values):
		self.driver.applyScriptValues(values)


class NumbersSymbolsDialog(_FieldsDialog):
	"""How numbers and symbols are read: the language of numbers, whole numbers or groups of digits, the language of
	the names of symbols (default, text, or the text only for chosen languages), and the punctuation levels"""

	def __init__(self, parent, driver, **kwargs):
		# Translators: Title of the window of numbers and symbols
		self.title = _("Number and symbol processing")
		super().__init__(parent, driver, **kwargs)

	def getFields(self):
		return self.driver.getNumberSymbolFields()

	def makeSettings(self, settingsSizer):
		super().makeSettings(settingsSizer)
		# The number of digits of a long number can be changed only while "Read long numbers digit by digit" is checked
		controls = {field["id"]: control for field, control in self.controls}
		check, digits = controls.get("longNumbers"), controls.get("longNumberDigits")
		if check is not None and digits is not None:
			digits.Enable(check.GetValue())

			def onCheck(evt):
				digits.Enable(check.GetValue())
				evt.Skip()

			check.Bind(wx.EVT_CHECKBOX, onCheck)

	def takeValues(self, values):
		self.driver.applyNumberSymbolValues(values)


class TextRulesDialog(_FieldsDialog):
	"""Special text read as words: email addresses, currency, units, data sizes, times and durations, weekday and
	month names, dates written in numbers, plus and minus signs, ranges"""

	def __init__(self, parent, driver, **kwargs):
		# Translators: Title of the window of special text
		self.title = _("Emails, currency, units, dates and times")
		super().__init__(parent, driver, **kwargs)

	def getFields(self):
		# one list for each kind of text: None (as written) or a reading style; and lists of details
		return self.driver.getTextRuleFields()

	def makeSettings(self, settingsSizer):
		super().makeSettings(settingsSizer)
		# A list of details (the digits of email addresses...) can be used only while its kind of text is read
		self.controlsById = {field["id"]: control for field, control in self.controls}
		self.enableDetails()
		for field, control in self.controls:
			if any(other.get("needs") == field["id"] for other, _control in self.controls):
				control.Bind(wx.EVT_CHOICE, self.onStyle)

	def enableDetails(self):
		for field, control in self.controls:
			if "needs" in field:
				control.Enable(self.controlsById[field["needs"]].GetSelection() > 0)

	def onStyle(self, evt):
		self.enableDetails()
		evt.Skip()

	def makeExtraControls(self, helper):
		# Translators: Button that reads a sentence with every kind of text in the styles that the window shows
		self.exampleButton = helper.addItem(wx.Button(self, label=_("Hear e&xamples")))
		self.exampleButton.Bind(wx.EVT_BUTTON, self.onExample)

	def onExample(self, evt):
		try:
			self.driver.speakTextRuleExample(self.getValues())
		except Exception:
			log.error("AutoLang: unable to read the examples", exc_info=True)

	def takeValues(self, values):
		self.driver.applyTextRuleValues(values)
