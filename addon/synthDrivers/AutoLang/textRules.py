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
SPELL_NAME = "spellName"         # email: the name letter by letter, the rest in words
CHEQUE = "cheque"                # currency, Indian cheque style: "rupees 1,500 and 50 paise only"
LAKH = "lakh"                    # currency, Indian amounts: "1 lakh 50 thousand rupees"
LETTERS = "letters"              # units and data sizes: "5 k g", "10 M B" (Kannada "5 ಕೆಜಿ", "10 ಎಂಬಿ")
ROUNDED = "rounded"              # data sizes in the largest fitting unit: 15,234 KB as "14.9 megabytes"
ROUNDED_LETTERS = "roundedLetters"
TWELVE_HOUR = "twelveHour"       # times: 14:30 as "2 30 P M"
TWENTY_FOUR_HOUR = "twentyFourHour"  # times: 2:30 PM as "14 30"
EVERYDAY = "everyday"            # times: "half past 2 in the afternoon", "ಮಧ್ಯಾಹ್ನ ಎರಡೂವರೆ ಗಂಟೆ", "दोपहर ढाई बजे"
DAY_PARTS = "dayParts"           # times, Indian style: "2 30 in the afternoon", "ಮಧ್ಯಾಹ್ನ 2 ಗಂಟೆ 30 ನಿಮಿಷ"
DAY_FIRST_WEEKDAY = "dmyWeekday"     # dates: "4 December 2026, Friday"
MONTH_FIRST_WEEKDAY = "mdyWeekday"
NUMBER_LANGUAGE = "numberLanguage"   # weekday and month names: in the language that reads the numbers
FROM_TO = "fromTo"               # ranges: "from 5 to 10", "5 ರಿಂದ 10 ರವರೆಗೆ", "5 से 10 तक"
STYLES = {
	EMAILS: (WORDS_STYLE, AT_THE_RATE, ENGLISH, SPELL_NAME, SPELL),
	CURRENCY: (WORDS_STYLE, LAKH, CHEQUE),
	UNITS: (WORDS_STYLE, LETTERS),
	DATA_SIZES: (WORDS_STYLE, LETTERS, ROUNDED, ROUNDED_LETTERS),
	TIMES: (WORDS_STYLE, TWELVE_HOUR, TWENTY_FOUR_HOUR, DAY_PARTS, EVERYDAY),
	NAMES: (WORDS_STYLE, NUMBER_LANGUAGE),
	DATES: (DAY_FIRST, MONTH_FIRST, DAY_FIRST_WEEKDAY, MONTH_FIRST_WEEKDAY),
	SIGNS: (WORDS_STYLE,),
	RANGES: (WORDS_STYLE, FROM_TO),
}

# Details of a rule, each with its own list in the window. They matter only while their rule is read. The first choice
# is used when nothing was chosen, and is not saved. {detail: (its rule, choices)}
EMAIL_DIGITS = "emailDigits"     # narayan123: "one two three", or as one number
PERCENT = "percent"              # Kannada "ಶೇಕಡ 50" or "50 ಪರ್ಸೆಂಟ್", Hindi "प्रतिशत" or "परसेंट"
SECONDS = "seconds"              # the seconds of a time such as 10:30:15
DATE_FORM = "dateForm"           # how a date is said
ONE_BY_ONE, WHOLE = "oneByOne", "whole"
STANDARD, COLLOQUIAL = "standard", "colloquial"
READ, SKIP = "read", "skip"
FULL, NOT_THIS_YEAR, ORDINAL, DATE_NUMBERS = "full", "notThisYear", "ordinal", "numbers"
DETAILS = {
	EMAIL_DIGITS: (EMAILS, (ONE_BY_ONE, WHOLE)),
	PERCENT: (UNITS, (STANDARD, COLLOQUIAL)),
	SECONDS: (TIMES, (READ, SKIP)),
	DATE_FORM: (DATES, (FULL, NOT_THIS_YEAR, ORDINAL, DATE_NUMBERS)),
}


# Read by the button "Hear examples" of the window
EXAMPLE = ("name12@gmail.com; ₹1,500.50; 5 kg, 60 km/h, 25°C, 50%; 10 MB, 15,234 KB; 14:30:15; Mon, 4 Dec; 04/12/2026; "
           "+91, -5; 5-10.")


def _known(rule, style):
	return style in STYLES.get(rule, ()) or (rule in DETAILS and style in DETAILS[rule][1])


def detail(styles, name):
	"""The choice of a detail"""
	return styles.get(name, DETAILS[name][1][0])


def normalizeStyles(rules, dateOrder=DAY_FIRST):
	"""{rule: style} with only the rules that are read and known styles. rules is such a dict, or - as older versions
	saved it - a set of rule names that are on (dates then use dateOrder)"""
	if isinstance(rules, dict):
		return {rule: style for rule, style in rules.items() if _known(rule, style)}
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
		elif _known(rule, style):
			styles[rule] = style
	return styles


def formatStyles(styles):
	return ",".join(f"{rule}={styles[rule]}" for rule in (*ALL_RULES, *DETAILS) if rule in styles)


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
		"deg": ("degree", "degrees"), "%": ("percent", "percent"), "%colloquial": ("percent", "percent"),
		"nm": ("nanometre", "nanometres"), "um": ("micrometre", "micrometres"), "yd": ("yard", "yards"),
		"mile": ("mile", "miles"),
		"mm2": ("square millimetre", "square millimetres"), "cm2": ("square centimetre", "square centimetres"),
		"m2": ("square metre", "square metres"), "km2": ("square kilometre", "square kilometres"),
		"in2": ("square inch", "square inches"), "ft2": ("square foot", "square feet"),
		"cm3": ("cubic centimetre", "cubic centimetres"), "m3": ("cubic metre", "cubic metres"),
		"ft3": ("cubic foot", "cubic feet"), "cc": ("C C", "C C"),
		"ug": ("microgram", "micrograms"), "oz": ("ounce", "ounces"), "lb": ("pound", "pounds"),
		"dl": ("decilitre", "decilitres"),
		"mV": ("millivolt", "millivolts"), "V": ("volt", "volts"), "kV": ("kilovolt", "kilovolts"),
		"W": ("watt", "watts"), "kW": ("kilowatt", "kilowatts"), "MW": ("megawatt", "megawatts"),
		"mA": ("milliampere", "milliamperes"), "Ah": ("ampere hour", "ampere hours"),
		"mAh": ("milliampere hour", "milliampere hours"),
		"Wh": ("watt hour", "watt hours"), "kWh": ("kilowatt hour", "kilowatt hours"), "ohm": ("ohm", "ohms"),
		"Hz": ("hertz", "hertz"), "kHz": ("kilohertz", "kilohertz"), "MHz": ("megahertz", "megahertz"),
		"GHz": ("gigahertz", "gigahertz"), "dB": ("decibel", "decibels"),
		"px": ("pixel", "pixels"), "MP": ("megapixel", "megapixels"),
		"kcal": ("kilocalorie", "kilocalories"), "mmHg": ("millimetre of mercury", "millimetres of mercury"),
		"turn": ("revolution", "revolutions"), "frame": ("frame", "frames"), "dots": ("dot", "dots"),
		"by": "by",
		# "{n}": the number with its unit; the word after a "/": km/h
		"per": {"h": "{n} per hour", "s": "{n} per second", "min": "{n} per minute", "m": "{n} per metre",
		        "m2": "{n} per square metre", "m3": "{n} per cubic metre", "l": "{n} per litre", "dl": "{n} per decilitre",
		        "kg": "{n} per kilogram", "in": "{n} per inch", "day": "{n} per day"},
		"digits": ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"),
		"B": ("byte", "bytes"), "KB": ("kilobyte", "kilobytes"), "MB": ("megabyte", "megabytes"),
		"GB": ("gigabyte", "gigabytes"), "TB": ("terabyte", "terabytes"), "PB": ("petabyte", "petabytes"),
		"b": ("bit", "bits"), "Kb": ("kilobit", "kilobits"), "Mb": ("megabit", "megabits"),
		"Gb": ("gigabit", "gigabits"), "Tb": ("terabit", "terabits"),
		"hour": ("hour", "hours"), "minute": ("minute", "minutes"), "second": ("second", "seconds"),
		"ms": ("millisecond", "milliseconds"),
		"am": "A M", "pm": "P M", "oclock": "o'clock", "hours": "hours", "oh": "oh", "and": "and",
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
		"C": "ಡಿಗ್ರಿ ಸೆಲ್ಸಿಯಸ್", "F": "ಡಿಗ್ರಿ ಫ್ಯಾರನ್‌ಹೀಟ್", "deg": "ಡಿಗ್ರಿ", "%": "<ಶೇಕಡ",
		"%colloquial": "ಪರ್ಸೆಂಟ್",
		"nm": "ನ್ಯಾನೋಮೀಟರ್", "um": "ಮೈಕ್ರೋಮೀಟರ್", "yd": "ಗಜ", "mile": "ಮೈಲಿ",
		"mm2": "ಚದರ ಮಿಲಿಮೀಟರ್", "cm2": "ಚದರ ಸೆಂಟಿಮೀಟರ್", "m2": "ಚದರ ಮೀಟರ್", "km2": "ಚದರ ಕಿಲೋಮೀಟರ್",
		"in2": "ಚದರ ಇಂಚು", "ft2": "ಚದರ ಅಡಿ", "cm3": "ಘನ ಸೆಂಟಿಮೀಟರ್", "m3": "ಘನ ಮೀಟರ್", "ft3": "ಘನ ಅಡಿ", "cc": "ಸಿಸಿ",
		"ug": "ಮೈಕ್ರೋಗ್ರಾಂ", "oz": "ಔನ್ಸ್", "lb": "ಪೌಂಡ್", "dl": "ಡೆಸಿಲೀಟರ್",
		"mV": "ಮಿಲಿವೋಲ್ಟ್", "V": "ವೋಲ್ಟ್", "kV": "ಕಿಲೋವೋಲ್ಟ್", "W": "ವ್ಯಾಟ್", "kW": "ಕಿಲೋವ್ಯಾಟ್", "MW": "ಮೆಗಾವ್ಯಾಟ್",
		"mA": "ಮಿಲಿಆಂಪಿಯರ್", "Ah": "ಆಂಪಿಯರ್ ಅವರ್", "mAh": "ಮಿಲಿಆಂಪಿಯರ್ ಅವರ್", "Wh": "ವ್ಯಾಟ್ ಅವರ್",
		"kWh": "ಕಿಲೋವ್ಯಾಟ್ ಅವರ್", "ohm": "ಓಮ್",
		"Hz": "ಹರ್ಟ್ಝ್", "kHz": "ಕಿಲೋಹರ್ಟ್ಝ್", "MHz": "ಮೆಗಾಹರ್ಟ್ಝ್", "GHz": "ಗಿಗಾಹರ್ಟ್ಝ್", "dB": "ಡೆಸಿಬಲ್",
		"px": "ಪಿಕ್ಸೆಲ್", "MP": "ಮೆಗಾಪಿಕ್ಸೆಲ್", "kcal": "ಕಿಲೋಕ್ಯಾಲೊರಿ", "mmHg": "ಮಿಲಿಮೀಟರ್ ಪಾದರಸ",
		"turn": "ಸುತ್ತು", "frame": "ಫ್ರೇಮ್", "dots": "ಡಾಟ್", "by": "ಬೈ",
		"per": {"h": "ಗಂಟೆಗೆ {n}", "s": "ಸೆಕೆಂಡಿಗೆ {n}", "min": "ನಿಮಿಷಕ್ಕೆ {n}", "m": "ಮೀಟರ್‌ಗೆ {n}",
		        "m2": "ಚದರ ಮೀಟರ್‌ಗೆ {n}", "m3": "ಘನ ಮೀಟರ್‌ಗೆ {n}", "l": "ಲೀಟರ್‌ಗೆ {n}", "dl": "ಡೆಸಿಲೀಟರ್‌ಗೆ {n}",
		        "kg": "ಕಿಲೋಗ್ರಾಂಗೆ {n}", "in": "ಇಂಚಿಗೆ {n}", "day": "ದಿನಕ್ಕೆ {n}"},
		"digits": ("ಸೊನ್ನೆ", "ಒಂದು", "ಎರಡು", "ಮೂರು", "ನಾಲ್ಕು", "ಐದು", "ಆರು", "ಏಳು", "ಎಂಟು", "ಒಂಬತ್ತು"),
		"letters": ("ಎ", "ಬಿ", "ಸಿ", "ಡಿ", "ಇ", "ಎಫ್", "ಜಿ", "ಎಚ್", "ಐ", "ಜೆ", "ಕೆ", "ಎಲ್", "ಎಂ", "ಎನ್", "ಓ", "ಪಿ", "ಕ್ಯೂ",
		            "ಆರ್", "ಎಸ್", "ಟಿ", "ಯು", "ವಿ", "ಡಬ್ಲ್ಯೂ", "ಎಕ್ಸ್", "ವೈ", "ಝಡ್"),
		"B": "ಬೈಟ್", "KB": "ಕಿಲೋಬೈಟ್", "MB": "ಮೆಗಾಬೈಟ್", "GB": "ಗಿಗಾಬೈಟ್", "TB": "ಟೆರಾಬೈಟ್",
		"PB": "ಪೆಟಾಬೈಟ್", "b": "ಬಿಟ್", "Kb": "ಕಿಲೋಬಿಟ್", "Mb": "ಮೆಗಾಬಿಟ್", "Gb": "ಗಿಗಾಬಿಟ್", "Tb": "ಟೆರಾಬಿಟ್",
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
		"C": "डिग्री सेल्सियस", "F": "डिग्री फ़ारेनहाइट", "deg": "डिग्री", "%": "प्रतिशत",
		"%colloquial": "परसेंट",
		"nm": "नैनोमीटर", "um": "माइक्रोमीटर", "yd": "गज", "mile": "मील",
		"mm2": "वर्ग मिलीमीटर", "cm2": "वर्ग सेंटीमीटर", "m2": "वर्ग मीटर", "km2": "वर्ग किलोमीटर",
		"in2": "वर्ग इंच", "ft2": "वर्ग फ़ुट", "cm3": "घन सेंटीमीटर", "m3": "घन मीटर", "ft3": "घन फ़ुट", "cc": "सीसी",
		"ug": "माइक्रोग्राम", "oz": "औंस", "lb": "पाउंड", "dl": "डेसीलीटर",
		"mV": "मिलीवोल्ट", "V": "वोल्ट", "kV": "किलोवोल्ट", "W": "वाट", "kW": "किलोवाट", "MW": "मेगावाट",
		"mA": "मिलीऐम्पियर", "Ah": "ऐम्पियर आवर", "mAh": "मिलीऐम्पियर आवर", "Wh": "वाट आवर", "kWh": "किलोवाट आवर",
		"ohm": "ओम",
		"Hz": "हर्ट्ज़", "kHz": "किलोहर्ट्ज़", "MHz": "मेगाहर्ट्ज़", "GHz": "गीगाहर्ट्ज़", "dB": "डेसिबल",
		"px": "पिक्सेल", "MP": "मेगापिक्सेल", "kcal": "किलोकैलोरी", "mmHg": "मिलीमीटर पारा",
		"turn": "चक्कर", "frame": "फ़्रेम", "dots": "डॉट", "by": "बाई",
		"per": {"h": "{n} प्रति घंटा", "s": "{n} प्रति सेकंड", "min": "{n} प्रति मिनट", "m": "{n} प्रति मीटर",
		        "m2": "{n} प्रति वर्ग मीटर", "m3": "{n} प्रति घन मीटर", "l": "{n} प्रति लीटर", "dl": "{n} प्रति डेसीलीटर",
		        "kg": "{n} प्रति किलोग्राम", "in": "{n} प्रति इंच", "day": "{n} प्रति दिन"},
		"digits": ("शून्य", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ"),
		"letters": ("ए", "बी", "सी", "डी", "ई", "एफ़", "जी", "एच", "आई", "जे", "के", "एल", "एम", "एन", "ओ", "पी", "क्यू",
		            "आर", "एस", "टी", "यू", "वी", "डब्ल्यू", "एक्स", "वाई", "ज़ेड"),
		"B": "बाइट", "KB": "किलोबाइट", "MB": "मेगाबाइट", "GB": "गीगाबाइट", "TB": "टेराबाइट",
		"PB": "पेटाबाइट", "b": "बिट", "Kb": "किलोबिट", "Mb": "मेगाबिट", "Gb": "गीगाबिट", "Tb": "टेराबिट",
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
	return number.strip() in ("1", "1.0", "-1", "1/2", "1/4", "3/4")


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


def per(lang, key, text):
	"""text with "per hour" and the like, in the order of the language: "ಗಂಟೆಗೆ 60 ಕಿಲೋಮೀಟರ್" """
	return (wordsFor(lang).get("per") or WORDS["en"]["per"])[key].format(n=text)


def spelled(lang, letters):
	"""Latin letters by their names: "M B"; Kannada "ಎಂಬಿ", so that the voice does not change for them"""
	names = wordsFor(lang).get("letters")
	if names is None:
		return " ".join(letters)
	return "".join(names[ord(c) - 97] if "a" <= c <= "z" else c for c in letters.lower())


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
_LATIN_END = r"(?![A-Za-z0-9])"   # an ending of an Indian language may follow: 50%ರಷ್ಟು, 100kmಗೂ
_INDIC = "\u0900-\u0dff"          # letters and vowel signs of the scripts of India
# A number with its sign or as a range: 5, -5, 5-10. A word that goes before the number needs them in one piece
_AMOUNT = r"(?:(?:(?<![^\s(\[=:,])[+\-−±])?" + NUM + r"|" + NUM + r"\s?[-–]\s?" + NUM + r")"

_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

_CURRENCY_NAMES = {
	"₹": "rupee", "ರೂ": "rupee", "ರೂ.": "rupee", "रु": "rupee", "रु.": "rupee", "रू": "rupee", "रू.": "rupee",
	"rs": "rupee", "rs.": "rupee", "inr": "rupee", "re": "rupee", "re.": "rupee",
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
	r"(?<![\w$₹€£¥" + _INDIC + r"])(₹|ರೂ\.?|रु\.?|रू\.?|US\$|\$|€|£|¥|Rs\.?|Re\.?|INR|USD|EUR|GBP|JPY)\s?(" + NUM + r")" + _MAGNITUDE
	+ r"(?:\s?/-)?" + _END,
	re.IGNORECASE,
)
_CURRENCY_AFTER = re.compile(_START + r"(" + NUM + r")" + _MAGNITUDE + r"\s?(INR|USD|EUR|GBP|JPY|ರೂ\.?|रु\.?|रू\.?)(?![^\W_]|[" + _INDIC + r"])")

# KB, MB... in capitals or small letters; kb/s, Mbps, Mb/s are bits. "Mb" alone is not touched: it can mean both
_DATA = re.compile(
	_START + r"(" + NUM + r")\s?(?:"
	r"([KkMmGgTtPp])(?:i?B|b(?=(?<=kb|mb|gb|tb)))(?!PS|(?<=b)ps|(?<=b)\s?/\s?s)(\s?/\s?(?:s(?:ec)?|day)|ps)?"
	r"|([KkMmGgTt])(?:b(?:it)?(?:ps|\s?/\s?s(?:ec)?)|BPS)"
	r"|(bytes?|bits?)(\s?/\s?s(?:ec)?)?"
	r")" + _LATIN_END
)
_DATA_SIZES = ("B", "KB", "MB", "GB", "TB", "PB")

# Units: {key: how it is written}. Each is a pattern; the ones that are also words stand in _SHORT_UNITS
_UNIT_PATTERNS = {
	"C": r"°\s?C|℃|º\s?C", "F": r"°\s?F|℉|º\s?F", "deg": r"°(?!\s?[A-Za-z])", "%": r"%",
	"mm2": r"mm²|mm2|sq\.?\s?mm", "cm2": r"cm²|cm2|sq\.?\s?cm", "km2": r"km²|km2|sq\.?\s?km",
	"m2": r"m²|m2|sq\.?\s?m(?:t|tr|trs)?|sqm", "in2": r"in²|sq\.?\s?in", "ft2": r"ft²|ft2|sq\.?\s?ft|sqft|sft",
	"cm3": r"cm³|cm3|cu\.?\s?cm", "m3": r"m³|m3|cu\.?\s?m", "ft3": r"ft³|cu\.?\s?ft|cft", "cc": r"cc",
	"mmHg": r"mm\s?Hg", "nm": r"nm", "um": r"[µμ]m", "mm": r"mm|MM", "cm": r"cm|CM|cms", "km": r"km|KM|Km|kms|KMs",
	"ft": r"ft|FT", "yd": r"yds?", "ug": r"[µμ]g|mcg", "mg": r"mg|MG", "kg": r"kg|KG|Kg|kgs|KGs|Kgs", "oz": r"oz",
	"lb": r"lbs?", "ml": r"ml|mL|ML", "dl": r"dl|dL",
	"mV": r"mV", "kV": r"kV|KV", "kW": r"kW|KW", "MW": r"MW", "mA": r"mA", "mAh": r"mAh|mah|MAH", "Ah": r"Ah",
	"Wh": r"Wh", "kWh": r"kWh|kwh|KWH|KWh", "ohm": r"[ΩΩ]", "V": r"V(?!\s\d)", "W": r"W",
	"Hz": r"Hz|hz", "kHz": r"kHz|KHz|khz", "MHz": r"MHz|Mhz|mhz", "GHz": r"GHz|Ghz|ghz", "dB": r"dB|db",
	"px": r"px", "kcal": r"kcal", "l": r"L|ltrs?|Ltrs?",
	"kmph": r"kmph|KMPH|kmh|kph", "mph": r"mph|MPH", "rpm": r"rpm|RPM", "fps": r"fps|FPS", "dpi": r"dpi|DPI", "ppi": r"ppi|PPI",
}
# 5 metres in one sign: (unit, per what)
_RATES = {"kmph": ("km", "h"), "mph": ("mile", "h"), "rpm": ("turn", "min"), "fps": ("frame", "s"), "dpi": ("dots", "in"),
          "ppi": ("px", "in")}
_PER = {"h": "h", "hr": "h", "hour": "h", "s": "s", "sec": "s", "min": "min", "m": "m", "m²": "m2", "m2": "m2",
        "m³": "m3", "m3": "m3", "l": "l", "L": "l", "dl": "dl", "dL": "dl", "kg": "kg", "day": "day"}
_PER_PATTERN = r"(?:\s?/\s?(" + "|".join(sorted(_PER, key=len, reverse=True)) + r"))?"
# The short ones that are also words (m, g, l, in) count only right after the number ("5m", "250g"); m and g also
# after one space ("5 m"), l after a decimal number ("1.5 l"). "50MP" is a camera, "50 MP" can be members of parliament
_UNITS = re.compile(
	_START + r"(" + _AMOUNT + r")(?:\s?(?:"
	+ "|".join(f"(?P<u{n}>{pattern})" for n, pattern in enumerate(
		pattern for _key, pattern in sorted(_UNIT_PATTERNS.items(), key=lambda item: -max(map(len, item[1].split("|"))))))
	+ r")" + _PER_PATTERN + _LATIN_END
	+ r"|(?P<attached>m|g|l|in|MP)" + _PER_PATTERN + _LATIN_END
	+ r"|\s(?P<spaced>m|g)" + _PER_PATTERN + _LATIN_END + r"(?!\s?[-/])"
	+ r"|(?<=\.\d)\s(?P<litre>l)" + _LATIN_END + r")"
)
_UNIT_ORDER = [key for key, _pattern in sorted(_UNIT_PATTERNS.items(), key=lambda item: -max(map(len, item[1].split("|"))))]
_LETTER_UNITS = frozenset(("mm", "cm", "km", "kg", "mg", "ml", "kV", "kW", "MW", "mA", "mAh", "Ah", "kWh", "rpm", "fps", "dpi",
                           "ppi", "cc"))
# 6 ft 2 in, 5'6", 5′6″
_FEET_INCHES = re.compile(_START + r"(\d{1,2})\s?(?:ft\.?|feet|'|′|’)\s?(\d{1,2}(?:\.\d)?)\s?(?:in\b|inches\b|\"|″|”|'')")
# 5 x 3 cm, 10 mm × 5 mm: a size
_SIZE = re.compile(r"(?<=\d)(\s?(?:mm|cm|m|km|in|ft|px)?)\s?[x×X]\s?(?=" + NUM + r"(?:\s?[x×X]\s?" + NUM + r")?\s?(?:mm|cm|m|km|in|ft|px)\b)")
# ಶೇ. 50, ಶೇಕಡ 50%
_KANNADA_PERCENT = re.compile(rf"(?<![\w{_INDIC}])(?:ಶೇಕಡಾ?|ಶೇ\.?)\s?(" + NUM + r"(?:\s?[-–]\s?" + NUM + r")?)(\s?%)?")
# Units written short in Kannada and Hindi: 5 ಕಿ.ಮೀ., 10 ಕೆ.ಜಿ, 5 किमी
_NATIVE_UNITS = {
	"kn": {"ಕಿಮೀ": "km", "ಸೆಂಮೀ": "cm", "ಸೆಮೀ": "cm", "ಮಿಮೀ": "mm", "ಕೆಜಿ": "kg", "ಕಿಗ್ರಾಂ": "kg", "ಮಿಗ್ರಾಂ": "mg", "ಮಿಲೀ": "ml",
	       "ಎಂಬಿ": "MB", "ಜಿಬಿ": "GB", "ಕೆಬಿ": "KB", "ಟಿಬಿ": "TB"},
	"hi": {"किमी": "km", "सेमी": "cm", "मिमी": "mm", "किग्रा": "kg", "मिग्रा": "mg", "मिली": "ml",
	       "एमबी": "MB", "जीबी": "GB", "केबी": "KB", "टीबी": "TB"},
}
_NATIVE_KEYS = {word: (lang, key) for lang, words in _NATIVE_UNITS.items() for word, key in words.items()}
_NATIVE = re.compile(
	_START + r"(" + NUM + r")\s?((?:ಕಿ|ಸೆಂ?|ಮಿ)\.?\s?ಮೀ|ಕೆ\.?\s?ಜಿ|(?:ಕಿ|ಮಿ)\.?\s?ಗ್ರಾಂ|ಮಿ\.?\s?ಲೀ|(?:ಎಂ|ಜಿ|ಕೆ|ಟಿ)\.?\s?ಬಿ"
	r"|(?:कि|से|मि)\.?\s?मी|(?:कि|मि)\.?\s?ग्रा|मि\.?\s?ली|(?:एम|जी|के|टी)\.?\s?बी)(?:\.(?=\s|$))?" + rf"(?![{_INDIC}])"
)

# 10:30, 10:30:15, 10:30 am, 10 am, 10.30 p.m. (with a full stop only when am or pm follows), and 10:30-11:45
_CLOCK = r"(\d{1,2})(?:([:.])([0-5]\d)(?::([0-5]\d))?)?(?![\d:])(?:\s?([AaPp])(?:\.\s?[Mm]\b\.?|[Mm]\b))?"
_TIME = re.compile(r"(?<![\d:.])" + _CLOCK + r"(?:(\s?[-–]\s?)" + _CLOCK + r")?")
# "10:30 ಗಂಟೆಗೆ", "10:30 बजे": the text itself says the word
_HOUR_WORD_FOLLOWS = re.compile(r"\s?(?:ಗಂಟೆ|बजे|बजकर|घंटे|o'clock|hrs?\b|hours?\b)")
# "ಬೆಳಿಗ್ಗೆ 10:30", "सुबह 10:30": the text itself says the part of the day
_DAY_PART_BEFORE = re.compile(r"(?:ಬೆಳಿಗ್ಗೆ|ಬೆಳಗ್ಗೆ|ಮುಂಜಾನೆ|ಮಧ್ಯಾಹ್ನ|ಸಂಜೆ|ರಾತ್ರಿ|ಪೂರ್ವಾಹ್ನ|ಅಪರಾಹ್ನ|सुबह|दोपहर|शाम|रात)\s?$")
# "10:30 ಕ್ಕೆ" (at 10:30), after the time became "10 ಗಂಟೆ 30 ನಿಮಿಷ"
_KANNADA_AT = re.compile(r"(?<=\d )(ನಿಮಿಷ|ಗಂಟೆ)\s?ಕ್ಕೆ")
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
_MONTH_AFTER = re.compile(r"(?:(?<=\d)|(?<=\d(?:st|nd|rd|th)))(\s?)" + _MONTHS + r"\b\.?")
# 04-Dec-2026, 4-December-26
_DAY_MONTH_YEAR = re.compile(r"(?<![\w/.-])(\d{1,2})-" + _MONTHS[:-1] + r"|May)[a-z]*-(\d{4}|\d{2})(?![\w/-])")
_DAYS_FULL = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_MONTHS_FULL = WORDS["en"]["months"]
# full names beside a number or a month, for the names in the language of the numbers
_FULL_MONTH_BEFORE = re.compile(r"\b(" + "|".join(_MONTHS_FULL) + r")\b(?=\s\d)")
_FULL_MONTH_AFTER = re.compile(r"(?<=\d)(?:st|nd|rd|th)?(\s)(" + "|".join(_MONTHS_FULL) + r")\b")
_FULL_DAY = re.compile(r"\b(" + "|".join(_DAYS_FULL) + r")\b(?=,?\s+(?:\d|" + "|".join(_MONTHS_FULL) + r"))")

# 04/12/2026, 4-12-2026, 04.12.2026, 04/12/26; and 2026-12-04 (year first: never ambiguous)
_DATE = re.compile(r"(?<![\w/.-])(\d{1,2})([/.-])(\d{1,2})\2(\d{4}|\d{2})(?![\w/-]|\.\d)")
_ISO_DATE = re.compile(r"(?<![\w/.-])(\d{4})([-/])(\d{1,2})\2(\d{1,2})(?![\w/-]|\.\d)")
# 2026-12-04T10:30:00.000Z: the date and time of a program
_ISO_TIME = re.compile(r"(?<![\w/.-])(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2}(?::\d{2})?)(?:[.,]\d+)?(Z\b)?")

# a sign right before a number: at the start, or after a space, bracket, =, : or comma ("+91", "-5", "±2")
_SIGN = re.compile(r"(?:^|(?<=[\s(\[=:,]))([+\-−±])(?=\d)")
_PLUSMINUS_BETWEEN = re.compile(r"(?<=\d)\s?±\s?(?=\d)")
# 5-10, 5–10, 5 – 10 (a hyphen with spaces is a minus: 10 - 5)
_RANGE = re.compile(r"(?<![\w.,/-])(" + NUM + r")(?:-|\s?–\s?)(" + NUM + r")(?![\w/-]|\.\d)")


# ----------------------------------------------------------------------
# The rules
# ----------------------------------------------------------------------

def _email(match, langOf, style=WORDS_STYLE, digits=ONE_BY_ONE):
	text = match.group()
	lang = "en" if style == ENGLISH else langOf(text)
	signs = {"@": "atTheRate" if style == AT_THE_RATE else "at", ".": "dot", "_": "underscore", "-": "hyphen", "+": "plus"}
	out, inName = [], True
	for part in re.findall(r"[@._+-]|\d+|[^@._+\d-]+", text):
		if part in signs:
			inName = inName and part != "@"
			out.append(word(lang, signs[part]))
		elif part.isdigit():
			out.append(_digits(lang, part) if digits == ONE_BY_ONE or style == SPELL else part)
		else:
			out.append(" ".join(part) if style == SPELL or (style == SPELL_NAME and inName) else part)
	return " " + " ".join(out) + " "


def _digits(lang, number):
	"""123 -> "one two three". Written as words, the digits are read by the voice of the address, not by the one of the
	numbers. A language without these words gets the digits apart: 1 2 3"""
	names = WORDS.get(baseLanguage(lang), {}).get("digits")
	return " ".join(names[int(c)] if names else c for c in number)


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
	number, size, rate, bits, plain, plainRate = match.groups()
	letters = style in (LETTERS, ROUNDED_LETTERS)
	if plain:
		key = "B" if plain.startswith("byte") else "b"
	elif bits:
		key, rate = bits.upper() + "b", True
	else:
		key = size.upper() + "B"
	if style in (ROUNDED, ROUNDED_LETTERS) and key in _DATA_SIZES and not rate and not plainRate:
		number, key = _rounded(number, key)
	perDay = bool(rate) and rate is not True and rate.endswith("day")
	if letters and key not in ("B", "b") and not perDay:
		if rate:
			key += "ps"
			rate = None
		return _apart(match, f"{number} {spelled(lang, key)}")
	text = withNumber(lang, key, number)
	return _apart(match, per(lang, "day" if perDay else "s", text) if rate or plainRate else text)


def _rounded(number, key):
	"""15,234 KB -> 14.9 MB: the largest unit that gives at least 1, as Windows counts (1,024 KB is 1 MB)"""
	value, index = float(number.replace(",", "")), _DATA_SIZES.index(key)
	if value < 1000:
		return number, key
	while value >= 1000 and index < len(_DATA_SIZES) - 1:
		value, index = value / 1024, index + 1
	digits = f"{value:.0f}" if value >= 100 else f"{value:.1f}"
	return digits[:-2] if digits.endswith(".0") else digits, _DATA_SIZES[index]


def _apart(match, text):
	"""An ending of an Indian language right after the unit stays apart from the new word"""
	follows = match.string[match.end():match.end() + 1]
	return text + " " if follows and "\u0900" <= follows <= "\u0dff" else text


def _unit(match, lang, style=WORDS_STYLE, percent=STANDARD):
	groups = match.groupdict()
	number = match.group(1)
	key = groups["attached"] or groups["spaced"] or groups["litre"]
	if key is None:
		key = next(_UNIT_ORDER[n] for n in range(len(_UNIT_ORDER)) if groups[f"u{n}"])
	perWhat = next((_PER[value] for value in _perGroups(match) if value), None)
	if match.string[max(0, match.start() - 2):match.start()] in ("1/", "3/"):
		one = "1"                                      # 1/2 kg: half a kilogram, not kilograms
	else:
		one = number
	if key == "%":
		value = word(lang, "%colloquial" if percent == COLLOQUIAL else "%")
		if value.startswith("<"):
			return f"{value[1:]} {number}"             # ಶೇಕಡ 50ರಷ್ಟು: the ending belongs to the number
		return _apart(match, f"{number} {value}")
	if style == LETTERS and key in _LETTER_UNITS and perWhat is None and (key not in ("cm", "mm") or "letters" not in wordsFor(lang)):
		return _apart(match, f"{number} {spelled(lang, key)}")
	if key in _RATES:
		key, perWhat = _RATES[key]
	value = word(lang, key, one)
	text = f"{number} {value}"
	return _apart(match, per(lang, perWhat, text) if perWhat else text)


def _perGroups(match):
	named = set(match.re.groupindex.values())
	return [match.group(n) for n in range(2, match.re.groups + 1) if n not in named]


def _nativeUnit(match, letters):
	lang, key = _NATIVE_KEYS[re.sub(r"[.\s]", "", match.group(2))]
	if key in _DATA_SIZES and letters:
		return match.group()
	return withNumber(lang, key, match.group(1))


def _nativeIfOn(match, styles):
	isData = _NATIVE_KEYS[re.sub(r"[.\s]", "", match.group(2))][1] in _DATA_SIZES
	style = styles.get(DATA_SIZES if isData else UNITS)
	return match.group() if style is None else _nativeUnit(match, style in (LETTERS, ROUNDED_LETTERS))


def _feetInches(match, lang):
	return f"{withNumber(lang, 'ft', match.group(1))} {withNumber(lang, 'in', match.group(2))}"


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


def _time(match, lang, style=WORDS_STYLE, seconds=READ):
	groups = match.groups()
	first, dash, second = groups[:5], groups[5], groups[6:]
	text, start = match.string, match.start()
	previous = text[start - 1:start]
	firstIs = _isTime(first, previous)
	if dash is None:
		if not firstIs:
			return match.group()
		if _HOUR_WORD_FOLLOWS.match(text, match.end()):
			return _bareClock(lang, first)
		return _oneTime(lang, first, style, seconds, bool(_DAY_PART_BEFORE.search(text, max(0, start - 12), start)))
	secondIs = _isTime(second, " ")
	if not secondIs:
		if not firstIs:
			return match.group()
		return _oneTime(lang, first, style, seconds, False) + match.string[match.start(6):match.end()]
	# 10-11 am, 10:30-11:45 am: the am or pm belongs to both; when the hours go down (10-1 pm), the first is am
	if second[4] and not first[4] and (firstIs or first[1] is None) and not previous.isalnum() and 1 <= int(first[0]) <= 12:
		half = second[4].lower()
		if int(first[0]) % 12 > int(second[0]) % 12:
			half = "a" if half == "p" else "p"
		first, firstIs = (*first[:4], half), True
	if not firstIs:
		return match.string[start:match.start(7)] + _oneTime(lang, second, style, seconds, False)
	if _HOUR_WORD_FOLLOWS.match(text, match.end()):
		return f"{_bareClock(lang, first)} {word(lang, 'to')} {_bareClock(lang, second)}"
	said = bool(_DAY_PART_BEFORE.search(text, max(0, start - 12), start))
	return _fromTo(lang, _oneTime(lang, first, style, seconds, said), _oneTime(lang, second, style, seconds, False))


def _isTime(groups, previous):
	hours, separator, _minutes, _seconds, half = groups
	if separator == ":":
		return int(hours) <= 23
	# 10.30 without am or pm is a decimal number, 10 alone a number
	return bool(half) and 1 <= int(hours) <= 12 and not previous.isalnum() and previous not in tuple("₹$€£¥,/_")


def _bareClock(lang, groups):
	"""only the numbers: "10 30 ಗಂಟೆಗೆ" """
	h, m = int(groups[0]), int(groups[2] or 0)
	if not m:
		return str(h)
	return f"{h} {word(lang, 'oh')} {m}" if m < 10 and not _usesHourWords(lang) else f"{h} {m}"


def _fromTo(lang, first, second):
	base = baseLanguage(lang)
	if base == "kn":
		for ending, start, end in (("ಷ", "ದಿಂದ", "ದವರೆಗೆ"), ("ಗಂಟೆ", "ಯಿಂದ", "ಯವರೆಗೆ"), ("್", "\u200cನಿಂದ", "\u200cನವರೆಗೆ")):
			if first.endswith(ending):
				first += start
			if second.endswith(ending):
				second += end
		return f"{first} {second}"
	text = f"{first} {word(lang, 'to')} {second}"
	return f"{text} {word(lang, 'until')}" if word(lang, "until") else text


def _oneTime(lang, groups, style, secondsStyle, partSaid):
	"""partSaid: the text itself says the part of the day before the time"""
	hours, _separator, minutes, seconds, half = groups
	h, m = int(hours), int(minutes or 0)
	s = int(seconds) if seconds is not None and secondsStyle == READ else None
	if style == WORDS_STYLE:
		text = _clock(lang, h, m, s, bool(half))
	else:
		# a time without am or pm is a 24-hour time (14:30, 09:15)
		hour24 = h if not half else (h % 12) + (12 if half.lower() == "p" else 0)
		if style == TWENTY_FOUR_HOUR:
			return _clock(lang, hour24, m, s, False)
		h = hour24 % 12 or 12
		if style in (DAY_PARTS, EVERYDAY):
			text = _everydayClock(lang, h, m) if style == EVERYDAY and not s else None
			text = text or _clock(lang, h, m, s, True)
			return text if partSaid else _before(word(lang, _dayPart(hour24)), text)
		half = "a" if hour24 < 12 else "p"
		text = _clock(lang, h, m, s, True)
	if half and not partSaid:
		text = _before(word(lang, "am" if half.lower() == "a" else "pm"), text)
	return text


# "ಎರಡೂ" + "ವರೆ": half past 2
_KANNADA_HOURS = ("ಒಂದೂ", "ಎರಡೂ", "ಮೂರೂ", "ನಾಲ್ಕೂ", "ಐದೂ", "ಆರೂ", "ಏಳೂ", "ಎಂಟೂ", "ಒಂಬತ್ತೂ", "ಹತ್ತೂ", "ಹನ್ನೊಂದೂ", "ಹನ್ನೆರಡೂ")
_HINDI_HOURS = ("एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ", "दस", "ग्यारह", "बारह")


def _everydayClock(lang, h, m):
	"""Half past 2, quarter to 3, 10 past 2; None if there is no such way to say it. h: 1 to 12"""
	base = baseLanguage(lang)
	following = h % 12 + 1
	if base == "kn":
		ending = {15: "ಕಾಲು", 30: "ವರೆ", 45: " ಮುಕ್ಕಾಲು"}.get(m)
		return f"{_KANNADA_HOURS[h - 1]}{ending} ಗಂಟೆ" if ending else None
	if base == "hi":
		if m == 30:
			return {1: "डेढ़", 2: "ढाई"}.get(h, f"साढ़े {_HINDI_HOURS[h - 1]}") + " बजे"
		if m == 15:
			return f"सवा {_HINDI_HOURS[h - 1]} बजे"
		if m == 45:
			return f"पौने {_HINDI_HOURS[following - 1]} बजे"
		return None
	if base in WORDS and base != "en":
		return None
	if m == 0:
		return f"{h} o'clock"
	if m % 5:
		return None
	if m <= 30:
		return f"{ {15: 'quarter', 30: 'half'}.get(m, m) } past {h}"
	return f"{'quarter' if m == 45 else 60 - m} to {following}"


def _clock(lang, h, m, s, named):
	"""the hours, minutes and seconds; named: a word (A M, morning) follows, so no "o'clock" """
	if baseLanguage(lang) == "hi":
		# "10 बजे", "10 बजकर 30 मिनट": घंटे would be a length of time
		text = f"{h} बजकर {m} मिनट" if m or s else f"{h} बजे"
		return f"{text} {s} सेकंड" if s else text
	if _usesHourWords(lang):
		text = f"{h} {word(lang, 'hour')}"
		if m:
			text += f" {m} {word(lang, 'minute')}"
		if s:
			text += f" {s} {word(lang, 'second')}"
		return text
	if m == 0 and not s:
		text = f"{h}" if named else f"{h} {word(lang, 'oclock' if 1 <= h <= 12 else 'hours')}"
	elif m < 10:
		text = f"{h} {word(lang, 'oh')} {m}"
	else:
		text = f"{h} {m}"
	if s:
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


def _fullYear(year):
	"""26 -> 2026, 98 -> 1998"""
	if len(year) == 4:
		return int(year)
	return int(year) + (2000 if int(year) < 70 else 1900)


def _spokenDate(lang, day, month, year, weekday, form=FULL):
	full = _fullYear(year)
	name = _names(lang, "months")[month - 1]
	if form == DATE_NUMBERS:
		text = f"{day} {month} {full}"
	else:
		said = "" if form == NOT_THIS_YEAR and full == datetime.date.today().year else f" {full}"
		if form == ORDINAL and baseLanguage(lang) == "kn":
			text = f"{name} {day},{said}"
		elif form == ORDINAL and wordsFor(lang) is WORDS["en"]:
			ending = "th" if 10 < day < 20 else {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
			text = f"{day}{ending} of {name}{said}"
		else:
			text = f"{day} {name}{said}"
	if weekday:
		try:
			text += ", " + _names(lang, "days")[datetime.date(full, month, day).weekday()]
		except ValueError:                         # 31 February: no weekday
			pass
	return text


def _date(match, lang, style, form=FULL):
	first, separator, second, year = match.groups()
	if separator == "." and len(year) == 2:
		return match.group()                       # 1.2.33 is more likely a version number
	dayFirst = style in (DAY_FIRST, DAY_FIRST_WEEKDAY)
	day, month = (int(first), int(second)) if dayFirst else (int(second), int(first))
	if not _validDate(day, month):
		day, month = month, day                    # 12/25/2026 can only be the 25th of December
	if not _validDate(day, month):
		return match.group()
	return _spokenDate(lang, day, month, year, style in (DAY_FIRST_WEEKDAY, MONTH_FIRST_WEEKDAY), form)


def _isoDate(match, lang, style=DAY_FIRST, form=FULL):
	year, month, day = match.group(1), int(match.group(3)), int(match.group(4))
	if not _validDate(day, month):
		return match.group()
	return _spokenDate(lang, day, month, year, style in (DAY_FIRST_WEEKDAY, MONTH_FIRST_WEEKDAY), form)


def _dayMonthYear(match, langOf):
	return f"{int(match.group(1))} {_monthName(match.group(2), langOf)} {_fullYear(match.group(3))}"


def _sign(match, lang):
	key = {"+": "plus", "-": "minus", "−": "minus", "±": "plusminus"}[match.group(1)]
	return word(lang, key) + " "


def _range(match, lang, style=WORDS_STYLE):
	first = match.group(1)
	if len(first) > 1 and first.isdigit() and int(first[0]) == 0:
		return match.group()                       # 080-23456789 is a telephone number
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
	if not text or not any(rule in styles for rule in ALL_RULES):
		return text
	if NAMES not in styles and not any(c.isdigit() or c == "@" for c in text):
		return text
	lang = numberLang
	if EMAILS in styles and "@" in text:
		digits = detail(styles, EMAIL_DIGITS)
		text = _EMAIL.sub(lambda m: _email(m, langOf, styles[EMAILS], digits), text)
	if DATES in styles:
		form = detail(styles, DATE_FORM)
		text = _ISO_TIME.sub(lambda m: f"{m.group(1)} {m.group(2)}{' U T C' if m.group(3) else ''}", text)
		text = _ISO_DATE.sub(lambda m: _isoDate(m, lang, styles[DATES], form), text)
		text = _DATE.sub(lambda m: _date(m, lang, styles[DATES], form), text)
	if TIMES in styles:
		seconds = detail(styles, SECONDS)
		text = _TIME.sub(lambda m: _time(m, lang, styles[TIMES], seconds), text)
		if baseLanguage(lang) == "kn":
			text = _KANNADA_AT.sub(lambda m: "ನಿಮಿಷಕ್ಕೆ" if m.group(1) == "ನಿಮಿಷ" else "ಗಂಟೆಗೆ", text)
		text = _DURATION_HM.sub(lambda m: _durationHM(m, lang), text)
		text = _DURATION.sub(lambda m: _duration(m, lang), text)
	if CURRENCY in styles:
		text = _CURRENCY_BEFORE.sub(lambda m: _currencyBefore(m, lang, styles[CURRENCY]), text)
		text = _CURRENCY_AFTER.sub(lambda m: _currencyAfter(m, lang, styles[CURRENCY]), text)
	if DATA_SIZES in styles:
		text = _DATA.sub(lambda m: _data(m, lang, styles[DATA_SIZES]), text)
	if UNITS in styles or DATA_SIZES in styles:
		text = _NATIVE.sub(lambda m: _nativeIfOn(m, styles), text)
	if UNITS in styles:
		percent = detail(styles, PERCENT)
		text = _FEET_INCHES.sub(lambda m: _feetInches(m, lang), text)
		text = _SIZE.sub(lambda m: f"{m.group(1)} {word(lang, 'by')} ", text)
		text = _KANNADA_PERCENT.sub(lambda m: f"ಶೇಕಡ {m.group(1)}", text)
		text = _UNITS.sub(lambda m: _unit(m, lang, styles[UNITS], percent), text)
	if NAMES in styles:
		if styles[NAMES] == NUMBER_LANGUAGE:
			namesOf = lambda _text: lang  # noqa: E731
			text = _DAY_MONTH_YEAR.sub(lambda m: _dayMonthYear(m, namesOf), text)
			text = _FULL_DAY.sub(lambda m: _dayName(m, namesOf), text)
			text = _DAY.sub(lambda m: _dayName(m, namesOf), text)
			text = _FULL_MONTH_BEFORE.sub(lambda m: _monthName(m.group(1), namesOf), text)
			text = _FULL_MONTH_AFTER.sub(lambda m: " " + _monthName(m.group(2), namesOf), text)
		else:
			namesOf = langOf
			text = _DAY_MONTH_YEAR.sub(lambda m: _dayMonthYear(m, namesOf), text)
			text = _DAY.sub(lambda m: _dayName(m, namesOf), text)
		text = _MONTH_BEFORE.sub(lambda m: _monthName(m.group(1), namesOf), text)
		text = _MONTH_AFTER.sub(lambda m: " " + _monthName(m.group(2), namesOf), text)
	if SIGNS in styles:
		text = _PLUSMINUS_BETWEEN.sub(" " + word(lang, "plusminus") + " ", text)
		text = _SIGN.sub(lambda m: _sign(m, lang), text)
	if RANGES in styles:
		text = _RANGE.sub(lambda m: _range(m, lang, styles[RANGES]), text)
	return re.sub(r"(?<=\S)  +", " ", text)

