"""Boot Health page (#10) and its permission flow (#11).

The page uses the module in separate steps (docs/mimari.md, decision 6):

    1. The first time the page is shown, everything that needs no root
       is collected and evaluated in a worker thread, and the result is
       shown right away (with esp_not_checked).
    2. Only when the user presses "Also inspect the EFI partition" is
       the helper run through pkexec, again in a worker thread, because
       pkexec waits for the password. The same state object gets the
       "esp" field and is evaluated again.

If the password window is closed or permission is not given, the
partial result stays on the page and the reason is shown under it.
The texts come from util.boothealth.messages.
"""

import json
from locale import gettext as _

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402

from util.boothealth import check, messages  # noqa: E402

PAGE_NAME = "page_boot_health"

LEVEL_ICONS = {
    "ok": "emblem-ok-symbolic",
    "info": "dialog-information-symbolic",
    "warning": "dialog-warning-symbolic",
}
LOADING_ICON = "content-loading-symbolic"
ERROR_ICON = "dialog-error-symbolic"


def escape(text):
    return GLib.markup_escape_text(text or "")


def labelled(label, text):
    """"<b>Label:</b> text" markup."""
    return "<b>{}</b> {}".format(escape(label), escape(text))


def wrapped_label(markup, css_class=None, selectable=False):
    label = Gtk.Label()
    label.set_markup(markup)
    label.set_line_wrap(True)
    label.set_xalign(0)
    label.set_selectable(selectable)
    if css_class:
        label.get_style_context().add_class(css_class)
    return label


class BootHealthPage(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.set_name("ui_boot_health_box")
        self.set_margin_start(20)
        self.set_margin_end(20)
        self.set_margin_top(15)
        self.set_margin_bottom(15)

        self.state = None
        self.result = None
        self.esp = None
        self.esp_reason = None
        self.started = False

        self.build_header()
        self.build_findings_list()
        self.build_details()
        self.build_esp_bar()

    # Widgets
    def build_header(self):
        self.ui_boot_health_header_box = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL, spacing=12)

        self.ui_boot_health_overall_image = Gtk.Image.new_from_icon_name(
            LOADING_ICON, Gtk.IconSize.DIALOG)
        self.ui_boot_health_header_box.pack_start(
            self.ui_boot_health_overall_image, False, False, 0)

        text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        text_box.set_valign(Gtk.Align.CENTER)
        self.ui_boot_health_overall_label = wrapped_label("")
        self.ui_boot_health_status_label = wrapped_label("", "dim-label")
        text_box.pack_start(self.ui_boot_health_overall_label,
                            False, False, 0)
        text_box.pack_start(self.ui_boot_health_status_label,
                            False, False, 0)
        self.ui_boot_health_header_box.pack_start(text_box, True, True, 0)

        self.pack_start(self.ui_boot_health_header_box, False, False, 0)

    def build_findings_list(self):
        self.ui_boot_health_findings_listbox = Gtk.ListBox()
        self.ui_boot_health_findings_listbox.set_selection_mode(
            Gtk.SelectionMode.NONE)

        self.ui_boot_health_scrolledwindow = Gtk.ScrolledWindow()
        self.ui_boot_health_scrolledwindow.set_policy(
            Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.ui_boot_health_scrolledwindow.set_shadow_type(
            Gtk.ShadowType.IN)
        self.ui_boot_health_scrolledwindow.add(
            self.ui_boot_health_findings_listbox)
        self.pack_start(self.ui_boot_health_scrolledwindow, True, True, 0)

    def build_details(self):
        # The same JSON as "python3 -m util.boothealth": useful when the
        # user asks for help on the forum. Selectable, so it can be copied.
        self.ui_boot_health_details_label = Gtk.Label()
        self.ui_boot_health_details_label.set_selectable(True)
        self.ui_boot_health_details_label.set_xalign(0)
        self.ui_boot_health_details_label.set_yalign(0)
        self.ui_boot_health_details_label.get_style_context().add_class(
            "monospace")

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_min_content_height(150)
        scrolled.add(self.ui_boot_health_details_label)

        self.ui_boot_health_details_expander = Gtk.Expander(
            label=_("Technical details"))
        self.ui_boot_health_details_expander.add(scrolled)
        self.pack_start(self.ui_boot_health_details_expander,
                        False, False, 0)

    def build_esp_bar(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        self.ui_boot_health_esp_button = Gtk.Button(
            label=_(messages.BUTTON_INSPECT_ESP))
        self.ui_boot_health_esp_button.set_sensitive(False)
        self.ui_boot_health_esp_button.connect(
            "clicked", self.on_ui_boot_health_esp_button_clicked)

        self.ui_boot_health_esp_spinner = Gtk.Spinner()
        self.ui_boot_health_esp_label = wrapped_label("", "dim-label")

        bar.pack_start(self.ui_boot_health_esp_button, False, False, 0)
        bar.pack_start(self.ui_boot_health_esp_spinner, False, False, 0)
        bar.pack_start(self.ui_boot_health_esp_label, True, True, 0)
        self.pack_end(bar, False, False, 0)

    # Step 1: no password
    def start(self):
        """Run the check without root, once, when the page is first shown."""
        if self.started:
            return
        self.started = True
        self.show_message(LOADING_ICON, _("Checking the boot chain..."))

        task = Gio.Task.new(callback=self.on_collect_finish)
        task.run_in_thread(self.collect)

    def collect(self, task, source_object, task_data, cancellable):
        try:
            self.state = check.collect_state()
            self.result = check.evaluate(self.state)
        except Exception as error:
            # The module is not supposed to raise; if it does, the page
            # says so instead of taking the whole application down.
            print("Boot Health: collecting failed:", error)
            task.return_boolean(False)
            return
        task.return_boolean(True)

    def on_collect_finish(self, source, task):
        if not task.propagate_boolean():
            self.show_message(ERROR_ICON,
                              _("The boot chain could not be checked."))
            return
        self.show_result()
        self.ui_boot_health_esp_button.set_sensitive(True)

    # Step 2: the EFI partition, through pkexec
    def on_ui_boot_health_esp_button_clicked(self, button):
        button.set_sensitive(False)
        self.ui_boot_health_esp_spinner.start()
        self.ui_boot_health_esp_label.set_text(
            _("Waiting for the administrator password..."))

        task = Gio.Task.new(callback=self.on_read_esp_finish)
        task.run_in_thread(self.read_esp)

    def read_esp(self, task, source_object, task_data, cancellable):
        # Blocks until the password window is answered.
        self.esp, self.esp_reason = check.read_esp()
        task.return_boolean(self.esp is not None)

    def on_read_esp_finish(self, source, task):
        self.ui_boot_health_esp_spinner.stop()
        self.ui_boot_health_esp_button.set_sensitive(True)

        if task.propagate_boolean():
            # The state is not collected again: only "esp" is added, so
            # both results describe the same moment (decision 6).
            self.state = check.add_esp(self.state, self.esp)
            self.result = check.evaluate(self.state)
            self.ui_boot_health_esp_button.set_label(
                _("Inspect the EFI partition again"))
            errors = self.esp.get("errors") or []
            if errors:
                # For example /boot/efi not mounted: the files were not
                # read, so do not say the partition was inspected.
                self.ui_boot_health_esp_label.set_text("\n".join(
                    messages.esp_error_text(error) for error in errors))
            else:
                self.ui_boot_health_esp_label.set_text(
                    _("The EFI partition was inspected."))
        else:
            reason = messages.esp_reason_text(self.esp_reason)
            if self.state.get("esp") is not None:
                # An earlier inspection succeeded and its result is still
                # on the page; say so, or it looks like the new result.
                reason = "{} {}".format(reason, _(
                    "The result shown is from the previous inspection."))
            self.ui_boot_health_esp_label.set_text(reason)
        self.show_result()

    # Showing the result
    def show_message(self, icon_name, text):
        self.ui_boot_health_overall_image.set_from_icon_name(
            icon_name, Gtk.IconSize.DIALOG)
        self.ui_boot_health_overall_label.set_markup(
            "<span size='x-large' weight='bold'>{}</span>".format(
                escape(text)))
        self.ui_boot_health_status_label.set_text("")

    def show_result(self):
        result = self.result
        live_session = bool(result.get("live_session"))

        self.show_message(
            LEVEL_ICONS.get(result["overall"], LEVEL_ICONS["info"]),
            messages.overall_title(result["overall"]))

        if live_session:
            self.ui_boot_health_status_label.set_text(
                messages.translate(messages.LIVE_NOTE))

        listbox = self.ui_boot_health_findings_listbox
        for row in listbox.get_children():
            listbox.remove(row)
        for finding in result["findings"]:
            listbox.add(self.finding_row(finding, live_session))
        listbox.show_all()

        self.ui_boot_health_details_label.set_text(json.dumps(
            {"state": self.state, "result": result,
             "esp_error": self.esp_reason},
            indent=1, ensure_ascii=False))

    def finding_row(self, finding, live_session):
        message = messages.finding_message(finding, live_session)

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        box.set_margin_start(12)
        box.set_margin_end(12)
        box.set_margin_top(10)
        box.set_margin_bottom(10)

        icon = Gtk.Image.new_from_icon_name(
            LEVEL_ICONS.get(finding.get("level"), LEVEL_ICONS["info"]),
            Gtk.IconSize.LARGE_TOOLBAR)
        icon.set_valign(Gtk.Align.START)
        box.pack_start(icon, False, False, 0)

        action = labelled(_("Recommended step:"), message["action"])
        labels = [
            wrapped_label("<b>{}</b>".format(escape(message["title"]))),
            wrapped_label(escape(message["detail"])),
            wrapped_label(action, selectable=True),
        ]
        if message["undo"]:
            undo = labelled(_("To undo:"), message["undo"])
            labels.append(wrapped_label(undo, selectable=True))
        if message["live_note"]:
            note = "<i>{}</i>".format(escape(message["live_note"]))
            labels.append(wrapped_label(note, "dim-label"))

        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for label in labels:
            texts.pack_start(label, False, False, 0)
        box.pack_start(texts, True, True, 0)

        row = Gtk.ListBoxRow()
        row.set_activatable(False)
        row.add(box)
        return row
