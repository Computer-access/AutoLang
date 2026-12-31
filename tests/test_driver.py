"""Tests of parts of the AutoLang synthesizer driver that need no running NVDA: the languages offered for numbers and
symbols, the protection against a nested synthesizer that asks NVDA to switch synthesizers, and the keys of the copy
and paste announcements. The small parts of NVDA that the driver imports are replaced."""

import builtins
import importlib.util
import sys
import types
import unittest
from collections import OrderedDict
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


class _DriverSetting:
	def __init__(self, id, displayName, **kwargs):
		self.id, self.displayName, self.useConfig, self.defaultVal = id, displayName, True, None
		self.__dict__.update(kwargs)


class _NumericDriverSetting(_DriverSetting):
	minVal, maxVal, minStep, largeStep = 0, 100, 1, 10


class _BooleanDriverSetting(_DriverSetting):
	pass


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
	_module("autoSettingsUtils.driverSetting", 
		BooleanDriverSetting=_BooleanDriverSetting, DriverSetting=_DriverSetting, NumericDriverSetting=_NumericDriverSetting)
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

	def test_english_then_indian_then_foreign(self):
		order = newDriver().orderedLanguages()
		self.assertEqual(order[0], "en")
		indian = [lang for lang in order if lang in autolang.INDIAN_LANGUAGES]
		self.assertIn("kn", indian)
		self.assertEqual(order[1:1 + len(indian)], indian)
		self.assertEqual(set(order[1 + len(indian):]) & set(autolang.INDIAN_LANGUAGES), set())
		self.assertEqual(len(order), len(set(order)))

	def test_only_checked_languages(self):
		driver = newDriver()
		driver.setSwitchLanguages({"kn", "hi"})
		self.assertEqual(self.languages(driver), ["en", "hi", "kn"])
		symbols = [lang for lang, name in driver.getSymbolChoices() if lang in driver.availableVoices]
		self.assertEqual(symbols, ["en", "hi", "kn"])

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
		self.assertEqual(driver.getSetUpLanguages(), ["en", "kn"])


def _values(*items):
	return OrderedDict((id, types.SimpleNamespace(id=id, displayName=name, language=lang)) for id, name, lang in items)


class _FakeSynth:
	"""A nested synthesizer. Like eSpeak NG it calls its plain variant "none" """
	supportedSettings = [
		_DriverSetting("voice", "Voice"), _DriverSetting("variant", "Variant"), _NumericDriverSetting("rate", "Rate"),
	]
	availableVoices = _values(
		("en-caribbean", "English (Caribbean)", "en-029"), ("en", "English (Great Britain)", "en-gb"),
		("en-us", "English (America)", "en-us"), ("kn", "Kannada", "kn"), ("ru", "Russian", "ru"),
	)
	availableVariants = _values(("none", "none", None), ("adam", "Adam", None), ("max", "Max", None))

	def __init__(self, name):
		self.name, self.voice, self.variant, self.rate = name, "ru", "max", 30

	def isSupported(self, settingId):
		return any(s.id == settingId for s in self.supportedSettings)


class _NoVariantSynth(_FakeSynth):
	supportedSettings = [_DriverSetting("voice", "Voice"), _NumericDriverSetting("rate", "Rate")]
	availableVariants = property(lambda self: (_ for _ in ()).throw(NotImplementedError))


class ChosenSynthTest(unittest.TestCase):

	def setUp(self):
		self.driver = newDriver()
		self.driver._availableSynths = {name: types.SimpleNamespace(displayName=name) for name in ("espeak", "sapi5", "plain")}
		self.synths = {"espeak": _FakeSynth("espeak"), "sapi5": _FakeSynth("sapi5"), "plain": _NoVariantSynth("plain")}
		original = autolang._getSynthInstance
		autolang._getSynthInstance = self.synths.__getitem__
		self.addCleanup(setattr, autolang, "_getSynthInstance", original)

	def fields(self, lang):
		return {field["id"]: field for field in self.driver.getDialogFields(lang)}

	def test_first_voice_and_variant_of_a_started_synthesizer(self):
		self.driver._loadSynth("sapi5")
		self.driver.selectSynth("kn", "sapi5")
		self.assertEqual(self.driver._settings["kn"].params, {"voice": "kn", "variant": "none"})
		self.driver.selectSynth("en", "sapi5")
		self.assertEqual(self.driver._settings["en"].params["voice"], "en")          # not the Caribbean one

	def test_first_values_come_when_the_synthesizer_starts(self):
		self.driver.selectSynth("kn", "sapi5")
		settings = self.driver._settings["kn"]
		self.assertTrue(settings.firstValues)
		# the choice survives saving and loading before that
		saved = autolang._encodeParams(settings.params, 100, settings.firstValues)
		self.assertEqual(autolang._decodeParams(saved), ({}, 100, True))
		self.assertTrue(self.driver.ensureSynthLoaded("sapi5"))
		self.assertEqual((settings.params, settings.firstValues), ({"voice": "kn", "variant": "none"}, False))

	def test_synthesizer_without_variants(self):
		self.driver._loadSynth("plain")
		self.driver.selectSynth("kn", "plain")
		self.assertEqual(self.driver._settings["kn"].params, {"voice": "kn"})
		self.assertEqual(list(self.fields("kn")), ["voice", "rate"])

	def test_own_settings_of_each_synthesizer_come_back(self):
		for name in ("espeak", "sapi5"):
			self.driver._loadSynth(name)
		self.driver.selectSynth("en", "sapi5")
		self.driver.applyDialogValues("en", {"voice": "en-us", "variant": "adam", "rate": 80})
		self.driver.selectSynth("en", "espeak")
		self.driver.applyDialogValues("en", {"rate": 55})
		settings = self.driver._settings["en"]
		self.assertEqual(settings.params, {"voice": "en", "variant": "none", "rate": 55})
		# also after they were saved and loaded
		settings.others = autolang._decodeOtherSynths(autolang._encodeOtherSynths(settings.others))
		self.driver.selectSynth("en", "sapi5")
		self.assertEqual(settings.params, {"voice": "en-us", "variant": "adam", "rate": 80})
		self.driver.selectSynth("en", "espeak")
		self.assertEqual(settings.params["rate"], 55)

	def test_rate_is_kept_when_the_voice_was_none(self):
		self.driver._loadSynth("sapi5")
		self.driver._settings["en"].others["sapi5"] = {"rate": 80}
		self.driver.selectSynth("en", "sapi5")
		self.assertEqual(self.driver._settings["en"].params, {"rate": 80, "voice": "en", "variant": "none"})

	def test_there_is_no_empty_choice(self):
		# settings saved by an older version, with voice and variant None: the window shows what is heard
		self.driver._loadSynth("espeak")
		fields = self.fields("kn")
		self.assertEqual((fields["voice"]["value"], fields["variant"]["value"]), ("kn", "max"))
		for id in ("voice", "variant"):
			ids = [option for option, name in fields[id]["options"]]
			self.assertNotIn(None, ids)
			self.assertIn(fields[id]["value"], ids)
			self.assertNotIn("none", [name.lower() for option, name in fields[id]["options"]])
		self.driver.applyDialogValues("kn", {id: field["value"] for id, field in fields.items()})
		self.assertEqual(self.driver._settings["kn"].params, {"voice": "kn", "variant": "max"})

	def test_window_and_speech_use_the_same_voice(self):
		synth, defaults = self.driver._loadSynth("espeak")
		for lang in ("en", "kn", "ru"):
			for params in ({}, {"voice": "removed voice"}, {"voice": "ru"}):
				self.driver._settings[lang].params = params
				self.driver._applySettings(synth, defaults, params, lang)
				self.assertEqual(self.fields(lang)["voice"]["value"], synth.voice, (lang, params))

	def test_cancel_brings_everything_back(self):
		self.driver._loadSynth("sapi5")
		self.driver.selectSynth("en", "sapi5")
		state = self.driver.getLanguageState("en")
		self.driver.applyDialogValues("en", {"voice": "en-us", "rate": 80})
		self.driver.setLanguageState("en", state)
		self.assertEqual(self.driver._settings["en"].params, {"voice": "en", "variant": "none"})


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
