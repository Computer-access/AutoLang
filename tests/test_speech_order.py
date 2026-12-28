"""Tests of the order in which the voices of the languages speak: the next voice must wait for the end of the sound of
the one before it, and a late report of a cancelled speech must not start it early. NVDA is replaced by small parts
(see test_driver)."""

import sys
import unittest

from test_driver import autolang, newDriver

audioTail = sys.modules["synthDrivers.AutoLang.audioTail"]
IndexCommand = autolang.IndexCommand
LangChangeCommand = autolang.LangChangeCommand


class FakeSynth:
	supportedCommands = {IndexCommand, LangChangeCommand}

	def __init__(self, name):
		self.name = name
		self.spoken, self.cancels, self.pauses = [], 0, []

	def speak(self, sequence):
		self.spoken.append(list(sequence))

	def cancel(self):
		self.cancels += 1

	def pause(self, switch):
		self.pauses.append(switch)

	def text(self):
		return [" ".join(i for i in s if isinstance(i, str)) for s in self.spoken]


class SpeechOrderTest(unittest.TestCase):

	def setUp(self):
		self.calls, self.timers = [], []
		wx = sys.modules["wx"]
		wx.GetApp = lambda: True
		wx.CallAfter = lambda f, *a: self.calls.append((f, a))
		wx.CallLater = lambda delay, f, *a: self.timers.append((delay, f, a))
		self.driver = driver = newDriver()
		self.en, self.kn = FakeSynth("sapi5"), FakeSynth("espeak")
		driver._settings["en"].synth, driver._settings["kn"].synth = "sapi5", "espeak"
		driver._synthCache = {"sapi5": (self.en, {}), "espeak": (self.kn, {})}
		driver._availableSynths = {}
		driver._applySettings = lambda *args: None
		driver._startLater = lambda: None
		self.left = {}
		audioTail.remaining = lambda synth: self.left.get(synth.name, 0.0)
		self.nvdaIndexes = []
		sys.modules["synthDriverHandler"].synthIndexReached.notify = lambda synth, index: self.nvdaIndexes.append(index)
		autolang.synthIndexReached.notify = lambda synth, index: self.nvdaIndexes.append(index)

	def tearDown(self):
		sys.modules["wx"].GetApp = lambda: None

	def run_(self):
		while self.calls:
			f, a = self.calls.pop(0)
			f(*a)

	def finish(self, synth):
		"""what a synthesizer reports when it finished its last speech"""
		for item in synth.spoken[-1]:
			if isinstance(item, IndexCommand):
				self.driver._onSynthIndexReached(synth, item.index)
		self.driver._onSynthDoneSpeaking(synth)

	def say(self, *parts):
		self.driver.speak([*parts, IndexCommand(7)])

	def test_next_voice_waits_for_the_end_of_the_sound(self):
		self.say("English", "ಕನ್ನಡ")
		self.assertEqual(self.en.text(), ["English"])
		self.left["sapi5"] = 0.3                      # reported its end, but 0.3 seconds are still to be heard
		self.finish(self.en)
		self.run_()
		self.assertEqual(self.kn.text(), [])
		self.left["sapi5"] = 0
		self.driver._onQuiet()
		self.run_()
		self.assertEqual(self.kn.text(), ["ಕನ್ನಡ"])

	def test_no_wait_when_the_sound_is_over(self):
		self.say("English", "ಕನ್ನಡ")
		self.finish(self.en)
		self.run_()
		self.assertEqual(self.kn.text(), ["ಕನ್ನಡ"])

	def test_same_voice_goes_on_at_once(self):
		self.say("One")
		self.left["sapi5"] = 0.3
		self.finish(self.en)
		self.run_()
		self.say("Two")
		self.assertEqual(self.en.text(), ["One", "Two"])

	def test_late_report_of_a_cancelled_speech(self):
		self.say("First", "ಕನ್ನಡ")
		self.finish(self.en)                          # now it is known that this synthesizer reports the marks
		self.run_()
		self.driver.cancel()
		self.say("Second", "ಕನ್ನಡ")
		self.driver.cancel()
		self.say("Third", "ಕನ್ನಡ")
		self.driver.cancel()
		self.say("Fourth", "ಎರಡು")
		kn = len(self.kn.spoken)
		self.driver._onSynthDoneSpeaking(self.en)     # of "Second"
		self.driver._onSynthDoneSpeaking(self.en)     # of "Third"
		self.run_()
		self.assertEqual(len(self.kn.spoken), kn)
		self.finish(self.en)
		self.run_()
		self.assertEqual(self.kn.text()[-1], "ಎರಡು")

	def test_report_that_waits_for_the_main_thread_while_a_key_is_pressed(self):
		self.say("First", "ಕನ್ನಡ")
		self.finish(self.en)                          # reported in another thread; the main thread is busy
		self.driver.cancel()
		self.say("Second", "ಎರಡು")
		self.run_()
		self.assertEqual(self.kn.text(), [])

	def test_synthesizer_that_fails_right_after_a_cancel_does_not_stop_the_reading(self):
		self.say("First", "ಕನ್ನಡ")
		self.finish(self.en)
		self.run_()
		self.driver.cancel()
		self.say("Second", "ಎರಡು")
		self.driver.cancel()
		self.say("Third", "ಮೂರು")
		self.driver._onSynthDoneSpeaking(self.en)     # it failed to speak: no mark
		for i in range(20):
			self.run_()
			timers, self.timers = self.timers, []
			for delay, f, a in timers:
				f(*a)
		self.assertEqual(self.kn.text()[-1], "ಮೂರು")

	def test_cancel_stops_the_sound_that_is_left(self):
		self.say("English")
		self.left["sapi5"] = 0.3
		self.finish(self.en)
		self.run_()
		self.driver.cancel()
		self.assertEqual(self.en.cancels, 1)

	def test_waiting_piece_is_forgotten_by_cancel(self):
		self.say("English", "ಕನ್ನಡ")
		self.left["sapi5"] = 0.3
		self.finish(self.en)
		self.run_()
		self.driver.cancel()
		self.left["sapi5"] = 0
		self.driver._onQuiet()
		self.run_()
		self.assertEqual(self.kn.text(), [])

	def test_pause_while_the_next_voice_waits(self):
		self.say("English", "ಕನ್ನಡ")
		self.left["sapi5"] = 0.3
		self.finish(self.en)
		self.run_()
		self.driver.pause(True)
		self.assertEqual(self.en.pauses, [True])
		self.left["sapi5"] = 0
		self.driver._resumeHeld()
		self.assertEqual(self.kn.text(), [])
		self.driver.pause(False)
		self.assertEqual(self.kn.text(), ["ಕನ್ನಡ"])

	def test_nvda_does_not_hear_of_the_marks_of_autolang(self):
		self.say("English", "ಕನ್ನಡ")
		self.finish(self.en)
		self.run_()
		self.finish(self.kn)
		self.assertEqual(self.nvdaIndexes, [7])

	def test_marks_stay_in_the_range_of_nvda(self):
		self.driver._lastIndex = 9998
		marks = set()
		for i in range(300):
			sequence, mark = self.driver._markEnd(self.en, ["text"])
			self.assertTrue(1 <= mark <= 9999)
			self.assertNotIn(mark, marks)
			marks.add(mark)


if __name__ == "__main__":
	unittest.main()
