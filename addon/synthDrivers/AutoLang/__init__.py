# Copyright (C) 2024 Alexander Linkov <kvark128@yandex.ru>
# Copyright (C) 2026 Dr. Narayan B Raikar (AutoLang modifications, derived from MultiLang by Alexander Linkov)
# This file is covered by the GNU General Public License.
# See the file COPYING.txt for more details.

"""AutoLang: a virtual synthesizer that reads every part of a text with the synthesizer, voice and settings chosen for its language."""

import json
import queue
import time
import importlib
import wx
from collections import OrderedDict, defaultdict
from io import StringIO
from configobj import ConfigObj
from dataclasses import dataclass, field
from typing import Optional

import synthDriverHandler
import languageHandler
import addonHandler
import config
from autoSettingsUtils.utils import StringParameterInfo
from autoSettingsUtils.driverSetting import BooleanDriverSetting, DriverSetting, NumericDriverSetting
from synthDriverHandler import VoiceInfo, synthDoneSpeaking, synthIndexReached
from speech.commands import IndexCommand, CharacterModeCommand, PitchCommand, LangChangeCommand, BaseProsodyCommand
from logHandler import log

try:
	import characterProcessing
except Exception:
	characterProcessing = None

from . import audioTail
from . import languageDetection
from . import textRules

addonHandler.initTranslation()

DRIVER_NAME = "AutoLang"
OLD_DRIVER_NAME = "MultiLang"
DEFAULT_SYNTH = "espeak"
SILENCE_SYNTH = "silence"

# Prefix of the ring settings that belong to one language
LANG_PREFIX = "lang_"
# Settings of one language that are not settings of its synthesizer
PSEUDO_IDS = ("synth", "sendLang", "symbolLevel")
# Settings of the nested synthesizers that are never shown
SKIPPED_SUB_SETTINGS = ("useWasapi",)
# The usual settings come first, in this order
MAIN_SETTINGS_ORDER = ("language", "voice", "variant", "pitch", "rate", "volume")
# Settings that can be changed with the settings ring (NVDA+Control+arrows)
RING_SETTINGS = ("voice", "variant", "pitch", "rate", "volume")
FAILURE_COOLDOWN = 60  # seconds
# The voice of the next language never waits longer than this for the end of the sound of the voice before it
MAX_TAIL = 0.6  # seconds
# NVDA numbers its indexes (marks in the speech) from 1 to 9999 and starts again; so do the marks of AutoLang
MAX_INDEX = 9999
PRELOAD_INTERVAL = 400  # milliseconds
PRELOAD_START_DELAY = 1500  # milliseconds
NUMBERS_AUTO = "auto"
NUMBERS_DEFAULT = "default"
# Any other value of numberMode is a language code: numbers are always read in that language
# How numbers are read: whole numbers (as the synthesizer reads them), or in groups of 1, 2 or 3 digits
GROUPING_WHOLE = "whole"
GROUPINGS = ("whole", "1", "2", "3")
# "Read long numbers digit by digit": a number of at least longNumberDigits digits (account, mobile number)
LONG_NUMBER_MIN, LONG_NUMBER_MAX, LONG_NUMBER_DEFAULT = 4, 20, 6
# symbolBase: the level of NVDA when the levels of the languages were last confirmed. FOLLOW_NVDA = the user changed
# NVDA's level (NVDA+P) since then: NVDA's level is used for every language until the levels are confirmed again
FOLLOW_NVDA = -2
# The language of the names of symbols (such as "comma")
SYMBOLS_DEFAULT = "default"
SYMBOLS_TEXT = "text"
# the names of symbols in the language of the text only for the chosen languages (symbolLanguages), else default
SYMBOLS_CHOSEN = "chosen"
# What AutoLang learned about the languages of a synthesizer is trusted for this long
SYNTH_LANGUAGES_MAX_AGE = 7 * 24 * 3600  # seconds
# A synthesizer that could not be started is not tried again for this long
SYNTH_FAILURE_MAX_AGE = 24 * 3600  # seconds
# When the user chooses a synthesizer for a language, the first value of these lists is chosen with it
FIRST_VALUE_SETTINGS = ("voice", "variant")
# Lists of a synthesizer whose value is always saved, even if it is the synthesizer's own
ALWAYS_SAVED_SETTINGS = ("voice", "variant", "language")
# The variant that eSpeak NG calls "none" is its voice as it is
PLAIN_VARIANT = "none"
# Value of the punctuation list that means "use the level of NVDA"
LEVEL_NVDA = -1
# Languages of India, shown after English in the lists of languages. All the others come after them
INDIAN_LANGUAGES = ("as", "bn", "gu", "hi", "kn", "kok", "mai", "ml", "mr", "ne", "or", "pa", "sa", "sd", "ta", "te", "ur")
# The usual forms of a language with many regions; its other forms (en-029: Caribbean...) come later in the list of voices
MAIN_REGIONS = {"en": ("us", "gb"), "pt": ("br",)}
# The language support of a synthesizer is not known
UNKNOWN = None

# Sentences read by the "Test voice" button, in the language itself
SAMPLE_TEXTS = {
	"en": "This is a test of the English voice. 1, 2, 3.",
	"kn": "ಇದು ಕನ್ನಡ ಧ್ವನಿಯ ಪರೀಕ್ಷೆ. ೧, ೨, ೩.",
	"hi": "यह हिंदी आवाज़ की जाँच है। १, २, ३।",
	"sa": "एषः संस्कृतध्वनेः परीक्षणम् अस्ति। १, २, ३।",
	"mr": "ही मराठी आवाजाची चाचणी आहे. १, २, ३.",
	"ne": "यो नेपाली आवाजको परीक्षण हो। १, २, ३।",
	"ta": "இது தமிழ் குரல் சோதனை. 1, 2, 3.",
	"te": "ఇది తెలుగు స్వర పరీక్ష. ౧, ౨, ౩.",
	"ml": "ഇത് മലയാളം ശബ്ദത്തിന്റെ പരിശോധനയാണ്. 1, 2, 3.",
	"bn": "এটি বাংলা কণ্ঠের পরীক্ষা। ১, ২, ৩।",
	"gu": "આ ગુજરાતી અવાજની કસોટી છે. ૧, ૨, ૩.",
	"pa": "ਇਹ ਪੰਜਾਬੀ ਆਵਾਜ਼ ਦੀ ਜਾਂਚ ਹੈ। ੧, ੨, ੩।",
	"or": "ଏହା ଓଡ଼ିଆ ସ୍ୱରର ପରୀକ୍ଷା। ୧, ୨, ୩।",
	"si": "මෙය සිංහල හඬ පරීක්ෂාවකි.",
	"ur": "یہ اردو آواز کی جانچ ہے۔",
	"ar": "هذا اختبار للصوت العربي.",
	"fa": "این آزمایش صدای فارسی است.",
	"ru": "Это проверка русского голоса. 1, 2, 3.",
	"uk": "Це перевірка українського голосу.",
	"fr": "Ceci est un test de la voix française.",
	"de": "Dies ist ein Test der deutschen Stimme.",
	"es": "Esta es una prueba de la voz en español.",
	"it": "Questa è una prova della voce italiana.",
	"pt": "Este é um teste da voz em português.",
	"zh": "这是中文语音测试。",
	"ja": "これは日本語の音声テストです。",
	"ko": "이것은 한국어 음성 테스트입니다.",
	"th": "นี่คือการทดสอบเสียงภาษาไทย",
	"el": "Αυτή είναι μια δοκιμή της ελληνικής φωνής.",
	"he": "זוהי בדיקה של הקול העברי.",
}


@dataclass
class VoiceSettings:
	synth: str = DEFAULT_SYNTH
	sendLang: bool = True
	# Own settings of the synthesizer for this language: voice, rate, pitch, volume, etc.
	params: dict = field(default_factory=dict)
	# Punctuation level for this language (None: use the level of NVDA)
	symbolLevel: Optional[int] = None
	# The synthesizer was just chosen and is not started yet: its first voice and first variant go into params as soon
	# as they are known (_fillFirstValues)
	firstValues: bool = False
	# Own settings of this language for the synthesizers it used before: {synthesizer: params}. They come back when
	# that synthesizer is chosen again
	others: dict = field(default_factory=dict)


@dataclass
class ScriptSettings:
	Latin: str = "en"
	Cyrillic: str = "ru"
	Arabic: str = "ar"
	Devanagari: str = "hi"
	Han: str = "zh"
	Armenian: str = "hy"
	Hebrew: str = "he"
	Bengali: str = "bn"
	Gurmukhi: str = "pa"
	Greek: str = "el"
	Gujarati: str = "gu"
	Oriya: str = "or"
	Tamil: str = "ta"
	Telugu: str = "te"
	Kannada: str = "kn"
	Malayalam: str = "ml"
	Sinhala: str = "si"
	Thai: str = "th"
	Lao: str = "lo"
	Tibetan: str = "bo"
	Georgian: str = "ka"
	Mongolian: str = "mn"
	Khmer: str = "km"
	Hiragana: str = "ja"
	Katakana: str = "ja"
	Hangul: str = "ko"


# The scripts that many languages share: (name in ScriptSettings, languages of the script, label, old setting id)
SHARED_SCRIPTS = (
	("Latin", languageDetection.LATIN, _("Latin script text (English etc.)"), "latinVoice"),
	("Cyrillic", languageDetection.CYRILLIC, _("Cyrillic script text (Russian etc.)"), "cyrillicVoice"),
	("Arabic", languageDetection.ARABIC, _("Arabic script text (Arabic, Urdu etc.)"), "arabicVoice"),
	("Devanagari", languageDetection.DEVANAGARI, _("Devanagari script text (Hindi, Marathi etc.)"), "devanagariVoice"),
	("Han", languageDetection.CJK, _("Chinese, Japanese and Korean text"), "CJKVoice"),
)

configSpecString = f"""
scriptLanguages = string(default="")
synthLanguages = string(default="")
useUnicodeLanguageDetection = boolean(default=True)
preloadSynths = boolean(default=True)
numberMode = string(default="default")
numberGrouping = string(default="whole")
longNumbers = boolean(default=False)
longNumberDigits = integer(default={LONG_NUMBER_DEFAULT})
textRules = string(default="")
dateOrder = string(default="dmy")
symbolMode = string(default="default")
symbolBase = integer(default=-1)
symbolLanguages = string(default="")
switchLanguages = string(default="")
minSwitchLetters = integer(default=0)
announceEdits = boolean(default=True)
announceSelection = boolean(default=True)

[languages]
	[[__many__]]
		synth = string(default={VoiceSettings.synth})
		sendLang = boolean(default={VoiceSettings.sendLang})
		params = string(default="")
		otherSynths = string(default="")
"""


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------

def _wxReady():
	try:
		return wx.GetApp() is not None
	except Exception:
		return False


def _callAfter(func, *args):
	"""wx.CallAfter that is safe before the wx application exists (NVDA loads the synthesizer before creating it)"""
	if _wxReady():
		wx.CallAfter(func, *args)
		return True
	return False


def _callLater(delay, func, *args):
	if _wxReady():
		wx.CallLater(delay, func, *args)
		return True
	return False


def _getSynthInstance(name):
	return importlib.import_module(f"synthDrivers.{name}", package="synthDrivers").SynthDriver()


def _detachFromConfig(synth):
	"""A nested synthesizer must not save its settings to the NVDA configuration. When it is stopped NVDA saves them; if
	the configuration has no section for this synthesizer, that raises an error, and OneCore is then left half stopped:
	it cannot be started again until NVDA restarts"""
	try:
		synth._unregisterConfigSaveAction()
	except Exception:
		pass
	synth.saveSettings = lambda: None


def _encodeParams(params, symbolLevel=None, firstValues=False):
	data = dict(params)
	if symbolLevel is not None:
		data["symbolLevel"] = symbolLevel
	if firstValues:
		data["firstValues"] = True
	return json.dumps(data, sort_keys=True, ensure_ascii=True) if data else ""


def _decodeParams(value):
	"""Returns (params, symbolLevel, firstValues)"""
	if not value or not isinstance(value, str):
		return {}, None, False
	try:
		data = json.loads(value)
	except ValueError:
		log.debugWarning(f"AutoLang: invalid parameters in the configuration: {value!r}")
		return {}, None, False
	if not isinstance(data, dict):
		return {}, None, False
	firstValues = data.pop("firstValues", None) is True
	level = data.pop("symbolLevel", None)
	if not isinstance(level, int) or isinstance(level, bool):
		level = None
	return data, level, firstValues


def _encodeOtherSynths(others):
	data = {name: params for name, params in others.items() if params}
	return json.dumps(data, sort_keys=True, ensure_ascii=True) if data else ""


def _decodeOtherSynths(value):
	try:
		data = json.loads(value or "{}")
	except (TypeError, ValueError):
		log.debugWarning(f"AutoLang: invalid settings of other synthesizers in the configuration: {value!r}")
		return {}
	if not isinstance(data, dict):
		return {}
	return {name: params for name, params in data.items() if isinstance(params, dict)}


def _languageName(lang):
	try:
		return languageHandler.getLanguageDescription(lang) or lang
	except Exception:
		return lang


def _baseLanguage(code):
	"""'kn-IN', 'kn_IN' and 'KN' all give 'kn'"""
	if not code or not isinstance(code, str):
		return None
	return code.replace("_", "-").split("-")[0].strip().lower() or None


def _isMainForm(code, lang):
	"""True for the usual form of a language: en, en-US, en-GB, kn-IN, fr-FR; not for en-029, en-GB-scotland or fr-BE"""
	parts = str(code or "").replace("_", "-").lower().split("-")
	return len(parts) == 1 or (len(parts) == 2 and parts[1] in (lang, "in", *MAIN_REGIONS.get(lang, ())))


def _symbolLevels():
	if characterProcessing is None:
		return []
	try:
		return [int(level) for level in characterProcessing.CONFIGURABLE_SPEECH_SYMBOL_LEVELS]
	except Exception:
		return []


def _symbolLevelLabel(level):
	try:
		for key, label in characterProcessing.SPEECH_SYMBOL_LEVEL_LABELS.items():
			if int(key) == level:
				return label
	except Exception:
		pass
	return str(level)


def _symbolLevelOptions():
	options = [(LEVEL_NVDA, _("Same as NVDA setting"))]
	options.extend((level, _symbolLevelLabel(level)) for level in _symbolLevels())
	return options


class _PseudoSetting:
	"""A setting of AutoLang that is shown among the settings of one language, but is not a setting of a nested synthesizer"""
	defaultVal = None
	useConfig = False

	def __init__(self, id, displayName):
		self.id = id
		self.displayName = displayName


class _Piece:
	"""A piece of speech that a nested synthesizer is speaking now"""

	def __init__(self, synth, endIndex, length):
		self.synth = synth
		# The index (mark) at the end of the piece, or None if the synthesizer knows no indexes
		self.endIndex = endIndex
		self.length = length          # number of characters
		self.endReached = None        # time.monotonic() at which the synthesizer reported endIndex
		self.started = time.monotonic()


# ----------------------------------------------------------------------
# Punctuation level per language
# ----------------------------------------------------------------------

_activeDriver = None
_originalProcessText = None


def _installTextHook(driver):
	"""NVDA converts punctuation to words before the text reaches the synthesizer, using one level for all text.
	This hook lets the level depend on the language of each piece of text. Returns True if the hook is active"""
	global _activeDriver, _originalProcessText
	_activeDriver = driver
	if _originalProcessText is not None:
		return True
	try:
		import speech.speech as speechModule
		original = speechModule.processText
	except Exception:
		log.debugWarning("AutoLang: unable to hook the punctuation processing", exc_info=True)
		return False

	def processText(locale, text, symbolLevel, *args, **kwargs):
		drv = _activeDriver
		if drv is not None:
			try:
				# emails, currency, units, dates and times: changed before NVDA turns their signs into words
				text = drv.applyTextRules(text)
			except Exception:
				log.debugWarning("AutoLang: the reading of special text failed", exc_info=True)
			try:
				newLocale = drv._getSymbolLocale(text, locale)
				level = drv._getSymbolLevelForText(text, symbolLevel)
				if newLocale is not None:
					locale = newLocale
				if level is not None:
					symbolLevel = level
			except Exception:
				log.debugWarning("AutoLang: punctuation hook failed", exc_info=True)
		return original(locale, text, symbolLevel, *args, **kwargs)

	_originalProcessText = original
	speechModule.processText = processText
	speechModule._autoLangHook = processText
	return True


def _removeTextHook():
	global _activeDriver, _originalProcessText
	_activeDriver = None
	if _originalProcessText is None:
		return
	try:
		import speech.speech as speechModule
		if getattr(speechModule, "_autoLangHook", None) is speechModule.processText:
			speechModule.processText = _originalProcessText
		del speechModule._autoLangHook
	except Exception:
		log.debugWarning("AutoLang: unable to remove the punctuation hook", exc_info=True)
	_originalProcessText = None


# ----------------------------------------------------------------------
# Keeping AutoLang as NVDA's synthesizer
# ----------------------------------------------------------------------
# NVDA's OneCore driver gives up after five speeches in a row that fail: it calls
# synthDriverHandler.findAndSetNextSynth("oneCore"), and NVDA then replaces the CURRENT synthesizer - AutoLang - with
# the next one of its default list (eSpeak NG). While OneCore is only one of AutoLang's nested synthesizers, this
# turned AutoLang off in the middle of the work. The function is wrapped while AutoLang is the synthesizer: a nested
# synthesizer that gives up is put aside for a minute (the synthesizer of the default language, or eSpeak NG, reads
# its languages meanwhile) and AutoLang stays. Every such event is written to the NVDA log.

_originalFindAndSetNextSynth = None
# modules whose own name findAndSetNextSynth was replaced: {module name: the original function}
_guardedModules = {}


def _guardedFindAndSetNextSynth(currentSynthName, *args, **kwargs):
	drv = _activeDriver
	try:
		active = (
			drv is not None and not drv._terminated and synthDriverHandler.getSynth() is drv
			and currentSynthName != DRIVER_NAME
		)
	except Exception:
		active = False
	if active:
		log.warning(
			f"AutoLang: the nested {currentSynthName} synthesizer asked NVDA to switch to another synthesizer "
			"(it failed to speak several times). AutoLang stays the synthesizer and uses another voice for its "
			"languages for a while"
		)
		try:
			drv._onNestedSynthGaveUp(currentSynthName)
		except Exception:
			log.error("AutoLang: unable to put the failed synthesizer aside", exc_info=True)
		return True
	return _originalFindAndSetNextSynth(currentSynthName, *args, **kwargs)


def _installSynthSwitchGuard():
	global _originalFindAndSetNextSynth
	if _originalFindAndSetNextSynth is not None:
		return True
	original = getattr(synthDriverHandler, "findAndSetNextSynth", None)
	if original is None:
		return False
	_originalFindAndSetNextSynth = original
	synthDriverHandler.findAndSetNextSynth = _guardedFindAndSetNextSynth
	return True


def _guardSynthModule(name):
	"""A synthesizer driver may have imported findAndSetNextSynth under its own name (OneCore does): replace that too"""
	if _originalFindAndSetNextSynth is None:
		return
	import sys
	moduleName = f"synthDrivers.{name}"
	module = sys.modules.get(moduleName)
	if module is None or moduleName in _guardedModules:
		return
	if getattr(module, "findAndSetNextSynth", None) is _originalFindAndSetNextSynth:
		module.findAndSetNextSynth = _guardedFindAndSetNextSynth
		_guardedModules[moduleName] = _originalFindAndSetNextSynth


def _removeSynthSwitchGuard():
	global _originalFindAndSetNextSynth
	import sys
	for moduleName, original in list(_guardedModules.items()):
		module = sys.modules.get(moduleName)
		if module is not None and getattr(module, "findAndSetNextSynth", None) is _guardedFindAndSetNextSynth:
			module.findAndSetNextSynth = original
	_guardedModules.clear()
	if _originalFindAndSetNextSynth is not None:
		if getattr(synthDriverHandler, "findAndSetNextSynth", None) is _guardedFindAndSetNextSynth:
			synthDriverHandler.findAndSetNextSynth = _originalFindAndSetNextSynth
		_originalFindAndSetNextSynth = None


# ----------------------------------------------------------------------
# The driver
# ----------------------------------------------------------------------

class SynthDriver(synthDriverHandler.SynthDriver):
	name = DRIVER_NAME
	description = _("AutoLang")

	supportedCommands = {IndexCommand, CharacterModeCommand, PitchCommand, LangChangeCommand}
	supportedNotifications = {synthIndexReached, synthDoneSpeaking}

	def __init__(self):
		super().__init__()
		# The piece that is being spoken, None between two pieces
		self._piece = None
		# synth -> (when it was cancelled while it was speaking, how many times). It may still report the end of each of
		# those speeches, later
		self._cancelledSynths = {}
		# Names of the synthesizers that are known to report the mark at the end of a piece
		self._reportsMarks = set()
		# Marks that AutoLang itself put at the end of the pieces; NVDA must not hear of them
		self._ownMarks = OrderedDict()
		self._markCount = 0
		self._lastIndex = 0
		# The synthesizer that reported its end last: some sound of it may still be heard, until _tailLimit at most
		self._tailSynth = None
		self._tailLimit = 0.0
		# Only for a synthesizer that plays in another process: when its sound is over at the latest
		self._remoteTail = 0.0
		# A piece that waits for the end of the sound of another voice
		self._held = None
		self._paused = False
		# name -> (synth instance, default values of its settings)
		self._synthCache = {}
		# name -> list of the settings supported by the instance
		self._subSettingsInfo = {}
		# name -> set of the languages of its voices, or UNKNOWN
		self._synthLanguages = {}
		# name -> when the languages were found out (seconds since 1970)
		self._synthLanguagesTime = {}
		# id of a ring setting -> (lang, synth name, original setting, setting shown to the user)
		self._proxyById = {}
		self._failedSynths = {}
		# Synthesizers whose failure was already told to the user in this session
		self._reportedFailures = set()
		self._pausedSynths = set()
		self._appliedState = {}
		self._terminated = False
		self._starting = False
		self._ready = False
		self._hookActive = False
		self._preloadQueue = []
		self._preloadRunning = False
		self._preloadWanted = False
		# Synthesizers whose languages are not known yet. They are started one by one, then stopped
		self._probeQueue = []
		# The language and synthesizer whose settings the settings ring shows now
		self._ringLang = None
		self._ringSynth = None
		self._ringMode = False
		self._ringDirty = True
		self._ringRefreshPending = False
		self._allowLoad = False
		self._uiInstalled = False
		self._uiAttempts = 0
		self._uiRetryPending = False
		self._editsRegistered = False
		self._synth = None
		self._lastSynth = None
		self.confspec = ConfigObj(StringIO(configSpecString), list_values=False, encoding="UTF-8")
		self.speechQueue = queue.Queue()

		self._voice = "en"
		try:
			lang = languageHandler.getLanguage().split("_")[0]
			if lang in self.availableVoices:
				self._voice = lang
		except Exception:
			log.debugWarning("AutoLang: unable to detect the language of NVDA", exc_info=True)
		# The language whose settings are being set up
		self._editLang = self._voice
		self.useUnicodeLanguageDetection = True
		self.numberMode = NUMBERS_DEFAULT
		self.numberGrouping = GROUPING_WHOLE
		# Numbers of at least longNumberDigits digits are read digit by digit (when longNumbers is on)
		self.longNumbers = False
		self.longNumberDigits = LONG_NUMBER_DEFAULT
		# Special text read as words: emails, currency, units... (textRules.ALL_RULES); all off at first
		# {rule: reading style}; a rule that is not here is not read (style None)
		self.textRules = {}
		self.symbolMode = SYMBOLS_DEFAULT
		self.symbolBase = -1
		# with SYMBOLS_CHOSEN: the languages whose own names of symbols are used
		self.symbolLanguages = set()
		# Languages that automatic detection may switch to (empty = all); text of another language is read in the
		# default language
		self.switchLanguages = set()
		# A piece of another language shorter than this many letters is read in the language around it (0 = off)
		self.minSwitchLetters = 0
		# Say "Copied selected text", "Pasted", "Undo"... after Control+C, Control+V, Control+Z... (editAnnouncements)
		self.announceEdits = True
		# Say how many characters, items or objects are selected (selectionAnnouncements)
		self.announceSelection = True
		self._symbolNoticeGiven = False
		self.preloadSynths = True

		self._settings = defaultdict(lambda: VoiceSettings())
		self._scriptSettings = ScriptSettings()

		self._originalDefaultValueForBaseProsodyCommand = BaseProsodyCommand.defaultValue
		BaseProsodyCommand.defaultValue = property(self._getProsodyDefault)

		synthDoneSpeaking.register(self._onSynthDoneSpeaking)
		synthIndexReached.register(self._onSynthIndexReached)
		audioTail.install(self._onQuiet)

	def _getProsodyDefault(self, command):
		synth = self._synth or self._lastSynth
		try:
			return getattr(synth, command.settingName)
		except Exception:
			return 50

	# ------------------------------------------------------------------
	# Configuration
	# ------------------------------------------------------------------

	def getConfigSpec(self):
		spec = super().getConfigSpec()
		spec.update(self.confspec)
		for lang in self.availableVoices:
			spec["languages"][lang] = self.confspec["languages"]["__many__"]
		return spec

	def initSettings(self):
		# This runs while NVDA starts, before its window system exists. It must never fail and must not use wx,
		# otherwise NVDA falls back to another synthesizer
		self._starting = True
		try:
			firstLoad = False
			try:
				firstLoad = not config.conf[self._configSection].isSet(self.name)
			except Exception:
				log.debugWarning("AutoLang: unable to read the configuration", exc_info=True)
			try:
				super().initSettings()
			except Exception:
				log.error("AutoLang: unable to initialize the settings. Using the default settings", exc_info=True)
			if firstLoad:
				try:
					self._migrateOldConfig()
				except Exception:
					log.error("AutoLang: unable to import the settings of MultiLang", exc_info=True)
			self._editLang = self._voice
		finally:
			self._starting = False
			self._ready = True
		try:
			self._hookActive = _installTextHook(self)
		except Exception:
			log.error("AutoLang: unable to install the punctuation hook", exc_info=True)
		try:
			_installSynthSwitchGuard()
			for name in list(self.availableSynths):
				_guardSynthModule(name)
		except Exception:
			log.error("AutoLang: unable to protect AutoLang from synthesizer switches", exc_info=True)
		self._startLater()

	def _migrateOldConfig(self):
		"""Imports the language settings from the configuration of the MultiLang add-on, if there are any"""
		section = config.conf[self._configSection]
		if not section.isSet(OLD_DRIVER_NAME) or not section[OLD_DRIVER_NAME].isSet("languages"):
			return
		oldLangs = section[OLD_DRIVER_NAME]["languages"]
		newLangs = section[self.name]["languages"]
		for lang in self.availableVoices:
			if not oldLangs.isSet(lang):
				continue
			for key in ("synth", "sendLang"):
				if oldLangs[lang].isSet(key):
					newLangs[lang][key] = oldLangs[lang][key]
		oldVoice = section[OLD_DRIVER_NAME].get("voice")
		if oldVoice in self.availableVoices:
			section[self.name]["voice"] = oldVoice
		self.loadSettings()
		log.info("AutoLang: imported the language settings of MultiLang")

	def saveSettings(self):
		super().saveSettings()
		section = config.conf[self._configSection][self.name]
		conf = section["languages"]
		for lang, settings in list(self._settings.items()):
			langConf = conf[lang]
			if langConf["synth"] != settings.synth:
				langConf["synth"] = settings.synth
			if langConf["sendLang"] != settings.sendLang:
				langConf["sendLang"] = settings.sendLang
			params = _encodeParams(settings.params, settings.symbolLevel, settings.firstValues)
			if (langConf["params"] or "") != params:
				langConf["params"] = params
			others = _encodeOtherSynths(settings.others)
			if (langConf["otherSynths"] or "") != others:
				langConf["otherSynths"] = others
		scripts = json.dumps({script: getattr(self._scriptSettings, script) for script, *_ in SHARED_SCRIPTS}, sort_keys=True)
		if (section["scriptLanguages"] or "") != scripts:
			section["scriptLanguages"] = scripts
		for key in ("useUnicodeLanguageDetection", "preloadSynths", "longNumbers", "announceEdits", "announceSelection"):
			if section[key] != bool(getattr(self, key)):
				section[key] = bool(getattr(self, key))
		for key in ("numberMode", "numberGrouping", "symbolMode", "symbolBase", "minSwitchLetters", "longNumberDigits"):
			if section[key] != getattr(self, key):
				section[key] = getattr(self, key)
		rules = textRules.formatStyles(self.textRules)
		if (section["textRules"] or "") != rules:
			section["textRules"] = rules
		switch = json.dumps(sorted(self.switchLanguages)) if self.switchLanguages else ""
		if (section["switchLanguages"] or "") != switch:
			section["switchLanguages"] = switch
		symbols = json.dumps(sorted(self.symbolLanguages)) if self.symbolLanguages else ""
		if (section["symbolLanguages"] or "") != symbols:
			section["symbolLanguages"] = symbols
		known = json.dumps(self._encodeSynthLanguages(), sort_keys=True)
		if (section["synthLanguages"] or "") != known:
			section["synthLanguages"] = known
		if self._ready and not self._terminated:
			self._scheduleRingRefresh()

	def loadSettings(self, onlyChanged=False):
		self._starting = True
		try:
			try:
				self._loadLanguageSettings()
			except Exception:
				# Never let a damaged setting stop AutoLang (NVDA calls this at every configuration profile switch)
				log.error("AutoLang: unable to load the language settings; the values in memory are kept", exc_info=True)
			for name in list(self._synthCache):
				self._fillFirstValues(name)
			super().loadSettings(onlyChanged=onlyChanged)
			self._dropUncheckedChoices()
			self._appliedState.clear()
		finally:
			self._starting = False
		if self._editLang not in self.availableVoices:
			self._editLang = self._voice
		self._ringDirty = True
		if self._ready and not self._terminated:
			self._schedulePreload(0)
			self._scheduleRingRefresh()

	def _loadLanguageSettings(self):
		section = config.conf[self._configSection][self.name]
		conf = section["languages"]
		self._settings.clear()
		for lang in self.availableVoices:
			if not conf.isSet(lang):
				continue
			settings = self._settings[lang]
			for param, value in conf[lang].items():
				if not conf[lang].isSet(param):
					continue
				if param == "synth" and value in self.availableSynths:
					settings.synth = value
				elif param == "sendLang" and isinstance(value, bool):
					settings.sendLang = value
				elif param == "params":
					settings.params, settings.symbolLevel, settings.firstValues = _decodeParams(value)
				elif param == "otherSynths":
					settings.others = _decodeOtherSynths(value)
		# Options that are set in the additional configuration window.
		# Loading the synthesizers in advance is no longer a choice: it is always done (preloadSynths stays in the
		# configuration only so that older versions still find it)
		value = section["useUnicodeLanguageDetection"]
		if isinstance(value, bool):
			self.useUnicodeLanguageDetection = value
		self.preloadSynths = True
		for key in ("numberMode", "numberGrouping", "symbolMode"):
			value = section[key]
			if isinstance(value, str):
				setattr(self, key, value)
		for key in ("symbolBase", "minSwitchLetters", "longNumberDigits"):
			value = section[key]
			if isinstance(value, int) and not isinstance(value, bool):
				setattr(self, key, value)
		value = section["longNumbers"]
		self.longNumbers = value if isinstance(value, bool) else False
		value = section["announceEdits"]
		self.announceEdits = value if isinstance(value, bool) else True
		value = section["announceSelection"]
		self.announceSelection = value if isinstance(value, bool) else True
		self.longNumberDigits = max(LONG_NUMBER_MIN, min(LONG_NUMBER_MAX, int(self.longNumberDigits)))
		# "emails=atTheRate,dates=dmy"; an older version saved "emails,dates" with the date order apart (dateOrder)
		self.textRules = textRules.parseStyles(section["textRules"], section["dateOrder"])
		self.switchLanguages = self._loadLanguageList(section["switchLanguages"])
		self.symbolLanguages = self._loadLanguageList(section["symbolLanguages"])
		if self.symbolBase == -1 and any(s.symbolLevel is not None for s in self._settings.values()):
			# Levels of languages saved by an older version: they count from NVDA's level of now
			self.symbolBase = self._nvdaSymbolLevel()
		self._loadSynthLanguages(section["synthLanguages"])
		# Languages of the shared scripts
		self._scriptSettings = ScriptSettings()
		saved = {}
		try:
			data = json.loads(section["scriptLanguages"] or "{}")
			if isinstance(data, dict):
				saved = data
		except ValueError:
			log.debugWarning("AutoLang: invalid script languages in the configuration", exc_info=True)
		for script, family, label, oldId in SHARED_SCRIPTS:
			lang = saved.get(script)
			if lang is None and section.isSet(oldId):
				# Setting of the older versions of AutoLang and MultiLang
				lang = section[oldId]
			if lang in family:
				setattr(self._scriptSettings, script, lang)

	def terminate(self):
		self._terminated = True
		self._logStop()
		_removeTextHook()
		_removeSynthSwitchGuard()
		try:
			from . import editAnnouncements
			editAnnouncements.unregister()
			from . import selectionAnnouncements
			selectionAnnouncements.unregister()
		except Exception:
			log.debugWarning("AutoLang: unable to stop the announcements of copy, paste and selection", exc_info=True)
		try:
			from . import settingsUi
			settingsUi.uninstall()
		except Exception:
			log.debugWarning("AutoLang: unable to remove the settings window changes", exc_info=True)
		try:
			self.cancel()
		except Exception:
			log.debugWarning("AutoLang: unable to cancel the speech", exc_info=True)
		try:
			self.saveSettings()
		except Exception:
			log.error("AutoLang: unable to save the settings", exc_info=True)
		self._unregisterConfigSaveAction()
		audioTail.uninstall()
		synthIndexReached.unregister(self._onSynthIndexReached)
		synthDoneSpeaking.unregister(self._onSynthDoneSpeaking)
		BaseProsodyCommand.defaultValue = self._originalDefaultValueForBaseProsodyCommand
		self._synth = None
		self._lastSynth = None
		for synth, defaultConf in list(self._synthCache.values()):
			try:
				synth.cancel()
				synth.terminate()
			except Exception:
				log.debugWarning("AutoLang: unable to terminate a nested synthesizer", exc_info=True)
		self._synthCache.clear()

	@staticmethod
	def _logStop():
		"""Writes to the NVDA log why AutoLang stops, so that an unexpected switch to another synthesizer leaves a trace"""
		try:
			import traceback
			wanted = config.conf["speech"]["synth"]
			try:
				profile = config.conf.profiles[-1].name or "normal configuration"
			except Exception:
				profile = "unknown"
			caller = "".join(traceback.format_stack(limit=8)[:-2]).rstrip()
			if wanted != DRIVER_NAME:
				log.warning(
					f"AutoLang: stopping. NVDA's synthesizer setting is now {wanted!r} "
					f"(configuration profile: {profile}). If you did not choose this, check the synthesizer of that "
					f"profile. Called from:\n{caller}"
				)
			else:
				log.info(f"AutoLang: stopping (configuration profile: {profile}). Called from:\n{caller}")
		except Exception:
			log.debugWarning("AutoLang: unable to log why it stops", exc_info=True)

	@classmethod
	def check(cls):
		return True

	def _startLater(self):
		"""Things that need NVDA's window system. Called when the synthesizer starts and at every speech until they are done"""
		if self._terminated or not _wxReady():
			return
		if not self._uiInstalled:
			self._installUi()
		if not self._editsRegistered:
			self._editsRegistered = True
			try:
				from . import editAnnouncements
				editAnnouncements.register(self)
				from . import selectionAnnouncements
				selectionAnnouncements.register(self)
			except Exception:
				log.error("AutoLang: unable to start the announcements of copy, paste and selection", exc_info=True)
		self._schedulePreload(PRELOAD_START_DELAY)
		if self._ringDirty:
			self._scheduleRingRefresh()

	def _installUi(self):
		"""Adds AutoLang settings to NVDA's Tools menu. NVDA creates its menus a little after its window system, so this
		is tried again until it works"""
		try:
			from . import settingsUi
			settingsUi.install(SynthDriver)
			self._uiInstalled = True
		except (AttributeError, TypeError):
			# The menus of NVDA do not exist yet
			if self._uiAttempts < 60 and not self._uiRetryPending:
				self._uiAttempts += 1
				if _callLater(1000, self._retryInstallUi):
					self._uiRetryPending = True
		except Exception:
			self._uiInstalled = True
			log.error("AutoLang: unable to add AutoLang settings to the Tools menu", exc_info=True)

	def _retryInstallUi(self):
		self._uiRetryPending = False
		if not self._terminated and not self._uiInstalled:
			self._installUi()

	# ------------------------------------------------------------------
	# Punctuation level
	# ------------------------------------------------------------------

	def _getSymbolLocale(self, text, locale):
		"""The language whose names of symbols NVDA uses for this text, or None to leave it as NVDA decided"""
		if self.symbolMode in self.availableVoices:
			return self.symbolMode                    # always in one chosen language
		if self.symbolMode in (SYMBOLS_TEXT, SYMBOLS_CHOSEN):
			if not self.useUnicodeLanguageDetection:
				return self._voice
			lang = languageDetection.detectTextLanguage(text, self._scriptSettings)
			lang = self.allowedLanguage(lang) if lang else self._voice
			if self.symbolMode == SYMBOLS_CHOSEN and lang not in self.symbolLanguages:
				return self._voice
			return lang
		return self._voice

	@staticmethod
	def _nvdaSymbolLevel():
		try:
			return int(config.conf["speech"]["symbolLevel"])
		except Exception:
			return -1

	def languageLevelsActive(self):
		"""True while the punctuation levels of the languages are used. Changing NVDA's level (NVDA+P, or NVDA's
		Speech settings) always wins: from then on NVDA's level is used for every language, until the user turns the
		levels of the languages on again in the AutoLang settings"""
		if self.symbolBase == FOLLOW_NVDA:
			return False
		now = self._nvdaSymbolLevel()
		if self.symbolBase >= 0 and now != self.symbolBase:
			self.symbolBase = FOLLOW_NVDA
			if any(s.symbolLevel is not None for s in self._settings.values()) and not self._symbolNoticeGiven:
				self._symbolNoticeGiven = True
				try:
					import ui
					# Translators: Spoken once when the user changes NVDA's punctuation level while languages have their own
					_callLater(300, ui.message, _("AutoLang: NVDA's punctuation level is now used for every language."))
				except Exception:
					pass
			return False
		return True

	def setLanguageLevelsActive(self, on):
		self.symbolBase = self._nvdaSymbolLevel() if on else FOLLOW_NVDA
		self._symbolNoticeGiven = False

	def _getSymbolLevelForText(self, text, symbolLevel):
		"""Called for every piece of text that NVDA prepares. Returns the level for the language of the text, or None"""
		if not self.languageLevelsActive():
			return None
		if not self.useUnicodeLanguageDetection:
			lang = self._voice
		else:
			lang = self.allowedLanguage(languageDetection.detectTextLanguage(text, self._scriptSettings) or self._voice)
		settings = self._settings.get(lang)
		if settings is None or settings.symbolLevel is None:
			return None
		# Only replace the level chosen by the user in NVDA. Leave levels that NVDA forces (for example when spelling)
		if int(symbolLevel) != self._nvdaSymbolLevel():
			return None
		level = settings.symbolLevel
		try:
			return characterProcessing.SymbolLevel(level)
		except Exception:
			return level

	# ------------------------------------------------------------------
	# Supported settings.
	# NVDA's Speech settings show only the default language. Everything else is in AutoLang's own window, which is
	# opened from NVDA's Tools menu (see settingsUi). The settings ring gets more while it is built (see _refreshRing)
	# ------------------------------------------------------------------

	_languageSetting = DriverSetting("editLang", _("Language to set up"), availableInSettingsRing=True, useConfig=False)

	_generalSettings = (
		DriverSetting("voice", _("&Default language"), availableInSettingsRing=True),
	)

	def _get_supportedSettings(self):
		if not self._ringMode:
			return list(self._generalSettings)
		settings = [self._languageSetting]
		try:
			settings.extend(self._getLanguageBlock(self._ringLang, self._ringSynth))
		except Exception:
			log.debugWarning("AutoLang: unable to build the settings of the language", exc_info=True)
		settings.extend(self._generalSettings)
		return settings

	def _get_initialSettingsRingSetting(self):
		"""The settings ring starts with the rate of the language, like in NVDA"""
		settings = list(self.supportedSettings)
		for i, s in enumerate(settings):
			if s.availableInSettingsRing and s.id.startswith(LANG_PREFIX) and s.id.endswith("_rate"):
				return i
		for i, s in enumerate(settings):
			if s.availableInSettingsRing:
				return i
		return None

	def _eligibleSubSettings(self, synthName):
		info = self._subSettingsInfo.get(synthName)
		if not info:
			return []
		return [s for s in info if s.id not in SKIPPED_SUB_SETTINGS and not s.id.startswith("_")]

	def _orderedSubSettings(self, synthName):
		"""Settings of the synthesizer: the usual ones first, then the ones only this synthesizer has"""
		available = OrderedDict((s.id, s) for s in self._eligibleSubSettings(synthName))
		main = [available.pop(id) for id in MAIN_SETTINGS_ORDER if id in available]
		return main, list(available.values())

	def _getLanguageBlock(self, lang, synthName):
		"""Settings of one language, for the settings ring"""
		langName = _languageName(lang)
		block = [self._getProxy(lang, synthName, langName, _PseudoSetting("synth", _("Synthesizer")))]
		if synthName not in self._synthCache and not self._isFailed(synthName) and self._allowLoad:
			try:
				self._loadSynth(synthName)
			except Exception:
				self._failedSynths[synthName] = time.monotonic()
				log.error(f"AutoLang: unable to load the {synthName} synthesizer", exc_info=True)
		main, others = self._orderedSubSettings(synthName)
		if main or others:
			block.extend(self._getProxy(lang, synthName, langName, s) for s in main)
			block.extend(self._getProxy(lang, synthName, langName, s) for s in others)
		return block

	def _makeProxyId(self, lang, synthName, settingId):
		# The identifier must be lowercase, because NVDA builds the name of the attribute with the list
		# of available values using str.capitalize()
		if settingId in PSEUDO_IDS:
			return f"{LANG_PREFIX}{lang}_{settingId}".lower()
		return f"{LANG_PREFIX}{lang}_{synthName}_{settingId}".lower()

	def _getProxy(self, lang, synthName, langName, setting):
		id = self._makeProxyId(lang, synthName, setting.id)
		entry = self._proxyById.get(id)
		if entry is None:
			entry = (lang, synthName, setting, self._makeProxySetting(id, langName, setting))
			self._proxyById[id] = entry
		return entry[3]

	def _makeProxySetting(self, id, langName, setting):
		# Translators: Label of a setting of the settings ring that belongs to one language.
		# {language} is the name of the language, {setting} is the name of the setting, e.g. "Rate".
		label = _("{language}: {setting}").format(language=langName, setting=setting.displayName)
		ring = setting.id in RING_SETTINGS or setting.id == "synth"
		if isinstance(setting, NumericDriverSetting):
			return NumericDriverSetting(
				id, label, availableInSettingsRing=ring, defaultVal=setting.defaultVal,
				minVal=setting.minVal, maxVal=setting.maxVal, minStep=setting.minStep,
				normalStep=setting.normalStep, largeStep=setting.largeStep,
				displayName=label, useConfig=False,
			)
		if isinstance(setting, BooleanDriverSetting):
			return BooleanDriverSetting(
				id, label, availableInSettingsRing=ring, displayName=label,
				defaultVal=setting.defaultVal, useConfig=False,
			)
		return DriverSetting(id, label, availableInSettingsRing=ring, defaultVal=setting.defaultVal, displayName=label, useConfig=False)

	def __getattr__(self, name):
		# Called only when the normal lookup fails. Handles the settings of the languages in the settings ring
		if name.startswith("_") or "_proxyById" not in self.__dict__:
			raise AttributeError(name)
		entry = self._proxyById.get(name)
		if entry is not None:
			return self._getLangValue(*entry[:3])
		if name.startswith("availableLang_") and name.endswith("s"):
			entry = self._proxyById.get(LANG_PREFIX + name[len("availableLang_"):-1])
			if entry is not None:
				return self._getLangAvailableValues(*entry[:3])
		raise AttributeError(name)

	def __setattr__(self, name, value):
		if name.startswith(LANG_PREFIX) and "_proxyById" in self.__dict__:
			entry = self._proxyById.get(name)
			if entry is not None:
				self._setLangValue(*entry[:3], value)
				return
		super().__setattr__(name, value)

	# ------------------------------------------------------------------
	# Settings of one language
	# ------------------------------------------------------------------

	def _getLangAvailableValues(self, lang, synthName, setting):
		"""The values of a list setting, as an OrderedDict of StringParameterInfo"""
		if setting.id == "synth":
			return OrderedDict((id, StringParameterInfo(id, name)) for id, name in self.getSynthChoices(lang))
		if setting.id == "symbolLevel":
			return OrderedDict((id, StringParameterInfo(id, name)) for id, name in _symbolLevelOptions())
		if setting.id == "voice":
			voices = self.getVoicesForLanguage(synthName, lang)
			settings = self._settings[lang]
			chosen = settings.params.get("voice") if settings.synth == synthName else None
			if chosen is not None and chosen not in voices:
				# a voice of another language that was chosen for this one stays in the list
				every = self._synthCache[synthName][0].availableVoices if synthName in self._synthCache else {}
				if chosen in every:
					voices = OrderedDict(voices)
					voices[chosen] = every[chosen]
			return voices
		return self._getAvailableValues(synthName, setting.id)

	def _getAvailableValues(self, synthName, settingId):
		"""The values that the synthesizer itself has for a list setting"""
		entry = self._synthCache.get(synthName)
		if entry is None:
			return OrderedDict()
		attr = f"available{settingId.capitalize()}s"
		try:
			values = getattr(entry[0], attr)
		except Exception:
			log.debugWarning(f"AutoLang: unable to get {attr} of {synthName}", exc_info=True)
			return OrderedDict()
		if settingId == "variant" and PLAIN_VARIANT in values:
			values = OrderedDict(values)
			# Translators: The variant that eSpeak NG calls "none": its voice as it is, without a variant
			values[PLAIN_VARIANT] = StringParameterInfo(PLAIN_VARIANT, _("Standard"))
		return values

	def _getLangValue(self, lang, synthName, setting):
		settings = self._settings[lang]
		if setting.id == "synth":
			return settings.synth
		if setting.id == "sendLang":
			return settings.sendLang
		if setting.id == "symbolLevel":
			return LEVEL_NVDA if settings.symbolLevel is None else settings.symbolLevel
		value = setting.defaultVal
		entry = self._synthCache.get(synthName)
		if entry is not None and setting.id in entry[1]:
			value = entry[1][setting.id]
		if settings.synth == synthName and setting.id in settings.params:
			value = settings.params[setting.id]
		if not isinstance(setting, (NumericDriverSetting, BooleanDriverSetting)):
			# A list setting must show a value that is in its list
			values = self._getLangAvailableValues(lang, synthName, setting)
			if values and value not in values:
				value = next(iter(values))
		return value

	def _setLangValue(self, lang, synthName, setting, value):
		"""Called by the settings ring"""
		settings = self._settings[lang]
		if setting.id == "synth":
			if value in self.availableSynths and value != settings.synth:
				self.selectSynth(lang, value)
				self._commitRing()
			return
		if setting.id == "symbolLevel":
			if value == LEVEL_NVDA:
				settings.symbolLevel = None
			elif value in _symbolLevels():
				settings.symbolLevel = value
			return
		if settings.synth != synthName:
			return
		value = self._checkValue(lang, synthName, setting, value)
		if value is None:
			return
		settings.params[setting.id] = value
		self._appliedState.pop(synthName, None)

	def _checkValue(self, lang, synthName, setting, value):
		"""Returns the value in the form that the setting accepts, or None"""
		if isinstance(setting, NumericDriverSetting):
			try:
				value = int(value)
			except (TypeError, ValueError):
				return None
			return max(setting.minVal, min(setting.maxVal, value))
		if isinstance(setting, BooleanDriverSetting):
			return bool(value)
		if value not in self._getLangAvailableValues(lang, synthName, setting):
			return None
		return value

	def _set_editLang(self, lang):
		"""The language to set up was changed, for example with the settings ring"""
		if lang in self.availableVoices and lang != self._editLang:
			self._editLang = lang
			self._commitRing()

	def _get_editLang(self):
		return self._editLang

	def _get_availableEditlangs(self):
		return self.availableVoices

	# ------------------------------------------------------------------
	# Used by the settings windows (see settingsUi)
	# ------------------------------------------------------------------

	def getLanguageChoices(self):
		return [(id, info.displayName) for id, info in self.availableVoices.items()]

	def setEditLanguage(self, lang):
		if lang in self.availableVoices:
			self._editLang = lang

	def getSynthName(self, lang):
		return self._settings[lang].synth

	def getSynthDisplayName(self, name):
		info = self.availableSynths.get(name)
		return info.displayName if info is not None else name

	def selectSynth(self, lang, synthName):
		"""Chooses the synthesizer of a language, with its first voice and first variant. The voice, rate, pitch and
		other settings of the language belong to one synthesizer: those of the previous one are kept for the next time
		it is chosen, and those that this one had before come back"""
		settings = self._settings[lang]
		if synthName == settings.synth or synthName not in self.availableSynths:
			return
		settings.others[settings.synth] = settings.params
		settings.synth = synthName
		settings.params = dict(settings.others.pop(synthName, {}))
		settings.firstValues = "voice" not in settings.params
		self._fillFirstValues(synthName)
		self._appliedState.pop(synthName, None)

	def _fillFirstValues(self, synthName):
		"""Gives the languages that wait for it (firstValues) the first voice and the first variant of the synthesizer.
		Does nothing while the synthesizer is not started: choosing it in the settings window must not take time"""
		if synthName not in self._synthCache:
			return
		synth = self._synthCache[synthName][0]
		for lang, settings in list(self._settings.items()):
			if settings.synth != synthName or not settings.firstValues:
				continue
			for id in FIRST_VALUE_SETTINGS:
				if id in settings.params or not synth.isSupported(id):
					continue
				values = self.getVoicesForLanguage(synthName, lang) if id == "voice" else self._getAvailableValues(synthName, id)
				first = next(iter(values), None)
				if first is not None:
					settings.params[id] = first
			settings.firstValues = False

	def ensureSynthLoaded(self, name):
		"""Starts the synthesizer if needed. Returns False if it cannot be started"""
		if name in self._synthCache:
			return True
		try:
			self._loadSynth(name)
			self._failedSynths.pop(name, None)
			return True
		except Exception:
			self._failedSynths[name] = time.monotonic()
			log.error(f"AutoLang: unable to load the {name} synthesizer", exc_info=True)
			return False

	def _encodeSynthLanguages(self):
		"""What is known about the languages of the synthesizers, in a form that can be saved"""
		data = {}
		for name, languages in self._synthLanguages.items():
			if name not in self._synthLanguagesTime:
				continue
			if languages is False:
				data[name] = {"languages": [], "failed": True, "time": self._synthLanguagesTime[name]}
			else:
				data[name] = {"languages": None if languages is UNKNOWN else sorted(languages), "time": self._synthLanguagesTime[name]}
		return data

	def _loadSynthLanguages(self, text):
		"""Takes what was found out in earlier sessions, so that the synthesizers need not be started again"""
		try:
			data = json.loads(text or "{}")
		except ValueError:
			log.debugWarning("AutoLang: invalid synthesizer languages in the configuration", exc_info=True)
			return
		if not isinstance(data, dict):
			return
		now = time.time()
		for name, entry in data.items():
			if name in self._synthLanguages or name not in self.availableSynths or not isinstance(entry, dict):
				continue
			stamp, languages = entry.get("time"), entry.get("languages")
			failed = entry.get("failed") is True
			maxAge = SYNTH_FAILURE_MAX_AGE if failed else SYNTH_LANGUAGES_MAX_AGE
			if not isinstance(stamp, (int, float)) or now - stamp > maxAge:
				continue
			if failed:
				self._synthLanguages[name] = False
			elif languages is None:
				self._synthLanguages[name] = UNKNOWN
			elif isinstance(languages, list) and all(isinstance(lang, str) for lang in languages):
				self._synthLanguages[name] = set(languages)
			else:
				continue
			self._synthLanguagesTime[name] = stamp

	def _computeSynthLanguages(self, name):
		"""The languages that the voices of the synthesizer speak, or UNKNOWN"""
		try:
			voices = self._synthCache[name][0].availableVoices
			languages = {_baseLanguage(getattr(voice, "language", None)) for voice in voices.values()}
		except Exception:
			log.debugWarning(f"AutoLang: unable to read the voices of {name}", exc_info=True)
			return UNKNOWN
		languages.discard(None)
		return languages or UNKNOWN

	def getSynthChoices(self, lang):
		"""[(id, name)] of the synthesizers that can speak the language. This only uses what is already known, so it
		is instant. A synthesizer whose languages are not known yet is listed, because it may speak the language.
		The synthesizer in use is always in the list"""
		current = self._settings[lang].synth
		choices = []
		for name, info in self.availableSynths.items():
			if name != current:
				languages = self._synthLanguages.get(name, UNKNOWN)
				if languages is False or (languages is not UNKNOWN and lang not in languages):
					continue
			choices.append((name, info.displayName))
		return choices

	def _probeSynth(self, name):
		"""Finds out the languages of a synthesizer that is not in use: starts it, reads its voices and stops it"""
		synth = None
		try:
			synth = _getSynthInstance(name)
			_guardSynthModule(name)
			_detachFromConfig(synth)
			voices = synth.availableVoices
			languages = {_baseLanguage(getattr(voice, "language", None)) for voice in voices.values()}
			languages.discard(None)
			result = languages or UNKNOWN
		except Exception:
			log.debugWarning(f"AutoLang: unable to check the languages of the {name} synthesizer", exc_info=True)
			result = False
		finally:
			if synth is not None:
				try:
					synth.terminate()
				except Exception:
					log.debugWarning(f"AutoLang: unable to stop the {name} synthesizer after checking it", exc_info=True)
		self._synthLanguages[name] = result
		self._synthLanguagesTime[name] = time.time()

	def ensureProbing(self):
		"""Starts finding out the languages of the synthesizers that are not known yet, in the background"""
		self._fillProbeQueue()
		self._startChain(0)

	def _fillProbeQueue(self):
		for name in self.availableSynths:
			if name not in self._synthLanguages and name not in self._synthCache and name not in self._probeQueue:
				self._probeQueue.append(name)

	def getVoicesForLanguage(self, synthName, lang):
		"""The voices of the synthesizer that speak the language, in its own order, but the usual forms of the language
		first (eSpeak NG begins with English as spoken in the Caribbean). If it reports no languages, or none of its
		voices speaks this language, all voices are returned so that the user is never left without a choice"""
		entry = self._synthCache.get(synthName)
		if entry is None:
			return OrderedDict()
		try:
			voices = entry[0].availableVoices
		except Exception:
			return OrderedDict()
		matching = [(id, v) for id, v in voices.items() if _baseLanguage(getattr(v, "language", None)) == lang]
		matching.sort(key=lambda item: not _isMainForm(item[1].language, lang))
		return OrderedDict(matching) or voices

	def getDialogTitle(self, lang):
		# Translators: Title of the window with the settings of one language.
		# {language} is the name of the language, {synth} is the name of the synthesizer.
		return _("{language} - settings of {synth}").format(language=_languageName(lang), synth=self.getSynthDisplayName(self.getSynthName(lang)))

	def getDialogFields(self, lang):
		"""Description of the controls of the window with the settings of one language"""
		synthName = self._settings[lang].synth
		settings = self._settings[lang]
		fields = []
		main, others = self._orderedSubSettings(synthName)

		def add(setting):
			value = self._getLangValue(lang, synthName, setting)
			if isinstance(setting, NumericDriverSetting):
				try:
					value = max(setting.minVal, min(setting.maxVal, int(value)))
				except (TypeError, ValueError):
					value = setting.minVal
				fields.append(dict(
					id=setting.id, kind="slider", label=setting.displayName, value=value,
					min=setting.minVal, max=setting.maxVal, step=setting.minStep, largeStep=setting.largeStep,
				))
			elif isinstance(setting, BooleanDriverSetting):
				fields.append(dict(id=setting.id, kind="check", label=setting.displayName, value=bool(value)))
			else:
				# value is the one in use, also when nothing was chosen (_getLangValue): there is no empty choice
				options = [(id, info.displayName) for id, info in self._getLangAvailableValues(lang, synthName, setting).items()]
				if options:
					fields.append(dict(id=setting.id, kind="choice", label=setting.displayName, value=value, options=options))

		for setting in main:
			add(setting)
		if _symbolLevels() and self._hookActive:
			fields.append(dict(
				id="symbolLevel", kind="choice", label=_("Punctuation level of this language"), options=_symbolLevelOptions(),
				value=LEVEL_NVDA if settings.symbolLevel is None else settings.symbolLevel,
			))
		for setting in others:
			add(setting)
		return fields

	# ------------------------------------------------------------------
	# Helpers for the settings windows and the AutoLang commands
	# ------------------------------------------------------------------

	def isLanguageSetUp(self, lang):
		"""True if the user changed anything for the language"""
		settings = self._settings.get(lang)
		if settings is None:
			return False
		return settings.synth != DEFAULT_SYNTH or bool(settings.params) or settings.firstValues or settings.symbolLevel is not None

	def getSetUpLanguages(self):
		"""The default language and every checked language that the user set up, in the order of the language list"""
		return [lang for lang in self.orderedLanguages()
		        if lang == self._voice or (self.isLanguageSetUp(lang) and self.isSwitchLanguage(lang))]

	def getLanguageLabel(self, lang):
		"""Name of the language for the list of languages to set up. A language that is set up also shows its
		synthesizer, so the list tells at once which languages are ready"""
		info = self.availableVoices.get(lang)
		name = info.displayName if info is not None else lang
		if not self.isLanguageSetUp(lang):
			return name
		# Translators: An item of the list of languages to set up. {language} is the name of the language,
		# {synth} is the synthesizer chosen for it
		return _("{language} (uses {synth})").format(language=name, synth=self.getSynthDisplayName(self._settings[lang].synth))

	def getLanguageName(self, lang):
		return _languageName(lang)

	def getLanguageState(self, lang):
		"""A copy of the settings of the language, to restore them if the user cancels"""
		settings = self._settings[lang]
		return VoiceSettings(
			synth=settings.synth, sendLang=settings.sendLang, params=dict(settings.params), symbolLevel=settings.symbolLevel,
			firstValues=settings.firstValues, others=dict(settings.others),
		)

	def setLanguageState(self, lang, state):
		settings = self._settings[lang]
		settings.synth = state.synth
		settings.sendLang = state.sendLang
		settings.params = dict(state.params)
		settings.symbolLevel = state.symbolLevel
		settings.firstValues = state.firstValues
		settings.others = dict(state.others)
		self._appliedState.pop(state.synth, None)

	def resetLanguage(self, lang):
		"""Forgets the voice, rate, pitch and other values chosen for the language. The synthesizer stays"""
		settings = self._settings[lang]
		settings.params = {}
		settings.firstValues = False
		settings.symbolLevel = None
		self._appliedState.pop(settings.synth, None)

	def speakSample(self, lang):
		"""Reads a short sentence with the synthesizer and the settings of the language, even if the sentence is
		not written in the script of the language (automatic detection is not used for it)"""
		settings = self._settings[lang]
		text = SAMPLE_TEXTS.get(lang)
		if text is None:
			# Not translated: the sentence is read by the voice of the language being tested
			text = f"{_languageName(lang)}. 1, 2, 3."
		self.cancel()
		self._appliedState.pop(settings.synth, None)
		sequence = [LangChangeCommand(lang), text] if settings.sendLang else [text]
		self.speechQueue.put((lang, sequence, True))
		self.pumpSpeech()

	def setAutomaticDetection(self, enabled):
		self.useUnicodeLanguageDetection = bool(enabled)
		try:
			self.saveSettings()
		except Exception:
			log.debugWarning("AutoLang: unable to save the automatic detection", exc_info=True)

	def setDefaultLanguage(self, lang):
		"""Changes the default language the way NVDA changes a voice, so that NVDA's settings stay in step"""
		if lang not in self.availableVoices or lang == self._voice:
			return
		try:
			from synthDriverHandler import changeVoice
			changeVoice(self, lang)
		except Exception:
			log.debugWarning("AutoLang: unable to change the voice in the usual way", exc_info=True)
			self._set_voice(lang)

	def applyDialogValues(self, lang, values):
		"""Takes the values from the window with the settings of one language"""
		settings = self._settings[lang]
		synthName = settings.synth
		bySetting = {s.id: s for s in self._eligibleSubSettings(synthName)}
		defaults = self._synthCache[synthName][1] if synthName in self._synthCache else {}
		params = dict(settings.params)
		for id, value in values.items():
			if id == "symbolLevel":
				new = None if value == LEVEL_NVDA else value
				if new is not None and new != settings.symbolLevel:
					self.setLanguageLevelsActive(True)          # a level just chosen must be heard
				settings.symbolLevel = new
			elif id == "sendLang":
				settings.sendLang = bool(value)
			elif id in bySetting:
				checked = self._checkValue(lang, synthName, bySetting[id], value)
				if checked is None:
					continue
				if id not in ALWAYS_SAVED_SETTINGS and id in defaults and defaults[id] == checked:
					# Same as the synthesizer's own value: no need to keep it
					params.pop(id, None)
				else:
					params[id] = checked
		settings.params = params
		settings.firstValues = False
		self._appliedState.pop(synthName, None)

	def getNumberChoices(self):
		"""default language, the surrounding text, then the configured languages by name"""
		out = [(id, info.displayName) for id, info in self.availableNumbermodes.items()]
		for lang in self.getConfiguredLanguages():
			out.append((lang, _languageName(lang)))
		return out

	def getConfiguredLanguages(self, chosen=None):
		"""The languages offered for numbers and for the names of symbols: exactly the languages checked in the
		language list of the settings window (the default language is always checked), in its order. While every
		language is checked, every language is offered. chosen is no longer used: a language that is unchecked leaves
		these lists (setSwitchLanguages moves a number or symbol setting that used it back to the default language)"""
		return [lang for lang in self.orderedLanguages() if self.isSwitchLanguage(lang)]

	def isSwitchLanguage(self, lang):
		"""True if the language is checked in the language list (AutoLang switches to it)"""
		if lang not in self.availableVoices:
			return False
		return not self.switchLanguages or lang == self._voice or lang in self.switchLanguages

	def _loadLanguageList(self, text):
		try:
			data = json.loads(text or "[]")
		except ValueError:
			log.debugWarning("AutoLang: invalid list of languages in the configuration", exc_info=True)
			return set()
		return {lang for lang in data if lang in self.availableVoices} if isinstance(data, list) else set()

	def setSwitchLanguages(self, languages, default=None):
		"""the languages checked in the language list of the settings window: AutoLang switches only to them.
		All checked = no limit (a language added later is switched to as well). default: the default language chosen
		in the settings window (it may not be saved yet); it is always switched to.
		A number or symbol setting that names a language which is no longer checked goes back to the default language,
		so that the lists of the Number and symbol processing window always match the checked languages"""
		chosen = {lang for lang in languages if lang in self.availableVoices}
		keep = {lang for lang in (self._voice, default) if lang in self.availableVoices}
		self.switchLanguages = set() if chosen >= set(self.availableVoices) else (chosen | keep)
		self._dropUncheckedChoices()

	def _dropUncheckedChoices(self):
		if self.numberMode in self.availableVoices and not self.isSwitchLanguage(self.numberMode):
			log.debug(f"AutoLang: {self.numberMode} is no longer checked; numbers are read in the default language")
			self.numberMode = NUMBERS_DEFAULT
		if self.symbolMode in self.availableVoices and not self.isSwitchLanguage(self.symbolMode):
			log.debug(f"AutoLang: {self.symbolMode} is no longer checked; symbol names are read in the default language")
			self.symbolMode = SYMBOLS_DEFAULT

	def orderedLanguages(self):
		"""all languages for the lists: English first, then the Indian languages, then the others; each part by name"""
		key = lambda lang: _languageName(lang).lower()
		group = lambda lang: 0 if lang == "en" else 1 if lang in INDIAN_LANGUAGES else 2
		return sorted(self.availableVoices, key=lambda lang: (group(lang), key(lang)))

	def getNumberSymbolFields(self):
		"""The window "Number and symbol processing": numbers and symbols are set up the same way"""
		return [
			# Translators: A list in the Number and symbol processing window
			dict(id="numberMode", kind="choice", label=_("Language for numbers"), options=self.getNumberChoices(), value=self.numberMode),
			# Translators: A list in the Number and symbol processing window
			dict(id="numberGrouping", kind="choice", label=_("Number reading style"), options=self.getGroupingChoices(), value=self.numberGrouping),
			# Translators: A check box in the Number and symbol processing window
			dict(id="longNumbers", kind="check", label=_("Read &long numbers digit by digit (such as account and mobile numbers)"),
			     value=bool(self.longNumbers)),
			# Translators: The number after the check box "Read long numbers digit by digit"
			dict(id="longNumberDigits", kind="number", label=_("Minimum number of digits in a long number"),
			     min=LONG_NUMBER_MIN, max=LONG_NUMBER_MAX, value=int(self.longNumberDigits)),
			# Translators: A list in the Number and symbol processing window
			dict(id="symbolMode", kind="choice", label=_("Language for symbol names"), options=self.getSymbolChoices(), value=self.symbolMode),
			# Translators: A check box in the Number and symbol processing window
			dict(id="languageLevels", kind="check", label=_("Use the &punctuation level set for each language (pressing NVDA+P turns this off)"),
			     value=self.languageLevelsActive()),
		]

	def applyNumberSymbolValues(self, values):
		if "numberMode" in values: self.numberMode = values["numberMode"]
		if "numberGrouping" in values: self.setNumberGrouping(values["numberGrouping"])
		if "longNumbers" in values: self.longNumbers = bool(values["longNumbers"])
		if "longNumberDigits" in values:
			try: self.longNumberDigits = max(LONG_NUMBER_MIN, min(LONG_NUMBER_MAX, int(values["longNumberDigits"])))
			except (TypeError, ValueError): pass
		if "symbolMode" in values: self.symbolMode = values["symbolMode"]
		if "symbolLanguages" in values:
			self.symbolLanguages = {lang for lang in values["symbolLanguages"] if lang in self.availableVoices}
		if "languageLevels" in values and bool(values["languageLevels"]) != self.languageLevelsActive():
			self.setLanguageLevelsActive(bool(values["languageLevels"]))

	def getGroupingChoices(self):
		return [
			# Translators: Choices of "Number reading style"
			(GROUPING_WHOLE, _("Whole number (12345)")),
			("1", _("Single digits (1 2 3 4 5)")),
			("2", _("Groups of two digits (12 34 5)")),
			("3", _("Groups of three digits (123 45)")),
		]

	def setNumberGrouping(self, value):
		if value in GROUPINGS:
			self.numberGrouping = value

	def getSymbolChoices(self):
		"""like the numbers: default language, the surrounding text, then the configured languages by name"""
		out = [(id, info.displayName) for id, info in self.availableSymbolmodes.items() if id != SYMBOLS_CHOSEN]
		for lang in self.getConfiguredLanguages():
			out.append((lang, _languageName(lang)))
		return out

	def applyMainValues(self, defaultLanguage, numberMode, symbolMode, numberGrouping=None, languageLevels=None):
		"""Takes the values of the main AutoLang window"""
		self.numberMode = numberMode
		self.symbolMode = symbolMode
		if numberGrouping is not None: self.setNumberGrouping(numberGrouping)
		if languageLevels is not None and languageLevels != self.languageLevelsActive():
			self.setLanguageLevelsActive(languageLevels)
		self.setDefaultLanguage(defaultLanguage)

	def getScriptFields(self):
		"""Language detection: automatic detection, the languages to switch to, short pieces, and the languages of
		the shared scripts"""
		fields = [
			dict(id="useUnicodeLanguageDetection", kind="check", label=_("Find the language automatically from the script"), value=bool(self.useUnicodeLanguageDetection)),
			# Translators: A setting of language detection
			dict(id="minSwitchLetters", kind="number", label=_("Do not switch for a piece of fewer letters than (0 = always switch)"),
			     min=0, max=20, value=int(self.minSwitchLetters or 0)),
		]
		for script, family, label, oldId in SHARED_SCRIPTS:
			options = [(id, info.displayName) for id, info in self.availableVoices.items() if id in family]
			fields.append(dict(id=script, label=label, options=options, value=getattr(self._scriptSettings, script)))
		return fields

	def applyScriptValues(self, values):
		for script, family, label, oldId in SHARED_SCRIPTS:
			if values.get(script) in family:
				setattr(self._scriptSettings, script, values[script])
		if "useUnicodeLanguageDetection" in values:
			self.useUnicodeLanguageDetection = bool(values["useUnicodeLanguageDetection"])
		if "switchLanguages" in values:
			self.setSwitchLanguages(values["switchLanguages"])
		if "minSwitchLetters" in values:
			try: self.minSwitchLetters = max(0, min(20, int(values["minSwitchLetters"])))
			except (TypeError, ValueError): pass

	# ------------------------------------------------------------------
	# The settings ring (NVDA+Control+arrows)
	# ------------------------------------------------------------------

	def _commitRing(self):
		"""The language or the synthesizer of the settings ring changed. Start the synthesizer and rebuild the ring"""
		settings = self._settings[self._editLang]
		self._appliedState.pop(settings.synth, None)
		self._refreshRing()

	def _scheduleRingRefresh(self):
		if self._ringRefreshPending or self._terminated:
			return
		if _callAfter(self._doRingRefresh):
			self._ringRefreshPending = True

	def _doRingRefresh(self):
		self._ringRefreshPending = False
		self._refreshRing()

	def _refreshRing(self):
		"""Makes the settings ring use the settings of the language to set up"""
		try:
			import globalVars
			ring = globalVars.settingsRing
			if ring is None or synthDriverHandler.getSynth() is not self:
				return
			self._ringLang = self._editLang
			self._ringSynth = self._settings[self._editLang].synth
			self._ringMode = True
			self._allowLoad = True
			try:
				ring.updateSupportedSettings(self)
			finally:
				self._ringMode = False
				self._allowLoad = False
			self._ringDirty = False
		except Exception:
			self._ringMode = False
			self._allowLoad = False
			log.debugWarning("AutoLang: unable to refresh the settings ring", exc_info=True)

	# ------------------------------------------------------------------
	# Nested synthesizers
	# ------------------------------------------------------------------

	def _loadSynth(self, name):
		"""Returns the cached instance of the nested synthesizer, creating it if needed. May raise an exception"""
		entry = self._synthCache.get(name)
		if entry is not None:
			return entry
		synth = _getSynthInstance(name)
		_guardSynthModule(name)
		defaultConf = {}
		try:
			for setting in synth.supportedSettings:
				if not hasattr(synth, setting.id):
					setattr(synth, setting.id, setting.defaultVal)
				defaultConf[setting.id] = getattr(synth, setting.id)
			_detachFromConfig(synth)
		except Exception:
			try:
				synth.terminate()
			except Exception:
				pass
			raise
		entry = (synth, defaultConf)
		self._synthCache[name] = entry
		self._subSettingsInfo[name] = list(synth.supportedSettings)
		self._synthLanguages[name] = self._computeSynthLanguages(name)
		self._synthLanguagesTime[name] = time.time()
		self._fillFirstValues(name)
		log.debug(f"AutoLang: loaded the {name} synthesizer")
		if name == self._settings[self._editLang].synth:
			# The settings ring needs to know the settings of this synthesizer
			self._ringDirty = True
			if self._ready:
				self._scheduleRingRefresh()
		return entry

	def _isFailed(self, name):
		failedAt = self._failedSynths.get(name)
		if failedAt is None:
			return False
		if time.monotonic() - failedAt > FAILURE_COOLDOWN:
			del self._failedSynths[name]
			return False
		return True

	def _schedulePreload(self, delay):
		"""Loads the synthesizers in advance, one by one while NVDA is idle, so that the first switch to a language
		does not freeze the screen reader. Afterwards the other synthesizers are checked for their languages"""
		if not self.preloadSynths or self._terminated:
			return
		for lang in [self._voice] + list(self._settings):
			name = self._settings[lang].synth
			if name not in self._synthCache and name not in self._preloadQueue:
				self._preloadQueue.append(name)
		self._fillProbeQueue()
		self._startChain(delay)

	def _startChain(self, delay):
		if self._terminated or self._preloadRunning or not (self._preloadQueue or self._probeQueue):
			return
		if _callLater(delay, self._preloadStep):
			self._preloadRunning = True
			self._preloadWanted = False
		else:
			# NVDA has not created its window system yet. Try again at the first speech
			self._preloadWanted = True

	def _preloadStep(self):
		if self._terminated:
			self._preloadRunning = False
			return
		# Do not interrupt the speech: try again a little later
		if self._synth is not None or not self.speechQueue.empty():
			_callLater(PRELOAD_INTERVAL, self._preloadStep)
			return
		if self._preloadQueue:
			name = self._preloadQueue.pop(0)
			if name not in self._synthCache and not self._isFailed(name):
				try:
					self._loadSynth(name)
				except Exception:
					self._failedSynths[name] = time.monotonic()
					log.error(f"AutoLang: unable to load the {name} synthesizer", exc_info=True)
		elif self._probeQueue:
			name = self._probeQueue.pop(0)
			if name not in self._synthLanguages and name not in self._synthCache:
				self._probeSynth(name)
		if self._preloadQueue or self._probeQueue:
			_callLater(PRELOAD_INTERVAL, self._preloadStep)
		else:
			self._preloadRunning = False

	def _getSynth(self, lang):
		"""Returns the nested synthesizer for the language with the language settings applied.
		Never raises: if the configured synthesizer is unavailable, a fallback one is used for the time being"""
		settings = self._settings[lang]
		candidates = [settings.synth]
		for name in (self._settings[self._voice].synth, DEFAULT_SYNTH):
			if name not in candidates:
				candidates.append(name)
		for name in candidates:
			if self._isFailed(name):
				continue
			try:
				synth, defaultConf = self._loadSynth(name)
			except Exception:
				self._failedSynths[name] = time.monotonic()
				log.error(f"AutoLang: unable to load the {name} synthesizer", exc_info=True)
				continue
			if name != settings.synth:
				self._reportFallback(lang, settings.synth, name)
			params = settings.params if name == settings.synth else {}
			state = (lang, _encodeParams(params))
			if self._appliedState.get(name) != state:
				try:
					self._applySettings(synth, defaultConf, params, lang)
					self._appliedState[name] = state
				except Exception:
					log.error(f"AutoLang: unable to apply the settings to the {name} synthesizer", exc_info=True)
			return synth
		return None

	def _reportFallback(self, lang, wanted, used):
		"""Tells the user once per session that a synthesizer could not start, so that a wrong voice is not a mystery"""
		if wanted in self._reportedFailures or self._starting:
			return
		self._reportedFailures.add(wanted)
		# Translators: Spoken when the synthesizer chosen for a language cannot start.
		# {synth} is that synthesizer, {language} the language, {fallback} the synthesizer used instead
		message = _("AutoLang: {synth} could not start. {language} is read with {fallback}.").format(
			synth=self.getSynthDisplayName(wanted), language=_languageName(lang), fallback=self.getSynthDisplayName(used),
		)
		log.warning(message)
		try:
			import ui
			# Later, so that the message does not interrupt the speech that is being prepared now
			_callLater(500, ui.message, message)
		except Exception:
			pass

	def _onNestedSynthGaveUp(self, name):
		"""A nested synthesizer failed to speak several times and asked NVDA to switch to another synthesizer. It is put
		aside for FAILURE_COOLDOWN seconds; the speech goes on with the fallback synthesizer"""
		if self._terminated:
			return
		self._failedSynths[name] = time.monotonic()
		self._appliedState.pop(name, None)
		entry = self._synthCache.get(name)
		if entry is not None and self._synth is entry[0]:
			# it may never say that it finished: do not wait for it
			try:
				entry[0].cancel()
			except Exception:
				log.debugWarning(f"AutoLang: unable to stop the {name} synthesizer", exc_info=True)
			self._synth = None
			self._piece = None
			if not _callAfter(self._continueAfterError):
				self._continueAfterError()
		if name not in self._reportedFailures:
			self._reportedFailures.add(name)
			# Translators: Spoken when a synthesizer used by AutoLang stops working. {synth} is its name
			message = _("AutoLang: {synth} stopped speaking. Another voice is used for a minute.").format(synth=self.getSynthDisplayName(name))
			try:
				import ui
				_callLater(500, ui.message, message)
			except Exception:
				pass

	def _applySettings(self, synth, defaultConf, params, lang):
		"""Gives the nested synthesizer the settings of the language. A setting that was not chosen gets the
		synthesizer's own value, so that the settings of another language never stay behind"""
		# A synthesizer may have a language setting that decides which voices exist, so it comes first
		if synth.isSupported("language"):
			self._setSynthValue(synth, "language", params.get("language", defaultConf.get("language")))
		if synth.isSupported("voice"):
			voice = params.get("voice")
			if voice is None or voice not in synth.availableVoices:
				# Not chosen (settings saved before version 2026.12.10), or no longer installed: the synthesizer's own
				# voice, if it speaks this language, else the first voice that does
				try:
					voices = self.getVoicesForLanguage(synth.name, lang)
					default = defaultConf.get("voice")
					voice = default if (not voices or default in voices) else next(iter(voices))
				except Exception:
					log.debugWarning(f"AutoLang: unable to choose a voice of {synth.name}", exc_info=True)
					voice = defaultConf.get("voice")
			if voice is not None and voice in synth.availableVoices:
				self._setSynthValue(synth, "voice", voice)
		for setting in synth.supportedSettings:
			if setting.id in ("language", "voice"):
				continue
			if setting.id in params:
				val = params[setting.id]
			elif setting.useConfig and setting.id in defaultConf:
				val = defaultConf[setting.id]
			else:
				continue
			self._setSynthValue(synth, setting.id, val)

	def _setSynthValue(self, synth, settingId, value):
		if value is None:
			return
		try:
			if getattr(synth, settingId) != value:
				setattr(synth, settingId, value)
		except Exception:
			log.debugWarning(f"AutoLang: unable to set {settingId} of {synth.name}", exc_info=True)

	# ------------------------------------------------------------------
	# Speech
	# ------------------------------------------------------------------

	# One nested synthesizer speaks at a time. The next piece starts when two things are true:
	# 1. the synthesizer reported that it finished THIS piece. The report carries no name of the speech it belongs to,
	#    and the report of a cancelled speech can come late, when the next speech of the same synthesizer has begun. So
	#    every piece ends with a mark (an index), and a report that comes before the mark right after a cancel is the
	#    one of the cancelled speech.
	# 2. if the next piece needs another voice: the sound of this piece is over (see audioTail). A piece for the same
	#    voice starts at once, so that long reading in one language has no gaps.

	def _onSynthDoneSpeaking(self, synth):
		"""Called in any thread"""
		if synth is self:
			return
		piece = self._piece
		now = time.monotonic()
		cancelledAt, count = self._cancelledSynths.pop(synth, (0, 0))
		if piece is None or piece.synth is not synth:
			if count > 1:
				self._cancelledSynths[synth] = (cancelledAt, count - 1)
			if count and piece is None and self._held is None:
				synthDoneSpeaking.notify(synth=self)
			return
		if count and piece.endReached is None and (synth.name in self._reportsMarks or now - cancelledAt < 0.025):
			log.debug(f"AutoLang: {synth.name} reported the end of a speech that was cancelled")
			if count > 1:
				self._cancelledSynths[synth] = (cancelledAt, count - 1)
			_callAfter(self._watchPiece, piece, 0)
			return
		if piece.endReached is not None:
			self._reportsMarks.add(synth.name)
			if self._playsElsewhere(synth) and now - piece.endReached < 0.03:
				# the mark came together with the report, so before the end of the sound; it comes once more at the end
				self._remoteTail = now + audioTail.MAX_BUFFER
		if not _callAfter(self._pieceDone, piece):
			self._pieceDone(piece)

	@staticmethod
	def _playsElsewhere(synth):
		"""NVDA's 32-bit SAPI 5 driver has the same early report as the 64-bit one, but plays in a process of its own"""
		return synth.name == "sapi5_32"

	def _pieceDone(self, piece):
		"""The synthesizer finished the piece (main thread). Between its report and this call the speech may have been
		cancelled and another piece started: then there is nothing to do"""
		if piece is not self._piece:
			return
		self._piece = None
		self._synth = None
		self._tailSynth = piece.synth
		self._tailLimit = time.monotonic() + MAX_TAIL
		self.pumpSpeech()

	def _watchPiece(self, piece, silent):
		"""A report was taken for the one of a cancelled speech. If it belonged to this piece after all (a synthesizer
		that failed to speak), no other report will come: go on when nothing has been heard for a while"""
		if piece is not self._piece or self._terminated:
			return
		left = audioTail.remaining(piece.synth)
		if left is None:
			over = time.monotonic() - piece.started > 2 + piece.length / 8
		else:
			silent = 0 if left > 0 or self._paused else silent + 1
			over = silent >= 5
		if over:
			log.debugWarning(f"AutoLang: {piece.synth.name} did not report the end of its speech")
			self._pieceDone(piece)
		else:
			_callLater(250, self._watchPiece, piece, silent)

	def _onSynthIndexReached(self, synth, index):
		"""Called in any thread"""
		if synth is self:
			return
		piece = self._piece
		if piece is not None and piece.synth is synth and piece.endIndex == index:
			if piece.endReached is None:
				piece.endReached = time.monotonic()
		elif self._remoteTail and synth is self._tailSynth:
			self._remoteTail = 0.0
			self._onQuiet()
		if index not in self._ownMarks:
			synthIndexReached.notify(synth=self, index=index)

	def _markEnd(self, synth, speechSequence):
		"""Returns (sequence with an index after its last text, that index). NVDA's own index is used if there is one"""
		supported = getattr(synth, "supportedCommands", None)
		if not supported or IndexCommand not in supported:
			return speechSequence, None
		for item in speechSequence:
			if isinstance(item, IndexCommand):
				self._lastIndex = item.index
				self._ownMarks.pop(item.index, None)
		for item in reversed(speechSequence):
			if isinstance(item, IndexCommand):
				return speechSequence, item.index
			if isinstance(item, str):
				break
		# far from the indexes that NVDA uses now
		while True:
			self._markCount = (self._markCount + 1) % 2000
			mark = (self._lastIndex + 4000 + self._markCount) % MAX_INDEX + 1
			if mark not in self._ownMarks:
				break
		self._ownMarks[mark] = True
		while len(self._ownMarks) > 200:
			self._ownMarks.popitem(last=False)
		return speechSequence + [IndexCommand(mark)], mark

	def _tailLeft(self):
		"""The seconds of sound of the last voice that are still to be heard"""
		synth = self._tailSynth
		if synth is None:
			return 0.0
		now = time.monotonic()
		if self._paused:
			self._tailLimit = max(self._tailLimit, now + MAX_TAIL)
		if self._playsElsewhere(synth):
			left = self._remoteTail - now
		else:
			left = audioTail.remaining(synth) or 0.0
		left = min(left, self._tailLimit - now)
		if left <= 0:
			self._tailSynth = None
			self._remoteTail = 0.0
			return 0.0
		return left

	def _isSameVoice(self, lang):
		"""True if the language is read by the voice that spoke last, with the same settings"""
		settings = self._settings[lang]
		entry = self._synthCache.get(settings.synth)
		return (
			entry is not None and entry[0] is self._tailSynth
			and self._appliedState.get(settings.synth) == (lang, _encodeParams(settings.params))
		)

	def _onQuiet(self):
		"""The sound of a player is over (called in any thread)"""
		if self._held is not None:
			_callAfter(self._resumeHeld)

	def _resumeHeld(self):
		if self._held is not None and not self._terminated:
			self.pumpSpeech()

	def _reportIndexes(self, speechSequence):
		for item in speechSequence:
			if isinstance(item, IndexCommand):
				synthIndexReached.notify(synth=self, index=item.index)

	def _filterCommands(self, synth, speechSequence):
		"""Removes the commands that the nested synthesizer does not support"""
		supported = getattr(synth, "supportedCommands", None)
		if not supported:
			return speechSequence
		try:
			allowed = tuple(supported)
			return [item for item in speechSequence if isinstance(item, (str, IndexCommand)) or isinstance(item, allowed)]
		except Exception:
			return speechSequence

	def pumpSpeech(self):
		"""Speaks the next piece, if nothing is being spoken (main thread)"""
		if self._piece is not None or (self._held is not None and self._paused):
			return

		while True:
			if self._held is not None:
				item, self._held = self._held, None
			else:
				try:
					item = self.speechQueue.get_nowait()
				except queue.Empty:
					self._synth = None
					synthDoneSpeaking.notify(synth=self)
					return
			lang, speechSequence, hasText = item
			if not hasText:
				self._reportIndexes(speechSequence)
				continue
			if self._tailSynth is not None and not self._isSameVoice(lang):
				left = self._tailLeft()
				# _onQuiet goes on as soon as the sound is over; the timer is for players that never tell it
				if left > 0 and _callLater(max(10, int(left * 1000) + 10), self._resumeHeld):
					self._held = item
					return
			newSynth = self._getSynth(lang)
			if newSynth is None:
				# No synthesizer is available at all. Do not let NVDA wait for the speech that will never come
				self._reportIndexes(speechSequence)
				continue
			self._tailSynth = None
			self._remoteTail = 0.0
			self._synth = newSynth
			self._lastSynth = newSynth
			break

		# Make sure that the synthesizer is not paused
		if self._synth in self._pausedSynths:
			self._pausedSynths.discard(self._synth)
			try:
				self._synth.pause(False)
			except Exception:
				log.debugWarning("AutoLang: unable to resume the synthesizer", exc_info=True)
		self._paused = False
		try:
			speechSequence, mark = self._markEnd(newSynth, self._filterCommands(newSynth, speechSequence))
			self._piece = _Piece(newSynth, mark, sum(len(item) for item in speechSequence if isinstance(item, str)))
			newSynth.speak(speechSequence)
		except Exception:
			log.error("AutoLang: the synthesizer failed to speak", exc_info=True)
			self._synth = None
			self._piece = None
			self._reportIndexes(speechSequence)
			if not _callAfter(self._continueAfterError):
				self._continueAfterError()

	# ------------------------------------------------------------------
	# Languages and numbers of the text, before it is split between the synthesizers
	# ------------------------------------------------------------------

	def allowedLanguage(self, lang):
		"""The language a piece of text is read in: itself, or - when it is not among the languages to switch to, or
		not known - the default language. Document tags such as en_US count as their language (en)"""
		if lang is None:
			return self._voice
		base = lang if lang in self.availableVoices else _baseLanguage(lang)
		if base not in self.availableVoices:
			return self._voice
		if self.switchLanguages and base != self._voice and base not in self.switchLanguages:
			return self._voice
		return base

	def numberLanguage(self):
		"""A language chosen for all numbers (the digits of every script), or None (default language / text around)"""
		return self.numberMode if self.numberMode in self.availableVoices else None

	def _textLanguage(self, text):
		"""The language AutoLang reads this text in (from its script), or the default language"""
		if not self.useUnicodeLanguageDetection:
			return self._voice
		lang = languageDetection.detectTextLanguage(text, self._scriptSettings)
		return self.allowedLanguage(lang) if lang else self._voice

	def applyTextRules(self, text):
		"""Emails, currency, units, data sizes, times, names, dates, signs and ranges as words (textRules). The words
		that go with a number are in the language that reads the numbers"""
		if not self.textRules or not isinstance(text, str):
			return text
		numberLang = self.numberLanguage()
		if numberLang is None:
			numberLang = self._textLanguage(text) if self.numberMode == NUMBERS_AUTO else self._voice
		return textRules.apply(text, self.textRules, numberLang, self._textLanguage)

	def getTextRuleFields(self):
		"""The window "Emails, currency, units, dates and times": one list for each kind of text. The first choice,
		None, leaves the text as it is written; the others are reading styles (textRules.STYLES)"""
		T = textRules
		# Translators: The first choice of every list of the window "Emails, currency, units, dates and times":
		# the text is left as it is written
		none = (T.NONE, _("None (as written)"))
		# Translators: Lists of the window "Emails, currency, units, dates and times" and their choices. The
		# examples show what is read
		lists = (
			(T.EMAILS, _("Read &email addresses as"), (
				(T.WORDS_STYLE, _("Words: name at gmail dot com")),
				(T.AT_THE_RATE, _("Indian style: name at the rate gmail dot com")),
				(T.ENGLISH, _("English words in every language: name at gmail dot com")),
				(T.SPELL_NAME, _("Name letter by letter, the rest in words: n a m e at gmail dot com")),
				(T.SPELL, _("Letter by letter: n a m e at g m a i l dot c o m")),
			)),
			(T.EMAIL_DIGITS, _("Di&gits in email addresses (name123) are read"), (
				(T.ONE_BY_ONE, _("One by one: one two three")),
				(T.WHOLE, _("As one number: 123")),
			)),
			(T.CURRENCY, _("Read &currency (₹, Rs, $, €, £, ¥) as"), (
				(T.WORDS_STYLE, _("Words: ₹1,500.50 as 1,500 rupees 50 paise")),
				(T.LAKH, _("Indian lakh and crore: ₹1,50,000 as 1 lakh 50 thousand rupees")),
				(T.CHEQUE, _("Indian cheque style: rupees 1,500 and 50 paise only")),
			)),
			(T.UNITS, _("Read &units of measurement (5 cm, 2 kg, 25°C, 50%) as"), (
				(T.WORDS_STYLE, _("Words: 5 centimetres, 25 degrees Celsius")),
				(T.LETTERS, _("Short, letter by letter: 5 k g (Kannada 5 ಕೆಜಿ)")),
			)),
			(T.PERCENT, _("Perce&nt (50%) in Kannada and Hindi is read as"), (
				(T.STANDARD, _("Standard: ಶೇಕಡ 50, 50 प्रतिशत")),
				(T.COLLOQUIAL, _("Everyday: 50 ಪರ್ಸೆಂಟ್, 50 परसेंट")),
			)),
			(T.DATA_SIZES, _("Read &file and data sizes (10 MB, 100 Mbps) as"), (
				(T.WORDS_STYLE, _("Words: 10 megabytes, 100 megabits per second")),
				(T.LETTERS, _("Letters: 10 M B, 100 M b p s")),
				(T.ROUNDED, _("Words, large numbers shortened: 15,234 KB as 14.9 megabytes")),
				(T.ROUNDED_LETTERS, _("Letters, large numbers shortened: 15,234 KB as 14.9 M B")),
			)),
			(T.TIMES, _("Read &times and durations (14:30, 10:30 am, 45 sec) as"), (
				(T.WORDS_STYLE, _("As written: 14 30, 10 30 A M")),
				(T.TWELVE_HOUR, _("12-hour clock: 2 30 P M")),
				(T.TWENTY_FOUR_HOUR, _("24-hour clock: 2:30 PM as 14 30")),
				(T.DAY_PARTS, _("Indian style, part of the day: 2 30 in the afternoon")),
				(T.EVERYDAY, _("Everyday words: half past 2 in the afternoon (ಮಧ್ಯಾಹ್ನ ಎರಡೂವರೆ ಗಂಟೆ)")),
			)),
			(T.SECONDS, _("&Seconds of a time (10:30:15) are"), (
				(T.READ, _("Read")),
				(T.SKIP, _("Left out")),
			)),
			(T.NAMES, _("Read short &weekday and month names (Mon, Dec) as"), (
				(T.WORDS_STYLE, _("Full names: Monday, December")),
				(T.NUMBER_LANGUAGE, _("Full names in the language that reads the numbers: ಸೋಮವಾರ, 4 ಡಿಸೆಂಬರ್")),
			)),
			(T.DATES, _("Read &dates written in numbers (04/12/2026, 2026-12-04) as"), (
				(T.DAY_FIRST, _("Day, month, year: 4 December 2026")),
				(T.MONTH_FIRST, _("Month, day, year: 04/12/2026 is 12 April 2026")),
				(T.DAY_FIRST_WEEKDAY, _("Day, month, year with the weekday: 4 December 2026, Friday")),
				(T.MONTH_FIRST_WEEKDAY, _("Month, day, year with the weekday")),
			)),
			(T.DATE_FORM, _("&How these dates are said"), (
				(T.FULL, _("In full: 4 December 2026")),
				(T.NOT_THIS_YEAR, _("Without the year when it is this year: 4 December")),
				(T.ORDINAL, _("4th of December 2026 (Kannada: ಡಿಸೆಂಬರ್ 4, 2026)")),
				(T.DATE_NUMBERS, _("Only numbers: 4 12 2026")),
			)),
			(T.SIGNS, _("Read &plus and minus signs before numbers (+91, -5, ±2) as"), (
				(T.WORDS_STYLE, _("Words: plus 91, minus 5")),
			)),
			(T.RANGES, _("Read &ranges between numbers (5-10) as"), (
				(T.WORDS_STYLE, _("5 to 10")),
				(T.FROM_TO, _("Full: from 5 to 10")),
			)),
		)
		fields = []
		for rule, label, styles in lists:
			if rule in T.DETAILS:
				# belongs to the list before it: "needs" is the list that must not be None
				fields.append(dict(id=rule, kind="choice", label=label, options=list(styles),
				                   value=T.detail(self.textRules, rule), needs=T.DETAILS[rule][0]))
			else:
				fields.append(dict(id=rule, kind="choice", label=label, options=[none, *styles],
				                   value=self.textRules.get(rule, T.NONE)))
		return fields

	def speakTextRuleExample(self, values):
		"""Reads a sentence with every kind of text as these values of the window read it. NVDA prepares the text before
		speakMessage returns, so the values are needed only until then"""
		import speech
		saved = self.textRules
		try:
			self.applyTextRuleValues(values)
			speech.cancelSpeech()
			speech.speakMessage(textRules.EXAMPLE)
		finally:
			self.textRules = saved

	def applyTextRuleValues(self, values):
		styles = dict(self.textRules)
		for rule in textRules.ALL_RULES:
			if rule not in values:
				continue
			if values[rule] in textRules.STYLES[rule]:
				styles[rule] = values[rule]
			else:
				styles.pop(rule, None)                # None: left as written
		for name, (_rule, choices) in textRules.DETAILS.items():
			if values.get(name) in choices[1:]:
				styles[name] = values[name]
			elif name in values:
				styles.pop(name, None)                # the first choice is not saved
		self.textRules = styles

	def _numberSplitting(self):
		"""(size, longMinimum) for languageDetection.groupDigits; (0, 0) when numbers are read whole"""
		try:
			size = int(self.numberGrouping)
		except ValueError:
			size = 0
		longMinimum = int(self.longNumberDigits) if self.longNumbers else 0
		return size, longMinimum

	def _groupNumbers(self, speechSequence):
		"""Numbers read digit by digit or in groups of two or three digits: 12345 -> 1 2 3 4 5 / 12 34 5 / 123 45,
		and long numbers (account, mobile numbers) digit by digit. In any script (१२३, ೧೨೩).
		Spelling (character mode) is left as it is"""
		size, longMinimum = self._numberSplitting()
		if not size and not longMinimum:
			return speechSequence
		out, charMode = [], False
		for item in speechSequence:
			if isinstance(item, CharacterModeCommand):
				charMode = item.state
			elif isinstance(item, str) and not charMode:
				item = languageDetection.groupDigits(item, size, longMinimum)
			out.append(item)
		return out

	def _limitSwitching(self, speechSequence):
		"""Only the chosen languages are switched to, and a piece of another language shorter than minSwitchLetters
		letters is read in the language of the text before it (a stray English letter inside Kannada text...)"""
		out, current = [], self._voice
		minimum = max(0, int(self.minSwitchLetters or 0))
		items = list(speechSequence)
		for n, item in enumerate(items):
			if isinstance(item, LangChangeCommand):
				lang = self.allowedLanguage(item.lang) if item.lang else self._voice
				if minimum and lang != current:
					# the text that follows, up to the next language change
					following = ""
					for nxt in items[n + 1:]:
						if isinstance(nxt, LangChangeCommand): break
						if isinstance(nxt, str): following += nxt
					if 0 < sum(1 for c in following if c.isalpha()) < minimum and out:
						lang = current
				current = lang
				out.append(LangChangeCommand(lang))
			else:
				out.append(item)
		return out

	def textLanguages(self, text):
		"""The languages AutoLang reads this text in, in order, each once"""
		seq = [text]
		if self.useUnicodeLanguageDetection:
			seq = languageDetection.addDetectedLanguageCommands(seq, self._voice, self._scriptSettings,
			                                                    self.numberMode == NUMBERS_AUTO, numberLang=self.numberLanguage())
		langs, current = [], self._voice
		for item in self._limitSwitching(list(seq)):
			if isinstance(item, LangChangeCommand):
				current = item.lang or self._voice
			elif isinstance(item, str) and item.strip() and current not in langs:
				langs.append(current)
		return langs

	def _continueAfterError(self):
		if self._synth is None and not self._terminated:
			self.pumpSpeech()

	def speak(self, speechSequence):
		speechSequence = list(speechSequence)
		try:
			self._speak(speechSequence)
		except Exception:
			# A fault in AutoLang must never leave NVDA without speech: read the text in the default language as it is
			log.error("AutoLang: unable to prepare the speech; reading it in the default language", exc_info=True)
			try:
				plain = [item for item in speechSequence if isinstance(item, (str, IndexCommand))]
				self.speechQueue.put((self._voice, plain, any(isinstance(item, str) and item.strip() for item in plain)))
				self.pumpSpeech()
			except Exception:
				log.error("AutoLang: unable to read the text in the default language", exc_info=True)

	def _speak(self, speechSequence):
		if self._preloadWanted or not self._uiInstalled or self._ringDirty or not self._editsRegistered:
			self._startLater()
		if self.numberGrouping != GROUPING_WHOLE or self.longNumbers:
			speechSequence = self._groupNumbers(speechSequence)
		if self.useUnicodeLanguageDetection:
			speechSequence = languageDetection.addDetectedLanguageCommands(
				speechSequence, self._voice, self._scriptSettings, self.numberMode == NUMBERS_AUTO,
				numberLang=self.numberLanguage(),
			)
		speechSequence = self._limitSwitching(speechSequence)

		lang = self._voice
		settings = self._settings[lang]
		newSpeechSequence = []
		hasText = False
		for item in speechSequence:
			if isinstance(item, str):
				if item.isspace():
					continue
				if settings.sendLang and not hasText:
					newSpeechSequence.append(LangChangeCommand(lang))
				newSpeechSequence.append(item)
				hasText = True
			elif isinstance(item, LangChangeCommand):
				# For an unknown language, use the default language (already done by _limitSwitching)
				newLang = item.lang if item.lang in self.availableVoices else self._voice
				if newLang == lang:
					continue
				newSettings = self._settings[newLang]
				if (
					newSettings.synth == settings.synth and newSettings.sendLang == settings.sendLang
					and newSettings.params == settings.params and not newSettings.firstValues and not settings.firstValues
				):
					if newSettings.sendLang and hasText:
						newSpeechSequence.append(LangChangeCommand(newLang))
				elif hasText:
					self.speechQueue.put((lang, newSpeechSequence, hasText))
					newSpeechSequence = list(filter(lambda e: not isinstance(e, (str, IndexCommand, LangChangeCommand)), newSpeechSequence))
					hasText = False
				lang = newLang
				settings = newSettings
			else:
				newSpeechSequence.append(item)

		self.speechQueue.put((lang, newSpeechSequence, hasText))
		self.pumpSpeech()

	def pause(self, switch):
		synth = self._synth
		if synth is None and self._tailLeft() > 0:
			synth = self._tailSynth                      # its last sound is still heard
		self._paused = bool(switch) and (synth is not None or self._held is not None)
		if synth is not None:
			if switch:
				self._pausedSynths.add(synth)
			else:
				self._pausedSynths.discard(synth)
			synth.pause(switch)
		if not switch:
			self._resumeHeld()

	def cancel(self):
		try:
			while True:
				self.speechQueue.get_nowait()
		except queue.Empty:
			pass
		self._held = None
		synth = self._synth
		if synth is not None:
			self._cancelledSynths[synth] = (time.monotonic(), self._cancelledSynths.get(synth, (0, 0))[1] + 1)
		elif self._tailLeft() > 0:
			# It reported its end already, but it is still heard
			synth = self._tailSynth
		self._piece = None
		self._synth = None
		self._tailSynth = None
		self._remoteTail = 0.0
		self._paused = False
		if synth is not None:
			synth.cancel()

	# ------------------------------------------------------------------
	# Languages and synthesizers
	# ------------------------------------------------------------------

	def _getAvailableVoices(self):
		langs = list(set(languageDetection.LATIN + languageDetection.CYRILLIC + languageDetection.ARABIC + languageDetection.DEVANAGARI + languageDetection.CJK + tuple(vars(ScriptSettings()).values())))
		langs.sort()
		voices = OrderedDict()
		for lang in langs:
			voices[lang] = VoiceInfo(lang, f"{_languageName(lang)}, {lang}", lang)
		return voices

	# The default language
	def _get_voice(self):
		return self._voice

	def _set_voice(self, voice):
		if voice in self.availableVoices:
			self._voice = voice
			if self._ready and not self._starting:
				# NVDA rebuilds the settings ring after a voice change. Add the settings of the language to it again
				self._ringDirty = True
				self._scheduleRingRefresh()

	def _getAvailableSynths(self):
		synths = OrderedDict()
		for id, displayName in synthDriverHandler.getSynthList():
			if id in (self.name, OLD_DRIVER_NAME, SILENCE_SYNTH):
				continue
			synths[id] = StringParameterInfo(id, displayName)
		return synths

	def _get_availableSynths(self):
		if not hasattr(self, "_availableSynths"):
			self._availableSynths = self._getAvailableSynths()
		return self._availableSynths

	# Numbers
	def _get_availableNumbermodes(self):
		return OrderedDict([
			# Translators: A choice of "Language for numbers" and of "Language for symbol names"
			(NUMBERS_DEFAULT, StringParameterInfo(NUMBERS_DEFAULT, _("Default language"))),
			# Translators: A choice of "Language for numbers" and of "Language for symbol names"
			(NUMBERS_AUTO, StringParameterInfo(NUMBERS_AUTO, _("Language of the surrounding text"))),
		])

	def _get_numberMode(self):
		return self._numberMode

	def _set_numberMode(self, value):
		if value in (NUMBERS_AUTO, NUMBERS_DEFAULT) or value in self.availableVoices:
			self._numberMode = value

	# Symbols
	def _get_availableSymbolmodes(self):
		return OrderedDict([
			(SYMBOLS_DEFAULT, StringParameterInfo(SYMBOLS_DEFAULT, _("Default language"))),
			(SYMBOLS_TEXT, StringParameterInfo(SYMBOLS_TEXT, _("Language of the surrounding text"))),
			# older choice: still understood, no longer offered (a chosen language replaces it)
			(SYMBOLS_CHOSEN, StringParameterInfo(SYMBOLS_CHOSEN, _("Language of the surrounding text"))),
		])

	def _get_symbolMode(self):
		return self._symbolMode

	def _set_symbolMode(self, value):
		if value in (SYMBOLS_DEFAULT, SYMBOLS_TEXT, SYMBOLS_CHOSEN) or value in self.availableVoices:
			self._symbolMode = value
