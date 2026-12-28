"""Tests of the reading of special text (textRules.py). The module needs no NVDA."""

import importlib.util
import unittest
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "addon" / "synthDrivers" / "AutoLang" / "textRules.py"
spec = importlib.util.spec_from_file_location("textRules_under_test", PATH)
rules = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rules)


def latinIsEnglish(text):
	"""stands in for AutoLang's script detection"""
	if any("ಀ" <= c <= "೿" for c in text):
		return "kn"
	if any("ऀ" <= c <= "ॿ" for c in text):
		return "hi"
	return "en"


def run(text, *names, lang="en", order=rules.DAY_FIRST):
	return rules.apply(text, set(names), lang, latinIsEnglish, order).strip()


class EmailTest(unittest.TestCase):

	def test_email(self):
		self.assertEqual(run("Write to dr.raikar_1@gmail.com today", rules.EMAILS),
		                 "Write to dr dot raikar underscore one at gmail dot com today")

	def test_email_words_follow_the_address_not_the_numbers(self):
		self.assertEqual(run("ಮೇಲ್: a-b@x.in", rules.EMAILS, lang="kn"), "ಮೇಲ್: a hyphen b at x dot in")

	def test_off_by_default(self):
		self.assertEqual(run("a@b.com"), "a@b.com")


class CurrencyTest(unittest.TestCase):

	def test_rupees_and_paise(self):
		self.assertEqual(run("Pay ₹1,500.50 now", rules.CURRENCY), "Pay 1,500 rupees 50 paise now")
		self.assertEqual(run("Rs. 500/- only", rules.CURRENCY), "500 rupees only")
		self.assertEqual(run("Rs 1", rules.CURRENCY), "1 rupee")
		self.assertEqual(run("₹12.5", rules.CURRENCY), "12 rupees 50 paise")

	def test_other_currencies(self):
		self.assertEqual(run("$3.99 and €20 and £1.01", rules.CURRENCY),
		                 "3 dollars 99 cents and 20 euros and 1 pound 1 penny")
		self.assertEqual(run("Price 250 USD", rules.CURRENCY), "Price 250 dollars")

	def test_lakh_and_crore(self):
		self.assertEqual(run("₹5 lakh", rules.CURRENCY), "5 lakh rupees")
		self.assertEqual(run("Rs 2 cr", rules.CURRENCY), "2 crore rupees")
		self.assertEqual(run("₹5 ಲಕ್ಷ", rules.CURRENCY, lang="kn"), "5 ಲಕ್ಷ ರೂಪಾಯಿ")
		self.assertEqual(run("₹2 करोड़", rules.CURRENCY, lang="hi"), "2 करोड़ रुपये")

	def test_kannada_and_hindi_words(self):
		self.assertEqual(run("₹1,500.50", rules.CURRENCY, lang="kn"), "1,500 ರೂಪಾಯಿ 50 ಪೈಸೆ")
		self.assertEqual(run("₹5 lakh", rules.CURRENCY, lang="kn"), "5 ಲಕ್ಷ ರೂಪಾಯಿ")
		self.assertEqual(run("₹500", rules.CURRENCY, lang="hi"), "500 रुपये")

	def test_words_that_only_look_like_currency(self):
		self.assertEqual(run("hours 5 and Mrs 3", rules.CURRENCY), "hours 5 and Mrs 3")


class UnitsTest(unittest.TestCase):

	def test_units(self):
		self.assertEqual(run("5cm by 2.5 m, 250g, 1 kg, 2L, 3 ml", rules.UNITS),
		                 "5 centimetres by 2.5 metres, 250 grams, 1 kilogram, 2 litres, 3 millilitres")
		self.assertEqual(run("25°C, 98.6 °F, 50%, 60 km/h, 6ft, 5in", rules.UNITS),
		                 "25 degrees Celsius, 98.6 degrees Fahrenheit, 50 percent, 60 kilometres per hour, 6 feet, 5 inches")

	def test_kannada_percent_goes_first(self):
		self.assertEqual(run("50% ರಿಯಾಯಿತಿ", rules.UNITS, lang="kn"), "ಶೇಕಡ 50 ರಿಯಾಯಿತಿ")
		self.assertEqual(run("5 cm", rules.UNITS, lang="kn"), "5 ಸೆಂಟಿಮೀಟರ್")

	def test_words_are_not_units(self):
		for text in ("5 in a row", "5 min", "Room 5 l", "5 mango", "MP3 file", "1 g-force"):
			self.assertEqual(run(text, rules.UNITS), text)


class DataSizeTest(unittest.TestCase):

	def test_sizes(self):
		self.assertEqual(run("10 MB of 4GB, 1 KB, 100 Mbps", rules.DATA_SIZES),
		                 "10 megabytes of 4 gigabytes, 1 kilobyte, 100 megabits per second")
		self.assertEqual(run("2 GB", rules.DATA_SIZES, lang="kn"), "2 ಗಿಗಾಬೈಟ್")


class TimeTest(unittest.TestCase):

	def test_english_times(self):
		self.assertEqual(run("at 10:30", rules.TIMES), "at 10 30")
		self.assertEqual(run("at 9:05 am", rules.TIMES), "at 9 oh 5 A M")
		self.assertEqual(run("at 9:00", rules.TIMES), "at 9 o'clock")
		self.assertEqual(run("at 12:00 PM", rules.TIMES), "at 12 P M")
		self.assertEqual(run("10.30 p.m.", rules.TIMES), "10 30 P M")
		self.assertEqual(run("10:30:15", rules.TIMES), "10 30 and 15 seconds")

	def test_kannada_and_hindi_times(self):
		self.assertEqual(run("10:30 am", rules.TIMES, lang="kn"), "ಪೂರ್ವಾಹ್ನ 10 ಗಂಟೆ 30 ನಿಮಿಷ")
		self.assertEqual(run("4:00 pm", rules.TIMES, lang="kn"), "ಅಪರಾಹ್ನ 4 ಗಂಟೆ")
		self.assertEqual(run("10:30", rules.TIMES, lang="hi"), "10 बजकर 30 मिनट")

	def test_decimals_are_not_times(self):
		self.assertEqual(run("pi is 3.14 and v2.10", rules.TIMES), "pi is 3.14 and v2.10")

	def test_durations(self):
		self.assertEqual(run("45 sec, 2 mins, 3 hrs, 250 ms, 1 hr, 5s, 2h 30m", rules.TIMES),
		                 "45 seconds, 2 minutes, 3 hours, 250 milliseconds, 1 hour, 5 seconds, 2 hours 30 minutes")
		self.assertEqual(run("the 1990s", rules.TIMES), "the 1990s")
		self.assertEqual(run("45 sec", rules.TIMES, lang="kn"), "45 ಸೆಕೆಂಡ್")


class NamesAndDatesTest(unittest.TestCase):

	def test_names(self):
		self.assertEqual(run("Mon, 4 Dec 2026", rules.NAMES), "Monday, 4 December 2026")
		self.assertEqual(run("Sat 5 Dec", rules.NAMES), "Saturday 5 December")
		self.assertEqual(run("Due Jan 15", rules.NAMES), "Due January 15")
		self.assertEqual(run("4Dec", rules.NAMES), "4 December")

	def test_words_are_not_names(self):
		for text in ("I love the Sun", "Wed in June", "Mar the plan", "Sat down"):
			self.assertEqual(run(text, rules.NAMES), text)

	def test_dates(self):
		self.assertEqual(run("on 04/12/2026", rules.DATES), "on 4 December 2026")
		self.assertEqual(run("on 04/12/2026", rules.DATES, order=rules.MONTH_FIRST), "on 12 April 2026")
		self.assertEqual(run("2026-12-04", rules.DATES), "4 December 2026")
		self.assertEqual(run("04-12-2026", rules.DATES, lang="kn"), "4 ಡಿಸೆಂಬರ್ 2026")
		self.assertEqual(run("04.12.2026", rules.DATES, lang="hi"), "4 दिसंबर 2026")

	def test_not_dates(self):
		for text in ("31/31/2026", "version 1.2.33", "1/2"):
			self.assertEqual(run(text, rules.DATES), text)


class SignsAndRangesTest(unittest.TestCase):

	def test_signs(self):
		self.assertEqual(run("Call +91 98450 12345", rules.SIGNS), "Call plus 91 98450 12345")
		self.assertEqual(run("It is -5 degrees", rules.SIGNS), "It is minus 5 degrees")
		self.assertEqual(run("(−3) and ±2 and 5±0.1", rules.SIGNS), "(minus 3) and plus or minus 2 and 5 plus or minus 0.1")
		self.assertEqual(run("-5", rules.SIGNS, lang="kn"), "ಮೈನಸ್ 5")

	def test_hyphens_between_numbers_are_not_signs(self):
		self.assertEqual(run("080-2345 and 10 - 5", rules.SIGNS), "080-2345 and 10 - 5")

	def test_ranges(self):
		self.assertEqual(run("pages 5-10 and 2–3", rules.RANGES), "pages 5 to 10 and 2 to 3")
		self.assertEqual(run("5-10", rules.RANGES, lang="kn"), "5 ರಿಂದ 10")
		self.assertEqual(run("10 - 5", rules.RANGES), "10 - 5")

	def test_dates_before_ranges(self):
		self.assertEqual(run("2026-12-04", rules.DATES, rules.RANGES, rules.SIGNS), "4 December 2026")


class TogetherTest(unittest.TestCase):

	def test_all_rules(self):
		text = "Mon, 04/12/2026 at 10:30 am: pay ₹1,500.50 for 2 kg and 5 GB to a@b.in, temp -3°C"
		self.assertEqual(
			run(text, *rules.ALL_RULES),
			"Monday, 4 December 2026 at 10 30 A M: pay 1,500 rupees 50 paise for 2 kilograms and 5 gigabytes to "
			"a at b dot in , temp minus 3 degrees Celsius",
		)

	def test_text_without_numbers_is_untouched(self):
		self.assertEqual(run("Plain text.", *rules.ALL_RULES), "Plain text.")


def styled(text, rule, style, lang="en"):
	return rules.apply(text, {rule: style}, lang, latinIsEnglish).strip()


class StyleTest(unittest.TestCase):
	"""The reading styles chosen in the lists of the window"""

	def test_email_styles(self):
		self.assertEqual(styled("a.b@x.in", rules.EMAILS, rules.AT_THE_RATE), "a dot b at the rate x dot in")
		self.assertEqual(styled("ab@xy.in", rules.EMAILS, rules.SPELL), "a b at x y dot i n")
		self.assertEqual(styled("ಮೇಲ್ ab@x.in", rules.EMAILS, rules.ENGLISH), "ಮೇಲ್ ab at x dot in")

	def test_currency_lakh(self):
		self.assertEqual(styled("₹1,50,000", rules.CURRENCY, rules.LAKH), "1 lakh 50 thousand rupees")
		self.assertEqual(styled("₹2,50,00,500.50", rules.CURRENCY, rules.LAKH), "2 crore 50 lakh 500 rupees 50 paise")
		self.assertEqual(styled("₹1,500", rules.CURRENCY, rules.LAKH), "1,500 rupees")
		self.assertEqual(styled("₹1,50,000", rules.CURRENCY, rules.LAKH, "kn"), "1 ಲಕ್ಷ 50 ಸಾವಿರ ರೂಪಾಯಿ")

	def test_currency_cheque(self):
		self.assertEqual(styled("Rs. 1,500.50", rules.CURRENCY, rules.CHEQUE), "rupees 1,500 and 50 paise only")
		self.assertEqual(styled("₹1,500", rules.CURRENCY, rules.CHEQUE, "kn"), "ರೂಪಾಯಿ 1,500 ಮಾತ್ರ")

	def test_data_letters(self):
		self.assertEqual(styled("10 MB at 100 Mbps", rules.DATA_SIZES, rules.LETTERS), "10 M B at 100 M b p s")

	def test_twelve_hour(self):
		self.assertEqual(styled("14:30", rules.TIMES, rules.TWELVE_HOUR), "2 30 P M")
		self.assertEqual(styled("00:05", rules.TIMES, rules.TWELVE_HOUR), "12 oh 5 A M")

	def test_day_parts(self):
		self.assertEqual(styled("14:30", rules.TIMES, rules.DAY_PARTS), "2 30 in the afternoon")
		self.assertEqual(styled("9:00 pm", rules.TIMES, rules.DAY_PARTS), "9 at night")
		self.assertEqual(styled("07:15", rules.TIMES, rules.DAY_PARTS, "kn"), "ಬೆಳಿಗ್ಗೆ 7 ಗಂಟೆ 15 ನಿಮಿಷ")
		self.assertEqual(styled("18:00", rules.TIMES, rules.DAY_PARTS, "hi"), "शाम 6 बजे")

	def test_date_with_weekday(self):
		self.assertEqual(styled("04/12/2026", rules.DATES, rules.DAY_FIRST_WEEKDAY), "4 December 2026, Friday")
		self.assertEqual(styled("12/04/2026", rules.DATES, rules.MONTH_FIRST_WEEKDAY), "4 December 2026, Friday")
		self.assertEqual(styled("2026-12-04", rules.DATES, rules.DAY_FIRST_WEEKDAY, "kn"), "4 ಡಿಸೆಂಬರ್ 2026, ಶುಕ್ರವಾರ")

	def test_range_from_to(self):
		self.assertEqual(styled("5-10", rules.RANGES, rules.FROM_TO), "from 5 to 10")
		self.assertEqual(styled("5-10", rules.RANGES, rules.FROM_TO, "kn"), "5 ರಿಂದ 10 ರವರೆಗೆ")
		self.assertEqual(styled("5-10", rules.RANGES, rules.FROM_TO, "hi"), "5 से 10 तक")

	def test_saved_text(self):
		# the new form, and the form of an older version (rules that are on, the date order apart)
		self.assertEqual(rules.parseStyles("emails=atTheRate,dates=mdyWeekday"),
		                 {rules.EMAILS: rules.AT_THE_RATE, rules.DATES: rules.MONTH_FIRST_WEEKDAY})
		self.assertEqual(rules.parseStyles("emails,dates", "mdy"), {rules.EMAILS: rules.WORDS_STYLE, rules.DATES: rules.MONTH_FIRST})
		self.assertEqual(rules.parseStyles("emails=bad,nothing=words"), {})
		styles = {rules.TIMES: rules.DAY_PARTS, rules.CURRENCY: rules.LAKH}
		self.assertEqual(rules.parseStyles(rules.formatStyles(styles)), styles)


class MoreEmailTest(unittest.TestCase):

	def test_digits(self):
		self.assertEqual(styled("raikar12@x.in", rules.EMAILS, rules.WORDS_STYLE), "raikar one two at x dot in")
		for style in rules.STYLES[rules.EMAILS]:
			text = rules.apply("raikar12@x.in", {rules.EMAILS: style, rules.EMAIL_DIGITS: rules.WHOLE}, "en", latinIsEnglish)
			self.assertEqual("12" in text, style != rules.SPELL)

	def test_digits_are_read_by_the_voice_of_the_address(self):
		self.assertNotRegex(styled("ಮೇಲ್ raikar12@x.in", rules.EMAILS, rules.WORDS_STYLE, "kn"), r"\d")

	def test_name_spelled(self):
		self.assertEqual(styled("a.bc+1@gmail.com", rules.EMAILS, rules.SPELL_NAME), "a dot b c plus one at gmail dot com")


class MoreDataTest(unittest.TestCase):

	def test_writing(self):
		for text, english in (
			("16 gb RAM", "16 gigabytes RAM"), ("10MB/s", "10 megabytes per second"), ("2 MBps", "2 megabytes per second"),
			("100 mbps", "100 megabits per second"), ("512 kb/s", "512 kilobits per second"), ("2 PB", "2 petabytes"),
			("1.5GB/day", "1.5 gigabytes per day"), ("1 Gbps", "1 gigabit per second"), ("8 bits", "8 bits"),
		):
			self.assertEqual(run(text, rules.DATA_SIZES), english)
		for text in ("1 Mb", "Class 5 B", "5K run"):
			self.assertEqual(run(text, rules.DATA_SIZES), text)

	def test_kannada_and_hindi(self):
		self.assertEqual(run("100 Mbps", rules.DATA_SIZES, lang="kn"), "ಸೆಕೆಂಡಿಗೆ 100 ಮೆಗಾಬಿಟ್")
		self.assertEqual(run("10 MB/s", rules.DATA_SIZES, lang="hi"), "10 मेगाबाइट प्रति सेकंड")
		self.assertEqual(run("10 ಎಂ.ಬಿ ಮತ್ತು 2 ಜಿಬಿ", rules.DATA_SIZES, lang="kn"), "10 ಮೆಗಾಬೈಟ್ ಮತ್ತು 2 ಗಿಗಾಬೈಟ್")
		self.assertEqual(styled("10 MB", rules.DATA_SIZES, rules.LETTERS, "kn"), "10 ಎಂಬಿ")
		self.assertEqual(styled("2 GB", rules.DATA_SIZES, rules.LETTERS, "hi"), "2 जीबी")

	def test_rounded(self):
		for text, english in (
			("15,234 KB", "14.9 megabytes"), ("1,048,576 bytes", "1 megabyte"), ("512 KB", "512 kilobytes"),
			("250,000 KB", "244 megabytes"), ("3,500 MB", "3.4 gigabytes"), ("1000 Mbps", "1000 megabits per second"),
		):
			self.assertEqual(styled(text, rules.DATA_SIZES, rules.ROUNDED), english)
		self.assertEqual(styled("15,234 KB", rules.DATA_SIZES, rules.ROUNDED_LETTERS), "14.9 M B")


class MoreUnitsTest(unittest.TestCase):

	def test_more_units(self):
		for text, english in (
			("20 m²", "20 square metres"), ("1200 sq ft", "1200 square feet"), ("5 m3", "5 cubic metres"),
			("5 kg/m3", "5 kilograms per cubic metre"), ("90 mg/dL", "90 milligrams per decilitre"),
			("5 m/s", "5 metres per second"), ("60 mph", "60 miles per hour"), ("230 V", "230 volts"),
			("3.5 GHz", "3.5 gigahertz"), ("5000 mAh", "5000 milliampere hours"), ("5 KG", "5 kilograms"),
			("5 lbs", "5 pounds"), ("5 L", "5 litres"), ("1.5 l", "1.5 litres"), ("1/2 kg", "1/2 kilogram"),
			("6 ft 2 in", "6 feet 2 inches"), ("5'6\"", "5 feet 6 inches"), ("3 x 4 cm", "3 by 4 centimetres"),
			("25°", "25 degrees"), ("1500 rpm", "1500 revolutions per minute"),
		):
			self.assertEqual(run(text, rules.UNITS), english)

	def test_not_units(self):
		for text in ("Section 5A", "Win 7 V 8", "1920x1080", "4x4", "10 x 3 = 30", "50 MPs", "10 MP", "A4", "version 2.10"):
			self.assertEqual(run(text, rules.UNITS), text)

	def test_order_of_kannada(self):
		self.assertEqual(run("60 km/h", rules.UNITS, lang="kn"), "ಗಂಟೆಗೆ 60 ಕಿಲೋಮೀಟರ್")
		self.assertEqual(run("5-10%", rules.UNITS, rules.RANGES, lang="kn"), "ಶೇಕಡ 5 ರಿಂದ 10")
		self.assertEqual(run("-5%", rules.UNITS, rules.SIGNS, lang="kn"), "ಶೇಕಡ ಮೈನಸ್ 5")
		self.assertEqual(run("50%ರಷ್ಟು", rules.UNITS, lang="kn"), "ಶೇಕಡ 50ರಷ್ಟು")
		self.assertEqual(run("ಶೇ. 50ರಷ್ಟು", rules.UNITS, lang="kn"), "ಶೇಕಡ 50ರಷ್ಟು")
		self.assertEqual(run("ಶೇಕಡ 50%", rules.UNITS, lang="kn"), "ಶೇಕಡ 50")

	def test_written_in_kannada_and_hindi(self):
		self.assertEqual(run("10 ಕಿ.ಮೀ. ದೂರ, 2 ಕೆಜಿ", rules.UNITS), "10 ಕಿಲೋಮೀಟರ್ ದೂರ, 2 ಕಿಲೋಗ್ರಾಂ")
		self.assertEqual(run("5 किमी दूर", rules.UNITS), "5 किलोमीटर दूर")
		self.assertEqual(run("100kmಗೂ", rules.UNITS, lang="kn"), "100 ಕಿಲೋಮೀಟರ್ ಗೂ")

	def test_percent_and_letters(self):
		both = {rules.UNITS: rules.LETTERS, rules.PERCENT: rules.COLLOQUIAL}
		self.assertEqual(rules.apply("50%", both, "kn", latinIsEnglish), "50 ಪರ್ಸೆಂಟ್")
		self.assertEqual(rules.apply("50%", both, "hi", latinIsEnglish), "50 परसेंट")
		self.assertEqual(rules.apply("5 kg", both, "kn", latinIsEnglish), "5 ಕೆಜಿ")
		self.assertEqual(rules.apply("5 kg, 5 km/h", both, "en", latinIsEnglish), "5 k g, 5 kilometres per hour")

	def test_rupees_in_kannada(self):
		self.assertEqual(run("ರೂ. 500 ಮತ್ತು 20 ರೂ.", rules.CURRENCY, lang="kn"), "500 ರೂಪಾಯಿ ಮತ್ತು 20 ರೂಪಾಯಿ")
		for text in ("ಯಾರೂ 5 ಜನ ಇಲ್ಲ", "ದೇವರೂ 5"):
			self.assertEqual(run(text, *rules.ALL_RULES, lang="kn"), text)


class MoreTimesTest(unittest.TestCase):

	def test_hours_alone(self):
		self.assertEqual(run("10am, 5 pm", rules.TIMES), "10 A M, 5 P M")
		self.assertEqual(run("5 pm", rules.TIMES, lang="kn"), "ಅಪರಾಹ್ನ 5 ಗಂಟೆ")
		for text in ("at 5 as usual", "5 amps", "10", "24:00", "₹5 pm"):
			self.assertEqual(run(text, rules.TIMES), text)

	def test_ranges(self):
		self.assertEqual(run("9am-5pm", rules.TIMES), "9 A M to 5 P M")
		self.assertEqual(run("10-1 pm", rules.TIMES), "10 A M to 1 P M")
		self.assertEqual(run("10:30-11:45", rules.TIMES, lang="kn"), "10 ಗಂಟೆ 30 ನಿಮಿಷದಿಂದ 11 ಗಂಟೆ 45 ನಿಮಿಷದವರೆಗೆ")
		self.assertEqual(run("10:30 - 11", rules.TIMES), "10 30 - 11")

	def test_word_in_the_text(self):
		self.assertEqual(run("ಬೆಳಿಗ್ಗೆ 10:30 ಗಂಟೆಗೆ", rules.TIMES, lang="kn"), "ಬೆಳಿಗ್ಗೆ 10 30 ಗಂಟೆಗೆ")
		self.assertEqual(run("10:00 ಗಂಟೆಗೆ", rules.TIMES, lang="kn"), "10 ಗಂಟೆಗೆ")
		self.assertEqual(run("10:30 बजे", rules.TIMES, lang="hi"), "10 30 बजे")
		self.assertEqual(run("10:30ಕ್ಕೆ", rules.TIMES, lang="kn"), "10 ಗಂಟೆ 30 ನಿಮಿಷಕ್ಕೆ")
		self.assertEqual(styled("ಬೆಳಿಗ್ಗೆ 10:30", rules.TIMES, rules.DAY_PARTS, "kn"), "ಬೆಳಿಗ್ಗೆ 10 ಗಂಟೆ 30 ನಿಮಿಷ")

	def test_everyday(self):
		for text, english, kannada, hindi in (
			("14:30", "half past 2 in the afternoon", "ಮಧ್ಯಾಹ್ನ ಎರಡೂವರೆ ಗಂಟೆ", "दोपहर ढाई बजे"),
			("1:30 am", "half past 1 at night", "ರಾತ್ರಿ ಒಂದೂವರೆ ಗಂಟೆ", "रात डेढ़ बजे"),
			("10:15", "quarter past 10 in the morning", "ಬೆಳಿಗ್ಗೆ ಹತ್ತೂಕಾಲು ಗಂಟೆ", "सुबह सवा दस बजे"),
			("12:45", "quarter to 1 in the afternoon", "ಮಧ್ಯಾಹ್ನ ಹನ್ನೆರಡೂ ಮುಕ್ಕಾಲು ಗಂಟೆ", "दोपहर पौने एक बजे"),
			("9:07", "9 oh 7 in the morning", "ಬೆಳಿಗ್ಗೆ 9 ಗಂಟೆ 7 ನಿಮಿಷ", "सुबह 9 बजकर 7 मिनट"),
		):
			for lang, expected in (("en", english), ("kn", kannada), ("hi", hindi)):
				self.assertEqual(styled(text, rules.TIMES, rules.EVERYDAY, lang), expected)

	def test_clock_and_seconds(self):
		self.assertEqual(styled("2:30 pm", rules.TIMES, rules.TWENTY_FOUR_HOUR), "14 30")
		self.assertEqual(styled("14:00", rules.TIMES, rules.TWENTY_FOUR_HOUR), "14 hours")
		self.assertEqual(run("10:30:00", rules.TIMES), "10 30")
		self.assertEqual(rules.apply("10:30:15", {rules.TIMES: rules.WORDS_STYLE, rules.SECONDS: rules.SKIP}, "en", latinIsEnglish), "10 30")


class MoreDatesTest(unittest.TestCase):

	def form(self, text, form, lang="en", order=rules.DAY_FIRST):
		return rules.apply(text, {rules.DATES: order, rules.DATE_FORM: form}, lang, latinIsEnglish)

	def test_writing(self):
		for text, english in (
			("4/12/26", "4 December 2026"), ("2026/12/04", "4 December 2026"), ("12/25/2026", "25 December 2026"),
			("2026-12-04T10:30:00Z", "4 December 2026 10:30:00 U T C"),
		):
			self.assertEqual(run(text, rules.DATES), english)
		self.assertEqual(run("04-Dec-2026, 4th Dec, 4-May-26", rules.NAMES), "4 December 2026, 4th December, 4 May 2026")

	def test_forms(self):
		import datetime
		year = datetime.date.today().year
		self.assertEqual(self.form(f"04/12/{year}", rules.NOT_THIS_YEAR), "4 December")
		self.assertEqual(self.form("04/12/1999", rules.NOT_THIS_YEAR), "4 December 1999")
		self.assertEqual(self.form("03/12/2026", rules.ORDINAL), "3rd of December 2026")
		self.assertEqual(self.form("04/12/2026", rules.ORDINAL, "kn"), "ಡಿಸೆಂಬರ್ 4, 2026")
		self.assertEqual(self.form("04/12/2026", rules.DATE_NUMBERS, "hi"), "4 12 2026")
		self.assertEqual(self.form("04/12/2026", rules.ORDINAL, "en", rules.DAY_FIRST_WEEKDAY), "4th of December 2026, Friday")

	def test_names_in_the_language_of_the_numbers(self):
		for text, kannada in (("Mon, 4 Dec", "ಸೋಮವಾರ, 4 ಡಿಸೆಂಬರ್"), ("Friday, 4 December 2026", "ಶುಕ್ರವಾರ, 4 ಡಿಸೆಂಬರ್ 2026"),
		                      ("Dec 4, 2026", "ಡಿಸೆಂಬರ್ 4, 2026"), ("May 5", "ಮೇ 5"), ("4th March", "4 ಮಾರ್ಚ್")):
			self.assertEqual(styled(text, rules.NAMES, rules.NUMBER_LANGUAGE, "kn"), kannada)
		for text in ("may 5 people", "I love Sunday", "In March we go"):
			self.assertEqual(styled(text, rules.NAMES, rules.NUMBER_LANGUAGE, "kn"), text)


class OrdinaryTextTest(unittest.TestCase):

	def test_left_alone(self):
		for text in ("IP 192.168.1.10", "call 080-23456789", "COVID-19", "Order #123-456-789", "http://a.com/2026/12/04/x",
		             "9/11", "1-2-3", "MP3 file", "the 1990s", "v1.2.3", "He said \"5\"", "24/7", "PM Modi"):
			for lang in ("en", "kn", "hi"):
				self.assertEqual(run(text, *rules.ALL_RULES, lang=lang), text)

	def test_mixed_languages(self):
		self.assertEqual(
			run("ಸಭೆ 04/12/2026 ರಂದು ಬೆಳಿಗ್ಗೆ 10:30 ಗಂಟೆಗೆ, file 10 MB, mail a1@x.in", *rules.ALL_RULES, lang="kn"),
			"ಸಭೆ 4 ಡಿಸೆಂಬರ್ 2026 ರಂದು ಬೆಳಿಗ್ಗೆ 10 30 ಗಂಟೆಗೆ, file 10 ಮೆಗಾಬೈಟ್, mail a one at x dot in",
		)


class DetailsTest(unittest.TestCase):

	def test_saved(self):
		styles = {rules.EMAILS: rules.SPELL_NAME, rules.EMAIL_DIGITS: rules.WHOLE, rules.DATE_FORM: rules.ORDINAL}
		self.assertEqual(rules.parseStyles(rules.formatStyles(styles)), styles)
		self.assertEqual(rules.parseStyles("emailDigits=bad,seconds=skip"), {rules.SECONDS: rules.SKIP})

	def test_details_alone_change_nothing(self):
		self.assertEqual(rules.apply("10:30:15", {rules.SECONDS: rules.SKIP}, "en", latinIsEnglish), "10:30:15")

	def test_every_language_has_every_word(self):
		for lang in ("kn", "hi"):
			missing = set(rules.WORDS["en"]) - set(rules.WORDS[lang]) - {"oclock", "oh", "hours"}
			self.assertEqual(missing, set())


class SpeedTest(unittest.TestCase):

	def test_long_list_of_numbers_is_quick(self):
		# A long line such as a row of a spreadsheet must not keep NVDA waiting
		import time
		text = "1,1" * 4000 + "a"
		allRules = {name: rules.STYLES[name][0] for name in rules.ALL_RULES}
		for sample in (text, "1" * 8000, "1-" * 4000, "10:3 " * 2000, "1 " * 4000, "a.b-c " * 1500, "10 am-" * 1500):
			start = time.perf_counter()
			rules.apply(sample, allRules, "en", latinIsEnglish)
			self.assertLess(time.perf_counter() - start, 0.5, sample[:10])

	def test_numbers_in_a_list_still_read(self):
		self.assertEqual(run("1,500 km", rules.UNITS), "1,500 kilometres")


if __name__ == "__main__":
	unittest.main()
