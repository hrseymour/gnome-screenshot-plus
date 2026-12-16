"""Exercise the GTK controller's credential flow without requiring a display."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from test_core import app


def controller_class():
    # The controller is nested in main() so importing core functions stays
    # independent of GTK. Execute the actual controller methods with test doubles.
    source = Path(app.__file__).read_text()
    tree = ast.parse(source)
    cls = next(node for node in ast.walk(tree)
               if isinstance(node, ast.ClassDef) and node.name == 'ScreenshotApp')
    namespace = dict(vars(app))
    namespace['Gtk'] = SimpleNamespace(ResponseType=SimpleNamespace(OK=-5))
    exec(compile(ast.Module(body=[cls], type_ignores=[]), app.__file__, 'exec'), namespace)
    return namespace['ScreenshotApp']


class CredentialFlowTests(unittest.TestCase):
    def setUp(self):
        cls = controller_class()
        self.ui = cls.__new__(cls)
        self.ui.window = Mock()
        self.ui.credentials_busy = True
        self.ui.manage_api_key = Mock()
        self.ui.save_setting = Mock()
        self.ui.ocr_model = 'gemini-3.8-flash'
        self.ui.suppress_auto_toggle = False

    def test_existing_credential_resumes_without_dialog(self):
        ready, cancel = Mock(), Mock()
        self.ui.credentials_checked(True, 'available', ready, cancel, False)
        ready.assert_called_once_with()
        self.ui.manage_api_key.assert_not_called()
        self.assertFalse(self.ui.credentials_busy)
        self.ui.window.set_sensitive.assert_called_once_with(True)

    def test_missing_credential_opens_dialog(self):
        ready, cancel = Mock(), Mock()
        self.ui.credentials_checked(False, 'missing', ready, cancel, False)
        self.ui.manage_api_key.assert_called_once_with(False, 'missing', ready, cancel)
        ready.assert_not_called()
        self.assertTrue(self.ui.credentials_busy)

    def test_header_settings_open_even_with_key(self):
        self.ui.credentials_checked(True, 'available', None, None, True)
        self.ui.manage_api_key.assert_called_once_with(True, 'available', None, None)

    def test_saved_key_resumes_requested_action(self):
        ready, cancel = Mock(), Mock()
        self.ui.keyring_result(-5, 'gemini-custom', '', ready, cancel)
        ready.assert_called_once_with()
        cancel.assert_not_called()
        self.ui.save_setting.assert_called_once_with('ocr_model', 'gemini-custom')
        self.assertFalse(self.ui.credentials_busy)

    def test_removal_does_not_resume(self):
        ready, cancel = Mock(), Mock()
        self.ui.keyring_result(1, 'gemini-custom', '', ready, cancel)
        ready.assert_not_called()
        cancel.assert_called_once_with()
        self.ui.save_setting.assert_not_called()

    def test_cancel_enabling_auto_ocr_reverts_checkbox(self):
        button = Mock()
        button.get_active.return_value = True
        self.ui.check_credentials = Mock()
        self.ui.auto_ocr_changed(button)
        ready, cancel = self.ui.check_credentials.call_args.args
        cancel()
        button.set_active.assert_called_once_with(False)
        self.ui.save_setting.assert_not_called()
        self.assertFalse(self.ui.suppress_auto_toggle)

    def test_confirm_auto_ocr_persists(self):
        button = Mock()
        button.get_active.return_value = True
        self.ui.check_credentials = Mock()
        self.ui.auto_ocr_changed(button)
        ready, _ = self.ui.check_credentials.call_args.args
        ready()
        self.ui.save_setting.assert_called_once_with('auto_ocr', True)

    def test_ocr_and_semantic_gate_before_network(self):
        self.ui.check_credentials = Mock()
        self.ui.current_id = 'capture'
        self.ui.ocr_jobs = set()
        self.ui.extract_text()
        self.ui.check_credentials.assert_called_once()
        self.assertEqual(self.ui.ocr_jobs, set())
        self.ui.check_credentials.reset_mock()
        self.ui.search = Mock()
        self.ui.search.get_text.return_value = 'invoice'
        self.ui.history = Mock()
        self.ui.begin_semantic_search = Mock()
        self.ui.semantic_search()
        self.ui.begin_semantic_search.assert_not_called()
        self.ui.check_credentials.call_args.args[0]()
        self.ui.begin_semantic_search.assert_called_once_with('invoice')

    def test_credential_status_never_returns_key(self):
        with patch.dict(app.os.environ, {'GEMINI_API_KEY': 'secret-test-token'}, clear=True):
            available, msg = app.credential_status()
            self.assertTrue(available)
            self.assertNotIn('secret-test-token', msg)
        with patch.dict(app.os.environ, {}, clear=True), patch.object(app, 'keyring_command', return_value=''):
            self.assertFalse(app.credential_status()[0])


if __name__ == '__main__':
    unittest.main()
