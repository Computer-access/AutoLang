# Changelog

All notable changes to AutoLang are listed here. Versions are written as `year.month.number`.

## 2026.12.10

### Changed
- **AutoLang settings** window, made simpler:
  - The focus is on the first language when the window opens.
  - The languages are in this order: English, then the Indian languages, then all the others. The language lists of the Number and symbol processing window have the same order.
  - After the list comes the check box **Select this language as default** (before: "Set this as the default language"), then the list **Select the synthesizer for the selected language** (before: "Synthesizer for this language").
- When you choose a synthesizer for a language, its first voice for that language and its first variant are chosen with it.
- The voice, variant, rate, pitch, volume and other settings are kept for each synthesizer of a language, also after NVDA restarts. When you choose a synthesizer that you used before, they come back.
- In the list of voices, the usual forms of a language come first. eSpeak NG began the English voices with English (Caribbean); now English (Great Britain) and English (America) come before it.
- The first variant of eSpeak NG is called **Standard**. eSpeak NG itself calls it "none".

### Removed
- The buttons **Check all languages** and **Clear all checks except the default language**.
- The choice **None** in the lists of the voice, variant and language of a synthesizer. A voice is always selected. Your earlier settings stay: where None was chosen, the window now shows the voice and variant that you already hear.

### Fixed
- When the voice chosen for a language was removed from the computer, that language was read with the voice of the language read before it. Now a voice that speaks the language is used.

## 2026.12.9

### Added
- **Emails, currency, units, dates and times** window: new reading styles, new lists and a **Hear examples** button that reads a sentence with every kind of text in the styles that the window shows. Your saved choices stay as they were.
  - Email addresses: the name letter by letter and the rest in words. The new list **Digits in email addresses** reads name123 as "name one two three" (the new default) or as one number.
  - Units: short, letter by letter (5 k g, Kannada 5 ಕೆಜಿ). The new list **Percent in Kannada and Hindi** has ಶೇಕಡ 50 or 50 ಪರ್ಸೆಂಟ್.
  - File and data sizes: large numbers shortened, 15,234 KB as "14.9 megabytes" or "14.9 M B". In Kannada and Hindi, letters are now read as ಎಂಬಿ, जीबी without a change of voice.
  - Times: 24-hour clock, and everyday words: "half past 2 in the afternoon", "ಮಧ್ಯಾಹ್ನ ಎರಡೂವರೆ ಗಂಟೆ", "दोपहर ढाई बजे". The new list **Seconds of a time** can leave the seconds out.
  - Weekday and month names in the language that reads the numbers: ಸೋಮವಾರ, 4 ಡಿಸೆಂಬರ್.
  - Dates: the new list **How these dates are said**: in full, without the year when it is this year, 4th of December 2026 (ಡಿಸೆಂಬರ್ 4, 2026), or only numbers.
- **Announce how much is selected (characters, items, objects)** check box in the AutoLang settings window. Whenever text is selected, AutoLang tells how much is selected in all: NVDA reads the text just selected, then "Selected 25 characters". NVDA's own word "selected" is left out, so nothing is said twice. In lists, trees and tables (files in File Explorer, for example), Shift with the arrows, Control+Space, Control+A and the like are followed by "Selected 3 items" (or cells, or objects). Letters are counted as they are read: ಕ್ಷೇ is one. On by default; a command turns it on or off (Input gestures, category AutoLang).

### Changed
- After **Control+C**, AutoLang looks at the clipboard and tells what really happened: "Copied selected text", or "No text selected" when nothing was copied. Files are counted ("Copied 3 selected items"); a picture or another thing without text is "Copied selected object". If text is selected but the program does not let it be copied (a password), AutoLang says "Not copied". If an editor copies the whole line without a selection, it says only "Copied". In web pages (browse mode) these messages take the place of NVDA's "No selection" and "Copied to clipboard", which were said besides "Copied". Before, "Copied" was said after every Control+C.
- **Control+X** and **Control+V** tell what really happened too. Control+X: "Cut selected text", "Cut 3 selected items", "Cut selected object", "No text selected" or "Not cut". Control+V: "Pasted" ("Pasted 3 items" for files), "Not pasted" when nothing changed (a text that cannot be changed, a button, a web page in browse mode), "Nothing to paste" when the clipboard is empty. Where a program does not tell NVDA, only the name of the command is said: "Paste". Before, "Cut" and "Pasted" were said after every press of the keys.

### Fixed
- Emails, sizes, dates, times and units that were read as written, or wrongly:
  - Email addresses: the digits were read as one number and by the voice of the numbers; the plus sign was not read.
  - Sizes: 10 MB/s, 16 gb, 2 PB, 1.5 GB/day, 10 ಎಂಬಿ.
  - Dates: 4/12/26 was "December 26" and is now 2026; 2026/12/04, 04-Dec-2026, 4th Dec, 2026-12-04T10:30; 12/25/2026 can only be the 25th of December.
  - Times: 10am and 5 pm; 10:30:00 without "0 seconds"; ranges (9am-5pm, "10 ಗಂಟೆ 30 ನಿಮಿಷದಿಂದ 11 ಗಂಟೆ 45 ನಿಮಿಷದವರೆಗೆ"); "10:30 ಗಂಟೆಗೆ" no longer says ಗಂಟೆ twice; Hindi says "10 बजकर 30 मिनट", not a length of time.
  - Units: about 40 more (square and cubic metres and feet, kg/m3, mg/dL, m/s, mph, V, W, kWh, mAh, Hz to GHz, dB, rpm, px, °, 5'6", 3 x 4 cm...), KG and KM in capitals, and 10 ಕಿ.ಮೀ., 2 ಕೆಜಿ, 5 किमी, ರೂ. 500 written in Kannada and Hindi. In Kannada the order is natural: "ಗಂಟೆಗೆ 60 ಕಿಲೋಮೀಟರ್", "ಶೇಕಡ 5 ರಿಂದ 10", and 50%ರಷ್ಟು is read.
  - A telephone number such as 080-23456789 is not read as a range.
- Two voices were sometimes heard at the same time when the language changed, for example a Kannada sentence that began before the end of the English one. There were three causes:
  - NVDA's Microsoft Speech API version 5 (SAPI 5) driver reports that it has finished while up to 0.4 seconds of its sound are still to be heard. AutoLang now waits until the sound of one voice is over before another voice begins. A voice that goes on in its own language does not wait.
  - When a key interrupted the speech, a late report of the interrupted speech was sometimes taken for the end of the new one, and the next language began at once. AutoLang now knows which speech a report belongs to.
  - The last sound of a voice that had already reported its end was not stopped by a key, and the next line was read over it.
- Windows OneCore voices could not start ("AutoLang: Windows OneCore voices could not start") until NVDA was restarted, if NVDA had never used them by themselves: AutoLang's background check of their languages left them half stopped.

## 2026.12.8

### Added
- **Announce copy, cut, paste, undo and redo (Control+C, X, V, Z, Y)** check box in the AutoLang settings window. AutoLang says "Copied", "Cut", "Pasted", "Undo" or "Redo" after Control+C, Control+X, Control+V, Control+Z, and Control+Y or Control+Shift+Z. The keys still work in the program as before. On by default; works with any keyboard layout. A command turns it on or off (Input gestures, category AutoLang).
- **Check all languages** and **Clear all checks except the default language** buttons after the Languages list.
- When AutoLang stops, the NVDA log tells why: the synthesizer NVDA changed to, the active configuration profile, and what asked for the change.

### Fixed
- AutoLang sometimes turned itself off in the middle of the work and NVDA went on with eSpeak NG. The cause: when Windows OneCore voices fail to speak five times in a row, they ask NVDA to change to the next synthesizer, and NVDA replaced AutoLang itself. Now AutoLang stays the synthesizer: the failing voice rests for a minute, another voice reads its languages, and AutoLang tells you once. Any other synthesizer that makes the same request is handled the same way.
- The lists "Language for numbers" and "Language for symbol names" now show exactly the languages checked in the Languages list. Before, while every language was still checked, they showed only the languages with a synthesizer chosen, and a language that had been chosen earlier stayed in the list after its check box was cleared. Clearing the check box of the language used for numbers or symbol names now sets that setting back to the default language.
- A new default language chosen in the settings window is counted as checked at once, and the earlier default language is no longer kept as checked after OK when its check box was cleared.
- The command "Change the default language to the next language that you have set up" skips languages whose check box is cleared.
- A fault while preparing the speech, or a damaged setting when a configuration profile changes, could leave NVDA silent. AutoLang now writes the error to the log and reads the text in the default language.

## 2026.12.7

### Fixed
- A long list of numbers separated by commas (such as "1,11,11,11" repeated in a table or a log) made NVDA wait for a second or more before speaking when currency, units, data sizes or durations were read as words. It is now read at once.
- The user guide (readme.html) and the Kannada translation file in the add-on were out of date; they are rebuilt.
- The translation template (translations/AutoLang.pot) now has every message of the add-on. The Russian translation lists the new messages as not yet translated.

## 2026.12.6

### Changed
- The **Emails, currency, units, dates and times** window has a list for each kind of text instead of a check box. The first choice is **None (as written)**; the others are reading styles. New styles: email addresses "at the rate" (Indian style), in English words, or letter by letter; currency in Indian lakh and crore (₹1,50,000 as 1 lakh 50 thousand rupees) or Indian cheque style (rupees 1,500 and 50 paise only); data sizes as letters (10 M B); times on the 12-hour clock (14:30 as 2 30 P M) or with the part of the day, Indian style (ಮಧ್ಯಾಹ್ನ 2 ಗಂಟೆ 30 ನಿಮಿಷ, 2 30 in the afternoon); dates with the weekday (4 December 2026, Friday); ranges in full (from 5 to 10, 5 ರಿಂದ 10 ರವರೆಗೆ). The date order is now part of the dates list. Settings of the earlier version are kept.
- In the Languages list, English comes right after the Indian languages.
- The Number and symbol processing window shows only the default language and the languages checked in the Languages list.

## 2026.12.5

### Added
- **Read long numbers digit by digit (such as account and mobile numbers)**, in the Number and symbol processing window, with **Minimum number of digits in a long number** (6 by default; for example 5 or 6). Shorter numbers follow the number reading style, so amounts and years stay whole.
- A command to turn it on or off (assign a key in Input gestures, category AutoLang). The AutoLang status reports it too.
- **Emails, currency, units, dates and times** window (a new button in the AutoLang settings window): email addresses, currency (₹, Rs, $, €, £, ¥, with paise and cents, lakh and crore), units of measurement, file and data sizes, times and durations, short weekday and month names, dates written in numbers (day-first or month-first), plus and minus signs, and ranges (5-10 as "5 to 10") can each be read as words. Words are in English, Kannada or Hindi, in the language that reads the numbers. All off by default.

### Changed
- The Number and symbol processing window lists only the default language and the languages you have configured, instead of every language.
- Clearer names in that window: "Language for numbers", "Number reading style", "Language for symbol names"; the choices are "Default language", "Language of the surrounding text" or a language name.

## 2026.12.4

### Added
- **Languages** list with a check box for each language: AutoLang switches only to the checked languages. Indian languages come first.
- **Set this as the default language** check box.
- **Number and symbol processing** window: read numbers in the default language, in the language of the nearby text, or always in one language; read numbers whole, digit by digit, or in groups of two or three; read symbol names in a chosen language.
- **Test voice** and **Reset to the synthesizer's own values** buttons in the voice window.
- **Do not switch for a piece of fewer letters than**: a short word or letter of another script is read in the language around it.
- Commands (keys can be given in Input gestures, category AutoLang): open settings, switch detection on or off, next default language, status, languages of the current line, change how numbers are read, check for updates.
- **Update check**: once a day AutoLang looks for a new version on GitHub and offers to download and install it.
- AutoLang tells you once when a synthesizer cannot start and which one is used instead.

### Changed
- Each language's punctuation level is used until you change NVDA's own level (NVDA+P); then NVDA's level is used for all languages.
- "Additional language script configuration" is now **Language detection and scripts**.
- The project moved to https://github.com/Computer-access/AutoLang.

## 2026.11.13

### Changed
- **AutoLang settings now have a window of their own, in NVDA's Tools menu** ("AutoLang settings..."). It replaces the extra controls that were inside NVDA's Speech settings. NVDA's Speech settings now show only the default language for AutoLang. The menu item exists only while AutoLang is the synthesizer.
- The window holds: default language, language to set up, synthesizer for that language, the two buttons (voice, rate, pitch and other settings; additional language script configuration), read numbers in, and read symbols in. OK saves; Cancel forgets the changes made in the window.
- The list of synthesizers for a language is now instant. AutoLang finds out the languages that the synthesizers speak in the background after NVDA starts (one synthesizer at a time, each stopped after it is checked) and remembers the answer for a week. A synthesizer that could not be started is not tried again for a day. Synthesizers that are not checked yet are listed for every language.
- "Read numbers in" and "Read symbols in" are saved by AutoLang itself under the same names as before.

### Added
- **None** for the voice, the variant and the language setting of a synthesizer. It is selected when nothing was chosen. It means: use the synthesizer's own value (for the voice: the own voice if it speaks the language, otherwise the first voice that does).

### Fixed
- A language that did not choose a variant or voice could keep the variant or voice that another language had set on the same synthesizer.
- The delay when choosing a language and moving to the list of synthesizers.

## 2026.11.12

### Added
- **Read symbols in**: choose whether the names of symbols (comma, question mark and so on) are read in the default language or in the language of the text around them. It sits next to "Read numbers in".
- A spoken message, "Checking the synthesizers. Please wait.", when the synthesizers have to be started to find out which languages they speak.
- The time that the AutoLang controls need to appear in the Speech settings is written to the NVDA log, to help find slow starts.

### Changed
- "Languages for scripts" is now **Additional language script configuration**. "Find the language automatically from the script" and "Load synthesizers in advance" moved into it, together with the languages of the shared scripts.
- The languages that each synthesizer speaks are saved in the configuration and trusted for a week. After the first check, choosing a language and moving to the synthesizer list is quick and no synthesizer has to be started for it. A synthesizer that is started for any other reason is checked at the same time.
- The two options that moved are saved by AutoLang itself under the same names as before, so earlier choices are kept.

### Fixed
- The pause after choosing a language and pressing Tab to the synthesizer list (all synthesizers were being started at that moment).
- A Python deprecation warning (`isSet`) that was written to the NVDA log while speaking.
- A harmless "unexpected done speaking" warning that was written to the log whenever speech was cancelled. It is now a debug message.

## 2026.11.11

### Changed
- New settings design. The Speech settings now have fixed controls: default language, language to set up, synthesizer for that language, and two buttons.
- The voice, variant, pitch, rate, volume, punctuation level and synthesizer-specific settings of a language are in their own window.
- The languages of the shared scripts (Latin, Cyrillic, Arabic, Devanagari, CJK) are in their own window.
- For a language, only the synthesizers that can speak it are listed, and only the voices that speak it.
- Only values that differ from the synthesizer's own values are stored in the configuration.

### Fixed
- The Speech settings window stopped working after the language or the synthesizer was changed, and could not be closed. NVDA's settings panel is not rebuilt any more.

## 2026.11.5 to 2026.11.10

- Fixed a freeze of the Speech settings window when a synthesizer with check box settings, such as IBMTTS, was replaced.
- Fixed NVDA starting with another synthesizer after a restart: the add-on used the window system before NVDA had created it.
- Added the settings ring (NVDA+Control+arrows) for the synthesizer, voice, variant, pitch, rate and volume of a language.

## 2026.11.1 to 2026.11.4

- First AutoLang versions, made from MultiLang 2024.
- Synthesizers are started in the background after NVDA starts, so the first switch to a language has no delay.
- Voice, rate, pitch, volume and punctuation level for every language.
- Settings of the old MultiLang add-on are imported.
- Fixed: language settings were not saved when NVDA saved its configuration; a failed synthesizer overwrote the user's choice; the language written in the text was overridden by the Latin setting; zero-width joiners in Indian-language text.

## MultiLang

AutoLang is based on MultiLang by Alexander Linkov (Kvark).
