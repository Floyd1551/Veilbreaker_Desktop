"""Independent article view for a closable Tools workspace tab."""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QTextBrowser, QVBoxLayout, QWidget


class ReferenceArticle(QWidget):
    # Clicked link as percent-encoded text; ToolboxPage.open_link routes it.
    link_requested = Signal(str)

    def __init__(self, title, markup, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        heading = QLabel(title)
        heading.setObjectName('section')
        heading.setWordWrap(True)
        layout.addWidget(heading)
        self.body = QTextBrowser()
        self.body.setAccessibleName(title + ' reference article')
        self.body.document().setDefaultStyleSheet('a { color: #72e2ed; } th { color: #dce8ed; }')
        self.body.setOpenLinks(False)
        self.body.anchorClicked.connect(lambda url: self.link_requested.emit(bytes(url.toEncoded()).decode()))
        self.body.setHtml(markup)
        layout.addWidget(self.body, 1)
