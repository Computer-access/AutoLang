import re, sys
t = open(sys.argv[1], encoding="utf-8", errors="replace").read()
entries = re.split(r"(?m)^(?=[A-Z]+ - \S+ \(\d\d:\d\d)", t)
n = 0
for e in entries:
	if re.match(r"(ERROR|CRITICAL)", e) or "AutoLang" in e and "Traceback" in e or "AutoLang:" in e:
		if "failed to speak" in e and "-2147200966" in e: continue   # SAPI 5 without a sound card
		n += 1
		if n < 40: sys.stdout.buffer.write(("NVDALOG " + e.strip()[:900].replace("\n", "\nNVDALOG   ") + "\n").encode("utf-8"))
print("NVDALOG entries:", n)
