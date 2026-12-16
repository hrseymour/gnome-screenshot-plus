import importlib.util
from pathlib import Path
import os
import io
import json
from unittest.mock import patch
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('screenshot_clone', Path(__file__).resolve().parents[1] / 'screenshot-clone.py')
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class CoreTests(unittest.TestCase):
    def test_settings_defaults_and_persistence(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'config' / 'settings.json'
            settings = app.Settings(path)
            self.assertEqual(settings.values['mode'], 'area')
            self.assertFalse(settings.values['auto_ocr'])
            self.assertFalse(path.exists())
            settings.update('mode', 'window')
            settings.update('delay', 4)
            settings.update('auto_ocr', True)
            restored = app.Settings(path)
            self.assertEqual(restored.values['mode'], 'window')
            self.assertEqual(restored.values['delay'], 4)
            self.assertTrue(restored.values['auto_ocr'])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertNotIn('API_KEY', path.read_text())

    def test_cli_precedence_and_no_history(self):
        with tempfile.TemporaryDirectory() as d:
            settings = app.Settings(Path(d) / 'settings.json')
            settings.update('mode', 'window')
            settings.update('delay', 8)
            settings.update('auto_ocr', True)
            args = app.arguments(['--screen', '--delay', '0', '--no-history', '--auto-ocr', '--ocr-model', 'temporary-model'])
            prefs = app.effective_settings(settings.values, args, {'GEMINI_OCR_MODEL': 'env-model'})
            self.assertEqual(prefs['mode'], 'screen')
            self.assertEqual(prefs['delay'], 0)
            self.assertFalse(prefs['archive'])
            self.assertFalse(prefs['auto_ocr'])
            self.assertEqual(prefs['ocr_model'], 'temporary-model')
            settings.update('include_pointer', True)
            restored = app.Settings(settings.path).values
            self.assertEqual(restored['mode'], 'window')
            self.assertEqual(restored['delay'], 8)
            self.assertTrue(restored['auto_ocr'])
            self.assertTrue(restored['archive'])
            self.assertTrue(restored['include_pointer'])
            self.assertEqual(restored['ocr_model'], 'gemini-3.8-flash')
            prefs = app.effective_settings(restored, app.arguments(['--no-auto-ocr', '--no-include-pointer']), {'GEMINI_OCR_MODEL': 'env-model'})
            self.assertFalse(prefs['auto_ocr'])
            self.assertFalse(prefs['include_pointer'])
            self.assertEqual(prefs['ocr_model'], 'env-model')

    def test_invalid_settings(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'settings.json'
            path.write_text('{broken json')
            settings = app.Settings(path)
            self.assertEqual(settings.values, app.DEFAULTS)
            self.assertTrue(settings.error)
            path.write_text(json.dumps({'mode': 'wrong', 'delay': True, 'auto_ocr': 'yes', 'archive': False, 'ocr_model': 'bad/model'}))
            values = app.Settings(path).values
            self.assertEqual(values['mode'], 'area')
            self.assertEqual(values['delay'], 0)
            self.assertFalse(values['auto_ocr'])
            self.assertFalse(values['archive'])
            self.assertEqual(values['ocr_model'], 'gemini-3.8-flash')

    def test_portal_targets(self):
        self.assertIsNone(app.portal_target('area', 0))
        self.assertIsNone(app.portal_target('area', 1))
        self.assertEqual(app.portal_target('area', 5), 4)
        self.assertEqual(app.portal_target('screen', 5), 1)
        self.assertEqual(app.portal_target('window', 15), 8)

    def test_history(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'history.sqlite3'
            h = app.History(path)
            h.add('a', b'png', b'thumb', 3440, 1440)
            h.add('b', b'other', b'thumb', 640, 480, False)
            self.assertEqual(h.get('a')['state'], 'pending')
            self.assertEqual(h.get('b')['state'], 'skipped')
            h.finish('a', 'Invoice $123.45 Straße')
            self.assertEqual([x['id'] for x in h.list('STRASSE')], ['a'])
            self.assertEqual([x['id'] for x in h.list('$123.45')], ['a'])
            self.assertEqual(h.list('%'), [])
            self.assertEqual(len(h.list(limit=1)), 1)
            self.assertEqual(app.History(path).get('a')['png'], b'png')
            h.finish('b', error='missing language')
            self.assertEqual(h.get('b')['state'], 'error')
            h.delete('a')
            h.finish('a', 'late worker')
            self.assertIsNone(h.get('a'))
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_discard_removes_text_and_vector_and_late_ocr_cannot_restore(self):
        with tempfile.TemporaryDirectory() as d:
            h = app.History(Path(d) / 'history.sqlite3')
            h.add('discarded', b'png', b'thumb', 10, 10)
            h.add('keep', b'other', b'thumb', 10, 10)
            h.finish('discarded', 'discard this', embedding=[1, 0])
            h.finish('keep', 'keep this', embedding=[0, 1])
            h.delete('discarded')
            # Simulate both stages of an OCR worker finishing after discard.
            h.finish('discarded', 'late OCR')
            h.finish('discarded', 'late OCR', embedding=[1, 0])
            h.delete('discarded')  # repeated deletion is harmless
            self.assertIsNone(h.get('discarded'))
            self.assertEqual(h.list('discard'), [])
            self.assertEqual(h.list('late OCR'), [])
            self.assertEqual([r['id'] for r in h.list()], ['keep'])
            rows, count = h.semantic([1, 0])
            self.assertEqual(count, 1)
            self.assertEqual([r['id'] for r in rows], ['keep'])

    def test_capture_commands(self):
        self.assertIn('--select', app.x11_command('area', False, 'out.png'))
        self.assertIn('--hidecursor', app.x11_command('screen', False, 'out.png'))
        self.assertNotIn('--hidecursor', app.x11_command('screen', True, 'out.png'))
        self.assertIn('123', app.x11_command('window', False, 'out.png', '123'))
        with self.assertRaises(RuntimeError):
            app.x11_command('window', False, 'out.png')

    def test_native_gnome_commands(self):
        self.assertEqual(app.gnome_command('area', False, 'out.png'),
                         ['gnome-screenshot', '--area', '--file', 'out.png'])
        self.assertEqual(app.gnome_command('window', True, 'out.png'),
                         ['gnome-screenshot', '--window', '--include-pointer', '--file', 'out.png'])
        self.assertEqual(app.gnome_command('screen', False, 'out.png'),
                         ['gnome-screenshot', '--file', 'out.png'])
        self.assertNotIn('--interactive', app.gnome_command('area', True, 'out.png'))

    def test_native_capture_success_cancel_and_failure(self):
        from subprocess import CompletedProcess
        png = (Path(__file__).parent / 'fixtures' / 'ocr.png').read_bytes()
        def capture(cmd, **kwargs):
            Path(cmd[-1]).write_bytes(png)
            return CompletedProcess(cmd, 0, b'', b'')
        with patch.object(app.subprocess, 'run', side_effect=capture):
            self.assertEqual(app.native_capture_result('area', False, 'gnome-screenshot'), png)
        with patch.object(app.subprocess, 'run', return_value=CompletedProcess([], 0, b'', b'')):
            self.assertIsNone(app.native_capture_result('area', False, 'gnome-screenshot'))
        with patch.object(app.subprocess, 'run', return_value=CompletedProcess([], 1, b'', b'AccessDenied')):
            with self.assertRaises(RuntimeError):
                app.native_capture_result('area', False, 'gnome-screenshot')

    def test_environment_key_precedence(self):
        with patch.dict(os.environ, {'GEMINI_API_KEY': 'env-key', 'GOOGLE_API_KEY': 'other-key'}, clear=True), patch.object(app, 'keyring_command') as ring:
            self.assertEqual(app.resolve_api_key(), 'env-key')
            ring.assert_not_called()
        with patch.dict(os.environ, {'GOOGLE_API_KEY': 'other-key'}, clear=True):
            self.assertEqual(app.resolve_api_key(), 'other-key')

    def test_keyring_fallback_and_missing(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(app, 'keyring_command', return_value='saved-key') as ring:
            self.assertEqual(app.resolve_api_key(), 'saved-key')
            ring.assert_called_once_with('lookup')
        with patch.dict(os.environ, {}, clear=True), patch.object(app, 'keyring_command', return_value=''):
            with self.assertRaisesRegex(RuntimeError, 'No Gemini API key'):
                app.resolve_api_key()

    def test_keyring_store_uses_stdin(self):
        from subprocess import CompletedProcess
        with patch.object(app.shutil, 'which', return_value='/usr/bin/secret-tool'), patch.object(app.subprocess, 'run', return_value=CompletedProcess([], 0, b'', b'')) as run:
            app.store_api_key('test-secret')
            self.assertNotIn('test-secret', run.call_args.args[0])
            self.assertEqual(run.call_args.kwargs['input'], b'test-secret')
            self.assertEqual(run.call_args.kwargs['stderr'], app.subprocess.DEVNULL)
        with self.assertRaises(ValueError):
            app.store_api_key('invalid key')

    def test_keyring_lookup_and_clear(self):
        from subprocess import CompletedProcess
        with patch.object(app.shutil, 'which', return_value='/usr/bin/secret-tool'), patch.object(app.subprocess, 'run', return_value=CompletedProcess([], 0, b'saved-key\n', b'')) as run:
            self.assertEqual(app.keyring_command('lookup'), 'saved-key')
            app.keyring_command('clear')
            self.assertEqual(run.call_args.args[0][1], 'clear')
        with patch.object(app.shutil, 'which', return_value=None):
            with self.assertRaisesRegex(RuntimeError, 'libsecret-tools'):
                app.keyring_command('lookup')

    def test_ocr_request(self):
        png = (Path(__file__).parent / 'fixtures' / 'ocr.png').read_bytes()
        reply = {'candidates': [{'finishReason': 'STOP', 'content': {'parts': [
            {'text': 'private thought', 'thought': True}, {'text': 'Invoice $123.45'}]}}]}
        with patch.dict(os.environ, {'GEMINI_API_KEY': 'test-key'}), patch.object(app.urllib.request, 'urlopen', return_value=io.BytesIO(json.dumps(reply).encode())) as http:
            self.assertEqual(app.recognize(png), 'Invoice $123.45')
            request = http.call_args.args[0]
            self.assertTrue(request.full_url.endswith('gemini-3.8-flash:generateContent'))
            self.assertNotIn('test-key', request.full_url)
            self.assertEqual(app.base64.b64decode(json.loads(request.data)['contents'][0]['parts'][0]['inlineData']['data']), png)

    def test_ocr_failure(self):
        with self.assertRaises(RuntimeError):
            app.recognize(b'not an image')
        with patch.object(app, 'gemini_request', return_value={'candidates': [{'finishReason': 'MAX_TOKENS'}]}):
            with self.assertRaises(RuntimeError):
                app.recognize(b'\x89PNG\r\n\x1a\n')

    def test_empty_ocr(self):
        with patch.object(app, 'gemini_request', return_value={'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': '[NO TEXT]'}]}}]}):
            self.assertEqual(app.recognize(b'\x89PNG\r\n\x1a\n'), '')

    def test_embedding_request(self):
        with patch.object(app, 'gemini_request', return_value={'embedding': {'values': [3, 4]}}) as req:
            self.assertEqual(app.embed('car', query=True), [0.6, 0.8])
            self.assertEqual(req.call_args.args[0], 'gemini-embedding-2')
            self.assertEqual(req.call_args.args[2]['content']['parts'][0]['text'], 'task: search result | query: car')

    def test_semantic_ranking(self):
        with tempfile.TemporaryDirectory() as d:
            h = app.History(Path(d) / 'history.sqlite3')
            for ident in ['a', 'b', 'c']:
                h.add(ident, b'png', b'thumb', 10, 10)
            h.finish('a', 'automobile', embedding=[1, 0])
            h.finish('b', 'dinner', embedding=[0, 1])
            h.finish('c', 'not indexed')
            rows, count = h.semantic([1, 0.1])
            self.assertEqual(count, 2)
            self.assertEqual([r['id'] for r in rows], ['a', 'b'])
            h.delete('a')
            self.assertEqual(h.semantic([1, 0.1])[1], 1)

if __name__ == '__main__':
    unittest.main()
