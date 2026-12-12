# Copyright (C) 2026 Dr. Narayan B Raikar
# This file is covered by the GNU General Public License.
# See the file COPYING.txt for more details.

"""Reading of special text: email addresses, currency, units, data sizes, times and durations, weekday and month
names, dates written with numbers, plus and minus signs and ranges (5-10).

The text is changed before NVDA turns punctuation into words, so "₹1,500.50" becomes "1,500 rupees 50 paise" and the
synthesizer reads it naturally. Words that belong to a number (rupees, centimetres, minutes...) are written in the
language that reads the numbers; weekday and month names and email addresses in the language of their own text.
Languages without their own words here use English. No NVDA module is needed, so the rules are tested on their own.
"""

import datetime
import re

# Rule names (each one is a list of the window "Emails, currency, units, dates and times")
EMAILS = "emails"
CURRENCY = "currency"
UNITS = "units"
DATA_SIZES = "dataSizes"
TIMES = "times"
NAMES = "names"
DATES = "dates"
SIGNS = "signs"
RANGES = "ranges"
ALL_RULES = (EMAILS, CURRENCY, UNITS, DATA_SIZES, TIMES, NAMES, DATES, SIGNS, RANGES)

# Order of the numbers of a date such as 04/12/2026
DAY_FIRST = "dmy"
MONTH_FIRST = "mdy"
DATE_ORDERS = (DAY_FIRST, MONTH_FIRST)

# Reading styles. Each rule is read in one style, or not at all (NONE: the text is left as it is written).
# The first style of each rule is the one an older version meant by "on".
NONE = "none"
WORDS_STYLE = "words"            # in words, in the language that reads the numbers (email: of the address)
AT_THE_RATE = "atTheRate"        # email, Indian style: "name at the rate gmail dot com"
ENGLISH = "english"              # email: always English words
SPELL = "spell"                  # email: letter by letter
CHEQUE = "cheque"                # currency, Indian cheque style: "rupees 1,500 and 50 paise only"
LAKH = "lakh"                    # currency, Indian amounts: "1 lakh 50 thousand rupees"
LETTERS = "letters"              # data sizes: "10 M B"
TWELVE_HOUR = "twelveHour"       # times: 14:30 as "2 30 P M"
DAY_PARTS = "dayParts"           # times, Indian style: "2 30 in the afternoon", "ಮಧ್ಯಾಹ್ನ 2 ಗಂಟೆ 30 ನಿಮಿಷ"
DAY_FIRST_WEEKDAY = "dmyWeekday"     # dates: "4 December 2026, Friday"
MONTH_FIRST_WEEKDAY = "mdyWeekday"
FROM_TO = "fromTo"               # ranges: "from 5 to 10", "5 ರಿಂದ 10 ರವರೆಗೆ", "5 से 10 तक"
STYLES = {
	EMAILS: (WORDS_STYLE, AT_THE_RATE, ENGLISH, SPELL),
	CURRENCY: (WORDS_STYLE, LAKH, CHEQUE),
	UNITS: (WORDS_STYLE,),
	DATA_SIZES: (WORDS_STYLE, LETTERS),
	TIMES: (WORDS_STYLE, TWELVE_HOUR, DAY_PARTS),
	NAMES: (WORDS_STYLE,),
	DATES: (DAY_FIRST, MONTH_FIRST, DAY_FIRST_WEEKDAY, MONTH_FIRST_WEEKDAY),
	SIGNS: (WORDS_STYLE,),
	RANGES: (WORDS_STYLE, FROM_TO),
}


def normalizeStyles(rules, dateOrder=DAY_FIRST):
	"""{rule: style} with only the rules that are read and known styles. rules is such a dict, or - as older versions
	saved it - a set of rule names that are on (dates then use dateOrder)"""
	if isinstance(rules, dict):
		return {rule: style for rule, style in rules.items() if rule in STYLES and style in STYLES[rule]}
	out = {}
	for rule in rules or ():
		if rule in STYLES:
			out[rule] = (dateOrder if dateOrder in DATE_ORDERS else DAY_FIRST) if rule == DATES else STYLES[rule][0]
	return out


def parseStyles(value, dateOrder=DAY_FIRST):
	"""The configuration text "emails=atTheRate,dates=dmy" - or the older "emails,dates" - as {rule: style}"""
	if not isinstance(value, str):
		return {}
	styles = {}
	for item in value.split(","):
		rule, sep, style = item.strip().partition("=")
		if not sep:
			styles.update(normalizeStyles({rule}, dateOrder))
		elif rule in STYLES and style in STYLES[rule]:
			styles[rule] = style
	return styles


def formatStyles(styles):
	return ",".join(f"{rule}={styles[rule]}" for rule in ALL_RULES if rule in styles)

# ----------------------------------------------------------------------
# Words. English entries are (singular, plural); the others one word. A word starting with "<" goes BEFORE the
# number (Kannada "ಶೇಕಡ 50" for 50%).
# ----------------------------------------------------------------------

WORDS = {
	"en": {
		"at": "at", "dot": "dot", "underscore": "underscore", "hyphen": "hyphen", "plus": "plus",
		"minus": "minus", "plusminus": "plus or minus", "to": "to",
		"rupee": ("rupee", "rupees"), "paisa": ("paisa", "paise"), "dollar": ("dollar", "dollars"),
		"cent": ("cent", "cents"), "euro": ("euro", "euros"), "pound": ("pound", "pounds"),
		"penny": ("penny", "pence"), "yen": ("yen", "yen"),
		"mm": ("millimetre", "millimetres"), "cm": ("centimetre", "centimetres"), "m": ("metre", "metres"),
		"km": ("kilometre", "kilometres"), "in": ("inch", "inches"), "ft": ("foot", "feet"),
		"mg": ("milligram", "milligrams"), "g": ("gram", "grams"), "kg": ("kilogram", "kilograms"),
		"ml": ("millilitre", "millilitres"), "l": ("litre", "litres"),
		"C": ("degree Celsius", "degrees Celsius"), "F": ("degree Fahrenheit", "degrees Fahrenheit"),
		"%": ("percent", "percent"), "kmh": ("kilometre per hour", "kilometres per hour"),
		"B": ("byte", "bytes"), "KB": ("kilobyte", "kilobytes"), "MB": ("megabyte", "megabytes"),
		"GB": ("gigabyte", "gigabytes"), "TB": ("terabyte", "terabytes"),
		"kbps": ("kilobit per second", "kilobits per second"), "mbps": ("megabit per second", "megabits per second"),
		"gbps": ("gigabit per second", "gigabits per second"),
		"hour": ("hour", "hours"), "minute": ("minute", "minutes"), "second": ("second", "seconds"),
		"ms": ("millisecond", "milliseconds"),
		"am": "A M", "pm": "P M", "oclock": "o'clock", "oh": "oh", "and": "and",
		"thousand": "thousand", "lakh": "lakh", "crore": "crore", "million": "million", "billion": "billion",
		"atTheRate": "at the rate", "only": "only", "from": "from", "until": "",
		"morning": "in the morning", "afternoon": "in the afternoon", "evening": "in the evening", "night": "at night",
		"days": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
		"months": ("January", "February", "March", "April", "May", "June", "July", "August", "September",
		           "October", "November", "December"),
	},
	"kn": {
		"at": "ಅಟ್", "dot": "ಡಾಟ್", "underscore": "ಅಂಡರ್‌ಸ್ಕೋರ್", "hyphen": "ಹೈಫನ್", "plus": "ಪ್ಲಸ್",
		"minus": "ಮೈನಸ್", "plusminus": "ಪ್ಲಸ್ ಅಥವಾ ಮೈನಸ್", "to": "ರಿಂದ",
		"rupee": "ರೂಪಾಯಿ", "paisa": "ಪೈಸೆ", "dollar": "ಡಾಲರ್", "cent": "ಸೆಂಟ್", "euro": "ಯೂರೋ",
		"pound": "ಪೌಂಡ್", "penny": "ಪೆನ್ಸ್", "yen": "ಯೆನ್",
		"mm": "ಮಿಲಿಮೀಟರ್", "cm": "ಸೆಂಟಿಮೀಟರ್", "m": "ಮೀಟರ್", "km": "ಕಿಲೋಮೀಟರ್", "in": "ಇಂಚು", "ft": "ಅಡಿ",
		"mg": "ಮಿಲಿಗ್ರಾಂ", "g": "ಗ್ರಾಂ", "kg": "ಕಿಲೋಗ್ರಾಂ", "ml": "ಮಿಲಿಲೀಟರ್", "l": "ಲೀಟರ್",
		"C": "ಡಿಗ್ರಿ ಸೆಲ್ಸಿಯಸ್", "F": "ಡಿಗ್ರಿ ಫ್ಯಾರನ್‌ಹೀಟ್", "%": "<ಶೇಕಡ", "kmh": "ಕಿಲೋಮೀಟರ್ ಪ್ರತಿ ಗಂಟೆ",
		"B": "ಬೈಟ್", "KB": "ಕಿಲೋಬೈಟ್", "MB": "ಮೆಗಾಬೈಟ್", "GB": "ಗಿಗಾಬೈಟ್", "TB": "ಟೆರಾಬೈಟ್",
		"kbps": "ಕಿಲೋಬಿಟ್ ಪ್ರತಿ ಸೆಕೆಂಡ್", "mbps": "ಮೆಗಾಬಿಟ್ ಪ್ರತಿ ಸೆಕೆಂಡ್", "gbps": "ಗಿಗಾಬಿಟ್ ಪ್ರತಿ ಸೆಕೆಂಡ್",
		"hour": "ಗಂಟೆ", "minute": "ನಿಮಿಷ", "second": "ಸೆಕೆಂಡ್", "ms": "ಮಿಲಿಸೆಕೆಂಡ್",
		"am": "<ಪೂರ್ವಾಹ್ನ", "pm": "<ಅಪರಾಹ್ನ",
		"thousand": "ಸಾವಿರ", "lakh": "ಲಕ್ಷ", "crore": "ಕೋಟಿ", "million": "ಮಿಲಿಯನ್", "billion": "ಬಿಲಿಯನ್",
		"atTheRate": "ಅಟ್ ದ ರೇಟ್", "only": "ಮಾತ್ರ", "and": "ಮತ್ತು", "from": "", "until": "ರವರೆಗೆ",
		"morning": "<ಬೆಳಿಗ್ಗೆ", "afternoon": "<ಮಧ್ಯಾಹ್ನ", "evening": "<ಸಂಜೆ", "night": "<ರಾತ್ರಿ",
		"days": ("ಸೋಮವಾರ", "ಮಂಗಳವಾರ", "ಬುಧವಾರ", "ಗುರುವಾರ", "ಶುಕ್ರವಾರ", "ಶನಿವಾರ", "ಭಾನುವಾರ"),
		"months": ("ಜನವರಿ", "ಫೆಬ್ರವರಿ", "ಮಾರ್ಚ್", "ಏಪ್ರಿಲ್", "ಮೇ", "ಜೂನ್", "ಜುಲೈ", "ಆಗಸ್ಟ್", "ಸೆಪ್ಟೆಂಬರ್",
		           "ಅಕ್ಟೋಬರ್", "ನವೆಂಬರ್", "ಡಿಸೆಂಬರ್"),
	},
	"hi": {
		"at": "एट", "dot": "डॉट", "underscore": "अंडरस्कोर", "hyphen": "हाइफ़न", "plus": "प्लस",
		"minus": "माइनस", "plusminus": "प्लस या माइनस", "to": "से",
		"rupee": "रुपये", "paisa": "पैसे", "dollar": "डॉलर", "cent": "सेंट", "euro": "यूरो",
		"pound": "पाउंड", "penny": "पेंस", "yen": "येन",
		"mm": "मिलीमीटर", "cm": "सेंटीमीटर", "m": "मीटर", "km": "किलोमीटर", "in": "इंच", "ft": "फ़ुट",
		"mg": "मिलीग्राम", "g": "ग्राम", "kg": "किलोग्राम", "ml": "मिलीलीटर", "l": "लीटर",
		"C": "डिग्री सेल्सियस", "F": "डिग्री फ़ारेनहाइट", "%": "प्रतिशत", "kmh": "किलोमीटर प्रति घंटा",
		"B": "बाइट", "KB": "किलोबाइट", "MB": "मेगाबाइट", "GB": "गीगाबाइट", "TB": "टेराबाइट",
		"kbps": "किलोबिट प्रति सेकंड", "mbps": "मेगाबिट प्रति सेकंड", "gbps": "गीगाबिट प्रति सेकंड",
		"hour": "घंटे", "minute": "मिनट", "second": "सेकंड", "ms": "मिलीसेकंड",
		"am": "<पूर्वाह्न", "pm": "<अपराह्न",
		"thousand": "हज़ार", "lakh": "लाख", "crore": "करोड़", "million": "मिलियन", "billion": "बिलियन",
		"atTheRate": "एट द रेट", "only": "मात्र", "and": "और", "from": "", "until": "तक",
		"morning": "<सुबह", "afternoon": "<दोपहर", "evening": "<शाम", "night": "<रात",
		"days": ("सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"),
		"months": ("जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर",
		           "नवंबर", "दिसंबर"),
	},
}
# Languages written in Devanagari that read these Hindi words well
WORDS["mr"] = WORDS["hi"]
WORDS["sa"] = WORDS["hi"]
WORDS["ne"] = WORDS["hi"]


def baseLanguage(lang):
	return (lang or "en").replace("-", "_").split("_")[0].lower()


def wordsFor(lang):
	return WORDS.get(baseLanguage(lang), WORDS["en"])


def _isOne(number):
	return number.strip() in ("1", "1.0", "-1")


def word(lang, key, number=None):
	"""The word for key in lang; English uses the singular after the number 1"""
	value = wordsFor(lang).get(key)
	if value is None:
		value = WORDS["en"][key]
	if isinstance(value, tuple):
		value = value[0] if number is not None and _isOne(number) else value[1]
	return value


def withNumber(lang, key, number):
	"""number and its word in the right order ("50 percent", "ಶೇಕಡ 50")"""
	value = word(lang, key, number)
	if value.startswith("<"):
		return f"{value[1:]} {number}"
	return f"{number} {value}"


def _before(value, text):
	"""a word that goes before (marked "<") or after the text"""
	return f"{value[1:]} {text}" if value.startswith("<") else f"{text} {value}"


# ----------------------------------------------------------------------
# Patterns. Digits of any script count (\d); "not a letter" is (?![^\W_])
# ----------------------------------------------------------------------

# A number: 1500, 1,500, 1,50,000, 12.5
NUM = r"\d+(?:,\d{2,3})*(?:\.\d+)?"
# the number does not continue a word or another number. (?<!\d,) also keeps a long list such as "1,11,11,11"
# from being tried again at every comma: that took a second for a few thousand characters, and NVDA waited
_START = r"(?<![\w.])(?<!\d,)"
_END = r"(?![^\W_])"              # no letter follows

_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

_CURRENCY_NAMES = {
	"₹": "rupee", "rs": "rupee", "rs.": "rupee", "inr": "rupee", "re": "rupee", "re.": "rupee",
	"$": "dollar", "us$": "dollar", "usd": "dollar",
	"€": "euro", "eur": "euro", "£": "pound", "gbp": "pound", "¥": "yen", "jpy": "yen",
}
_SUBUNITS = {"rupee": "paisa", "dollar": "cent", "euro": "cent", "pound": "penny"}
_MAGNITUDES = {"thousand": "thousand", "k": "thousand", "lakh": "lakh", "lakhs": "lakh", "lac": "lakh",
               "crore": "crore", "crores": "crore", "cr": "crore", "million": "million", "mn": "million",
               "billion": "billion", "bn": "billion", "ಸಾವಿರ": "thousand", "ಲಕ್ಷ": "lakh", "ಕೋಟಿ": "crore",
               "हज़ार": "thousand", "हजार": "thousand", "लाख": "lakh", "करोड़": "crore", "करोड": "crore"}
_MAGNITUDE = (r"(?:\s?(thousand|k|lakhs?|lac|crores?|cr|million|mn|billion|bn|ಸಾವಿರ|ಲಕ್ಷ|ಕೋಟಿ|हज़ार|हजार|लाख|करोड़|करोड)"
              r"(?![^\W_])\.?)?")
_CURRENCY_BEFORE = re.compile(
	r"(?<![\w$₹€£¥])(₹|US\$|\$|€|£|¥|Rs\.?|Re\.?|INR|USD|EUR|GBP|JPY)\s?(" + NUM + r")" + _MAGNITUDE
	+ r"(?:\s?/-)?" + _END,
	re.IGNORECASE,
)
_CURRENCY_AFTER = re.compile(_START + r"(" + NUM + r")" + _MAGNITUDE + r"\s?(INR|USD|EUR|GBP|JPY)" + _END)

_DATA = re.compile(_START + r"(" + NUM + r")\s?(KiB|MiB|GiB|TiB|KB|kB|MB|GB|TB|[KkMG]bps|bytes?)" + _END)
_DATA_KEYS = {"kib": "KB", "mib": "MB", "gib": "GB", "tib": "TB", "kb": "KB", "mb": "MB", "gb": "GB", "tb": "TB",
              "kbps": "kbps", "mbps": "mbps", "gbps": "gbps", "byte": "B", "bytes": "B"}

# Units. The short ones that are also words (m, g, l, in) count only right after the number ("5m", "250g");
# m and g also after one space ("5 m")
_UNITS = re.compile(
	_START + r"(" + NUM + r")(?:"
	r"\s?(°\s?C|℃|°\s?F|℉|%|km/h|kmph|mm|cm|km|kg|mg|ml|ft)" + _END
	+ r"|(m|g|l|L|in)" + _END
	+ r"|\s(m|g)" + _END + r"(?!\s?[-/]))"
)
_UNIT_KEYS = {"°c": "C", "℃": "C", "°f": "F", "℉": "F", "%": "%", "km/h": "kmh", "kmph": "kmh", "mm": "mm",
              "cm": "cm", "km": "km", "kg": "kg", "mg": "mg", "ml": "ml", "ft": "ft", "m": "m", "g": "g", "l": "l",
              "in": "in"}

# 10:30, 10:30:15, 10:30 am, 10.30 p.m. (with a full stop only when am or pm follows)
_TIME = re.compile(
	r"(?<![\d:.])([01]?\d|2[0-3])([:.])([0-5]\d)(?::([0-5]\d))?(?![\d:])"
	r"(?:\s?([AaPp])\.?\s?[Mm]\b\.?)?"
)
_DURATION_HM = re.compile(_START + r"(\d+)\s?h\s?(\d+)\s?m(?:in)?" + _END)
_DURATION = re.compile(
	_START + r"(" + NUM + r")\s?(ms|msec|secs?|mins?|hrs?)" + _END
	+ r"|" + _START + r"(\d{1,3})(s|h)" + _END
)
_DURATION_KEYS = {"ms": "ms", "msec": "ms", "sec": "second", "secs": "second", "s": "second", "min": "minute",
                  "mins": "minute", "hr": "hour", "hrs": "hour", "h": "hour"}

_DAY_ABBR = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_MONTH_ABBR = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_MONTHS = r"(Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec)"
# "Mon," "Tues." "Sat 4 Dec": a weekday abbreviation before a comma or a date
_DAY = re.compile(r"\b(Mon|Tues|Tue|Wed|Thurs|Thur|Thu|Fri|Sat|Sun)\b\.?(?=,|\s+\d)")
# a month abbreviation before a number ("Dec 4", "Dec-2026") or after one ("4 Dec", "4Dec")
_MONTH_BEFORE = re.compile(r"\b" + _MONTHS + r"\b\.?(?=\s?[-,]?\s?\d)")
_MONTH_AFTER = re.compile(r"(?<=\d)(\s?)" + _MONTHS + r"\b\.?")

# 04/12/2026, 4-12-2026, 04.12.2026, 04/12/26; and 2026-12-04 (year first: never ambiguous)
_DATE = re.compile(r"(?<![\w/.-])(\d{1,2})([/.-])(\d{1,2})\2(\d{4}|\d{2})(?![\w/-]|\.\d)")
_ISO_DATE = re.compile(r"(?<![\w/.-])(\d{4})-(\d{2})-(\d{2})(?![\w-]|\.\d)")

# a sign right before a number: at the start, or after a space, bracket, =, : or comma ("+91", "-5", "±2")
_SIGN = re.compile(r"(?:^|(?<=[\s(\[=:,]))([+\-−±])(?=\d)")
_PLUSMINUS_BETWEEN = re.compile(r"(?<=\d)\s?±\s?(?=\d)")
# 5-10, 5–10, 5 – 10 (a hyphen with spaces is a minus: 10 - 5)
_RANGE = re.compile(r"(?<![\w.,/-])(" + NUM + r")(?:-|\s?–\s?)(" + NUM + r")(?![\w/-]|\.\d)")


# ----------------------------------------------------------------------
# The rules
# ----------------------------------------------------------------------

def _email(match, langOf, style=WORDS_STYLE):
	text = match.group()
	lang = "en" if style == ENGLISH else langOf(text)
	out = []
	for part in re.split(r"([@._-])", text):
		if part == "@":
			out.append(word(lang, "atTheRate" if style == AT_THE_RATE else "at"))
		elif part == ".":
			out.append(word(lang, "dot"))
		elif part == "_":
			out.append(word(lang, "underscore"))
		elif part == "-":
			out.append(word(lang, "hyphen"))
		elif part:
			out.append(" ".join(part) if style == SPELL else part)
	return " " + " ".join(out) + " "


def _indianAmount(lang, whole):
	"""Indian style: 150000 or 1,50,000 -> "1 lakh 50 thousand"; 25000000 -> "2 crore 50 lakh". Amounts below one
	lakh, and numbers that are not plain digits, stay as written"""
	digits = whole.replace(",", "")
	if not digits.isdigit():
		return whole
	n = int(digits)
	if n < 100000:
		return whole
	parts = []
	for size, key in ((10000000, "crore"), (100000, "lakh"), (1000, "thousand")):
		count, n = divmod(n, size)
		if count:
			parts.append(f"{count} {word(lang, key)}")
	if n:
		parts.append(str(n))
	return " ".join(parts)


def _money(lang, currency, amount, magnitude=None, style=WORDS_STYLE):
	"""₹1,500.50 -> "1,500 rupees 50 paise"; ₹5 lakh -> "5 lakh rupees"; other decimals stay as written.
	CHEQUE: "rupees 1,500 and 50 paise only". LAKH: ₹1,50,000 -> "1 lakh 50 thousand rupees" """
	if magnitude:
		whole, cents = f"{amount} {word(lang, _MAGNITUDES[magnitude.lower()])}", None
	else:
		whole, _sep, fraction = amount.partition(".")
		cents = None
		if fraction and _SUBUNITS.get(currency) and len(fraction) <= 2:
			cents = str(int(fraction.ljust(2, "0")))
		elif fraction:
			whole = amount                             # 12.345: stays as written
		if style == LAKH and not (fraction and cents is None):
			whole = _indianAmount(lang, whole)
	sub = _SUBUNITS.get(currency)
	if style == CHEQUE:
		text = f"{word(lang, currency, '2')} {whole}"
		if cents and cents != "0":
			text += f" {word(lang, 'and')} {withNumber(lang, sub, cents)}"
		return f"{text} {word(lang, 'only')}"
	text = f"{whole} {word(lang, currency, '2')}" if magnitude else withNumber(lang, currency, whole)
	if cents and cents != "0":
		text += " " + withNumber(lang, sub, cents)
	return text


def _currencyBefore(match, lang, style=WORDS_STYLE):
	return _money(lang, _CURRENCY_NAMES[match.group(1).lower()], match.group(2), match.group(3), style)


def _currencyAfter(match, lang, style=WORDS_STYLE):
	return _money(lang, _CURRENCY_NAMES[match.group(3).lower()], match.group(1), match.group(2), style)


def _data(match, lang, style=WORDS_STYLE):
	unit = match.group(2)
	if style == LETTERS and not unit.lower().startswith("byte"):
		return f"{match.group(1)} {' '.join(unit)}"
	return withNumber(lang, _DATA_KEYS[unit.lower()], match.group(1))


def _unit(match, lang):
	unit = (match.group(2) or match.group(3) or match.group(4)).replace(" ", "")
	key = "l" if unit == "L" else _UNIT_KEYS[unit.lower()]
	return withNumber(lang, key, match.group(1))


def _usesHourWords(lang):
	"""Kannada, Hindi...: "10 ಗಂಟೆ 30 ನಿಮಿಷ"; English and the others: "10 30" """
	base = baseLanguage(lang)
	return base in WORDS and base != "en"


def _dayPart(hour24):
	"""Indian way of telling the time: morning 4-11, afternoon 12-15, evening 16-19, night 20-3"""
	if 4 <= hour24 < 12:
		return "morning"
	if 12 <= hour24 < 16:
		return "afternoon"
	if 16 <= hour24 < 20:
		return "evening"
	return "night"


def _time(match, lang, style=WORDS_STYLE):
	hours, separator, minutes, seconds, half = match.groups()
	if separator == "." and not half:
		return match.group()                       # 10.30 without am or pm is a decimal number
	h, m = int(hours), int(minutes)
	s = int(seconds) if seconds is not None else None
	if style in (TWELVE_HOUR, DAY_PARTS):
		# a time without am or pm is a 24-hour time (14:30, 09:15)
		hour24 = h if not half else (h % 12) + (12 if half.lower() == "p" else 0)
		h = hour24 % 12 or 12
		if style == DAY_PARTS:
			return _before(word(lang, _dayPart(hour24)), _clock(lang, h, m, s, True))
		half = "a" if hour24 < 12 else "p"
	text = _clock(lang, h, m, s, bool(half))
	if half:
		text = _before(word(lang, "am" if half.lower() == "a" else "pm"), text)
	return text


def _clock(lang, h, m, s, named):
	"""the hours, minutes and seconds; named: a word (A M, morning) follows, so no "o'clock" """
	if _usesHourWords(lang):
		text = f"{h} {word(lang, 'hour')}"
		if m:
			text += f" {m} {word(lang, 'minute')}"
		if s:
			text += f" {s} {word(lang, 'second')}"
	else:
		if m == 0 and s is None:
			text = f"{h}" if named else f"{h} {word(lang, 'oclock')}"
		elif m < 10:
			text = f"{h} {word(lang, 'oh')} {m}"
		else:
			text = f"{h} {m}"
		if s is not None:
			text += f" {word(lang, 'and')} {withNumber(lang, 'second', str(s))}"
	return text


def _durationHM(match, lang):
	return f"{withNumber(lang, 'hour', match.group(1))} {withNumber(lang, 'minute', match.group(2))}"


def _duration(match, lang):
	number = match.group(1) or match.group(3)
	unit = (match.group(2) or match.group(4)).lower()
	return withNumber(lang, _DURATION_KEYS[unit], number)


def _names(lang, key):
	return wordsFor(lang).get(key) or WORDS["en"][key]


def _dayName(match, langOf):
	index = _DAY_ABBR.index(match.group(1)[:3].lower())
	return _names(langOf(match.group(1)), "days")[index]


def _monthName(name, langOf):
	return _names(langOf(name), "months")[_MONTH_ABBR.index(name[:3].lower())]


def _validDate(day, month):
	return 1 <= month <= 12 and 1 <= day <= 31


def _spokenDate(lang, day, month, year, weekday):
	text = f"{day} {_names(lang, 'months')[month - 1]} {year}"
	if weekday:
		full = int(year) if len(year) == 4 else 2000 + int(year)
		try:
			text += ", " + _names(lang, "days")[datetime.date(full, month, day).weekday()]
		except ValueError:                         # 31 February: no weekday
			pass
	return text


def _date(match, lang, style):
	first, separator, second, year = match.groups()
	if separator == "." and len(year) == 2:
		return match.group()                       # 1.2.33 is more likely a version number
	dayFirst = style in (DAY_FIRST, DAY_FIRST_WEEKDAY)
	day, month = (int(first), int(second)) if dayFirst else (int(second), int(first))
	if not _validDate(day, month):
		return match.group()
	return _spokenDate(lang, day, month, year, style in (DAY_FIRST_WEEKDAY, MONTH_FIRST_WEEKDAY))


def _isoDate(match, lang, style=DAY_FIRST):
	year, month, day = match.group(1), int(match.group(2)), int(match.group(3))
	if not _validDate(day, month):
		return match.group()
	return _spokenDate(lang, day, month, year, style in (DAY_FIRST_WEEKDAY, MONTH_FIRST_WEEKDAY))


def _sign(match, lang):
	key = {"+": "plus", "-": "minus", "−": "minus", "±": "plusminus"}[match.group(1)]
	return word(lang, key) + " "


def _range(match, lang, style=WORDS_STYLE):
	# English "5 to 10", Kannada "5 ರಿಂದ 10", Hindi "5 से 10"; FROM_TO: "from 5 to 10", "5 ರಿಂದ 10 ರವರೆಗೆ", "5 से 10 तक"
	text = f"{match.group(1)} {word(lang, 'to')} {match.group(2)}"
	if style == FROM_TO:
		text = " ".join(part for part in (word(lang, "from"), text, word(lang, "until")) if part)
	return text


def apply(text, rules, numberLang, langOf, dateOrder=DAY_FIRST):
	"""Returns the text with the chosen rules applied.
	rules: {rule: style} (or a set of rule names, each in its first style). numberLang: the language that reads the
	numbers; the words that go with a number are written in it. langOf(text) -> the language of a piece of text (for
	email addresses and weekday and month names)"""
	styles = normalizeStyles(rules, dateOrder)
	if not styles or not text:
		return text
	if NAMES not in styles and not any(c.isdigit() or c == "@" for c in text):
		return text
	lang = numberLang
	if EMAILS in styles and "@" in text:
		text = _EMAIL.sub(lambda m: _email(m, langOf, styles[EMAILS]), text)
	if DATES in styles:
		text = _ISO_DATE.sub(lambda m: _isoDate(m, lang, styles[DATES]), text)
		text = _DATE.sub(lambda m: _date(m, lang, styles[DATES]), text)
	if TIMES in styles:
		text = _TIME.sub(lambda m: _time(m, lang, styles[TIMES]), text)
		text = _DURATION_HM.sub(lambda m: _durationHM(m, lang), text)
		text = _DURATION.sub(lambda m: _duration(m, lang), text)
	if CURRENCY in styles:
		text = _CURRENCY_BEFORE.sub(lambda m: _currencyBefore(m, lang, styles[CURRENCY]), text)
		text = _CURRENCY_AFTER.sub(lambda m: _currencyAfter(m, lang, styles[CURRENCY]), text)
	if DATA_SIZES in styles:
		text = _DATA.sub(lambda m: _data(m, lang, styles[DATA_SIZES]), text)
	if UNITS in styles:
		text = _UNITS.sub(lambda m: _unit(m, lang), text)
	if NAMES in styles:
		text = _DAY.sub(lambda m: _dayName(m, langOf), text)
		text = _MONTH_BEFORE.sub(lambda m: _monthName(m.group(1), langOf), text)
		text = _MONTH_AFTER.sub(lambda m: " " + _monthName(m.group(2), langOf), text)
	if SIGNS in styles:
		text = _PLUSMINUS_BETWEEN.sub(" " + word(lang, "plusminus") + " ", text)
		text = _SIGN.sub(lambda m: _sign(m, lang), text)
	if RANGES in styles:
		text = _RANGE.sub(lambda m: _range(m, lang, styles[RANGES]), text)
	return re.sub(r"(?<=\S)  +", " ", text)

