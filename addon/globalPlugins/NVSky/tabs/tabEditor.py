"""
Edit-tab dialog for NVSky: one page for everything a person can change on a tab (its name, the
kinds of posts shown, the row template). The dialog only knows a TabSpec, so it holds nothing about
Bluesky; tabSpecs.py describes each kind of tab.
"""
import re

import wx

import ui as nvdaUi

from ..base import rowFormat
from ..base import uiutil


class TabSpec:
    """What the dialog needs to know about one tab."""

    def __init__(self, title, renamable=False):
        self.title = title
        self.renamable = renamable
        self.variables = []  # [(name, description)] usable in the template
        self.defaultTemplate = ""
        self.currentTemplate = None  # the tab's own template, None = the default
        self.sampleValues = dict  # () -> {variable: text}, used by the preview
        self.filterKinds = []  # [(key, label)]
        self.filterLabel = ""
        self.currentFilter = None  # {key: "hide"/"only"}, a kind left out is shown
        self.searchParams = None  # {"query", "author", "since", "until", "lang"} of a search tab

    def hasPages(self):
        return bool(self.renamable or self.variables or self.filterKinds or self.searchParams is not None)


class TabEditorDialog(uiutil.EscapeCloseDialog):
    """Shown non-modally after gui.mainFrame.prePopup(). OK checks the fields, then calls onApply(profile)."""

    STATES = ("show", "hide", "only")

    def __init__(self, parent, spec, onApply):
        # Translators: Title of the Edit tab dialog. {} is the tab's name.
        super().__init__(parent, title=_("Edit tab: {}").format(spec.title), size=(800, 660),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self._spec = spec
        self._onApply = onApply
        self._known = {name for name, _description in spec.variables}
        self._state = {key: (spec.currentFilter or {}).get(key, "show") for key, _label in spec.filterKinds}
        self._labels = {
            # Translators: Setting of a kind in the filter list: such posts are shown.
            "show": _("Show"),
            # Translators: Setting of a kind in the filter list: such posts are hidden.
            "hide": _("Hide"),
            # Translators: Setting of a kind in the filter list: only such posts are shown.
            "only": _("Show only"),
        }
        try:
            self._values = spec.sampleValues()
        except Exception:
            self._values = {}
        self.nameCtrl = self.kindList = self.templateCtrl = None

        if spec.searchParams is not None:
            panel = wx.ScrolledWindow(self)
            panel.SetScrollRate(0, 10)
        else:
            panel = wx.Panel(self)
        frameSizer = wx.BoxSizer(wx.VERTICAL)
        frameSizer.Add(panel, proportion=1, flag=wx.EXPAND)
        self.SetSizer(frameSizer)
        sizer = wx.BoxSizer(wx.VERTICAL)

        if spec.renamable:
            # Translators: Label of the tab name field in the Edit tab dialog.
            sizer.Add(wx.StaticText(panel, label=_("Tab na&me:")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
            self.nameCtrl = wx.TextCtrl(panel, value=spec.title)
            sizer.Add(self.nameCtrl, flag=wx.EXPAND | wx.ALL, border=10)

        self.searchCtrls = {}
        self.sortChoice = None
        if spec.searchParams is not None:
            fields = [
                # Translators: Label of the search words field in the Edit tab dialog of a search tab.
                ("query", _("&Search:")),
                # Translators: Label of the "from handle" field in the Edit tab dialog of a search tab.
                ("author", _("&From handle:")),
                # Translators: Label of the "since date" field in the Edit tab dialog of a search tab.
                ("since", _("Si&nce (YYYY-MM-DD):")),
                # Translators: Label of the "until date" field in the Edit tab dialog of a search tab.
                ("until", _("&Until (YYYY-MM-DD):")),
                # Translators: Label of the "language" field in the Edit tab dialog of a search tab.
                ("lang", _("&Language:")),
                # Translators: Label of the "mentioning" field in the Edit tab dialog of a search tab.
                ("mentions", _("Mentionin&g (handle):")),
                # Translators: Label of the "link domain" field in the Edit tab dialog of a search tab.
                ("domain", _("Link &domain:")),
                # Translators: Label of the "exact link" field in the Edit tab dialog of a search tab.
                ("url", _("Exact link &address:")),
                # Translators: Label of the "hashtags" field in the Edit tab dialog of a search tab.
                ("tag", _("&Hashtags (without #):")),
            ]
            for key, label in fields:
                sizer.Add(wx.StaticText(panel, label=label), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
                ctrl = wx.TextCtrl(panel, value=spec.searchParams.get(key) or "")
                sizer.Add(ctrl, flag=wx.EXPAND | wx.LEFT | wx.RIGHT, border=10)
                self.searchCtrls[key] = ctrl
            # Translators: Label of the sort order choice in the Edit tab dialog of a search tab.
            sizer.Add(wx.StaticText(panel, label=_("Sort &order:")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
            # Translators: Sort order choices of a search: newest first, or the most popular first.
            self.sortChoice = wx.Choice(panel, choices=[_("Latest"), _("Top")])
            self.sortChoice.SetSelection(1 if spec.searchParams.get("sort") == "top" else 0)
            sizer.Add(self.sortChoice, flag=wx.LEFT | wx.RIGHT, border=10)

        if spec.filterKinds:
            sizer.Add(wx.StaticText(panel, label=spec.filterLabel), flag=wx.LEFT | wx.RIGHT, border=10)
            self.kindList = wx.ListCtrl(panel, style=wx.LC_REPORT | wx.LC_SINGLE_SEL, size=(-1, 200))
            # Translators: Column header for a kind of item in the filter list.
            self.kindList.InsertColumn(0, _("Kind"), width=340)
            # Translators: Column header for the setting of a kind in the filter list.
            self.kindList.InsertColumn(1, _("Setting"), width=160)
            sizer.Add(self.kindList, proportion=1, flag=wx.EXPAND | wx.ALL, border=10)
            # Translators: Button in the Edit tab dialog to show every kind again.
            self.resetFilterButton = wx.Button(panel, label=_("Reset filter to sho&w all"))
            sizer.Add(self.resetFilterButton, flag=wx.LEFT | wx.RIGHT | wx.BOTTOM, border=10)
            self.kindList.Bind(wx.EVT_CHAR_HOOK, self.onKindCharHook)
            self.kindList.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda e: self._cycle(e.GetIndex()))
            self.resetFilterButton.Bind(wx.EVT_BUTTON, self.onResetFilter)
            self._renderKinds(0)

        if spec.variables:
            # Translators: Label of the row template field in the Edit tab dialog.
            sizer.Add(wx.StaticText(panel, label=_("&Template:")), flag=wx.LEFT | wx.RIGHT | wx.TOP, border=10)
            self.templateCtrl = wx.TextCtrl(panel, value=spec.currentTemplate or spec.defaultTemplate)
            sizer.Add(self.templateCtrl, flag=wx.EXPAND | wx.ALL, border=10)
            # Translators: Button to insert a variable into the template.
            self.insertButton = wx.Button(panel, label=_("&Insert variable..."))
            sizer.Add(self.insertButton, flag=wx.LEFT | wx.RIGHT | wx.BOTTOM, border=10)
            # Translators: Label above the preview of a row in the Edit tab dialog.
            sizer.Add(wx.StaticText(panel, label=_("&Preview of a row (columns are read in this order):")),
                      flag=wx.LEFT | wx.RIGHT, border=10)
            # Multiline on purpose: Tab skips a read-only single-line edit. No wrapping, so a row stays one line that scrolls.
            self.previewCtrl = wx.TextCtrl(panel, style=wx.TE_READONLY | wx.TE_MULTILINE | wx.TE_DONTWRAP, size=(-1, 54))
            sizer.Add(self.previewCtrl, flag=wx.EXPAND | wx.ALL, border=10)
            # Translators: Button to put the template back to the default one.
            self.resetTemplateButton = wx.Button(panel, label=_("Reset to d&efault"))
            sizer.Add(self.resetTemplateButton, flag=wx.LEFT | wx.RIGHT | wx.BOTTOM, border=10)
            self.templateCtrl.Bind(wx.EVT_TEXT, lambda e: self._updatePreview())
            self.insertButton.Bind(wx.EVT_BUTTON, lambda e: self._insertVariable())
            self.resetTemplateButton.Bind(wx.EVT_BUTTON, self.onResetTemplate)
            self._updatePreview()

        buttonRow = wx.BoxSizer(wx.HORIZONTAL)
        # Translators: Button to apply the changes and close the Edit tab dialog.
        self.okBtn = wx.Button(panel, wx.ID_OK, label=_("OK"))
        # Translators: Button to close the Edit tab dialog without changes.
        self.cancelBtn = wx.Button(panel, wx.ID_CANCEL, label=_("Cancel"))
        self.okBtn.SetDefault()
        buttonRow.Add(self.okBtn, flag=wx.RIGHT, border=5)
        buttonRow.Add(self.cancelBtn)
        sizer.Add(buttonRow, flag=wx.ALIGN_RIGHT | wx.RIGHT | wx.BOTTOM, border=10)
        panel.SetSizer(sizer)
        if spec.searchParams is not None:
            sizer.FitInside(panel)

        self.okBtn.Bind(wx.EVT_BUTTON, self.onOk)
        self.cancelBtn.Bind(wx.EVT_BUTTON, lambda e: self.Close())
        # Size to what the rows need (a fixed size can clip the last rows), then force a full repaint, as InviteLinkDialog does.
        needed = frameSizer.GetMinSize()
        screen = wx.GetClientDisplayRect()
        self.SetClientSize(min(max(780, needed.x), screen.width), min(max(600, needed.y), screen.height))
        self.Layout()
        self.Refresh()
        self.CentreOnScreen()
        (self.nameCtrl or self.kindList or self.templateCtrl).SetFocus()

    # ---------------- filter ----------------

    def _renderKinds(self, index):
        self.kindList.Freeze()
        try:
            self.kindList.DeleteAllItems()
            for i, (key, label) in enumerate(self._spec.filterKinds):
                self.kindList.InsertItem(i, label)
                self.kindList.SetItem(i, 1, self._labels[self._state[key]])
            index = max(0, min(index, len(self._spec.filterKinds) - 1))
            self.kindList.Focus(index)
            self.kindList.Select(index)
        finally:
            self.kindList.Thaw()

    def _cycle(self, index):
        if not 0 <= index < len(self._spec.filterKinds):
            return
        key = self._spec.filterKinds[index][0]
        self._state[key] = self.STATES[(self.STATES.index(self._state[key]) + 1) % len(self.STATES)]
        self._renderKinds(index)

    def onKindCharHook(self, evt):
        if evt.GetKeyCode() == wx.WXK_SPACE and not evt.HasAnyModifiers():
            self._cycle(self.kindList.GetFocusedItem())
            return
        evt.Skip()

    def onResetFilter(self, evt):
        self._state = {key: "show" for key, _label in self._spec.filterKinds}
        self._renderKinds(0)
        self.kindList.SetFocus()
        # Translators: Announced after the filter was reset.
        nvdaUi.message(_("Every kind is shown."))

    # ---------------- template ----------------

    def _updatePreview(self):
        template = self.templateCtrl.GetValue()
        problem = rowFormat.validate(template, self._known)
        if problem:
            # Translators: Shown in the preview when the template has a problem. {} is the problem.
            self.previewCtrl.SetValue(_("Problem in the template: {}").format(problem))
        else:
            self.previewCtrl.SetValue(rowFormat.render(template, self._values))

    def onResetTemplate(self, evt):
        self.templateCtrl.SetValue(self._spec.defaultTemplate)
        self.templateCtrl.SetFocus()
        # Translators: Announced after the template was put back to the default one.
        nvdaUi.message(_("Template reset to default."))

    def _insertVariable(self):
        variables = self._spec.variables
        choices = [f"${name} - {description}" for name, description in variables]
        # Translators: Prompt and title of the dialog that picks a variable to insert into the template.
        dlg = wx.SingleChoiceDialog(self, _("Choose a variable to insert:"), _("Insert variable"), choices)
        chosen = dlg.GetSelection() if dlg.ShowModal() == wx.ID_OK else None
        dlg.Destroy()
        self.templateCtrl.SetFocus()
        if chosen is None:
            return
        name = variables[chosen][0]
        text = self.templateCtrl.GetValue()
        after = text[self.templateCtrl.GetInsertionPoint():][:1]
        needsBraces = after.isascii() and (after.isalnum() or after == "_")
        self.templateCtrl.WriteText("${%s}" % name if needsBraces else "$" + name)

    # ---------------- OK ----------------

    def _problem(self, control, message):
        control.SetFocus()
        nvdaUi.message(message)

    def onOk(self, evt):
        if self.nameCtrl is not None and not self.nameCtrl.GetValue().strip():
            # Translators: Announced when the tab name is left empty.
            self._problem(self.nameCtrl, _("A tab needs a name."))
            return
        if self.searchCtrls:
            if not self.searchCtrls["query"].GetValue().strip():
                # Translators: Announced when the search words of a search tab are left empty.
                self._problem(self.searchCtrls["query"], _("A search needs words to look for."))
                return
            for key in ("since", "until"):
                value = self.searchCtrls[key].GetValue().strip()
                if value and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                    # Translators: Announced when a date of a search is not written as YYYY-MM-DD.
                    self._problem(self.searchCtrls[key], _("Write the date as YYYY-MM-DD."))
                    return
        if self.templateCtrl is not None:
            template = self.templateCtrl.GetValue()
            problem = rowFormat.validate(template, self._known)
            if not template.strip():
                # Translators: Announced when the template is left empty.
                problem = _("The template can't be empty.")
            if problem:
                self._problem(self.templateCtrl, problem)
                return
        profile = {}
        if self.nameCtrl is not None:
            profile["name"] = self.nameCtrl.GetValue().strip()
        if self.searchCtrls:
            profile["search"] = {key: ctrl.GetValue().strip() for key, ctrl in self.searchCtrls.items()}
            profile["search"]["sort"] = "top" if self.sortChoice.GetSelection() == 1 else ""
        if self.kindList is not None:
            profile["filter"] = dict(self._state)
        if self.templateCtrl is not None:
            profile["template"] = self.templateCtrl.GetValue()
        self._onApply(profile)
        self.Close()
