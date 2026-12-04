# Copyright (C) 2026 Dr. Narayan B Raikar
# This file is covered by the GNU General Public License.
# See the file COPYING.txt for more details.

"""Finds out whether a newer AutoLang is published on GitHub, and installs it if the user wants.

The check runs in a background thread, so NVDA never waits for the network. Everything that touches the window
system runs in the main thread (wx.CallAfter).
	* checkNow(): the user asked. Every result is told: a new version, "you have the latest version" or an error.
	* checkAutomatically(): at most once a day, after NVDA starts. Silent unless a new version is found that the
	  user did not choose to skip.
"""

import json
import os
import re
import tempfile
import threading
import time
import urllib.error
import urllib.request

import wx
import gui
import ui
import config
import addonHandler
import globalVars
from gui import guiHelper
from logHandler import log

addonHandler.initTranslation()

ADDON_NAME = "AutoLang"
REPOSITORY = "narayan-b-raikar/AutoLang"
LATEST_RELEASE_URL = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
RELEASES_PAGE = f"https://github.com/{REPOSITORY}/releases"
USER_AGENT = "AutoLang-NVDA-addon"
# The automatic check runs at most this often
CHECK_INTERVAL = 24 * 3600  # seconds
NETWORK_TIMEOUT = 20  # seconds
CONFIG_SECTION = "autoLang"

config.conf.spec[CONFIG_SECTION] = {
	"autoCheckUpdates": "boolean(default=True)",
	"lastUpdateCheck": "integer(default=0)",
	"skippedVersion": "string(default='')",
}

_lock = threading.Lock()
_checking = False
_dialog = None


class UpdateError(Exception):
	pass


# ----------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------

def _section():
	return config.conf[CONFIG_SECTION]


def isAutomaticCheckEnabled():
	try:
		return bool(_section()["autoCheckUpdates"])
	except Exception:
		return True


def setAutomaticCheck(enabled):
	try:
		_section()["autoCheckUpdates"] = bool(enabled)
	except Exception:
		log.debugWarning("AutoLang: unable to save the update setting", exc_info=True)


def _setValue(key, value):
	try:
		_section()[key] = value
	except Exception:
		log.debugWarning(f"AutoLang: unable to save {key}", exc_info=True)


# ----------------------------------------------------------------------
# Versions
# ----------------------------------------------------------------------

def currentVersion():
	try:
		addon = addonHandler.getCodeAddon()
		if addon is not None:
			return addon.version
	except Exception:
		pass
	try:
		for addon in addonHandler.getRunningAddons():
			if addon.name == ADDON_NAME:
				return addon.version
	except Exception:
		log.debugWarning("AutoLang: unable to find the installed version", exc_info=True)
	return "0"


def parseVersion(text):
	"""'v2026.11.14' -> (2026, 11, 14). Text that has no numbers gives ()"""
	return tuple(int(part) for part in re.findall(r"\d+", text or ""))


def isNewer(latest, current):
	return parseVersion(latest) > parseVersion(current)


# ----------------------------------------------------------------------
# Network (background thread only)
# ----------------------------------------------------------------------

def _open(url, accept):
	request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept})
	try:
		return urllib.request.urlopen(request, timeout=NETWORK_TIMEOUT)
	except urllib.error.URLError as e:
		# NVDA has the same problem with its own update check: Windows may not have the root certificate yet.
		# NVDA's own helper adds it, then the request is tried again once
		if "CERTIFICATE_VERIFY_FAILED" not in str(getattr(e, "reason", e)):
			raise
		try:
			import updateCheck as nvdaUpdateCheck
			nvdaUpdateCheck._updateWindowsRootCertificates()
		except Exception:
			log.debugWarning("AutoLang: unable to update the root certificates", exc_info=True)
			raise e
		return urllib.request.urlopen(request, timeout=NETWORK_TIMEOUT)


def fetchLatestRelease():
	"""Returns a dict (version, notes, downloadUrl, pageUrl), or None if nothing is published. Raises UpdateError"""
	try:
		with _open(LATEST_RELEASE_URL, "application/vnd.github+json") as response:
			data = json.loads(response.read().decode("utf-8"))
	except urllib.error.HTTPError as e:
		if e.code == 404:
			return None
		raise UpdateError(_("The update server answered with error {code}.").format(code=e.code))
	except (urllib.error.URLError, OSError) as e:
		raise UpdateError(_("No connection to the update server. Please check your internet connection.\n\n{error}").format(error=getattr(e, "reason", e)))
	except ValueError:
		raise UpdateError(_("The update server sent an answer that could not be read."))
	if not isinstance(data, dict) or data.get("draft") or data.get("prerelease"):
		return None
	version = (data.get("tag_name") or data.get("name") or "").strip()
	if not parseVersion(version):
		return None
	downloadUrl = None
	for asset in data.get("assets") or ():
		url = asset.get("browser_download_url") or ""
		if url.lower().endswith(".nvda-addon"):
			downloadUrl = url
			break
	return dict(
		version=version.lstrip("vV"),
		notes=(data.get("body") or "").strip(),
		downloadUrl=downloadUrl,
		pageUrl=data.get("html_url") or RELEASES_PAGE,
	)


def _download(url, version):
	folder = os.path.join(tempfile.gettempdir(), "AutoLangUpdate")
	os.makedirs(folder, exist_ok=True)
	path = os.path.join(folder, f"AutoLang-{version}.nvda-addon")
	partial = path + ".part"
	try:
		with _open(url, "application/octet-stream") as response, open(partial, "wb") as f:
			while True:
				chunk = response.read(65536)
				if not chunk:
					break
				f.write(chunk)
		os.replace(partial, path)
	except Exception as e:
		try:
			os.remove(partial)
		except OSError:
			pass
		raise UpdateError(_("The new version could not be downloaded.\n\n{error}").format(error=e))
	return path


# ----------------------------------------------------------------------
# Checking
# ----------------------------------------------------------------------

def _canUseNetwork():
	# Never on the secure screens (sign-in, UAC)
	return not getattr(globalVars.appArgs, "secure", False)


def checkNow():
	"""The user asked for a check. Every result is told"""
	if not _canUseNetwork():
		return
	# Translators: Spoken when the user starts a check for a new AutoLang version
	ui.message(_("Checking for AutoLang updates..."))
	_startCheck(manual=True)


def checkAutomatically():
	"""Called a little after NVDA starts. Checks at most once a day, and only if the user wants it"""
	if not _canUseNetwork() or not isAutomaticCheckEnabled():
		return
	try:
		last = int(_section()["lastUpdateCheck"])
	except Exception:
		last = 0
	if 0 <= time.time() - last < CHECK_INTERVAL:
		return
	_startCheck(manual=False)


def _startCheck(manual):
	global _checking
	with _lock:
		if _checking:
			return
		_checking = True
	threading.Thread(target=_checkThread, args=(manual,), name="AutoLangUpdateCheck", daemon=True).start()


def _checkThread(manual):
	global _checking
	try:
		release, error = fetchLatestRelease(), None
	except UpdateError as e:
		release, error = None, str(e)
	except Exception as e:
		log.error("AutoLang: the update check failed", exc_info=True)
		release, error = None, str(e)
	finally:
		with _lock:
			_checking = False
	wx.CallAfter(_onChecked, manual, release, error)


def _onChecked(manual, release, error):
	if error is None:
		_setValue("lastUpdateCheck", int(time.time()))
	current = currentVersion()
	if error is not None:
		log.debugWarning(f"AutoLang: update check failed: {error}")
		if manual:
			gui.messageBox(error, _("AutoLang update"), wx.OK | wx.ICON_ERROR)
		return
	if release is None or not isNewer(release["version"], current):
		if manual:
			gui.messageBox(
				# Translators: {version} is the installed version of AutoLang
				_("You have the latest version of AutoLang ({version}).").format(version=current),
				_("AutoLang update"), wx.OK | wx.ICON_INFORMATION,
			)
		return
	if not manual:
		try:
			if _section()["skippedVersion"] == release["version"]:
				return
		except Exception:
			pass
	_showUpdateDialog(release, current, manual)


# ----------------------------------------------------------------------
# The window that offers the new version
# ----------------------------------------------------------------------

def _showUpdateDialog(release, current, manual):
	global _dialog
	if _dialog is not None:
		try:
			_dialog.Raise()
			return
		except Exception:
			_dialog = None
	gui.mainFrame.prePopup()
	try:
		_dialog = UpdateDialog(gui.mainFrame, release, current, manual)
		_dialog.Show()
		_dialog.Raise()
	finally:
		gui.mainFrame.postPopup()


class UpdateDialog(wx.Dialog):

	def __init__(self, parent, release, current, manual):
		# Translators: Title of the window that offers a new AutoLang version
		super().__init__(parent, title=_("AutoLang update"))
		self.release = release
		sizer = wx.BoxSizer(wx.VERTICAL)
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: {new} is the new version, {current} the installed one
		message = _("AutoLang version {new} is available. You have version {current}.").format(new=release["version"], current=current)
		helper.addItem(wx.StaticText(self, label=message))
		notes = release["notes"] or _("No description of the changes was published.")
		# Translators: Label of the text with the changes of the new version
		self.notes = helper.addLabeledControl(_("What is new:"), wx.TextCtrl, value=notes, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2, size=(500, 250))
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		if release["downloadUrl"]:
			# Translators: Button that downloads and installs the new version
			self.installButton = wx.Button(self, label=_("&Download and install"))
		else:
			# Translators: Button that opens the web page of the new version
			self.installButton = wx.Button(self, label=_("&Open the download page"))
		self.installButton.Bind(wx.EVT_BUTTON, self.onInstall)
		buttons.Add(self.installButton)
		if not manual:
			# Translators: Button: do not offer this version again
			skipButton = wx.Button(self, label=_("&Skip this version"))
			skipButton.Bind(wx.EVT_BUTTON, self.onSkip)
			buttons.Add(skipButton, flag=wx.LEFT, border=6)
		# Translators: Button that closes the update window without installing
		laterButton = wx.Button(self, wx.ID_CLOSE, label=_("&Later"))
		laterButton.Bind(wx.EVT_BUTTON, lambda evt: self.Close())
		buttons.Add(laterButton, flag=wx.LEFT, border=6)
		helper.addItem(buttons, flag=wx.ALIGN_RIGHT)
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self.onClose)
		sizer.Add(helper.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL | wx.EXPAND)
		self.SetSizer(sizer)
		sizer.Fit(self)
		self.CentreOnScreen()
		self.notes.SetFocus()

	def onClose(self, evt):
		global _dialog
		_dialog = None
		self.Destroy()

	def onSkip(self, evt):
		_setValue("skippedVersion", self.release["version"])
		self.Close()

	def onInstall(self, evt):
		if not self.release["downloadUrl"]:
			_openPage(self.release["pageUrl"])
			self.Close()
			return
		self.installButton.Disable()
		# Translators: Spoken while the new version is being downloaded
		ui.message(_("Downloading AutoLang {version}. Please wait.").format(version=self.release["version"]))
		threading.Thread(target=self._downloadThread, name="AutoLangUpdateDownload", daemon=True).start()

	def _downloadThread(self):
		try:
			path, error = _download(self.release["downloadUrl"], self.release["version"]), None
		except UpdateError as e:
			path, error = None, str(e)
		wx.CallAfter(self._onDownloaded, path, error)

	def _onDownloaded(self, path, error):
		if error is not None:
			gui.messageBox(error, _("AutoLang update"), wx.OK | wx.ICON_ERROR)
			try:
				self.installButton.Enable()
				self.installButton.SetFocus()
			except RuntimeError:
				pass
			return
		try:
			self.Close()
		except RuntimeError:
			pass
		_install(path)


def _openPage(url):
	try:
		os.startfile(url)
	except Exception:
		log.error("AutoLang: unable to open the web page", exc_info=True)


def _install(path):
	"""NVDA's own add-on installation: it asks for confirmation, then offers to restart"""
	try:
		from gui import addonGui
		if addonGui.installAddon(gui.mainFrame, path):
			wx.CallAfter(addonGui.promptUserForRestart)
		return
	except Exception:
		log.error("AutoLang: NVDA's add-on installation failed, opening the file instead", exc_info=True)
	try:
		os.startfile(path)
	except Exception:
		log.error("AutoLang: unable to open the downloaded add-on", exc_info=True)
		gui.messageBox(
			_("The new version was downloaded to:\n{path}\nPlease open this file to install it.").format(path=path),
			_("AutoLang update"), wx.OK | wx.ICON_INFORMATION,
		)
