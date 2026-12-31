# AutoLang architecture

## Speech

1. NVDA sends a speech sequence to `SynthDriver.speak`.
2. `languageDetection.addDetectedLanguageCommands` adds a language command in front of every piece of text, from the Unicode script of its characters. Numbers and symbols belong to no script.
3. `speak` puts the pieces that use the same synthesizer and the same settings together, and queues the others separately.
4. `pumpSpeech` takes the next piece, gets the nested synthesizer for its language (`_getSynth`), applies the language's settings to it (`_applySettings`) and speaks. When the nested synthesizer reports that it has finished, the next piece is taken (see "One voice at a time").
5. If a nested synthesizer cannot start, the synthesizer of the default language, or eSpeak NG, is used for a minute. NVDA is never left waiting.

### One voice at a time

NVDA's `synthDoneSpeaking` has two weak points, and both let two voices be heard together:

- It carries no name of the speech it belongs to, and it comes from another thread. The report of a cancelled speech can come when the next speech of the same synthesizer has already begun. So every piece ends with an index: NVDA's own, or one that `_markEnd` adds (from 1 to 9999, far from the numbers NVDA uses now, and never passed on to NVDA). `_cancelledSynths` remembers which synthesizers were cancelled while speaking; a report from one of them that comes before the index of the current piece is the old one and is ignored. `_watchPiece` goes on after about a second of silence if that was wrong (a synthesizer that failed to speak). `_pieceDone` runs in the main thread and does nothing if its piece is no longer the current one.
- Some drivers send it before the sound is over. NVDA's `sapi5` calls `_onEndStream` before `player.idle()`, with up to 0.4 seconds still in the buffer; eSpeak and OneCore send it after. `audioTail.py` wraps `feed`, `idle`, `stop` and `pause` of `nvwave.WavePlayer` while AutoLang is the synthesizer and knows when the sound of a player ends. If the next piece needs another voice, `pumpSpeech` keeps it in `_held` until then (0.6 seconds at most). A piece for the same voice with the same settings is spoken at once, so say all has no gaps. `sapi5_32` plays in a process of its own; there the second report of the last index marks the end of the sound.

`cancel` also stops a synthesizer that has reported its end but is still heard (`_tailSynth`).

## Settings

Everything the user sets for a language is kept in memory in `VoiceSettings` and saved in NVDA's configuration under `[speech][AutoLang][languages][<language code>]`:

| Key | Meaning |
| --- | --- |
| `synth` | Name of the synthesizer for the language |
| `sendLang` | Whether the nested synthesizer is told the language of the text |
| `params` | JSON with the voice, variant, pitch, rate, volume and other values that differ from the synthesizer's own, and the punctuation level. `firstValues` in it: the synthesizer was chosen but has not been started since, so its first voice and variant are not known yet |
| `otherSynths` | JSON `{synthesizer: params}`: the values of this language for the synthesizers it used before |

Other keys of `[speech][AutoLang]`:

| Key | Meaning |
| --- | --- |
| `voice` | Default language |
| `numberMode`, `symbolMode` | Language used for numbers and for the names of symbols (saved by AutoLang itself) |
| `scriptLanguages` | JSON with the languages of the shared scripts |
| `useUnicodeLanguageDetection`, `preloadSynths` | Options of the additional language script configuration window (saved by AutoLang itself) |
| `synthLanguages` | JSON with the languages that each synthesizer speaks, and when this was found out. Trusted for a week (a failure for a day), so that the list of synthesizers for a language can be shown without starting any synthesizer |

NVDA reads a driver's `supportedSettings` to build the Speech panel and to save and load settings. AutoLang keeps this list to the default language. Everything else is in the windows of `settingsUi.py`, which is opened from the Tools menu.

Choosing a synthesizer (`selectSynth`) also chooses its first voice for the language and its first variant. Choosing must not start the synthesizer, because the arrow keys in the list choose at every step; if it is not running, `firstValues` is set and `_fillFirstValues` does it when `_loadSynth` starts it. Settings saved by versions before 2026.12.10 may have no voice or variant ("None"): they are left as they are, `_applySettings` uses the synthesizer's own voice if it speaks the language, else the first one that does, and the window shows that same voice (`_getLangValue`).

## Settings ring

The settings ring (NVDA+Control+arrows) reads `supportedSettings` when it is built. `SynthDriver._refreshRing` switches the driver to a "ring mode" for that moment, so that the list also holds the settings of the language to set up. Ring entries are proxies whose values are read and written through `__getattr__` and `__setattr__`.

## Symbols and punctuation

NVDA turns symbols into words before the text reaches the synthesizer, using the symbol names of one language and one punctuation level for all text. AutoLang wraps `speech.speech.processText` while it is the synthesizer. It can replace the language ("Read symbols in") and the level of a language, described below.

### Punctuation level per language

NVDA turns punctuation into words before the text reaches the synthesizer, with one level for all text. AutoLang wraps `speech.speech.processText` while it is the synthesizer, finds the language of the text and replaces the level if that language has its own. A level that NVDA forces, for example when it spells a word, is left as it is.

## Start order

NVDA creates the synthesizer before its window system. `initSettings` must not fail and must not use `wx`. `_startLater` finishes the work when the window system exists: it adds the "AutoLang settings..." item to the Tools menu (`settingsUi.install`, retried until NVDA has created its menus), starts the background loading of the synthesizers in use, then the background check of the other synthesizers, and builds the settings ring.

## Staying the synthesizer

NVDA's OneCore driver calls `synthDriverHandler.findAndSetNextSynth("oneCore")` after five failed speeches in a row. NVDA then replaces the current synthesizer, which is AutoLang, with the next one of its default list. While AutoLang is the synthesizer it wraps that function (in `synthDriverHandler` and in every loaded `synthDrivers.<name>` module that imported it under its own name): a call from a nested synthesizer marks it failed for `FAILURE_COOLDOWN` seconds (`_onNestedSynthGaveUp`) and AutoLang stays. NVDA's own fallback, while it loads another synthesizer, is not affected, because AutoLang is no longer `getSynth()` then. `terminate` writes to the log why AutoLang stops (`_logStop`).

## Copy, paste and selection announcements

`editAnnouncements.py` listens to `inputCore.decide_executeGesture` (always answering True, so no key is taken over). It runs in NVDA's keyboard thread, recognizes Control+C, X, V, Z, Y and Control+Shift+Z by their virtual key codes, and speaks from the main thread a moment later. It is registered in `_startLater` and removed in `terminate`; the setting is `announceEdits`.

For Control+C and Control+X the clipboard's sequence number is noted in the keyboard thread, before the program gets the key. `_checkCopy` then looks at it every 50 ms until it has changed and is steady, or until `COPY_WAIT` is over, and `copyMessage` chooses the words. In browse mode NVDA copies by itself, so `CursorManager.script_copyToClipboard` is replaced by one with the same words. After Control+X, `_staysSelected` finds a text that was copied but not cut.

For Control+V, `focusState.read` notes the caret, its line and whether text is selected (for files: the item and the number of items) when the Control key goes down, which is before the program can get the V. `_checkPaste` reads the state again every 50 ms until it differs or `PASTE_WAIT` is over. If "before" was read too late, or only a line end was pasted, the text before the caret is compared with the end of the clipboard. `pasteMessage` says "Paste" for every place that does not tell.

`selectionAnnouncements.py` (setting `announceSelection`) replaces `speech.speakSelectionChange`, through which NVDA announces every change of a text selection. NVDA's function still does the work; only `speakTextSelected` is replaced while it runs, so that it reads the text without "selected", and the number of all selected characters follows. The number is kept from one change to the next, so that a very long selection is not read again at every key. For items, the same key listener calls `keyPressed`, and `selectedItems` asks the list control, UI Automation, or NVDA's `selectionContainer`.

