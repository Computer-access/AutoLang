"""Tests of parts of the AutoLang synthesizer driver that need no running NVDA: the languages offered for numbers and
symbols, the protection against a nested synthesizer that asks NVDA to switch synthesizers, and the keys of the copy
and paste announcements. The small parts of NVDA that the driver imports are replaced."""

import builtins
import importlib.util
import sys
import types
import unittest
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "addon" / "synthDrivers" / "AutoLang"


def _module(name, **attrs):
	module = types.ModuleType(name)
	module.__dict__.update(attrs)
	sys.modules[name] = module
	return module


class _AutoPropertyType(type):
	"""Like NVDA's AutoPropertyObject: _get_x / _set_x make a property x"""

	def __init__(cls, name, bases, namespace):
		super().__init__(name, bases, namespace)
		names = {n[5:] for n in dir(cls) if n.startswith(("_get_", "_set_"))}
		for prop in names:
			if prop in namespace and not isinstance(namespace[prop], property):
				continue
			getter = getattr(cls, f"_get_{prop}", None)
			setter = getattr(cls, f"_set_{prop}", None)
			setattr(cls, prop, property(
				(lambda self, g=getter: g(self)) if getter else None,
				(lambda self, v, s=setter: s(self, v)) if setter else None,
			))


class _BaseSynthDriver(metaclass=_AutoPropertyType):
	name = "base"

	def _get_availableVoices(self):
		if "_availableVoices" not in self.__dict__:
			self.__dict__["_availableVoices"] = self._getAvailableVoices()
		return self.__dict__["_availableVoices"]

	def isSupported(self, settingId):
		return False


class _Action:
	def register(self, handler):
		pass

	def unregister(self, handler):
		pass

	def notify(self, **kwargs):
		pass


class _Log:
	def __getattr__(self, name):
		return lambda *args, **kwargs: None


class _Command:
	def __init__(self, *args, **kwargs):
		self.args = args


class LangChangeCommand(_Command):
	def __init__(self, lang):
		self.lang = lang


class IndexCommand(_Command):
	def __init__(self, index):
		self.index = index


class _ConfigObj(dict):
	def __init__(self, *args, **kwargs):
		super().__init__(languages={"__many__": {}})


calls = []


def _originalFindAndSetNextSynth(name, *args, **kwargs):
	calls.append(name)
	return True


def loadDriver():
	builtins._ = lambda text: text
	_module("wx", GetApp=lambda: None)
	_module("configobj", ConfigObj=_ConfigObj)
	_module("languageHandler", getLanguage=lambda: "en", getLanguageDescription=lambda lang: {
		"en": "English", "kn": "Kannada", "hi": "Hindi", "sa": "Sanskrit", "ru": "Russian", "fr": "French",
	}.get(lang, lang))
	_module("addonHandler", initTranslation=lambda: None)
	_module("config", conf={})
	_module("autoSettingsUtils")
	_module("autoSettingsUtils.utils", StringParameterInfo=lambda id, name: types.SimpleNamespace(id=id, displayName=name))
	_module("autoSettingsUtils.driverSetting", BooleanDriverSetting=_Command, DriverSetting=_Command, NumericDriverSetting=_Command)
	_module(
		"synthDriverHandler", SynthDriver=_BaseSynthDriver, synthDoneSpeaking=_Action(), synthIndexReached=_Action(),
		VoiceInfo=lambda id, name, lang: types.SimpleNamespace(id=id, displayName=name, language=lang),
		getSynth=lambda: None, findAndSetNextSynth=_originalFindAndSetNextSynth, getSynthList=lambda: [],
	)
	_module("speech")
	_module(
		"speech.commands", IndexCommand=IndexCommand,
		CharacterModeCommand=type("CharacterModeCommand", (_Command,), {}), PitchCommand=type("PitchCommand", (_Command,), {}),
		LangChangeCommand=LangChangeCommand, BaseProsodyCommand=type("BaseProsodyCommand", (), {"defaultValue": 50}),
	)
	_module("logHandler", log=_Log())
	package = types.ModuleType("synthDrivers.AutoLang")
	package.__path__ = [str(PACKAGE)]
	_module("synthDrivers").__path__ = []
	spec = importlib.util.spec_from_file_location("synthDrivers.AutoLang", PACKAGE / "__init__.py", submodule_search_locations=[str(PACKAGE)])
	module = importlib.util.module_from_spec(spec)
	sys.modules["synthDrivers.AutoLang"] = module
	spec.loader.exec_module(module)
	return module


autolang = loadDriver()
from synthDrivers.AutoLang import editAnnouncements  # noqa: E402


def newDriver():
	driver = autolang.SynthDriver()
	driver._voice = "en"
	return driver


class LanguageListTest(unittest.TestCase):

	def languages(self, driver):
		return [lang for lang, name in driver.getNumberChoices() if lang in driver.availableVoices]

	def test_all_checked_offers_every_language(self):
		driver = newDriver()
		self.assertEqual(self.languages(driver), driver.orderedLanguages())

	def test_only_checked_languages(self):
		driver = newDriver()
		driver.setSwitchLanguages({"kn", "hi"})
		self.assertEqual(self.languages(driver), ["hi", "kn", "en"])
		symbols = [lang for lang, name in driver.getSymbolChoices() if lang in driver.availableVoices]
		self.assertEqual(symbols, ["hi", "kn", "en"])

	def test_unchecked_language_leaves_the_number_and_symbol_settings(self):
		driver = newDriver()
		driver.numberMode = "ru"
		driver.symbolMode = "sa"
		driver.setSwitchLanguages({"kn", "sa"})
		self.assertEqual(driver.numberMode, autolang.NUMBERS_DEFAULT)
		self.assertEqual(driver.symbolMode, "sa")
		self.assertNotIn("ru", self.languages(driver))

	def test_new_default_of_the_window_is_kept(self):
		driver = newDriver()
		driver.setSwitchLanguages({"hi"}, default="kn")
		self.assertIn("kn", self.languages(driver))

	def test_next_default_language_uses_checked_languages(self):
		driver = newDriver()
		driver._settings["kn"].synth = "oneCore"
		driver._settings["fr"].synth = "oneCore"
		driver.setSwitchLanguages({"kn"})
		self.assertEqual(driver.getSetUpLanguages(), ["kn", "en"])


class SynthSwitchGuardTest(unittest.TestCase):

	def setUp(self):
		calls.clear()
		self.driver = newDriver()
		autolang._activeDriver = self.driver
		self.assertTrue(autolang._installSynthSwitchGuard())

	def tearDown(self):
		autolang._removeSynthSwitchGuard()
		autolang._activeDriver = None
		sys.modules["synthDriverHandler"].getSynth = lambda: None

	def test_nested_synth_cannot_replace_autolang(self):
		sys.modules["synthDriverHandler"].getSynth = lambda: self.driver
		handler = sys.modules["synthDriverHandler"].findAndSetNextSynth
		self.assertIs(handler, autolang._guardedFindAndSetNextSynth)
		self.assertTrue(handler("oneCore"))
		self.assertEqual(calls, [])
		self.assertTrue(self.driver._isFailed("oneCore"))

	def test_module_that_imported_the_function_is_guarded(self):
		sys.modules["synthDriverHandler"].getSynth = lambda: self.driver
		oneCore = _module("synthDrivers.oneCore", findAndSetNextSynth=_originalFindAndSetNextSynth)
		autolang._guardSynthModule("oneCore")
		oneCore.findAndSetNextSynth("oneCore")
		self.assertEqual(calls, [])
		autolang._removeSynthSwitchGuard()
		self.assertIs(oneCore.findAndSetNextSynth, _originalFindAndSetNextSynth)
		self.assertIs(sys.modules["synthDriverHandler"].findAndSetNextSynth, _originalFindAndSetNextSynth)

	def test_nvda_own_fallback_still_works(self):
		# while NVDA is loading another synthesizer, AutoLang is not the synthesizer: the call goes through
		sys.modules["synthDriverHandler"].getSynth = lambda: None
		sys.modules["synthDriverHandler"].findAndSetNextSynth("espeak")
		self.assertEqual(calls, ["espeak"])


class EditKeysTest(unittest.TestCase):
	E = editAnnouncements

	def test_keys(self):
		ctrl, shift = self.E.VK_CONTROL, self.E.VK_SHIFT
		self.assertEqual(self.E.actionFor(self.E.VK_C, [ctrl]), self.E.COPY)
		self.assertEqual(self.E.actionFor(self.E.VK_X, [ctrl]), self.E.CUT)
		self.assertEqual(self.E.actionFor(self.E.VK_V, [ctrl]), self.E.PASTE)
		self.assertEqual(self.E.actionFor(self.E.VK_Z, [ctrl]), self.E.UNDO)
		self.assertEqual(self.E.actionFor(self.E.VK_Y, [ctrl]), self.E.REDO)
		self.assertEqual(self.E.actionFor(self.E.VK_Z, [ctrl, shift]), self.E.REDO)

	def test_other_keys_are_not_announced(self):
		ctrl, shift = self.E.VK_CONTROL, self.E.VK_SHIFT
		self.assertIsNone(self.E.actionFor(self.E.VK_C, []))                          # typing c
		self.assertIsNone(self.E.actionFor(self.E.VK_C, [ctrl, shift]))               # Control+Shift+C
		self.assertIsNone(self.E.actionFor(self.E.VK_V, [ctrl, self.E.VK_MENU]))      # Control+Alt+V
		self.assertIsNone(self.E.actionFor(self.E.VK_V, [ctrl, self.E.VK_WIN]))       # Windows+Control+V
		self.assertIsNone(self.E.actionFor(0x41, [ctrl]))                             # Control+A

	def test_messages(self):
		for action in (self.E.COPY, self.E.CUT, self.E.PASTE, self.E.UNDO, self.E.REDO):
			self.assertTrue(self.E.message(action))


if __name__ == "__main__":
	unittest.main()
