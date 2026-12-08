

import sys
import os
import re
import keyword

from pylolm import Llama

from PySide6.QtCore import Qt, QThread, Signal, QSize

from PySide6.QtGui import (
    QAction,
    QKeySequence,
    QSyntaxHighlighter,
    QTextCharFormat,
    QColor,
    QFont,
    QTextCursor
)

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QTextEdit,
    QFileDialog,
    QVBoxLayout,
    QToolBar,
    QStyle,
)


qwen_2 = "/storage/emulated/0/AI/models/qwen2.5-0.5b-instruct-q4.gguf"


qwen_3 = "/storage/emulated/0/AI/models/qwen3.5-0.8b-instruct-q4.gguf"


MODEL_PATH = qwen_2



cpp_words = [
    "alignas",
    "alignof",
    "and",
    "and_eq",
    "asm",
    "auto",
    "bitand",
    "bitor",
    "bool",
    "break",
    "case",
    "catch",
    "char",
    "char8_t",
    "char16_t",
    "char32_t",
    "class",
    "compl",
    "concept",
    "const",
    "consteval",
    "constexpr",
    "constinit",
    "const_cast",
    "continue",
    "co_await",
    "co_return",
    "co_yield",
    "decltype",
    "default",
    "delete",
    "do",
    "double",
    "dynamic_cast",
    "else",
    "enum",
    "explicit",
    "export",
    "extern",
    "false",
    "float",
    "for",
    "friend",
    "goto",
    "if",
    "inline",
    "int",
    "long",
    "mutable",
    "namespace",
    "new",
    "noexcept",
    "not",
    "not_eq",
    "nullptr",
    "operator",
    "or",
    "or_eq",
    "private",
    "protected",
    "public",
    "register",
    "reinterpret_cast",
    "requires",
    "return",
    "short",
    "signed",
    "sizeof",
    "static",
    "static_assert",
    "static_cast",
    "struct",
    "switch",
    "template",
    "this",
    "thread_local",
    "throw",
    "true",
    "try",
    "typedef",
    "typeid",
    "typename",
    "union",
    "unsigned",
    "using",
    "virtual",
    "void",
    "volatile",
    "wchar_t",
    "while",
    "xor",
    "xor_eq"
]

python_functions = [
    "abs",
    "all",
    "any",
    "bin",
    "chr",
    "dict",
    "dir",
    "enumerate",
    "eval",
    "exec",
    "float",
    "format",
    "hasattr",
    "hex",
    "id",
    "input",
    "int",
    "isinstance",
    "len",
    "list",
    "map",
    "max",
    "min",
    "oct",
    "open",
    "ord",
    "print",
    "range",
    "round",
    "set",
    "sorted",
    "str",
    "sum",
    "tuple",
    "type",
    "zfill",
]


class PythonHighlighter(QSyntaxHighlighter):

    def __init__(self, document):
        super().__init__(document)

        self.rules = []

        keyword_format = QTextCharFormat()
        keyword_format.setForeground(QColor("#c68eeb"))

        for word in keyword.kwlist + python_functions + cpp_words:
            self.rules.append((re.compile(rf"\b{word}\b"), keyword_format))

        string_format = QTextCharFormat()
        string_format.setForeground(QColor("#9fbba7"))

        self.rules.append((re.compile(r'"[^"]*"|\'[^\']*\''), string_format))

        comment_format = QTextCharFormat()
        comment_format.setForeground(QColor("#888888"))

        self.rules.append((re.compile(r"#[^\n]*"), comment_format))

        number_format = QTextCharFormat()
        number_format.setForeground(QColor("#9eb9eb"))

        self.rules.append((re.compile(r"\b\d+(\.\d+)?\b"), number_format))

    def highlightBlock(self, text):
        for pattern, text_format in self.rules:
            for match in pattern.finditer(text):
                self.setFormat(match.start(), match.end() - match.start(), text_format)







class QwenWorker(QThread):
    response_ready = Signal(str)
    error_occurred = Signal(str)

    def __init__(self, model, messages):
        super().__init__()
        self.model = model
        self.messages = messages

    def run(self):
        try:
            response = self.model.create_chat_completion(
                self.messages,
                max_tokens=512,
                temperature=0.5
            )
            
            

            answer = response["choices"][0]["message"]["content"]
            self.response_ready.emit(answer)

        except Exception as error:
            self.error_occurred.emit(str(error))


class QwenWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Qwen Offline")
        self.resize(440, 650)

        self.current_file = None
        self.worker = None
        self.pending_messages = None

        self.messages = [
            {
                "role": "system",
                "content": "Keep responses concise and focused. Answer only what the user asks. For programming requests, provide one complete, simple, working program at a time. Avoid unnecessary explanations and multiple examples. Prefer short answers that can be generated quickly. Never intentionally leave code or sentences incomplete. You are a helpful and intelligent assistant. Answer in English and be concise unless asked for details. When a request requires a lengthy answer, divide the response into smaller parts. Never cut off a program, code example, or explanation midway. Complete one example at a time. If more information is needed, wait for Wilson to type 'continue' before providing the next part."
            }
        ]

        self.output = QTextEdit()
        #self.output.setReadOnly(True)
        #self.output.setPlaceholderText("Qwen responses appear here...")

        self.input = QTextEdit()
        self.input.setPlaceholderText("Write your message here...")
        self.input.setMaximumHeight(90)

        self.output.setStyleSheet("""
            QTextEdit {
                background-color: black;
                color: white;
                border: 1px solid #555555;
                padding: 8px;
            }
        """)

        self.input.setStyleSheet("""
            QTextEdit {
                background-color: black;
                color: white;
                border: 1px solid #555555;
                padding: 8px;
            }
        """)

        font = QFont("Hack", 15)
        font.setStyleHint(QFont.StyleHint.Monospace)

        self.output.setFont(font)
        self.input.setFont(font)
        
        #self.input.setFocus()

        layout = QVBoxLayout()
        layout.addWidget(self.output, 1)
        layout.addWidget(self.input)

        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)

        toolbar = QToolBar()
        toolbar.setMovable(False)
        toolbar.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        
        toolbar.setIconSize(QSize(32, 32))
        self.addToolBar(toolbar)

        open_action = QAction(
            self.style().standardIcon(
                QStyle.StandardPixmap.SP_DialogOpenButton
            ),
            "Open",
            self
        )
        open_action.triggered.connect(self.open_file)
        toolbar.addAction(open_action)

        save_action = QAction(
            self.style().standardIcon(
                QStyle.StandardPixmap.SP_DialogSaveButton
            ),
            "Save",
            self
        )
        save_action.triggered.connect(self.save_file)
        toolbar.addAction(save_action)

        send_action = QAction(
            self.style().standardIcon(
                QStyle.StandardPixmap.SP_ArrowForward
            ),
            "Send",
            self
        )
        send_action.triggered.connect(self.send_message)
        toolbar.addAction(send_action)

        self.send_action = send_action

        self.statusBar().showMessage("Loading Qwen...")

        try:
            self.model = Llama(
                MODEL_PATH,
                n_ctx=2048,
                n_threads=4
            )

            self.output.setPlainText(
                "Qwen loaded successfully!\n\nReady for your message."
            )

            self.statusBar().showMessage("Qwen is ready.")

        except Exception as error:
            self.model = None
            self.output.setPlainText(
                f"Model loading failed:\n\n{error}"
            )

    def open_file(self):
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Open File",
            "",
            "Text Files (*.txt);;All Files (*)"
        )

        if filename:
            try:
                with open(filename, "r", encoding="utf-8") as file:
                    self.input.setPlainText(file.read())

                self.current_file = filename

            except Exception as error:
                self.output.setPlainText(f"File error:\n{error}")

    def save_file(self):
        filename = self.current_file

        if filename is None:
            filename, _ = QFileDialog.getSaveFileName(
                self,
                "Save File",
                "message.txt",
                "Text Files (*.txt);;All Files (*)"
            )

        if filename:
            try:
                with open(filename, "w", encoding="utf-8") as file:
                    file.write(self.output.toPlainText())

                self.current_file = filename
                self.statusBar().showMessage("File saved.")

            except Exception as error:
                self.output.setPlainText(f"Save error:\n{error}")

    def send_message(self):
        #text = self.input.toPlainText().strip()
        
        text = self.input.textCursor().block().text()

        if not text:
            return

        if self.model is None:
            self.output.setPlainText("The model is not loaded.")
            return

        if self.worker and self.worker.isRunning():
            self.statusBar().showMessage("Qwen is still processing.")
            
            
            
            return

        self.pending_messages = self.messages + [
            {"role": "user", "content": text}
        ]

        #self.output.append(f"\n\nYou: {text}")
        
        cursor = self.output.textCursor()
        cursor.movePosition(QTextCursor.End)
        text_format = QTextCharFormat()
        text_format.setForeground(QColor("#94d6e0"))
        text_format.setFontWeight(QFont.Bold)
        
        cursor.insertText(f"\n\nYou: ", text_format)
        
        text_format.setForeground(QColor("#c1c1c1"))
        cursor.insertText(f"\n\n{text}", text_format)
        
        
        
        
        
        self.statusBar().showMessage("Qwen is ready is processing your message...")
        
        self.output.verticalScrollBar().setValue(
            self.output.verticalScrollBar().maximum()
        )
        #self.output.append("\n\nQwen is processing your message...")
        #self.input.clear(

        self.statusBar().showMessage("Generating response...")
        self.send_action.setEnabled(False)

        self.worker = QwenWorker(
            self.model,
            self.pending_messages.copy()
        )

        self.worker.response_ready.connect(self.show_response)
        self.worker.error_occurred.connect(self.show_error)
        self.worker.finished.connect(self.worker_finished)

        self.worker.start()

    def show_response(self, answer):
        self.messages = self.pending_messages + [
            {"role": "assistant", "content": answer}
        ]

        
        cursor = self.output.textCursor()
        cursor.movePosition(QTextCursor.End)
        text_format = QTextCharFormat()
        text_format.setForeground(QColor("orange"))
        text_format.setFontWeight(QFont.Bold)
        
        cursor.insertText(f"\n\nQwen: ", text_format)
        
        text_format.setForeground(QColor("white"))
        cursor.insertText(f"\n\n{answer}", text_format)

        self.output.verticalScrollBar().setValue(
            self.output.verticalScrollBar().maximum()
        )
        
        highlighter = PythonHighlighter(self.output.document())

    def show_error(self, error):
        self.output.append(f"\n\nQwen error:\n{error}")

    def worker_finished(self):
        self.send_action.setEnabled(True)
        self.statusBar().showMessage("Qwen is ready.")
        self.worker = None
        self.pending_messages = None

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.worker.wait()

        if self.model is not None:
            self.model.close()

        event.accept()
        
        
        


app = QApplication(sys.argv)

app.setPalette(app.style().standardPalette())

window = QwenWindow()
window.show()



sys.exit(app.exec())


