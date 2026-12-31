# AutoLang

Version 2026.12.10

AutoLang is a multilingual virtual speech synthesizer for NVDA. It finds the language of the text from its script (for example Kannada, Hindi, Tamil or English letters) and reads each part in the right language. For every language you can choose a different synthesizer, voice, rate, pitch and volume.

## Credits

* AutoLang is made and maintained by **Dr. Narayan B Raikar**.
* It is based on the **MultiLang** add-on written by **Alexander Linkov (Kvark)**. Please support the original author.
    * Original project: <https://gitverse.ru/kvark128/MultiLang>
    * Original author's e-mail: kvark128@yandex.ru
* License: GNU General Public License (see the file COPYING.txt).

## How to start

1. Press NVDA+Control+S, choose **AutoLang** and press OK.
2. Open the NVDA menu (NVDA+N), go to **Tools** and choose **AutoLang settings...**. (This item is in the Tools menu only while AutoLang is your synthesizer.)
3. Set up each language you need, as given below.
4. Press OK. Your settings are saved, like the other NVDA settings.

NVDA's own Speech settings show only **Default language** for AutoLang. All the other AutoLang settings are in the AutoLang settings window.

## The AutoLang settings window

The window has these controls, in this order:

1. **Languages**: the list of all languages, with a check box for each one. English comes first, then the Indian languages, then all the others. When the window opens, the focus is on the first language.
    * **Check** (Space) every language that AutoLang should switch to automatically, for example Kannada, Sanskrit, Hindi, Marathi and English. Text of a language that is not checked is read in the default language. At first all languages are checked: clear the ones you never read, so that a stray letter of another script never changes the voice.
    * The **selected** language (where you are in the list) is the one that the next controls set up.
    * The default language is marked "default language" and is always checked.
2. **Select this language as default** check box: checked when the language selected in the list is the default language. Check it for another language to make that one the default; the earlier default stops being the default. There is always one default language, so the check box cannot be cleared: AutoLang then tells you to choose another language. The default language is the main language of NVDA, used for text of a language that is not switched to.
3. **Select the synthesizer for the selected language**: the synthesizer that will read this language. When you choose a synthesizer, its first voice and its first variant are chosen with it, so the language can be read at once. To change them, or the rate, pitch and volume, press the next button. AutoLang keeps these settings for each synthesizer of a language: if you choose another synthesizer and later come back to this one, your voice, rate, pitch and volume come back too. Only the synthesizers that can speak the language are shown. This list appears at once. AutoLang finds out the languages of your synthesizers in the background after NVDA starts and remembers them for a week. A synthesizer that has not been checked yet is shown for every language. The synthesizer that is already chosen for the language is always shown.
4. **Voice, rate, pitch and other settings** button: opens a separate window (see below).
5. **Language detection and scripts** button: opens a separate window (see below).
6. **Number and symbol processing** button: opens a separate window (see below).
7. **Emails, currency, units, dates and times** button: opens a separate window (see below).
8. **Announce copy, cut, paste, undo and redo (Control+C, X, V, Z, Y)**: when checked, AutoLang says "Copied selected text" or "No text selected" after Control+C (see "Copying, cutting, pasting and selecting" below), tells in the same way what Control+X and Control+V did, and says "Undo" or "Redo" after Control+Z, and Control+Y or Control+Shift+Z. The keys work in the program exactly as before. On by default. It works with every keyboard layout. It is not said while NVDA is asleep in a program or in input help mode.
9. **Announce how much is selected (characters, items, objects)**: when checked, AutoLang says how much is selected, for example "Selected 25 characters" or "Selected 3 items". On by default. See "Copying and selecting" below.
10. **Check for updates automatically when NVDA starts**: on by default. See "Updates" below.
11. **Check for updates now** button.

In the list of languages, a language that you have set up also shows its synthesizer, for example "Kannada, kn (uses IBMTTS)". So you can find your languages quickly.

Press OK to save everything. Press Cancel to leave the window and forget the changes you made in it.

## Voice, rate, pitch and other settings window

Press the button after the synthesizer list. A window opens for the language and synthesizer you chose. It shows these settings, in this order:

1. **Voice**: only the voices that speak this language are shown. If the synthesizer does not tell the language of its voices, all voices are shown. The usual forms of a language come first, for example English (Great Britain) and English (America) before English (Caribbean). A voice is always selected: the one that you hear now.
2. **Variant**: only for synthesizers that have variants. The first variant of eSpeak NG, **Standard**, is its voice as it is. (eSpeak NG itself calls it "none".)
3. **Pitch**, **Rate** and **Volume**
4. **Punctuation level of this language**: Same as NVDA setting, none, some, most or all. See "Punctuation levels" below.
5. **Other settings of the synthesizer**: for example language, inflection, rate boost, head size, roughness and breathiness. You see only the settings that your synthesizer has.
6. **Test voice** button: reads a short sentence in this language with the values that the window shows now. Change the rate or the voice, press Test voice again, and listen.
7. **Reset to the synthesizer's own values** button: forgets the voice, rate, pitch and other values chosen for this language, and shows the ones that the synthesizer itself starts with. The synthesizer stays the same.

Press OK to go back to the AutoLang settings window. Press Cancel to leave this window without changes (also the changes made by Test voice and Reset are forgotten). Your choices are saved when you press OK in the AutoLang settings window.

## Language detection and scripts window

Press the button "Language detection and scripts". This window has settings that are for all languages:

1. **Find the language automatically from the script**: switch automatic language detection on or off. Keep it on to let AutoLang switch languages by itself.
2. **Do not switch for a piece of fewer letters than**: a word or letter of another language that is shorter than this is read in the language around it, for example a single English letter inside Kannada text. 0 = always switch (as before).
3. **The language for each shared script.** Many languages share one script. For example, English, German and French all use Latin letters, and Hindi and Marathi both use Devanagari. Here you choose the language that is used for each of these scripts: Latin, Cyrillic, Arabic, Devanagari, and Chinese, Japanese and Korean. Kannada, Tamil, Telugu and other scripts that belong to one language need no choice.

## Copying, cutting, pasting and selecting

After **Control+C** AutoLang looks at the clipboard and says what happened:

| What happened | What is said |
|---|---|
| Text was copied | Copied selected text |
| Nothing was copied, because nothing is selected | No text selected |
| Files or folders were copied | Copied 3 selected items |
| A picture, a shape or another thing without text was copied | Copied selected object |
| Text is selected, but the program did not copy it (a password, a protected page) | Not copied |
| Nothing is selected, but the program copied something (some editors copy the whole line) | Copied |

In a program whose selection NVDA cannot read, AutoLang goes by the clipboard alone: "Copied selected text" if it changed, "No text selected" if it did not change within 0.7 seconds.

After **Control+X** it is the same with "Cut": "Cut selected text", "Cut 3 selected items", "Cut selected object", "No text selected", "Not cut" (a password, a text that cannot be changed), or only "Cut" when an editor cuts the whole line. If a program copies the text but leaves it where it is, AutoLang says "Copied selected text".

After **Control+V** AutoLang looks at the place where you paste, before and after the key:

| What happened | What is said |
|---|---|
| Something was pasted | Pasted |
| Files or folders were pasted in File Explorer or on the desktop | Pasted 3 items |
| Nothing changed: a text that cannot be changed, a button, a web page in browse mode, text pasted into a folder | Not pasted |
| Nothing changed and the clipboard is empty | Nothing to paste |
| The program does not tell NVDA what happened (worksheets, drawing and music programs) | Paste |

"Not pasted" comes about a second after the key, because the program may need time (3 seconds in a folder). If a window opens instead, such as "Replace the files?", NVDA reads that window and AutoLang says nothing.

When you **select text**, NVDA reads the text just selected and AutoLang adds how much is selected in all: "hello, Selected 5 characters". When you take a part of the selection back, NVDA says that part and "unselected", and AutoLang tells how much is still selected. Of a text of 512 characters or more, only the number is said. A letter with its vowel signs and joined consonants counts as one character: ಕನ್ನಡ has three. This works in edit boxes, documents and web pages, wherever NVDA itself notices the selection.

When you **select items** with the keys (Shift with an arrow, Home, End, Page Up or Page Down; Control+Space; Control+A), AutoLang says how many are selected: "Selected 3 items", in tables "cells", and for shapes and the like "objects". Moving with the arrows alone says nothing more, because there the current item is always the selected one. If a program does not tell NVDA what is selected, nothing is said.

## Punctuation levels

Each language can have its own punctuation level (in its Voice, rate, pitch window); "Same as NVDA setting" follows NVDA's level. The levels of the languages are used only until you change NVDA's own level - with NVDA+P or in NVDA's Speech settings. From that moment NVDA's level is used for every language, and AutoLang says so once. This way, NVDA+P is always heard at once. To use the levels of the languages again, check **Use the punctuation level set for each language** in the Number and symbol processing window (choosing a level for a language does this too).

(Before version 2026.12.1, a level chosen for a language stayed in force whatever NVDA's level was, so NVDA+P seemed to do nothing.)

Document language tags (for example en-US in a web page) are understood by their language (English), when NVDA's "Automatic language switching" is on.

## Number and symbol processing window

Press the button "Number and symbol processing" in the AutoLang settings window. The language lists in this window (Language for numbers, Language for symbol names) show exactly the languages checked in the Languages list of the AutoLang settings window, in the same order; the default language is always among them. If you clear the check box of a language that was chosen here, numbers or symbol names go back to the default language.

1. **Language for numbers**: "Default language", "Language of the surrounding text", or one of your configured languages, for example "Kannada". With a chosen language, the digits of every script (1 2 3, १ २ ३, ೧ ೨ ೩ ...) are read in it.
2. **Number reading style**: "Whole number (12345)" (as the synthesizer reads it), "Single digits (1 2 3 4 5)", "Groups of two digits (12 34 5)" or "Groups of three digits (123 45)". Spelling is never changed.
3. **Read long numbers digit by digit (such as account and mobile numbers)**: when checked, a long number is read one digit at a time, and shorter numbers follow the number reading style. For example, "Rs 25000" is still read as twenty-five thousand, but the mobile number 9845012345 is read as 9 8 4 5 0 1 2 3 4 5. Off by default.
4. **Minimum number of digits in a long number**: 6 by default (4 to 20). Set it to 5 to read 5-digit numbers digit by digit as well. Available only while the check box above is checked. Digits separated by a space, comma or hyphen (98450 12345, 1,50,000) count as separate numbers.
5. **Language for symbol names**: the language in which symbol names (comma, question mark ...) are spoken: "Default language", "Language of the surrounding text" (the language being read), or one of your configured languages, for example "Kannada". (NVDA must have symbol names for that language; otherwise the English names are used.)
6. **Use the punctuation level set for each language**: see "Punctuation levels".

Press OK to go back to the AutoLang settings window; the values are saved when you press OK there.

## Emails, currency, units, dates and times window

Press the button "Emails, currency, units, dates and times" in the AutoLang settings window. There is one list for each kind of text. Its first choice, **None (as written)**, leaves the text alone; the other choices are reading styles. All are None by default. The **Hear examples** button at the end reads a sentence with every kind of text in the styles that the window shows, before you press OK.

| List | Choices after None |
|---|---|
| Read email addresses as | Words (name at gmail dot com); Indian style (name at the rate gmail dot com); English words in every language; Name letter by letter, the rest in words (n a m e at gmail dot com); Letter by letter (n a m e at g m a i l dot c o m) |
| Digits in email addresses (name123) are read | One by one (one two three); As one number (123) |
| Read currency as | Words (1,500 rupees 50 paise); Indian lakh and crore (₹1,50,000 as 1 lakh 50 thousand rupees); Indian cheque style (rupees 1,500 and 50 paise only) |
| Read units of measurement as | Words (5 centimetres); Short, letter by letter (5 k g, Kannada 5 ಕೆಜಿ) |
| Percent (50%) in Kannada and Hindi is read as | Standard (ಶೇಕಡ 50, 50 प्रतिशत); Everyday (50 ಪರ್ಸೆಂಟ್, 50 परसेंट) |
| Read file and data sizes as | Words (10 megabytes); Letters (10 M B, Kannada 10 ಎಂಬಿ); the same two with large numbers shortened (15,234 KB as 14.9 megabytes) |
| Read times and durations as | As written (14 30, 10 30 A M); 12-hour clock (14:30 as 2 30 P M); 24-hour clock (2:30 PM as 14 30); Indian style, part of the day (2 30 in the afternoon; ಮಧ್ಯಾಹ್ನ 2 ಗಂಟೆ 30 ನಿಮಿಷ: morning 4 to 11, afternoon 12 to 3, evening 4 to 7, night 8 to 3); Everyday words (half past 2 in the afternoon, ಮಧ್ಯಾಹ್ನ ಎರಡೂವರೆ ಗಂಟೆ, दोपहर ढाई बजे) |
| Seconds of a time (10:30:15) are | Read; Left out |
| Read short weekday and month names as | Full names (Monday, December); Full names in the language that reads the numbers (ಸೋಮವಾರ, 4 ಡಿಸೆಂಬರ್) |
| Read dates written in numbers as | Day, month, year; Month, day, year; either one with the weekday (4 December 2026, Friday) |
| How these dates are said | In full (4 December 2026); Without the year when it is this year (4 December); 4th of December 2026 (Kannada: ಡಿಸೆಂಬರ್ 4, 2026); Only numbers (4 12 2026) |
| Read plus and minus signs before numbers as | Words (plus 91, minus 5) |
| Read ranges between numbers as | 5 to 10; Full (from 5 to 10, 5 ರಿಂದ 10 ರವರೆಗೆ, 5 से 10 तक) |

The lists for digits in email addresses, percent, seconds and "How these dates are said" can be used only while the list before them is not None.

The table below shows the words style of each list.

The words that go with a number (rupees, centimetres, minutes ...) are spoken in the language that reads the numbers (see "Language for numbers"). Email addresses and weekday and month names use the language of their own text. AutoLang has these words in English, Kannada and Hindi (also used for Marathi, Sanskrit and Nepali); other languages use the English words.

| List | Written | Read (English) | Read (Kannada) |
|---|---|---|---|
| Email addresses | dr.raikar12@gmail.com | dr dot raikar one two at gmail dot com | (in the language of the address) |
| Currency | ₹1,500.50, Rs. 500/-, ₹5 lakh, $3.99 | 1,500 rupees 50 paise, 500 rupees, 5 lakh rupees, 3 dollars 99 cents | 1,500 ರೂಪಾಯಿ 50 ಪೈಸೆ, 5 ಲಕ್ಷ ರೂಪಾಯಿ |
| Units of measurement | 5 cm, 2.5 m, 250g, 2 L, 25°C, 50%, 60 km/h, 20 m², 230 V, 3.5 GHz, 5'6", 10 ಕಿ.ಮೀ. | 5 centimetres, 2.5 metres, 250 grams, 2 litres, 25 degrees Celsius, 50 percent, 60 kilometres per hour, 20 square metres, 230 volts, 3.5 gigahertz, 5 feet 6 inches, 10 ಕಿಲೋಮೀಟರ್ | 5 ಸೆಂಟಿಮೀಟರ್, ಶೇಕಡ 50, ಗಂಟೆಗೆ 60 ಕಿಲೋಮೀಟರ್ |
| File and data sizes | 10 MB, 4 GB, 100 Mbps, 10 MB/s | 10 megabytes, 4 gigabytes, 100 megabits per second, 10 megabytes per second | 10 ಮೆಗಾಬೈಟ್, ಸೆಕೆಂಡಿಗೆ 100 ಮೆಗಾಬಿಟ್ |
| Times and durations | 10:30 am, 5 pm, 9:05, 9am-5pm, 45 sec, 2 hrs, 2h 30m | 10 30 A M, 5 P M, 9 oh 5, 9 A M to 5 P M, 45 seconds, 2 hours, 2 hours 30 minutes | ಪೂರ್ವಾಹ್ನ 10 ಗಂಟೆ 30 ನಿಮಿಷ |
| Short weekday and month names | Mon, 4 Dec | Monday, 4 December | |
| Dates written in numbers | 04/12/2026, 4/12/26, 2026-12-04 | 4 December 2026 | 4 ಡಿಸೆಂಬರ್ 2026 |
| Plus and minus signs before numbers | +91, -5, ±2 | plus 91, minus 5, plus or minus 2 | ಪ್ಲಸ್ 91, ಮೈನಸ್ 5 |
| Ranges between numbers as "to" | 5-10 | 5 to 10 | 5 ರಿಂದ 10 |

**Dates**: "Day, month, year" (04/12/2026 is 4 December, as in India) or "Month, day, year" (12 April, as in the USA). Dates written year first (2026-12-04) are always clear.

To avoid mistakes, AutoLang is careful with short units and abbreviations that are also words: "5 in a row", "5 min", "Sat down" and "I love the Sun" are read as written. A hyphen with spaces around it (10 - 5) is a minus, not a range; a number that begins with 0, such as 080-23456789, is a telephone number and not a range. "5 B", "5A" and "700 Mb" are read as written, because they can mean different things. A time without am or pm written with a full stop (10.30) is a decimal number.

## Settings ring

Use NVDA+Control+Left or Right arrow to move between the settings, and NVDA+Control+Up or Down arrow to change the value. If your NVDA key is CapsLock, use CapsLock+Control+arrows.

The ring works on the language that you selected last in the list of languages of the AutoLang settings window, or in "Language to set up" in the ring. It has:

1. Language to set up
2. Synthesizer
3. Voice
4. Variant
5. Pitch
6. Rate
7. Volume
8. Default language

The ring starts on Rate. When you change the language or the synthesizer in the ring, the next items change to match. A synthesizer without variants has no Variant item. Ring changes are saved when NVDA saves its settings (press NVDA+Control+C, or turn on "Save configuration on exit" in General settings).

## Speed

A moment after NVDA starts, AutoLang loads the synthesizers you chose, one by one in the background. So there is no delay when a language is used for the first time. If a synthesizer cannot start, AutoLang keeps speaking with the synthesizer of the default language (or eSpeak NG) and tries again after one minute. It also tells you once, for example "AutoLang: IBMTTS could not start. Kannada is read with eSpeak NG."

Windows OneCore voices ask NVDA to change to another synthesizer when they fail to speak a few times in a row. Before version 2026.12.8 this turned AutoLang off in the middle of the work and NVDA spoke with eSpeak NG until it was restarted. Now AutoLang stays your synthesizer: the voice that failed rests for a minute, another voice reads its languages meanwhile, and AutoLang tells you once, for example "AutoLang: Windows OneCore voices stopped speaking. Another voice is used for a minute."

## Commands

AutoLang has these commands. They have no keys at first. To give them keys, open the NVDA menu, Preferences, **Input gestures**, and open the category **AutoLang**.

* **Open the AutoLang settings window.**
* **Switch automatic language detection on or off.** When it is off, everything is read in the default language. Useful for text with words of another script that you do not want to hear in another voice.
* **Change the default language to the next language that you have set up.** For example, switch between Kannada and English.
* **Tell the AutoLang status**: the default language and its synthesizer, whether automatic switching is on, how numbers are read, which punctuation level is used, and the other languages that are set up.
* **Tell the languages of the current line**: the languages in which AutoLang reads the line at the review cursor, for example "This line is read in: Kannada, English".
* **Change how numbers are read**: whole, digit by digit, groups of two, groups of three, in turn.
* **Read long numbers digit by digit, on or off.**
* **Announce copy, cut, paste, undo and redo, on or off.**
* **Announce how much is selected, on or off.**
* **Check for updates.**

The commands that change AutoLang work only while AutoLang is your synthesizer. Otherwise they say so.

## Updates

A little after NVDA starts, AutoLang checks once a day whether a new version is published on GitHub (<https://github.com/Computer-access/AutoLang/releases>). Nothing is said if there is no new version. If there is one, a window shows what is new, with these buttons:

* **Download and install**: downloads the new version and starts NVDA's usual installation. NVDA then asks to restart.
* **Skip this version**: this version is not offered again. A newer one will be.
* **Later**: closes the window. You are asked again the next day.

To check at once, press **Check for updates now** in the AutoLang settings window, or use the command "Check for updates". To stop the daily check, clear **Check for updates automatically when NVDA starts**. The check needs the internet and is never done on the Windows sign-in screen.

## If you used MultiLang before

The first time AutoLang starts, it copies your synthesizer choices from MultiLang. After that, please remove the MultiLang add-on. Voice, rate, pitch and volume must be set again. Settings profiles are not used any more.

## If something goes wrong

* Open the NVDA log (NVDA+F1) and find lines with the word "AutoLang". Send these lines to the person who maintains the add-on.
* If AutoLang still stops and another synthesizer speaks, the log has a line "AutoLang: stopping". It tells which synthesizer NVDA changed to and which configuration profile was active. A configuration profile (for a program, or for say all) can have a synthesizer of its own: open NVDA menu, Configuration profiles, and check the synthesizer of that profile.
* To keep AutoLang after restarting NVDA, save your settings: press NVDA+Control+C, or turn on "Save configuration on exit" in General settings.
