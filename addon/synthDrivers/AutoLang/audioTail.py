# Copyright (C) 2026 Dr. Narayan B Raikar
# This file is covered by the GNU General Public License.
# See the file COPYING.txt for more details.

"""How much sound of a nested synthesizer is still to be heard.

A synthesizer tells NVDA that it has finished speaking (synthDoneSpeaking). Some of them say so when the last sound is
handed over to Windows, not when it was heard: NVDA's SAPI 5 driver does (NVDA 2025.3 and later), and up to 0.4 seconds
of sound is then still in the buffer. When AutoLang started the voice of the next language at that moment, the two
voices were heard together.

NVDA's synthesizers play through nvwave.WavePlayer. While AutoLang is the synthesizer, the methods of that class that
feed, finish, stop and pause the sound also note here when the sound of the player ends. Nothing about the sound itself
is changed.
"""

import functools
import sys
import threading
import time
import weakref

from logHandler import log

# WASAPI: NVDA never has more than this much sound waiting in the buffer (BUFFER_MS in its wasapi.cpp), plus a little
MAX_BUFFER = 0.45  # seconds

_lock = threading.Lock()
# player -> _State
_states = weakref.WeakKeyDictionary()
# the replaced methods: (class, name, original function)
_replaced = []
# Called (in any thread) when a player has played everything
_onQuiet = None


class _State:
	__slots__ = ("end", "paused", "stops")

	def __init__(self):
		self.end = 0.0        # time.monotonic() at which the sound ends
		self.paused = None    # seconds that were left when the player was paused
		self.stops = 0        # number of stops, to find a stop during a feed


def _state(player):
	state = _states.get(player)
	if state is None:
		state = _states[player] = _State()
	return state


def _duration(player, data, args, kwargs):
	size = kwargs.get("size")
	if size is None and args and isinstance(args[0], int):
		size = args[0]
	if size is None:
		size = len(data) if isinstance(data, (bytes, bytearray, memoryview)) else 0
	return size / (player.channels * player.samplesPerSec * player.bitsPerSample / 8)


def _wrapFeed(original):
	@functools.wraps(original)
	def feed(self, data, *args, **kwargs):
		state = None
		try:
			seconds = _duration(self, data, args, kwargs)
			if seconds > 0:
				with _lock:
					state = _state(self)
					stops = state.stops
					state.end = max(state.end, time.monotonic()) + seconds
		except Exception:
			log.debugWarning("AutoLang: unable to note the sound of a player", exc_info=True)
			state = None
		result = original(self, data, *args, **kwargs)
		if state is not None and "Winmm" not in type(self).__name__:
			with _lock:
				if state.stops == stops:
					# feed returns when the rest fits in the buffer
					state.end = min(state.end, time.monotonic() + MAX_BUFFER)
		return result
	return feed


def _wrapEnd(original, isStop):
	@functools.wraps(original)
	def end(self, *args, **kwargs):
		result = original(self, *args, **kwargs)
		with _lock:
			state = _state(self)
			state.end = 0.0
			state.paused = None
			if isStop:
				state.stops += 1
		callback = _onQuiet
		if callback is not None:
			try:
				callback()
			except Exception:
				log.debugWarning("AutoLang: unable to go on after the end of the sound", exc_info=True)
		return result
	return end


def _wrapPause(original):
	@functools.wraps(original)
	def pause(self, switch, *args, **kwargs):
		result = original(self, switch, *args, **kwargs)
		with _lock:
			state = _state(self)
			now = time.monotonic()
			if switch and state.paused is None:
				state.paused = max(0.0, state.end - now)
			elif not switch and state.paused is not None:
				state.end = now + state.paused
				state.paused = None
		return result
	return pause


def install(onQuiet):
	"""Starts noting the sound of the players. onQuiet is called when a player has played everything or was stopped"""
	global _onQuiet
	_onQuiet = onQuiet
	if _replaced:
		return
	try:
		import nvwave
		cls = nvwave.WavePlayer
		for name, wrap in (
			("feed", _wrapFeed),
			("idle", functools.partial(_wrapEnd, isStop=False)),
			("stop", functools.partial(_wrapEnd, isStop=True)),
			("pause", _wrapPause),
		):
			original = cls.__dict__[name]
			setattr(cls, name, wrap(original))
			_replaced.append((cls, name, original))
	except Exception:
		log.error("AutoLang: unable to follow the end of the sound; the synthesizers' own reports are used", exc_info=True)


def uninstall():
	global _onQuiet
	_onQuiet = None
	for cls, name, original in _replaced:
		if getattr(cls.__dict__.get(name), "__wrapped__", None) is original:
			setattr(cls, name, original)
	_replaced.clear()
	_states.clear()


def _players(synth):
	"""The sound players of a synthesizer: in the driver itself (self.player, self._player) or in a module of the
	driver (synthDrivers._espeak.player)"""
	import nvwave
	cls = nvwave.WavePlayer
	found = [value for value in list(vars(synth).values()) if isinstance(value, cls)]
	if found:
		return found
	for base in type(synth).__mro__:
		module = sys.modules.get(base.__module__)
		if module is None or not base.__module__.startswith("synthDrivers."):
			continue
		for value in list(vars(module).values()):
			if isinstance(value, cls):
				found.append(value)
			elif type(value) is type(sys) and value.__name__.startswith("synthDrivers."):
				found.extend(v for v in list(vars(value).values()) if isinstance(v, cls))
	return found


def remaining(synth):
	"""The seconds of sound of this synthesizer that are still to be heard. None: its sound cannot be followed (it does
	not play through NVDA)"""
	try:
		players = _players(synth)
	except Exception:
		log.debugWarning("AutoLang: unable to find the player of a synthesizer", exc_info=True)
		return None
	if not players or not _replaced:
		return None
	now, left = time.monotonic(), 0.0
	with _lock:
		for player in players:
			state = _states.get(player)
			if state is not None:
				left = max(left, state.end - now if state.paused is None else state.paused)
	return max(0.0, left)
