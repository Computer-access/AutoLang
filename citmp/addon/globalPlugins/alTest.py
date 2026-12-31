import json, os, random, threading, time, traceback
import globalPluginHandler, nvwave, queueHandler, speech, synthDriverHandler, config
from speech.commands import LangChangeCommand, IndexCommand
from logHandler import log

OUT = os.environ.get("ALTEST_OUT", ".")
MODE = os.environ.get("ALTEST_MODE", "")
events = []      # (time, player id, kind, seconds)
speaks = []      # (time, synth name, text)
lock = threading.Lock()
_logFile = open(os.path.join(OUT, "speech.log"), "a", encoding="utf-8")


def out(line):
	with lock:
		_logFile.write(f"{time.time():.3f}\t{line}\n"); _logFile.flush()


class FakeWasapi:
	"""The behaviour of NVDA's wasapi.cpp without a sound card: a 400 ms buffer that empties in real time. GitHub's
	Windows has no sound device. Everything above it (WavePlayer, the synthesizers) is NVDA's own code"""

	class P:
		pass

	def __init__(self):
		self.players, self.next = {}, 1

	def wasPlay_create(self, endpoint, fmt, callback):
		p = self.P(); p.rate = fmt.nAvgBytesPerSec; p.callback = callback; p.sent = 0.0; p.start = None
		p.state = "stopped"; p.ends = []; p.nextId = 0; p.wake = threading.Event(); p.pausedAt = None; p.id = self.next
		self.players[self.next] = p; self.next += 1
		return p.id

	def _pos(self, p):
		if p.start is None: return 0.0
		return min(p.sent, (p.pausedAt or time.perf_counter()) - p.start)

	def _fire(self, p):
		pos = self._pos(p)
		for item in list(p.ends):
			if pos >= item[1] - 1e-6:
				p.ends.remove(item); p.callback(p.id, item[0])

	def _wait(self, p, limit):
		if p.ends: limit = min(limit, max(0, p.ends[0][1] - self._pos(p)))
		p.wake.wait(max(0.001, limit)); p.wake.clear()

	def _reset(self, p):
		p.sent = 0.0; p.start = None; p.ends = []; p.state = "stopped"; p.nextId = 0; p.pausedAt = None

	def wasPlay_open(self, h): return 0
	def wasPlay_destroy(self, h): self.players.pop(h, None)

	def wasPlay_feed(self, h, data, size, feedId):
		p = self.players[h]
		if p.state == "stopping": self._reset(p)
		left = size / p.rate
		while left > 1e-9:
			if p.state == "stopping": self._reset(p); return 0
			pad = p.sent - self._pos(p)
			if pad > 0.2:
				self._wait(p, pad - 0.2)
				if p.state == "stopping": self._reset(p); return 0
				pad = p.sent - self._pos(p)
			n = min(left, 0.4 - pad)
			now = time.perf_counter()
			if p.start is None: p.start = now; p.interval = [now, now + n, h]; events.append(p.interval)
			elif pad <= 0: p.start = now - p.sent; p.interval = [now, now + n, h]; events.append(p.interval)
			else: p.interval[1] += n
			p.state = "playing"; p.sent += n; left -= n
			self._fire(p)
		if p.state == "playing": self._fire(p)
		if feedId is not None:
			feedId._obj.value = p.nextId; p.nextId += 1
			p.ends.append((feedId._obj.value, p.sent))
		return 0

	def wasPlay_sync(self, h):
		p = self.players[h]; target = p.sent
		while self._pos(p) < target - 1e-6:
			if p.state != "playing": return 0
			self._fire(p); self._wait(p, target - self._pos(p))
		if p.state == "playing": self._fire(p)
		return 0

	def wasPlay_idle(self, h):
		self.wasPlay_sync(h); self.wasPlay_stop(h); self._reset(self.players[h]); return 0

	def wasPlay_stop(self, h):
		p = self.players[h]
		if p.start is not None and p.state == "playing":
			p.interval[1] = min(p.interval[1], time.perf_counter())
		p.state = "stopping"; p.wake.set(); return 0

	def wasPlay_pause(self, h):
		p = self.players[h]
		if p.state == "playing" and p.pausedAt is None: p.pausedAt = time.perf_counter()
		return 0

	def wasPlay_resume(self, h):
		p = self.players[h]
		if p.pausedAt is not None:
			d = time.perf_counter() - p.pausedAt; p.start += d; p.interval[1] += d; p.pausedAt = None
		return 0

	def wasPlay_setChannelVolume(self, h, c, v): return 0
	def wasPlay_startTrimmingLeadingSilence(self, h, s): return 0
	def wasSilence_init(self, d): return 0
	def wasSilence_playFor(self, *a): return 0
	def wasSilence_terminate(self): return 0


def intervals():
	return sorted((s, e, p) for s, e, p in list(events) if e - s > 0.002)


def analyse():
	iv = intervals(); overlaps, gaps = [], []
	for i, (s, e, p) in enumerate(iv):
		for s2, e2, p2 in iv[i + 1:]:
			if p2 == p: continue
			o = min(e, e2) - max(s, s2)
			if o > 0.03: overlaps.append(round(o * 1000))
	for a, b in zip(iv, iv[1:]):
		if a[2] != b[2] and b[0] >= a[1]: gaps.append(round((b[0] - a[1]) * 1000))
	return dict(pieces=len(iv), overlaps=len(overlaps), worst_ms=max(overlaps, default=0), total_ms=sum(overlaps),
		gap_median_ms=sorted(gaps)[len(gaps) // 2] if gaps else None, gap_max_ms=max(gaps, default=None), gaps=gaps[:12])


def main(func, *args):
	done = threading.Event(); box = []
	def run():
		try: box.append(func(*args))
		except Exception: log.exception("alTest")
		done.set()
	queueHandler.queueFunction(queueHandler.eventQueue, run); done.wait(40)
	return box[0] if box else None


def busy():
	d = synthDriverHandler.getSynth()
	return d._synth is not None or getattr(d, "_held", None) is not None or not d.speechQueue.empty()


def waitQuiet(timeout=25):
	end = time.time() + timeout; quiet = 0
	while time.time() < end:
		time.sleep(0.05)
		quiet = 0 if busy() else quiet + 1
		if quiet >= 12: return True
	return False

EN = ["This is a short English line.", "English words come first here, then the other language.", "Good morning."]
OT = ["Namaskara, idu Kannada vakya.", "Mattondu bhashe illide.", "Haudu."]


def say(parts, cancel=False):
	if cancel: speech.cancelSpeech()
	seq = []
	for lang, text in parts: seq += [LangChangeCommand(lang), text]
	speech.speak(seq)


def setSynths(a, b, params=None):
	d = synthDriverHandler.getSynth()
	d.useUnicodeLanguageDetection = False
	for lang, name in (("en", a), ("kn", b)):
		d._settings[lang].synth = name
		d._settings[lang].params = dict((params or {}).get(lang, {}))
	d._appliedState.clear()
	return [d.ensureSynthLoaded(a), d.ensureSynthLoaded(b), sorted(d._synthCache)]


def scenario(name, func):
	main(speech.cancelSpeech); waitQuiet(3); time.sleep(0.4)
	events.clear(); t = time.time()
	func(); ok = waitQuiet(); time.sleep(0.5)
	out(f"RESULT {name}: {json.dumps(analyse())} finished={ok} took={time.time() - t:.1f}s")


def overlapTests():
	try:
		time.sleep(10)
		startAutoLang(); time.sleep(6)
		d = synthDriverHandler.getSynth()
		out(f"SYNTH {d.name}")
		for n in ("sapi5", "oneCore"):
			main(d.ensureSynthLoaded, n)
			try: out(f"VOICES {n}: {[v.displayName for v in d._synthCache[n][0].availableVoices.values()]}")
			except Exception as e: out(f"VOICES {n}: {e!r}")
		rnd = random.Random(5)
		pairs = os.environ.get("ALTEST_PAIRS", "sapi5+espeak,espeak+sapi5,oneCore+espeak,espeak+oneCore,sapi5+oneCore,sapi5+sapi5").split(",")
		for pair in pairs:
			a, b = pair.split("+")
			params = {"en": {"rate": 60}, "kn": {"rate": 70}} if a == b else None
			out(f"SET {pair}: {main(setSynths, a, b, params)}")
			def plain():
				for i in range(4): main(say, [("en", EN[i % 3]), ("kn", OT[i % 3])]); 
			def sayAll():
				for i in range(5):
					main(say, [("en", EN[i % 3])]); main(say, [("kn", OT[i % 3])])
			def sameVoice():
				for i in range(5): main(say, [("en", EN[i % 3])])
			def rapid():
				for i in range(40):
					main(say, [("en", EN[i % 3]), ("kn", OT[i % 3])], True)
					time.sleep(rnd.choice((0.01, 0.03, 0.06, 0.12, 0.25, 0.5, 0.9)) * rnd.uniform(0.7, 1.3))
			def tail():
				# a key pressed just as the English line ends: the Kannada line must not start over it
				for i in range(8):
					main(say, [("en", "Good morning.")], True)
					limit = time.time() + 6
					time.sleep(0.2)
					while busy() and time.time() < limit: time.sleep(0.005)
					main(say, [("kn", OT[i % 3])], i % 2 == 0)
					waitQuiet(8)
			def rapidBusy():
				# the main thread is busy when the key comes, as in a heavy program
				for i in range(25):
					def f(i=i):
						time.sleep(rnd.uniform(0, 0.15)); say([("en", "Yes."), ("kn", OT[i % 3])], True)
					main(f); time.sleep(rnd.uniform(0.2, 1.0))
			for f in (plain, sayAll, sameVoice, rapid, tail, rapidBusy): scenario(f"{pair} {f.__name__}", f)
	except Exception:
		out("ERROR " + traceback.format_exc())
	out("FINISHED")


class SilentPlayer:
	def __init__(self, channels, samplesPerSec, bitsPerSample, *args, **kwargs):
		self.channels, self.samplesPerSec, self.bitsPerSample = channels, samplesPerSec, bitsPerSample
	def open(self): pass
	def close(self): pass
	def feed(self, data, size=None, onDone=None):
		if onDone: onDone()
	def sync(self): pass
	def idle(self): pass
	def stop(self): pass
	def pause(self, switch): pass
	def setVolume(self, **k): pass


def startAutoLang():
	def start():
		if hasattr(nvwave, "wasapi"): nvwave.wasapi = FakeWasapi()
		else: nvwave.WavePlayer = SilentPlayer                  # older NVDA: only the keys are tested there
		return synthDriverHandler.setSynth("AutoLang")
	out(f"START {main(start)}")
	if not hasattr(synthDriverHandler, "pre_synthSpeak"):
		d = synthDriverHandler.getSynth(); speak = d.speak
		def speak2(seq): onSpeak(speechSequence=seq); speak(seq)
		d.speak = speak2


def keysMode():
	time.sleep(6); startAutoLang(); time.sleep(5)
	try:
		import wx, config
		from synthDrivers.AutoLang import settingsUi
		d = synthDriverHandler.getSynth()
		def dialog(): return next((w for w in wx.GetTopLevelWindows() if type(w).__name__ == "AutoLangSettingsDialog"), None)
		wx.CallAfter(settingsUi.openSettings); time.sleep(4)
		w = dialog(); c = w.announceSelectionCheck
		out(f"RESULT dialog: {c.GetLabel()!r} {c.GetValue()}")
		main(lambda: (c.SetValue(False), w.onOk(wx.CommandEvent()))); time.sleep(1)
		out(f"RESULT saved off: {d.announceSelection} {config.conf['speech']['AutoLang']['announceSelection']}")
		main(lambda: (setattr(d, "announceSelection", True), d.saveSettings()))
		out(f"RESULT saved on: {config.conf['speech']['AutoLang']['announceSelection']} dialog closed: {dialog() is None}")
		rulesTest(d, settingsUi)
	except Exception: out("ERROR " + traceback.format_exc().replace("\n", " / "))
	out("KEYSREADY")


SAMPLES = ["Mail dr.raikar12@gmail.com by 5 pm", "ಮೇಲ್: info24@csu.co.in ಗೆ ಕಳುಹಿಸಿ", "file.zip 15,234 KB 04/12/2026 14:30:15", "100 Mbps, 10 MB/s, 16 gb",
	"ಸಭೆ 04/12/26 ರಂದು ಬೆಳಿಗ್ಗೆ 10:30 ಗಂಟೆಗೆ, 5-10% ಹೆಚ್ಚು", "60 km/h, 230 V, 20 m², 5'6\"", "Mon, 4 Dec, 9am-5pm", "10 ಕಿ.ಮೀ. ದೂರ, 50%ರಷ್ಟು", "call 080-23456789 or +91 98450 12345", "Section 5A, 24/7, v1.2.3"]


def rulesTest(d, settingsUi):
	import wx
	from synthDrivers.AutoLang import textRules as T, languageDetection as L
	saved = dict(d.textRules), d.numberMode
	def segments(text):
		text = d.applyTextRules(text)
		seq = L.addDetectedLanguageCommands([text], d._voice, d._scriptSettings, d.numberMode == "auto", numberLang=d.numberLanguage())
		return [i.lang if isinstance(i, LangChangeCommand) else i for i in d._limitSwitching(seq)]
	d.textRules = T.normalizeStyles(set(T.ALL_RULES))
	for mode in ("default", "auto", "kn"):
		d.numberMode = mode
		for s in SAMPLES: out(f"RULES {mode} {s!r} -> {main(segments, s)}"); 
	for s in SAMPLES: main(speech.speakMessage, s); time.sleep(0.3); out("RULES spoken above"); main(speech.cancelSpeech)
	d.textRules, d.numberMode = saved
	box = []
	wx.CallAfter(lambda: box.append(settingsUi.TextRulesDialog(__import__("gui").mainFrame, d, multiInstanceAllowed=True)) or box[0].Show()); time.sleep(3)
	w = box[0]
	out(f"RULES dialog size {w.GetSize()} screen {wx.GetDisplaySize()}")
	def show(): return [(f["label"], c.GetStringSelection(), c.IsEnabled(), c.GetCount()) for f, c in w.controls]
	for row in main(show): out(f"RULES list {row}")
	def choose(n, i):
		c = w.controls[n][1]; c.SetSelection(i); e = wx.CommandEvent(wx.wxEVT_CHOICE, c.GetId()); e.SetEventObject(c); c.GetEventHandler().ProcessEvent(e)
	for n in range(len(w.controls)):
		if "needs" not in w.controls[n][0]: main(choose, n, 1)
	out(f"RULES enabled {[c.IsEnabled() for f, c in w.controls]}")
	main(choose, 1, 1)
	main(w.onExample, None); time.sleep(1.5); main(speech.cancelSpeech)
	out(f"RULES unchanged before OK: {d.textRules == saved[0]}")
	main(lambda: w.onOk(wx.CommandEvent())); time.sleep(0.5)
	main(d.saveSettings)
	out(f"RULES saved {config.conf['speech']['AutoLang']['textRules']}")
	d.textRules = saved[0]; main(d.saveSettings)


def state():
	import wx
	d = synthDriverHandler.getSynth(); conf = config.conf["speech"]["AutoLang"]
	out(f"STATE default={d._voice} edit={d._editLang} loaded={sorted(d._synthCache)}")
	for lang in ("en", "kn", "hi", "ru", "fr"):
		s = d._settings[lang]; c = conf["languages"][lang]
		out(f"STATE {lang}: {s.synth} {json.dumps(s.params)} first={getattr(s, chr(102)+"irstValues", None)} others={json.dumps(getattr(s, "others", None))}")
		out(f"STATE {lang} saved: {c['synth']} {c['params']} | {c.get('otherSynths')}")
	out("STATE windows " + str([w.GetTitle() for w in wx.GetTopLevelWindows() if w.IsShown()]))


def lists():
	d = synthDriverHandler.getSynth()
	for name in d._synthCache:
		for lang in ("en", "kn", "hi", "fr", "pt"):
			out(f"LISTS {name} {lang}: {[(v.displayName, v.language) for v in d.getVoicesForLanguage(name, lang).values()][:9]}")
	for lang in ("en", "kn"):
		out(f"LISTS synths {lang}: {d.getSynthChoices(lang)}")
		for f in d.getDialogFields(lang): out(f"LISTS window {lang}: {f['label']!r} = {f['value']!r} of {[n for i, n in f.get('options', [])][:6]}")


def ring():
	import globalVars
	d = synthDriverHandler.getSynth(); d.editLang = "en"; r = globalVars.settingsRing
	out("RING " + str([(x.setting.displayName, x._getReportValue(x.value) if hasattr(x, "_getReportValue") else x.value) for x in r.settings]))


def sapi():
	d = synthDriverHandler.getSynth(); d.selectSynth("en", "sapi5"); d._appliedState.clear(); speech.speakMessage("English with SAPI 5")


def openIt():
	from synthDrivers.AutoLang import settingsUi
	settingsUi.openSettings()


def settingsMode():
	time.sleep(6); startAutoLang(); time.sleep(12)
	out("KEYSREADY")
	ask = os.path.join(OUT, "ask")
	while True:
		time.sleep(0.1)
		if not os.path.exists(ask): continue
		time.sleep(0.05); cmd = open(ask).read().strip()
		try:
			if cmd == "open":
				import wx; wx.CallAfter(openIt)
			else: main({"state": state, "lists": lists, "ring": ring, "sapi": sapi, "save": lambda: config.conf.save()}[cmd])
		except Exception: out("ERROR " + traceback.format_exc().replace("\n", " / "))
		os.remove(ask); out("DONE " + cmd)


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	def __init__(self):
		super().__init__()
		if hasattr(synthDriverHandler, "pre_synthSpeak"): synthDriverHandler.pre_synthSpeak.register(self.onSpeak)
		global onSpeak; onSpeak = self.onSpeak
		out("LOADED")
		if MODE == "keys": threading.Thread(target=keysMode, daemon=True).start()
		if MODE == "settings": threading.Thread(target=settingsMode, daemon=True).start()
		if MODE == "overlap": threading.Thread(target=overlapTests, daemon=True).start()

	def event_gainFocus(self, obj, nextHandler):
		nextHandler()
		try: out(f"FOCUS {obj.role!r} {obj.windowClassName} {obj.UIAElement.cachedClassName if getattr(obj, 'UIAElement', None) else ''} {obj.appModule.appName} {obj.name!r}")
		except Exception as e: out(f"FOCUS {e!r}")

	def onSpeak(self, speechSequence=None, **kwargs):
		out("SPEAK " + " | ".join(i.strip() for i in speechSequence if isinstance(i, str)))
