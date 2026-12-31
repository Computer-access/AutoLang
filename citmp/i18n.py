"""Rebuilds AutoLang.pot from the source and adds the missing messages to the .po files (runs in the build job)"""
import ast, re, sys
from pathlib import Path
import polib
ROOT = Path(__file__).resolve().parents[1]; ADDON = ROOT / "addon"
TR = {"kn": {
	"Select this language as &default": "ಈ ಭಾಷೆಯನ್ನು &ಡೀಫಾಲ್ಟ್ ಆಗಿ ಆರಿಸಿ",
	"Select the &synthesizer for the selected language": "ಆಯ್ದ ಭಾಷೆಗೆ &ಸಿಂಥಸೈಸರ್ ಆರಿಸಿ",
	"Standard": "ಸಾಮಾನ್ಯ",
}, "ru": {
	"Select this language as &default": "Сделать этот язык языком по &умолчанию",
	"Select the &synthesizer for the selected language": "Выберите &синтезатор для выбранного языка",
	"Standard": "Стандартный",
}}
found = {}
for path in sorted(ADDON.rglob("*.py")):
	lines = path.read_text(encoding="utf-8").splitlines()
	for node in ast.walk(ast.parse("\n".join(lines))):
		if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "_" and node.args and isinstance(node.args[0], ast.Constant):
			line, comment = node.lineno, []
			i = line - 2
			while i >= 0 and lines[i].strip().startswith("#"): comment.insert(0, lines[i].strip().lstrip("# ")); i -= 1
			comment = " ".join(comment); at = comment.find("Translators:")
			e = found.setdefault(node.args[0].value, ["", []])
			if at >= 0 and not e[0]: e[0] = comment[at:]
			e[1].append((path.relative_to(ADDON).as_posix(), str(line)))
pot = polib.pofile(str(ROOT / "translations/AutoLang.pot"))
old = {e.msgid: e for e in pot}
print("I18N gone:", sorted(set(old) - set(found)), "new:", len(set(found) - set(old)))
new = polib.POFile(); new.metadata = pot.metadata; new.header = pot.header; new.metadata_is_fuzzy = pot.metadata_is_fuzzy
for msgid in sorted(found):
	comment, occ = found[msgid]
	new.append(polib.POEntry(msgid=msgid, msgstr="", comment=comment or (old[msgid].comment if msgid in old else ""), occurrences=occ))
new.save(str(ROOT / "translations/AutoLang.pot"))
for po in sorted(ADDON.glob("locale/*/LC_MESSAGES/*.po")):
	f = polib.pofile(str(po)); have = {e.msgid for e in f}; lang = po.parts[-3]
	for msgid in sorted(set(found) - have):
		tr = TR.get(lang, {}).get(msgid, "")
		f.append(polib.POEntry(msgid=msgid, msgstr=tr, comment=found[msgid][0]))
		if lang == "kn" and not tr: print("I18N kn missing:", msgid)
	for e in [e for e in f if e.msgid not in found]: f.remove(e)
	f.save(str(po)); print("I18N", lang, len(f.translated_entries()), "of", len(f))
