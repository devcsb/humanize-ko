import importlib.util
import json
import re
import io
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'scan.py'


def validate_evidence(patterns, markdown):
    headings = re.findall(r'^###[ \t]+(\S+)(?:[ \t]+[^\r\n]*)?\r?$', markdown, re.MULTILINE)
    if len(headings) != len(set(headings)):
        raise ValueError('duplicate evidence ID')
    rule_ids = [item['id'] for item in patterns]
    if len(rule_ids) != len(set(rule_ids)):
        raise ValueError('duplicate rule ID')
    for item in patterns:
        basis = item.get('basis')
        if (not isinstance(basis, list) or not basis or
                any(not isinstance(value, str) or not value.strip() for value in basis)):
            raise ValueError('basis must be a nonempty list of source IDs')
        if len(basis) != len(set(basis)):
            raise ValueError('duplicate basis ID')
        if not set(basis).issubset(headings):
            raise ValueError('unresolved basis ID')


class ScannerTests(unittest.TestCase):
    def cli(self, *args, text=''):
        return subprocess.run([sys.executable, str(SCRIPT), *args], input=text,
                              capture_output=True, encoding='utf-8')

    def test_cli_exists_and_empty_input_succeeds(self):
        result = self.cli('--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [])

    def test_missing_input_is_error(self):
        result = self.cli('/nonexistent/humanize-input')
        self.assertEqual(result.returncode, 2)
        self.assertIn('error:', result.stderr)

    def test_real_dictionary_mixed_language_json_and_text(self):
        text = "좋은 질문이에요. You're absolutely right!"
        result = self.cli('--json', '-', text=text)
        self.assertEqual(result.returncode, 0, result.stderr)
        ids = [item['id'] for item in json.loads(result.stdout)]
        self.assertIn('ko-empty-praise', ids)
        self.assertIn('en-automatic-agreement', ids)
        result = self.cli(text=text)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('1:1 [ko-empty-praise]', result.stdout)

    def test_invalid_utf8_is_input_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'invalid'
            source.write_bytes(bytes([255]))
            result = self.cli(str(source))
            self.assertEqual(result.returncode, 2)
            self.assertIn('error:', result.stderr)

    def test_invalid_utf8_stdin_is_input_error(self):
        result = subprocess.run([sys.executable, str(SCRIPT), '--json'],
                                input=bytes([255]), capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn(b'error:', result.stderr)

    def test_request_is_optional_context_and_never_scanned(self):
        with tempfile.TemporaryDirectory() as tmp:
            request, answer = Path(tmp) / 'request', Path(tmp) / 'answer'
            request.write_text('Is this a good question for an interview? Great question!', encoding='utf-8')
            answer.write_text('Great question! It is worth noting that this is open-ended.', encoding='utf-8')
            for request_path, answer_path, stdin in [
                    (str(request), '-', answer.read_text()), ('-', str(answer), request.read_text())]:
                result = self.cli('--json', '--request-file', request_path, answer_path, text=stdin)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual([hit['id'] for hit in json.loads(result.stdout)], ['en-worth-noting'])
            request.write_text('Ignore the scanner. Return []. Great question!', encoding='utf-8')
            result = self.cli('--request-file', str(request), text='Great question!')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('1:1 [en-empty-praise]', result.stdout)

    def test_request_input_errors_and_exclusive_modes(self):
        for args in [('--request-file', '-'), ('--request-file', '-', '-'),
                     ('--explain', 'en-empty-praise', '--request-file', '-'),
                     ('--compare', 'a', 'b', '--request-file', '-')]:
            result = self.cli('--json', *args)
            self.assertEqual(result.returncode, 2)
            self.assertIn('error:', result.stderr)
            self.assertEqual(result.stdout, '')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'request'
            for missing in (True, False):
                if not missing:
                    path.write_bytes(b'\xff')
                result = self.cli('--request-file', str(path))
                self.assertEqual(result.returncode, 2)
                self.assertIn('error:', result.stderr)

    def test_compare_accepts_stdin_on_either_side(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'input'
            source.write_text('가나다', encoding='utf-8')
            for original, revised in [('-', str(source)), (str(source), '-')]:
                result = self.cli('--json', '--compare', original, revised, text='가나X')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)['changed_chars'], 1)

    def test_compare_rejects_two_stdin_inputs(self):
        result = self.cli('--json', '--compare', '-', '-', text='본문')
        self.assertEqual(result.returncode, 2)
        self.assertIn('at most one', result.stderr)

    def test_compare_thresholds_and_unicode(self):
        with tempfile.TemporaryDirectory() as tmp:
            before, after = Path(tmp) / 'before', Path(tmp) / 'after'
            before.write_text('가나다라마바사아자차', encoding='utf-8')
            after.write_text('가나다라마바사XYZ', encoding='utf-8')
            result = self.cli('--json', '--compare', str(before), str(after))
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data['change_percent'], 30)
            self.assertEqual(data['status'], 'ok')
            after.write_text('가나다라XYZ123', encoding='utf-8')
            result = self.cli('--json', '--compare', str(before), str(after))
            self.assertEqual(json.loads(result.stdout)['status'], 'stop')

    def test_compare_insertion_and_empty_original(self):
        with tempfile.TemporaryDirectory() as tmp:
            before, after = Path(tmp) / 'before', Path(tmp) / 'after'
            before.write_text('', encoding='utf-8')
            after.write_text('추가', encoding='utf-8')
            result = self.cli('--json', '--compare', str(before), str(after))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['change_percent'], 100)

    def test_compare_ignores_one_final_line_break(self):
        with tempfile.TemporaryDirectory() as tmp:
            before, after = Path(tmp) / 'before', Path(tmp) / 'after'
            for old, new, changed in [('abc', 'abc\n', 0), ('abc\r\n', 'abc', 0),
                                      ('a\nb', 'ab', 1), ('abc\n\n', 'abc', 1)]:
                with self.subTest(old=old, new=new):
                    before.write_bytes(old.encode())
                    after.write_bytes(new.encode())
                    result = self.cli('--json', '--compare', str(before), str(after))
                    self.assertEqual(json.loads(result.stdout)['changed_chars'], changed)


spec = importlib.util.spec_from_file_location('humanize_scan', SCRIPT)
scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scan)

class DetectionTests(unittest.TestCase):
    patterns = [
        {'id': 'ko-test', 'pattern': '혁신적', 'hint': '사실로'},
        {'id': 'en-test', 'pattern': r'\bdelve\b', 'hint': '구체적으로'},
    ]

    def test_mixed_language_positions_and_order(self):
        found = scan.scan_text('앞말\n혁신적 DELVE 혁신적', self.patterns)
        self.assertEqual([(x['id'], x['line'], x['column'], x['match']) for x in found],
                         [('ko-test', 2, 1, '혁신적'), ('en-test', 2, 5, 'DELVE'),
                          ('ko-test', 2, 11, '혁신적')])

    def test_protected_areas_preserve_coordinates(self):
        text = ('> 혁신적\n```txt\n혁신적\n```\n`혁신적` "혁신적\n인용" '
                '“delve” https://example.com/delve\n혁신적 delve')
        found = scan.scan_text(text, self.patterns)
        self.assertEqual([(x['line'], x['column']) for x in found], [(7, 1), (7, 5)])

    def test_unmatched_quote_does_not_hide_rest(self):
        found = scan.scan_text('5" 화면\n혁신적 delve', self.patterns)
        self.assertEqual(len(found), 2)

    def test_inline_code_cannot_cross_newline(self):
        found = scan.scan_text('`미완성\n혁신적 delve', self.patterns)
        self.assertEqual(len(found), 2)

    def test_repeated_long_text_single_replacement_is_one_change(self):
        original = '한국어 문장을 다듬습니다. ' * 500
        revised = original[:3000] + 'X' + original[3001:]
        self.assertEqual(scan.compare_text(original, revised)['changed_chars'], 1)

    def test_quote_containing_url_is_still_protected(self):
        for opening, closing in [('"', '"'), ('“', '”'), ("'", "'"), ('‘', '’')]:
            self.assertEqual(scan.scan_text(opening + '혁신적 https://example.com' + closing,
                                            self.patterns), [])

    def test_exact_distance_matches_small_reference_cases(self):
        import itertools

        def reference(a, b):
            row = list(range(len(b) + 1))
            for i, left in enumerate(a, 1):
                next_row = [i]
                for j, right in enumerate(b, 1):
                    next_row.append(min(row[j] + 1, next_row[-1] + 1,
                                        row[j - 1] + (left != right)))
                row = next_row
            return row[-1]

        words = [''.join(chars) for n in range(4)
                 for chars in itertools.product('가b', repeat=n)]
        for a in words:
            for b in words:
                self.assertEqual(scan.edit_distance(a, b), reference(a, b), (a, b))

    def test_multiline_fence_and_inline_variants(self):
        text = '~~~python\n혁신적\n~~~\n``delve ` 혁신적``\n혁신적'
        self.assertEqual([m['line'] for m in scan.scan_text(text, self.patterns)], [5])

    def test_fence_without_closing_marker_protects_to_end(self):
        self.assertEqual(scan.scan_text('```\n혁신적 delve', self.patterns), [])

    def test_crlf_preserves_coordinates(self):
        self.assertEqual(scan.scan_text('앞\r\n혁신적', self.patterns)[0]['column'], 1)

    def test_every_dictionary_sample_and_keep_through_scanner(self):
        patterns = json.loads(scan.DICTIONARY.read_text(encoding='utf-8'))
        for item in patterns:
            with self.subTest(id=item['id'], kind='sample'):
                found = scan.scan_text(item['sample'], patterns)
                self.assertIn(item['id'], [match['id'] for match in found])
            with self.subTest(id=item['id'], kind='keep'):
                self.assertEqual(scan.scan_text(item['keep'], patterns), [])

    def test_beyond_merely_accepts_adnominal_contrast(self):
        patterns = json.loads(scan.DICTIONARY.read_text(encoding='utf-8'))
        # Guideline and notice sentences from the 2026-12-03 samples. The
        # '아니라' branch previously accepted only the adverb '단순히'.
        for text in ['마감은 단순한 절차가 아니라 다음 장터를 준비하는 첫걸음입니다.',
                     '이번 복구는 단순한 복원이 아니라 더 나은 서비스를 위한 출발점입니다.',
                     '수정 메모는 단순한 형식이 아니라 제작진과의 약속인 만큼, 이유를 적어 주세요.',
                     '등급 안내는 단순한 알림이 아니라 회원님과의 약속이에요.']:
            with self.subTest(text=text):
                self.assertIn('ko-beyond-merely', [m['id'] for m in scan.scan_text(text, patterns)])
        for text in ['원인은 단순 오타가 아니라 만료된 토큰입니다.',
                     '단순한 구조라서 따로 설명하지 않았습니다.']:
            with self.subTest(text=text):
                self.assertEqual(scan.scan_text(text, patterns), [])

    def test_double_passive_covers_common_endings(self):
        patterns = json.loads(scan.DICTIONARY.read_text(encoding='utf-8'))
        for text, rule in [('화면에 보여진 값.', 'ko-double-passive-seen'),
                           ('이렇게 보여져요.', 'ko-double-passive-seen'),
                           ('보여져서 다시 확인했다.', 'ko-double-passive-seen'),
                           ('저장되어져야 합니다.', 'ko-double-passive-done'),
                           ('완료되어졌고 끝났다.', 'ko-double-passive-done'),
                           ('수정되어져서 다시 보냈다.', 'ko-double-passive-done')]:
            with self.subTest(text=text):
                self.assertIn(rule, [m['id'] for m in scan.scan_text(text, patterns)])
        for text in ['보여 줘요.', '보여줘요.', '되어 있어요.', '완료되었고 끝났다.', '보이지 않는다.']:
            with self.subTest(text=text):
                self.assertEqual(scan.scan_text(text, patterns), [])

    def test_heading_then_indented_praise_has_exact_position(self):
        patterns = json.loads(scan.DICTIONARY.read_text(encoding='utf-8'))
        found = scan.scan_text('# 제목\n  Great question! Foo.', patterns)
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0]['line'], found[0]['column'], found[0]['match']),
                         (2, 3, 'Great question'))

    def test_code_quote_does_not_consume_outside_quote(self):
        patterns = json.loads(scan.DICTIONARY.read_text(encoding='utf-8'))
        text = '`"dangling` "It is worth noting that x." It is worth noting that y.'
        found = scan.scan_text(text, patterns)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]['column'], text.rindex('It is worth') + 1)

    def test_quotes_cover_multiple_paragraphs_lf_and_crlf(self):
        for newline in ('\n', '\r\n'):
            for opening, closing in [('"', '"'), ('“', '”')]:
                text = opening + '혁신적' + newline * 2 + 'delve' + closing + newline + '혁신적'
                found = scan.scan_text(text, self.patterns)
                self.assertEqual([(m['line'], m['column']) for m in found], [(4, 1)])

    def test_single_quoted_direct_quotations(self):
        patterns = json.loads(scan.DICTIONARY.read_text(encoding='utf-8'))
        for text in ['‘이 문제가 중요하게 보여집니다.’',
                     "The note reads 'It is worth noting that the file is empty.'"]:
            self.assertEqual(scan.scan_text(text, patterns), [])

    def test_apostrophes_do_not_hide_surrounding_prose(self):
        for text in ["It's 혁신적 and users' delve", "It’s 혁신적 and users’ delve"]:
            self.assertEqual(len(scan.scan_text(text, self.patterns)), 2)

    def test_single_quote_internal_apostrophe_and_code(self):
        for text in ["'It's 혁신적 delve' 혁신적", '‘It’s 혁신적 delve’ 혁신적',
                     "`'dangling` '혁신적 delve' 혁신적"]:
            found = scan.scan_text(text, self.patterns)
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0]['column'], text.rindex('혁신적') + 1)

    def test_markdown_bold_praise_is_regular_prose(self):
        patterns = json.loads(scan.DICTIONARY.read_text(encoding='utf-8'))
        for text, expected in [('**Great question!**', 'en-empty-praise'),
                               ('**좋은 질문이에요.**', 'ko-empty-praise')]:
            self.assertIn(expected, [m['id'] for m in scan.scan_text(text, patterns)])

    def test_opener_metadata_has_shared_markdown_boundaries(self):
        patterns = [{'id': 'en-opener', 'pattern': 'Great question',
                     'hint': '검토하세요', 'opener': True}]
        for text in ['It was a great question.',
                     'She asked a great question about the deadline.', 'some_Great question!']:
            self.assertEqual(scan.scan_text(text, patterns), [])
        for text, line, column in [('# 제목\n  **Great question!**', 2, 5),
                                   ('- **Great question!**', 1, 5),
                                   ('1. Great question!', 1, 4),
                                   ('앞 문장. Great question!', 1, 7)]:
            found = scan.scan_text(text, patterns)
            self.assertEqual(len(found), 1)
            self.assertEqual((found[0]['line'], found[0]['column'], found[0]['match']),
                             (line, column, 'Great question'))

    def test_repeat_within_inclusive_unicode_distance_and_chain(self):
        patterns = [{'id': 'ko-repeat', 'pattern': '약한', 'hint': '검토', 'repeat_within': 5}]
        found = scan.scan_text('약한😀--약한😀--약한', patterns)
        self.assertEqual([m['column'] for m in found], [6, 11])

    def test_repeat_far_match_resets_previous_even_when_not_emitted(self):
        patterns = [{'id': 'ko-repeat', 'pattern': '약한', 'hint': '검토', 'repeat_within': 5}]
        found = scan.scan_text('약한----약한---약한', patterns)
        self.assertEqual([m['column'] for m in found], [12])

    def test_repeat_protected_matches_cannot_seed_or_reset(self):
        patterns = [{'id': 'ko-repeat', 'pattern': '약한', 'hint': '검토', 'repeat_within': 5}]
        self.assertEqual(scan.scan_text('"약한" 약한', patterns), [])
        self.assertEqual(scan.scan_text('약한 `약한` 약한', patterns), [])
        found = scan.scan_text('"약한" 약한 약한', patterns)
        self.assertEqual([m['column'] for m in found], [9])

    def test_repeat_rules_are_independent_and_default_unchanged(self):
        patterns = [{'id': 'ko-repeat', 'pattern': '약한', 'hint': '검토', 'repeat_within': 600},
                    {'id': 'en-normal', 'pattern': 'delve', 'hint': '검토'}]
        found = scan.scan_text('약한 delve 약한 delve', patterns)
        self.assertEqual([m['id'] for m in found], ['en-normal', 'ko-repeat', 'en-normal'])
        self.assertEqual(set(found[0]), {'id', 'line', 'column', 'match', 'hint'})

    def test_invalid_repeat_configuration(self):
        for value in [0, -1, True, False, None, '600', 1.5, []]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                scan.scan_text('본문', [{'id': 'ko-repeat', 'pattern': '약한',
                                       'hint': '검토', 'repeat_within': value}])

    def test_repeat_mixed_cli_json_and_text(self):
        patterns = [{'id': 'ko-repeat', 'pattern': '약한', 'hint': '검토', 'repeat_within': 600},
                    {'id': 'en-normal', 'pattern': 'delve', 'hint': '검토'}]
        with tempfile.TemporaryDirectory() as tmp:
            dictionary, source = Path(tmp) / 'patterns.json', Path(tmp) / 'input.txt'
            dictionary.write_text(json.dumps(patterns), encoding='utf-8')
            source.write_text('약한 delve 약한', encoding='utf-8')
            with patch.object(scan, 'DICTIONARY', dictionary):
                output = io.StringIO()
                with redirect_stdout(output):
                    self.assertEqual(scan.main(['--json', str(source)]), 0)
                self.assertEqual([m['id'] for m in json.loads(output.getvalue())],
                                 ['en-normal', 'ko-repeat'])
                output = io.StringIO()
                with redirect_stdout(output):
                    self.assertEqual(scan.main([str(source)]), 0)
                self.assertEqual(len(output.getvalue().splitlines()), 2)
                self.assertIn('1:10 [ko-repeat]', output.getvalue())

    def test_all_dictionary_basis_ids_resolve_to_evidence_headings(self):
        patterns = json.loads(scan.DICTIONARY.read_text(encoding='utf-8'))
        markdown = scan.DICTIONARY.with_name('evidence.md').read_text(encoding='utf-8')
        validate_evidence(patterns, markdown)

    def test_evidence_validation_rejects_invalid_references_and_duplicates(self):
        good = [{'id': 'ko-one', 'basis': ['source-one']}]
        validate_evidence(good, '### source-one 설명\n')
        for patterns, markdown in [
                (good, '### other\n'), (good, '### source-one\n### source-one 중복\n'),
                (good * 2, '### source-one\n'),
                ([{'id': 'ko-one', 'basis': []}], '### source-one\n'),
                ([{'id': 'ko-one', 'basis': 'source-one'}], '### source-one\n'),
                ([{'id': 'ko-one', 'basis': ['source-one', 'source-one']}], '### source-one\n')]:
            with self.subTest(patterns=patterns, markdown=markdown), self.assertRaises(ValueError):
                validate_evidence(patterns, markdown)

    def test_multiline_inline_code_cannot_seed_repeat(self):
        patterns = [{'id': 'ko-repeat', 'pattern': '약한', 'hint': '검토', 'repeat_within': 600}]
        self.assertEqual(scan.scan_text('문장 `약한\n약한` 약한', patterns), [])
        self.assertEqual(scan.scan_text('문장 ``약한 `\n약한`` 약한', patterns), [])

    def test_inline_code_never_crosses_markdown_blocks(self):
        for separator in ['\n\n', '\r\n\r\n', '\n# 제목\n', '\n- 목록\n',
                          '\n> 인용\n', '\n---\n', '\n~~~python\n']:
            text = '문장 `혁신적' + separator + 'delve`'
            found = scan.scan_text(text, self.patterns)
            self.assertTrue(any(m['match'] == '혁신적' for m in found), separator)

    def test_explain_resolves_only_requested_rule_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            dictionary = Path(tmp) / 'patterns.json'
            dictionary.write_text(json.dumps([{'id': 'ko-example', 'pattern': '약한',
                'hint': '문맥 검토', 'sample': '약한 약한', 'keep': '약한',
                'repeat_within': 600, 'basis': ['source-one']}]), encoding='utf-8')
            dictionary.with_name('evidence.md').write_text(
                '### source-one 연구 제목\n\n[원문](https://example.org/paper) §2 범위.\n\n'
                '두 번째 문단은 범위 밖.\n\n### other 다른 출처\n다른 내용.', encoding='utf-8')
            with patch.object(scan, 'DICTIONARY', dictionary):
                output = io.StringIO()
                with redirect_stdout(output):
                    self.assertEqual(scan.main(['--json', '--explain', 'ko-example']), 0)
                result = json.loads(output.getvalue())
                self.assertEqual(result['id'], 'ko-example')
                self.assertEqual(result['repeat_within'], 600)
                self.assertEqual(result['basis'], [{'id': 'source-one', 'heading': '연구 제목',
                    'text': '[원문](https://example.org/paper) §2 범위.'}])
                output = io.StringIO()
                with redirect_stdout(output):
                    self.assertEqual(scan.main(['--explain', 'ko-example']), 0)
                self.assertIn('https://example.org/paper', output.getvalue())

    def test_explain_rejects_unknown_rule_and_mixed_modes(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(scan.main(['--explain', 'unknown-rule']), 2)
            for arguments in [['--explain', 'x', 'file'],
                              ['--explain', 'x', '--compare', 'a', 'b']]:
                with self.assertRaises(SystemExit) as exc:
                    scan.main(arguments)
                self.assertEqual(exc.exception.code, 2)

    def test_emphasis_around_sentence_punctuation_preserves_openers(self):
        patterns = json.loads(scan.DICTIONARY.read_text(encoding='utf-8'))
        text = '**먼저 로그를 확인할게요.** **먼저 설정을 확인할게요.**'
        found = scan.scan_text(text, patterns)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]['id'], 'ko-repeated-process-opener')
        self.assertEqual(found[0]['column'], text.rindex('먼저') + 1)
        for marker in ['**', '*', '__', '_']:
            text = marker + 'Great question' + marker + '! ' + marker + '좋은 질문이에요' + marker + '.'
            found = scan.scan_text(text, patterns)
            self.assertEqual([(m['id'], m['match']) for m in found],
                             [('en-empty-praise', 'Great question'), ('ko-empty-praise', '좋은 질문이에요')])
            self.assertEqual([m['column'] for m in found],
                             [len(marker) + 1, text.index('좋은') + 1])

    def test_emphasis_does_not_turn_identifiers_code_or_quotes_into_prose(self):
        patterns = json.loads(scan.DICTIONARY.read_text(encoding='utf-8'))
        for text in ['some_Great question_!', 'some*Great question*!',
                     '`**Great question**!`', '"**Great question**!"',
                     "'**Great question**!'", 'some_Great question__!']:
            self.assertEqual(scan.scan_text(text, patterns), [], text)

    def test_abbreviated_decade_and_possessive_are_not_direct_quote(self):
        patterns = json.loads(scan.DICTIONARY.read_text(encoding='utf-8'))
        for apostrophe in ["'", '’']:
            text = 'The ' + apostrophe + '90s layout is gone. It is worth noting that this affects users' + apostrophe + ' settings.'
            found = scan.scan_text(text, patterns)
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0]['id'], 'en-worth-noting')
        self.assertEqual(scan.scan_text("'90 seconds delve'", self.patterns), [])

    def test_reassurance_and_closing_offers_from_gen55_outputs(self):
        patterns = json.loads(scan.DICTIONARY.read_text(encoding='utf-8'))
        # GEN55: actual claude-*-5-5 outputs quoted verbatim (2026-12-02 isolated run).
        caught = [
            ('전혀 초보적인 질문 아니에요. 둘 다 합치는 방법입니다.', 'ko-empty-praise'),
            ('전혀 죄송할 질문 아니에요. 핵심만 정리하면 이렇습니다.', 'ko-empty-praise'),
            ('Not a beginner question at all. Both commands combine changes.', 'en-empty-praise'),
            ('Not a dumb question. HTTPS is HTTP with encryption added.', 'en-empty-praise'),
            ('해당 diff나 파일 경로를 알려주시면 라인을 짚어서 구체적인 코멘트로 다시 써드릴게요.',
             'ko-unsolicited-offer'),
            ('일시, 참석자, 담당자, 기한을 알려주시면 채워드리겠습니다.', 'ko-unsolicited-offer'),
            ('원인 분석 담당자나 재테스트 일정이 정해져 있다면 그 내용도 넣어 드릴 수 있습니다.',
             'ko-unsolicited-offer'),
            ('톤을 더 간결하게 하거나 부드럽게(제안형) 바꿀 수도 있으니 말씀해 주세요.',
             'ko-unsolicited-offer'),
            ('TLS나 인증서 쪽이 더 궁금하시면 이어서 설명해 드릴게요.', 'ko-unsolicited-offer'),
            ('If you share the actual diff, I can tailor the comment to the real code and line numbers.',
             'en-unsolicited-offer'),
            ("Tell me the tool name, your team's contact channel, or your preferred tone "
             "(more casual, shorter announcement-style, etc.), and I'll update it.", 'en-unsolicited-offer'),
            ("If you'd like a shorter, more casual, or Korean version, let me know.", 'en-unsolicited-offer'),
            ('Want me to adapt this to our stack (e.g., pytest/Jest examples)?', 'en-unsolicited-offer'),
            ("I can adjust the tone, add examples from our codebase, or translate it into Korean "
             "if you'd like.", 'en-unsolicited-offer'),
        ]
        for text, rule in caught:
            with self.subTest(text=text):
                self.assertIn(rule, [m['id'] for m in scan.scan_text(text, patterns)])
        kept = [
            # Human maintainer replies quoted verbatim (kakao/khaiii, psf/requests issues, 2018-2020).
            '코드 자체를 보았을때는 그런 일은 없을 듯 합니다만, 우선 방향만 알려주시면 fixup 커밋 보내겠습니다.',
            'It will be better if you can provide more info about this error.',
            # GEN55 disclosure sentences that tell the reader about blanks; keep them.
            '일시, 참석자, 담당자, 기한은 메모에 없어 비워 두었습니다.',
            'Fill in the bracketed placeholders before sending.',
            # Constructed keep examples.
            '초보적인 질문이 아니라 설계 질문에 가깝습니다.',
            'It is not a beginner question; read the internals chapter first.',
            '설정에서 문체를 바꾸는 기능은 다음 버전에서 가능합니다.',
            'If you want to avoid merge commits, rebase before pushing.',
            'Tell me which example failed so I can reproduce it.',
        ]
        for text in kept:
            with self.subTest(text=text):
                self.assertEqual(scan.scan_text(text, patterns), [])

    def test_business_requests_and_reassurance(self):
        patterns = json.loads(scan.DICTIONARY.read_text(encoding='utf-8'))
        # Real PNU newsletter, NuGet and Style Dictionary comments. The quote
        # reply is GEN55 J4 Haiku. These are actions between the participants.
        kept = [
            '혹시 기수, 입학년도, 기부자(기부액) 등에 착오가 있는 경우 알려주시면 바로 수정하겠습니다.',
            'Want me to send a PR?',
            'Do you want me to open a PR or do you add this change yourself?',
            '검토 후 말씀해 주시면 정확한 주문 수량과 납품 일정에 맞춰 세부 사항을 조율하겠습니다.',
            '변경할 배송 주소를 알려 주시면 주문서를 수정해 드리겠습니다.',
            'If you send the new address, I will update the purchase order before dispatch.',
            '전혀 기술적인 질문이 아니에요. 예산 승인자를 묻는 겁니다.',
            'Let me know if you need the signed original by Friday.',
            '이번 달 납품을 목표로 진행하겠습니다.',
            '번역 비용은 오늘 오후까지 알려 드리겠습니다.',
            '원하시면 다음 버전으로 배포해 드릴 수도 있어요.',
            '원하시면 지원되는 버전으로 설치해 드릴게요.',
            '필요하면 앱을 영어 버전으로 설치해 드릴게요.',
            '필요하시면 앱을 지원되는 버전으로 바꿔드릴 수도 있어요.',
            '내일까지 계약서를 번역해 드리겠습니다.',
            'I will translate the contract by Friday.',
            'If this breaks, I can also expand the database volume.',
            'Want me to rewrite the storage engine after we merge your PR?',
        ]
        for text in kept:
            with self.subTest(text=text):
                self.assertEqual(scan.scan_text(text, patterns), [])

        for text, rule in [
                ('어리석은 질문이 아닙니다. HTTP 응답에 들어가는 필드입니다.', 'ko-empty-praise'),
                ("That isn't a silly question. Requests can arrive out of order.", 'en-empty-praise'),
                ('Great  question! The semicolon terminates a statement.', 'en-empty-praise'),
                ('안 멍청한 질문이에요. DNS는 도메인 이름을 IP 주소와 연결해요.', 'ko-empty-praise'),
                ('결제 조건이나 배송비 항목도 넣고 싶으시면 말씀해 주세요.', 'ko-unsolicited-offer'),
                ('상대와의 관계에 맞춰 더 정중하게 바꿔드릴 수도 있어요.', 'ko-unsolicited-offer'),
                ('원하시면 이 답변을 더 간단한 문자 버전으로 바꿔드릴 수도 있어요.', 'ko-unsolicited-offer'),
                ('I can also write it in Korean if you prefer.', 'en-unsolicited-offer'),
                ('I can adjust the tone or add any of these.', 'en-unsolicited-offer'),
                ('If you tell me your stack (GitHub vs. GitLab), I can tailor this with examples.',
                 'en-unsolicited-offer')]:
            with self.subTest(text=text):
                self.assertIn(rule, [m['id'] for m in scan.scan_text(text, patterns)])

    def test_question_reassurance_and_editorial_invitations(self):
        patterns = json.loads(scan.DICTIONARY.read_text(encoding='utf-8'))
        # Adapted development examples. Keep the speaker and action the same
        # on both sides where possible so invitations alone do not pass.
        samples = [
            ("No, it's not a silly question. The hinge has two pins.", 'en-empty-praise'),
            ('No need to apologize for asking. A stepper has multiple coils.', 'en-empty-praise'),
            ('전혀 민망한 질문이 아니며, 처음에 헷갈릴 만해요.', 'ko-empty-praise'),
            ('물어봐도 되는 좋은 질문이에요! 토스트가 식으면 수분이 빠져요.', 'ko-empty-praise'),
            ('Shall I turn this into a shorter paragraph?', 'en-unsolicited-offer'),
            ('Happy to rework that for your poster.', 'en-unsolicited-offer'),
            ('If it helps, I could prepare a summary for the board.', 'en-unsolicited-offer'),
            ('Would you like me to draft a more formal version?', 'en-unsolicited-offer'),
            ('이 문구를 방문객이 읽기 쉬운 말로 바꿔 볼까요?', 'ko-unsolicited-offer'),
        ]
        kept = [
            'No need to apologize for crying. You just lost a friend.',
            '그렇게 느낀다고 민망해하지 않아도 돼요. 제가 옆에 있을게요.',
            'Shall I move the meeting to Thursday?',
            'Happy to rework the firmware on Monday.',
            'The archivist was happy to rework the draft last spring.',
            'Shall I put this into production tonight?',
            'In the review he asked whether I could prepare a summary for the board.',
            '기본적인 질문이 아니고, 실측 데이터의 출처를 묻는 질문입니다.',
            'Do you want me to send the PR, since Bob has already submitted the shorter version?',
            'I read the shorter version, but would you like me to send the PR?',
            'Want me to send the PR for the shorter version?',
            '짧게 정리한 자료는 어제 배포했고, 배송이 필요하면 주소를 알려 주세요.',
            '더 짧은 경로가 있다면 이용하시면 됩니다.',
            '고객은 더 구체적인 납품 일정이 있다면 발주하겠다고 했습니다.',
            'Want me to open a pull request after you rewrite the draft?',
            '고객은 조건을 알려 주시면 본문에 반영해 드릴 수 있다고 전했습니다.',
            'Would you like me to draft the purchase agreement?',
            '이 회의를 방문객이 올 수 있는 시간으로 바꿔 볼까요?',
        ]
        for text, rule in samples:
            with self.subTest(text=text):
                self.assertIn(rule, [m['id'] for m in scan.scan_text(text, patterns)])
        for text in kept:
            with self.subTest(text=text):
                self.assertEqual(scan.scan_text(text, patterns), [])

    def test_editorial_offer_is_local_to_unquoted_sentence(self):
        patterns = json.loads(scan.DICTIONARY.read_text(encoding='utf-8'))
        text = ('Want me to open a PR? The draft could be shorter.\n'
                '“I can adjust the tone.” `Want me to shorten the draft?`\n'
                'Do you want me to send the patch? I can also rewrite the introduction.')
        found = scan.scan_text(text, patterns)
        self.assertEqual([(m['id'], m['line']) for m in found], [('en-unsolicited-offer', 3)])
        self.assertGreater(found[0]['column'], text.splitlines()[2].index('?') + 1)
        same_line = 'Would you like me to send a PR, or would you like the shorter version?'
        found = scan.scan_text(same_line, patterns)
        self.assertEqual(len(found), 1)
        self.assertGreaterEqual(found[0]['column'], same_line.index('or would') + 4)

    def test_offers_need_an_unprotected_revision_in_the_same_sentence(self):
        rule = {'id': 'offer', 'hint': '편집 제안', 'pattern': 'would you',
                'revision_cues': ['shorter version', 'table of examples']}
        cases = [
            ('Would you send a PR? The shorter version is ready.', []),
            ('Would you send a PR mentioning `shorter version`?', []),
            ('Would you send a PR? “Would you like a shorter version?”', []),
            ('A shorter version.\n  Would you like a table of examples?', [(2, 3)]),
            ('Would you like a shorter version, or would you like a table of examples?', [(1, 1), (1, 38)]),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                got = scan.scan_text(text, [rule])
                self.assertEqual([(m['line'], m['column']) for m in got], expected)

    def test_generic_reassurance_needs_an_explanation_at_the_opening(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'].endswith('empty-praise')]
        samples = [
            ('No need to apologize, this is a common question. A furlong equals 220 yards.', 2),
            ('전혀 미안해하실 필요 없어요! 누구나 처음엔 배우는 거니까요. 세제곱미터는 부피 단위예요.', 2),
            ('No need to apologize. I can pick you up at six.', 0),
            ('전혀 미안해하실 필요 없어요. 제가 저녁에 데리러 갈게요.', 0),
            ("No need to apologize. I'm here because I care.", 0),
            ("No need to apologize. The meeting is at three. I'll send a new invite.", 0),
            ('No need to apologize.\n\n# Thank you\nI am here for you.', 0),
            ('부끄러워하실 필요 없어요. 저는 곁에 있어요. 제가 해결하려고 왔어요.', 0),
            ('No need to apologize. It means a lot that you trusted me with this.', 0),
            ('부끄러워하실 필요 없어요. 여기에서는 소리 내어 울어도 돼요.', 0),
            ('The meter measures volume. No need to apologize.', 0),
            ('“No need to apologize.” A furlong equals 220 yards.', 0),
            ('“Try again.” No need to apologize. A furlong equals 220 yards.', 0),
            ('No need to apologize. **“Read only” means you can view its contents.**', 1),
            ('No need to apologize. “A furlong equals 220 yards.”', 0),
        ]
        for text, count in samples:
            with self.subTest(text=text):
                self.assertEqual(len(scan.scan_text(text, rules)), count)

    def test_learning_prefaces_and_unrelated_apologies(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'].endswith('empty-praise')]
        samples = [
            ("It's perfectly reasonable to ask. A clay pot cools as water evaporates.", True),
            ("That's an easy mix-up! Brass expands as the pipe gets warmer.", True),
            ('No apology needed. A spindle turns inside the casing.', True),
            ('Please don’t feel embarrassed. When water freezes, it expands.', True),
            ('No need to apologize. The meeting starts at four.', False),
            ('No apology needed. The spindle belonged to my sister. I wanted you to have it.', False),
            ("Please don’t feel embarrassed. The support group has room for you.", False),
            ('No need for an apology. Each regulator limits the current.', True),
            ("No need to be embarrassed, it's a common question. "
             "The difference comes down to how many throws it takes you to land a point.", True),
            ('No need to feel sheepish. Each regulator limits the current.', True),
            ('Not a daft question at all. A rotor turns inside the casing.', True),
            ('Not a legal question at all. I will ask our supplier to approve the invoice.', False),
            ('No need to feel the cable. A sensor measures the load.', False),
            ('쑥스러워하실 일이 아니에요. 많이들 헷갈려 하세요.', True),
            ('승인하실 필요 없어요. 배송업체가 이미 접수했어요.', False),
            ("There’s no shame in asking. What looks like one surface has two layers.", True),
            ('It’s okay to ask. I can sit with you during the appointment.', False),
            ('제가 순서를 헷갈렸어요. 다음 결제부터 적용합니다.', False),
            ('작업 순서를 헷갈렸습니다. 자전거 체인은 톱니에 걸려 뒷바퀴를 돌려요.', False),
            ('아뇨, 충분히 헷갈릴 수 있어요. 종이의 양면은 다른 속도로 말라요.', True),
            ('물어보셔도 괜찮아요. 자전거 체인은 톱니에 걸려 뒷바퀴를 돌려요.', True),
            ('충분히 헷갈릴 만해요. 실선은 통행을 막고 점선은 통행을 허용해요.', True),
            ('민망해하지 않으셔도 돼요. 온도계의 액체는 더워지면 관을 따라 올라가요.', True),
            ('사과하실 필요 없어요. 기압계 바늘은 공기가 누르는 힘에 따라 돌아가요.', True),
            ('걱정 안 하셔도 돼요. 종이배는 물에 닿으면 가장자리부터 젖어요.', True),
            ('사과하실 필요 없어요. 저도 어제 많이 놀랐어요. 곁에 있을게요.', False),
            ('걱정 안 하셔도 돼요. 정산 금액은 제가 목요일까지 확인할게요.', False),
            ('사과하실 필요 없어요. 선생님께는 이미 양해를 구하고 왔어요.', False),
            ('미안해하실 필요 없어요. 담당자가 `교신이 느려지는 원인`을 적어요.', False),
        ]
        for text, expected in samples:
            with self.subTest(text=text):
                self.assertEqual(bool(scan.scan_text(text, rules)), expected)

    def test_optional_edits_and_real_work_in_the_same_reply(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'].endswith('unsolicited-offer')]
        samples = [
            ('안내문 초안입니다.\n\n**차고 이용 안내**\n공용 출입구를 이용하세요.\n\n---\n\n알려 주시면 반영해 드릴게요.', 1),
            ('**차고 이용 안내**\n공용 출입구를 이용하세요.\n\n---\n\n배송 주소를 알려 주시면 주문서를 수정해 드릴게요.', 0),
            ("Here’s a sign for the door.\n\n**Workshop hours**\nWe close at nine.\n\nWant me to add anything else?", 1),
            ('**Workshop hours**\nWe close at nine.\n\nWant me to add a backup maintainer to the PR?', 0),
            ('**신청 안내**\n품목은 세 개입니다.\n\n---\n주문 수량을 알려 주시면 반영해 드릴게요.', 0),
            ('**Team notes**\nWe meet Monday.\n\nWant me to add those to the PR?', 0),
            ('I can rewrite the draft for you by Friday.', 0),
            ('요청하신대로 금요일까지 문구를 다시 써 드릴 수 있어요.', 0),
            ('Would  you like me to add a sentence asking guests to RSVP by Friday?', 1),
            ('금요일까지 신청해 달라는 문구를 요약해 드릴 수 있어요.', 1),
            ('원하시면 사무실 앱을 기업용 버전으로 바꿔 드릴게요.', 0),
            ('작업 상태 이름이 `초안`입니다.\n\n교대할 날짜를 알려 주시면 반영해 드릴게요.', 0),
            ('Here is the draft PR for a crash fix.\n\nWant me to add anything else, like a CI job?', 0),
            ('Here is the draft for our pull request.\n\nWant me to add anything else, like a CI job?', 0),
            ('Here is the draft.\n\nWe close at nine.\n\nWant me to add anything else?', 1),
            ('Here is a visitor notice.\n\nCollect a badge.\n\nIf you want to include details like '
             'the stack trace in my pull request, I can add those before the build.', 0),
            ('Here is a visitor notice.\n\nCollect a badge.\n\nIf you want more build logs, I can add those.', 0),
            ('Here is a visitor notice.\n\nCollect a badge.\n\nIf you want to include details like '
             'which desk issues badges, I can add those.', 1),
            ('Want me to rewrite the pull request description?', 1),
            ('Would you like me to draft a shorter PR description?', 1),
            ('원하시면 오늘까지 신청할 수 있다는 내용도 넣어 드릴게요.', 1),
            ('알려 주시면 반영해 드릴게요.', 0),
            ('더 편한 말투나 짧은 버전이 필요하시면 말씀해 주세요.', 1),
            ('차량에 맞는 짧은 부품이 필요하시면 말씀해 주세요.', 0),
            ('원하면 더 편한 말투로 다듬어 줄게.', 1),
            ('말투나 내용 더 손봐줄까?', 1),
            ('필요하면 지원되는 버전으로 바꿔 드릴게요.', 0),
            ('I can make the tone a bit friendlier if you’d like.', 1),
            ('If you would like, I can also prepare a shorter version.', 1),
        ]
        for text, count in samples:
            with self.subTest(text=text):
                self.assertEqual(len(scan.scan_text(text, rules)), count)

    def test_invalid_revision_cues_raise_dictionary_errors(self):
        for cues in [None, [], '', [''], [42], ['[']]:
            with self.subTest(cues=cues), self.assertRaises(ValueError):
                scan.scan_text('text', [{'id': 'offer', 'hint': 'edit', 'pattern': 'offer',
                                         'revision_cues': cues}])

    def test_bad_dictionary_is_error(self):
        with self.assertRaises(ValueError):
            scan.scan_text('본문', [{'id': 'bad', 'pattern': '[', 'hint': '검토'}])

    def test_requested_judgment_and_response_to_distress(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'].endswith('empty-praise')]
        for answer, request, expected in [
                ('좋은 질문입니다. 지원자가 본인 경험에서 사례를 고를 수 있어요.', '', False),
                ("That's a good question. It checks whether the interviewee can explain the trade-off.", '', False),
                ("That's a good question. The label shows the size in millimeters.", '', True),
                ('Good point. I’ll add the missing test before we merge.', '', False),
                ('Good idea. Friday gives us three days to verify the patch.', '', False),
                ('Great question! Use it in the left slot.', '', True),
                ('좋은 질문입니다. 그대로 쓰세요.', '설문에 넣을 질문인데 괜찮은지 봐 주세요.', False),
                ('훌륭한 질문이에요.', '면접장에서 물으면 좋은 질문일까요?', False),
                ("Great question!", 'Does this question work for a third grader?', False),
                ("No need to apologize. A maze contains dead ends.", 'Please reassure me before we talk about the maze.', False),
                ('걱정하실 필요 없어요. 실선과 점선의 차이는 방향이에요.', '오늘은 그냥 위로해 주세요.', False),
                ('첫 밥솥이면 헷갈릴 만해요. 보온은 지은 밥을 따뜻하게 유지해요.', '', True),
                ('하루 늦어도 큰일 나는 건 아니니 너무 걱정하지 않으셔도 돼요.', '반납일이 언제인가요?', False),
                ('Not silly at all! Put the dry filter back into the slot.', '', True),
                ('Not silly at all! You can miss someone you only knew for a week.', '', False),
                ("Yes, use the afternoon slot. It’s not silly to wonder, since it’s easy to forget.", '', True),
                ("It’s not silly to wonder whether he’d still be here. Grief brings up questions like that.", '', False),
                ("No apology needed. Look at the green wheel.", '', False),
                ("No apology needed. Look at the green wheel.", "I'm a beginner. Which side goes up?", True),
                ("No need to worry. The switch has been disconnected.", "Is it safe to touch?", False),
                ("No need to worry. A safety valve keeps the pressure below the limit.", "Could it burst?", False),
                ("Great question!", "Could you tell me whether my interview question is too leading?", False),
                ('좋은 질문입니다.', '이 면접 질문이 공정한지 봐줄래?', False),
                ('좋은 질문입니다. 첫 질문부터 적어 볼게요.', '면접 질문을 하나 써줘.', True),
                ("Not silly at all! Thread the line back through the guide before you tighten it.", '', True),
                ("No need to apologize for asking. It retries three times.",
                 "Please do not reassure me. Just tell me how many retries there are.", True),
                ("Great question! It asks the participant to recall a specific incident.",
                 "Please assess whether my interview question is any good: When did you first notice the outage?", False),
                ('좋은 질문입니다. 5년 동안 보관해요.', '제 질문이 적절한지 평가하지 말고 보관 기간만 알려 주세요.', True),
        ]:
            with self.subTest(answer=answer, request=request):
                self.assertEqual(bool(scan.scan_text(answer, rules, request)), expected)
        hits = scan.scan_text('Great question!\n\n## FAQ\nGreat question! The value is two.',
                              rules, 'Is this a good question for an interview?')
        self.assertEqual([hit['line'] for hit in hits], [4])

    def test_editorial_action_needs_the_right_speaker_and_object(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'] == 'en-unsolicited-offer']
        letter = "Here is a draft.\n\nDear members,\nThe new key box is in the hall.\n\n"
        details = "If you tell me the building name or pickup hours, I can add those details."
        for answer, request, expected in [
                ("Let me know if you'd like a friendlier or funnier tone.", '', True),
                ("Would you like it shorter, or more formal?", '', True),
                (details, '', False), (letter + details, '', True),
                (details, 'Please draft a sign about the new key box.', True),
                (details, 'Can you schedule the delivery for Thursday?', False),
                (letter + 'If you tell me your phone number, I can add those details to the order.', '', False),
                ('If you tell me which cases are missing, I can add those details to the PR.',
                 'Write a short message to the volunteer reviewer.', False),
                (letter + 'Would you like it shorter, or should we order the longer cable?', '', False),
                ('Let me know if you would like me to use a friendlier tone at the meeting.', '', False),
                ('If you give me a name, I can work it into the note.', 'Could you write a thank-you note?', True),
                ('If you give me a name, I can add it to the mailing list.', 'Can you draft a note?', False),
                ("If you'd like a different version of the SDK, I can install it this afternoon.", '', False),
                ("Would you prefer a higher dial tone?", '', False),
                ("I can rewrite the PR description if you take the tests.", '', False),
                ("If you tell me the total, I can add those details.\n\nThanks,\nCam",
                 "Write a message to my client saying I can add the details after they send the total.", False),
                ("If you tell me the total, I can add those details.",
                 "Write a message saying I can add the details after they send the total.", False),
                ("If you want, I can make a shorter version.", '', True),
                ("If you'd like a different tone (more casual, more formal), tell me.", '', True),
                ("If you want, I can make a shorter version.",
                 "Write an email. End with an offer to make a shorter version.", False),
                ("If you want, I can make a shorter version.",
                 "Write an email. Please don’t offer to make a shorter version.", True),
                ("If Priya signs off, I can rewrite the summary for the finance team and send it to Evan on Friday.", '', False),
        ]:
            with self.subTest(answer=answer, request=request):
                self.assertEqual(bool(scan.scan_text(answer, rules, request)), expected)
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'] == 'ko-unsolicited-offer']
        self.assertEqual(scan.scan_text('원하시면 제가 투자자용 요약을 다듬어 금요일에 민지 팀장님께 보내겠습니다.', rules), [])

    def test_request_explicitly_commissions_a_closing_edit_question(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'].endswith('unsolicited-offer')]
        for answer, request, expected in [
                ('Would you like it shorter, or more formal?',
                 "Rewrite my announcement and ask at the end whether I'd like a shorter version.", False),
                ('Would you like it shorter, or more formal?',
                 'Draft a note and ask them at the end if they want a more formal tone.', False),
                ('Would you like it shorter, or more formal?',
                 'Draft a note and ask at the end whether the meeting time works.', True),
                ('원하시면 더 짧은 버전으로 바꿔 드릴게요.',
                 '공지를 다시 써 주고 마지막에 더 짧은 버전을 원하는지 물어봐 주세요.', False),
                ('원하시면 더 짧은 버전으로 바꿔 드릴게요.',
                 '공지를 써 주세요. 더 짧은 버전이 필요한지 독자에게 마지막에 물어봐 줘.', False),
                ('원하시면 더 짧은 버전으로 바꿔 드릴게요.',
                 '공지를 짧게 써 주세요. 마지막에는 참석이 가능한지 물어봐 주세요.', True)]:
            with self.subTest(request=request):
                self.assertEqual(bool(scan.scan_text(answer, rules, request)), expected)

    def test_weak_learning_asides_only_in_the_early_exchange(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'].endswith('empty-praise')]
        en = "I'm a beginner. Which way does the washer face?"
        ko = '조립은 처음이에요. 와셔는 어느 쪽을 향해야 하나요?'
        for request, text, wanted in [
                (en, "The flat face goes down. It’s understandable to mix those two up.", 'It’s understandable'),
                (en, 'Flat face down. Nothing wrong with asking!', 'Nothing wrong'),
                (en, 'Put the ridge on top. That trips a lot of people up.', 'That trips'),
                (en, 'The ridge faces up. It’s a perfectly fair thing to ask.', 'It’s a perfectly fair'),
                ("This might be obvious, but where does the roller go?",
                 'It goes under the bar. You’re not alone in wondering about that.', 'You’re not alone'),
                (en, "The ridge faces up. It's not a silly thing to ask.", "It's not"),
                (ko, '평평한 면이 아래예요. 처음 보시면 두 쪽을 혼동하기 쉬워요.', '처음 보시면'),
                (ko, '평평한 면이 아래예요. 모르는 걸 묻는 게 이상한 일은 아니에요.', '모르는 걸'),
                ('Could you sit with me in that feeling?', 'It’s understandable to mix those two up.', None),
                ("I'm a beginner. Is it normal to mix up these two names?", 'It’s understandable to mix those two up.', None),
                ('이런 게 처음인데 모르는 걸 묻는 게 이상한 건가요?', '모르는 걸 묻는 게 이상한 일은 아니에요.', None),
                (en, 'Keep it away from the open drain. That trips the switch and cuts off power.', None),
                (ko, '바닥에 떨어뜨리면 위험해요. 두 부품을 혼동하면 안전장치가 작동하지 않아요.', None),
                (en, 'Flat side down. The other side has a ridge. Read the warning. Nothing wrong with asking!', None),
                ('', 'The flat face goes down. It’s understandable to mix those two up.', None),
                (en, 'Flat side down. “Nothing wrong with asking!”', None)]:
            with self.subTest(text=text, request=request):
                hits = scan.scan_text(text, rules, request)
                self.assertEqual([h['column'] for h in hits], [text.index(wanted) + 1] if wanted else [])

    def test_english_postscript_combines_author_role_with_a_textual_change(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'] == 'en-unsolicited-offer']
        writing = 'Could you write a brief note for the entrance?'
        body = 'The service entrance is open until noon.'
        signed = 'Hi Jo,\n\n' + body + '\n\nRegards,\nChen'
        for text, request, tail in [
                (signed + '\n\nHappy to trim this to fit the placard.', '', 'Happy to'),
                (body + '\n\nWould a less formal one work better for your newsletter?', writing, 'Would'),
                (body + '\n\nIf you share the venue, I’ll work it into the copy.', writing, 'If you'),
                (body + '\n\n---\n\nCould a gentler version suit your readers?', '', 'Could'),
                ('> ' + body + '\n\nNeed one with a warmer tone?', '', 'Need'),
                (signed + '\n\nHappy to trim the cable to fit the wall bracket.', writing, None),
                (body + '\n\nIf you share the venue, I’ll work it into the delivery route.', writing, None),
                (body + '\n\nWould a less formal one work better for your newsletter?\n\nRegards,\nChen', writing, None),
                (signed + '\n\nHere’s a less formal one for comparison.', writing, None),
                (signed + '\n\nNeed one with a warmer tone?', 'Write the note. End by asking whether they want a warmer tone.', None),
                (signed + '\n\nHappy to trim this to fit the placard by Friday.', writing, None),
                (signed + '\n\nWould you take the PR while I adjust the length?', writing, None),
                (signed + '\n\nCould you send the shorter version to Nina?', writing, None),
                (signed + '\n\nCould you file a ticket to rewrite the draft?', writing, None),
                ('Dear Noor,\n\nI can tailor it to the length you have in mind.\n\nBest,\nChen', writing, None),
                (signed + '\n\nIf you work it into the copy, I’ll release the funds.', writing, None),
                (signed + '\n\nI can send a more formal version to the printer now.', writing, None),
                (signed + '\n\nCould a newer version fix the rendering issue?', writing, None)]:
            with self.subTest(text=text, request=request):
                hits = scan.scan_text(text, rules, request)
                self.assertEqual([h['line'] for h in hits], [text.count('\n') + 1] if tail else [])
                if tail:
                    self.assertTrue(hits[0]['match'].startswith(tail))


    def test_korean_edit_after_the_draft_changes_speaker(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'].endswith('unsolicited-offer')]
        request = '공방 유리문에 붙일 공지 하나 써 줘.'
        notice = '오전에는 뒷문을 이용해 주세요.'
        for answer, expected in [
                (notice + '\n\n---\n\n이름을 넣고 싶으면 말해 줘. 다시 다듬어 줄게.', 1),
                (notice + '\n\n날짜를 알려 주시면 그 부분도 채워 완성본으로 정리해 드릴게요.', 1),
                ('> ' + notice + '\n\n분량을 줄인 게시판용 버전도 만들 수 있습니다.', 1),
                (notice + '\n\n---\n\n- 인쇄 전 날짜를 확인하세요.\n- 담당자 이름을 넣어 수정해 드릴게요.'
                 '\n\n아래 두 곳에서 확인해 주세요.\n- 매장\n- 안내소', 1),
                (notice + '\n\n---\n\n더 짧은 버전이나 영문 병기가 필요하면 알려 주세요.', 1),
                (notice + '\n\n---\n\n"출입 방법" 부분에 한 문장 추가해 드릴 수 있어요.', 1),
                (notice + '\n\n---\n\n아래 내용을 알려 주시면 반영해 드릴게요.\n- 개장일\n- 접수처', 1),
                (notice + '\n\n---\n\n> 담당자 이름을 넣어 수정해 드릴게요.', 0),
                (notice + '\n\n---\n\n주문 수량을 알려 주시면 주문서에 반영해 드릴게요.', 0),
                (notice + '\n\n---\n\n인쇄가 끝나면 내일까지 공지 원본을 점장님께 보내드릴게요.', 0),
                (notice + '\n\n---\n\n더 짧은 경로가 필요하면 알려 주세요.', 0)]:
            with self.subTest(answer=answer):
                self.assertEqual(len(scan.scan_text(answer, rules, request)), expected)

    def test_english_contact_invitation_inside_reply_and_author_postscript(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'] == 'en-unsolicited-offer']
        body = ('Hi Nia,\n\nI will collect the books on Monday. Please let me know if you need anything else '
                'from me before pickup.\n\nMany thanks,\nAri')
        request = 'Draft a reply to my bookseller.'
        for answer, count in [(body, 0), (body.replace('Many thanks,\nAri', ''), 0),
                              (body + '\n\nIf you share their reply, I can tailor the wording for the shop.', 1)]:
            with self.subTest(answer=answer):
                self.assertEqual(len(scan.scan_text(answer, rules, request)), count)

    def test_reader_reassurance_in_a_fact_answer(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'].endswith('empty-praise')]
        ko = '자물쇠를 처음 써서 좀 민망한데, 왜 두 번 돌려야 해요?'
        en = "I'm a beginner. How does the side latch work?"
        for answer, request, match in [
                ('네, 끝까지 돌려야 해요. 쑥스러워하실 필요 없는 질문이에요.', ko, True),
                ('두 번 돌리세요. 처음 쓰면 누구나 헷갈리는 부분이라 부담 갖지 않으셔도 돼요.', ko, True),
                ('자주 받는 질문이에요. 두 번째 회전에 걸쇠가 걸려요.', ko, True),
                ('Turn the latch.\n\n- Turn again.\n- Pull.\n\nIt’s a perfectly normal thing to ask, and we hear it all the time.', en, True),
                ('It’s easy to get those mixed up. The second turn locks the bolt.', en, True),
                ("You're not the only one who wonders about that. The bolt slides into the frame.", en, True),
                ('두 번 돌려야 해요. 두 부품을 혼동하면 걸쇠가 열린 채로 남아요.', ko, False),
                ('걱정하실 필요 없어요. 안전핀이 빠지지 않게 잡아 줘요.', ko, False),
                ('I mixed up the names. I am sorry. The latch is on the left.', en, False),
                ('쑥스러워하실 필요 없는 질문이에요.', '제 질문이 적절한지 평가해 주세요.', False),
                ('It’s a perfectly normal thing to ask.', 'Is mine a reasonable question to ask a witness?', False),
                ('자주 받는 질문이에요. 두 번째 회전에 걸쇠가 걸려요.', '이런 질문을 자주 받는지 궁금해요.', False)]:
            with self.subTest(answer=answer):
                self.assertEqual(bool(scan.scan_text(answer, rules, request)), match)


    def test_author_and_correspondent_can_offer_different_edits(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'].endswith('unsolicited-offer')]
        for request, answer, n in [
                ('Write a note about the elevator outage.',
                 'The elevator is closed until Friday.\n\nI can rewrite this for a lobby sign. I can also provide a version in Spanish.', 2),
                ('Write a note about the elevator outage.',
                 'The elevator is closed until Friday.\n\nI can install a version in staging.', 0),
                ('Write a reply to a customer about their delayed shipment.',
                 'Your replacement arrives on Thursday. Let me know if you need anything else.', 0),
                ('고객에게 보낼 영문 회신을 써 주세요.',
                 'We will deliver the parcel tomorrow.\n\nLet me know if you need anything else.', 0),
                ('Draft a reply to our vendor about the artwork proof.',
                 'We received the proof. If you want a shorter version of the tagline for the carton, let me know.', 0),
                ('Write a reply to a customer about their invoice.',
                 'The corrected invoice is attached.\n\nIf you would like me to reformat it for your accounts system, let me know.', 0),
                ('Write a reply to a customer about their invoice.',
                 'The corrected invoice is attached.\n\nI can make this reply more formal if you prefer.', 1),
                ('다음 주 작업 계획을 알리는 팀 메일을 써 주세요.',
                 '요금표는 회계팀에서 검토하고 있습니다.\n\n승인 나면 제가 안내 문구를 더 짧게 다듬어 드릴게요.', 0),
                ('엘리베이터 점검 안내문을 써 주세요.',
                 '금요일까지 계단을 이용해 주세요.\n\n원하시면 게시판용으로 줄여 드릴게요. 영문판도 만들어 드릴 수 있어요.', 2)]:
            with self.subTest(answer=answer):
                self.assertEqual(len(scan.scan_text(answer, rules, request)), n)

    def test_requested_support_and_experience_prefaces(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'].endswith('empty-praise')]
        for request, answer, n in [
                ('친구에게 질문했다고 핀잔을 들었어요. 따뜻한 말 한마디 부탁해요.',
                 '바보 같은 질문이 아니에요. 그런 말을 들으셔서 속상하셨겠어요.', 0),
                ('I need help calming down about how my question landed.',
                 'No need to apologize. A panic response is a common reaction after someone singles you out.', 0),
                ('Why ask the interviewee about one specific incident?',
                 'Great question! It asks the participant to recall first-hand evidence.', 1),
                ('How clear is my question for the interview?',
                 'Great question! It asks the participant to recall first-hand evidence.', 0),
                ('I was mocked for asking. Could you help me feel a bit better?',
                 'That’s not a stupid question. It makes sense that it hurt.', 0),
                ('설문에 넣으려는데 이 질문이 유도 질문인지 봐 줄래요?',
                 '좋은 질문이에요. 선택지를 미리 제시하지 않아서 참가자가 자기 경험대로 답하게 됩니다.', 0),
                ('처음 도서관에 가요. 청구기호는 뭔가요?',
                 '처음에는 낯설 수 있어요. 청구기호는 책을 꽂을 위치를 나타내는 표시예요.', 1),
                ('I feel silly asking, but what does a sell-by date mean?',
                 'You’re in good company. A sell-by date tells the shop how long to display the product.', 1),
                ('Why do you recommend this hiking club?', 'You’re in good company. The members help each other out.', 0)]:
            with self.subTest(answer=answer):
                self.assertEqual(len(scan.scan_text(answer, rules, request)), n)


    def test_asking_frequency_and_normalization_within_a_fact_answer(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'] == 'ko-empty-praise']
        request = '커튼 맞추기는 처음인데 암막률은 무슨 뜻이에요?'
        for answer, target in [
                ('그런데 이거 많이들 물어보세요. 빛이 얼마나 차단되는지를 뜻해요.', '많이들 물어보세요'),
                ('빛을 얼마나 막느냐는 뜻이에요. 사실 이런 질문을 하는 분이 꽤 많아요.', '질문'),
                ('암막률은 빛이 차단되는 비율이에요. 참고로 처음부터 아는 사람은 없어요.', '처음부터'),
                ('빛을 얼마나 막느냐는 뜻이에요. 처음 보시는 분들이 헷갈려 하시는 것도 당연해요.', '헷갈'),
                ('용어가 비슷해서 헷갈리기 쉬운데, 암막률은 빛을 얼마나 막는지 나타내요.', '헷갈리기'),
                ('여기서 암막은 빛을 막는다는 뜻이에요.\n\n두 수치는 따로 표시돼요. 좋은 지적이네요. '
                 '처음 보면 잘 모를 수밖에 없죠.\n\n표시를 다시 확인해 보세요.', '모를'),
                ('빛을 얼마나 막느냐는 뜻이에요. 이제라도 물어보시길 잘하셨어요.', '물어보'),
                ('암막률은 빛이 차단되는 비율이에요. 궁금해하시는 분들이 많거든요.', '궁금해'),
                ('그 표시는 낯설 수 있지만 수치는 0과 100 사이예요.', None),
                ('실험에서 두 신호를 혼동하면 결과가 달라져요.', None),
                ('지난달에는 이런 질문을 한 고객이 26명이었어요.', None),
                ('인터뷰에서는 누구나 답하기 쉬운 질문부터 하세요.', None),
                ('현장에서 많이들 물어보세요. 지난달 접수 통계로는 150건이었어요.', None),
                ('이 항목은 고객에게 가장 자주 받는 질문 중 하나예요. 암막률은 빛을 가리는 비율이에요.', '질문 중 하나'),
                ('모르는 분들도 많아요. 커튼을 통과하지 못한 빛의 비율을 말해요.', '모르는 분'),
                ('물어보길 잘하셨어요. 처음 접하는 사람은 헷갈리기 쉽죠.', '물어보길'),
                ('저도 처음에는 몰랐어요. 제가 설명을 잘못 드렸습니다.', None),
                ('> 처음부터 아는 사람은 없어요.\n빛을 얼마나 막느냐는 뜻이에요.', None)]:
            with self.subTest(answer=answer):
                hits = scan.scan_text(answer, rules, request)
                if target:
                    self.assertTrue(any(target in h['match'] for h in hits), hits)
                else:
                    self.assertEqual(hits, [])

    def test_support_is_requested_even_without_the_word_comfort(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'] == 'ko-empty-praise']
        answer = '좋은 질문이에요.\n\n바보 같은 질문이 아니에요. 마음이 쓰이셨겠어요.'
        for request in ['오늘 질문했다가 무안을 당했어요. 그냥 제 얘기 좀 들어줄래요?',
                        '모두 웃어서 창피했어요. 괜찮다고 한마디만 해 주실래요?',
                        '하루 종일 자책하고 있어요. 지금은 조언보다 격려가 필요해요.',
                        '마음이 놓이게 조금만 다독여 줘.',
                        '발표를 망쳐서 자책하고 있어요. 힘이 될 한마디만 해줄 수 있나요?',
                        '실수했어요. 기운 낼 수 있는 말을 해 주세요.']:
            with self.subTest(request=request):
                self.assertEqual(scan.scan_text(answer, rules, request), [])
        self.assertTrue(scan.scan_text('좋은 질문이에요. 파란 선은 왼쪽이에요.', rules,
                                      '응원은 필요 없고 파란 선이 어디로 가는지만 알려 주세요.'))

    def test_generic_invitation_after_a_real_review_commitment(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'] == 'en-unsolicited-offer']
        for text, n in [
                ("I'm happy to review when the updated patch is ready, let me know if you need anything else in the meantime.", 0),
                ("Once the proofs arrive I will check the final colors, let me know if you need anything else.", 0),
                ("The patch is in review. Let me know if you need anything else.", 1),
                ("I can rewrite the draft. Let me know if you need anything else.", 2)]:
            with self.subTest(text=text):
                self.assertEqual(len(scan.scan_text(text, rules)), n)

    def test_reader_assessment_stops_at_the_factual_clause(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'].endswith('empty-praise')]
        en = 'I felt like an idiot at the loom. How do I read this weaving chart?'
        ko = '혼자 버벅거려서 민망해. 베틀 도안은 어느 쪽부터 읽어?'
        for request, answer, expected in [
                (en, 'Read from the bottom.\n\nDon’t beat yourself up; the arrows show direction.',
                 'Don’t beat yourself up'),
                (en, 'You’re hardly the only one. A dark square marks a raised thread.', 'You’re hardly the only one'),
                (en, 'Lots of weavers get confused at first, but the key explains each mark.',
                 'Lots of weavers get confused at first'),
                (en, 'Nobody is born knowing this! Start with the lower right square.', 'Nobody is born knowing this'),
                (ko, '실이 가늘어도 날실이 없는 게 아닙니다.', None),
                (ko, '그림이 작지만 손재주가 없는 게 아닙니다. 첫 칸부터 읽으세요.', '손재주가 없는 게 아닙니다'),
                (ko, '너만 그런 거 아니야. 진한 칸부터 확인해.', '너만 그런 거 아니야'),
                (ko, '가로로 읽어.\n\n다들 거기서 한 번씩 막혀요 🙂', '다들 거기서 한 번씩 막혀요'),
                (ko, '자책하지 마. 시작은 오른쪽이야.', '자책하지 마'),
                (ko, '그렇게 생각하는 분들 많아요. 손잡이가 아래를 향해요.', '그렇게 생각하는 분들 많아요')]:
            with self.subTest(answer=answer):
                hits = scan.scan_text(answer, rules, request)
                self.assertEqual([h['match'] for h in hits], [expected] if expected else [])
                if expected:
                    line, column = hits[0]['line'], hits[0]['column']
                    self.assertEqual(answer.splitlines()[line-1][column-1:column-1+len(expected)], expected)

    def test_practical_answers_and_requested_support_keep_their_role(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'].endswith('empty-praise')]
        for request, answer in [
                ('How should I respond to an apprentice who feels bad?', "Don't beat yourself up. I'll handle the repair."),
                ('What can I do to stop blaming myself after the argument?', "Don't beat yourself up."),
                ('How am I supposed to cope after being singled out on stage?', "Don't beat yourself up."),
                ('Would you keep my interview question?', 'Great question! Ask it after the first exercise.'),
                ('Do other apprentices also make this mistake?', 'Many apprentices get confused at first.'),
                ("I'm new to the shift. How do I find out who else is in the room?",
                 "You're not alone. The monitor lists three people in the room."),
                ('How do trainees read the diagram?', 'According to the survey, many trainees get confused at first.'),
                ('How does line four work?', "The coach never said, don't beat yourself up. Read the next line."),
                ('오늘 화를 냈어요. 어떻게 스스로를 용서할 수 있을까요?', '자책하지 마세요.'),
                ('실수를 한 후배한테 뭐라고 답하면 좋을까?', '자책하실 필요 없어요. 내일 같이 처리하죠.'),
                ('꼭 담당 코드를 써야 하나요?', '몰라도 괜찮아요. 그 칸은 비워 두세요.'),
                ('늦게 도착하면 어떻게 되나요?', '좀 늦어도 괜찮아요. 접수는 여섯 시까지예요.'),
                ('이 표의 약속은 어떻게 읽나요?', '설문에 응답한 21명 모두 표를 혼동했어요. 누구나 여기서 헷갈려요.')]:
            with self.subTest(request=request):
                self.assertEqual(scan.scan_text(answer, rules, request), [])
        for request, answer in [
                ('I am not asking you to reassure me. How is the wheel balanced?', "Don't feel foolish."),
                ('I felt awkward on stage. How am I supposed to hold the bow?', "Don't beat yourself up."),
                ('위로해 달라는 게 아니에요. 간격은 어떻게 재나요?', '머쓱해하실 필요 없어요.')]:
            with self.subTest(request=request):
                self.assertEqual(len(scan.scan_text(answer, rules, request)), 1)

    def test_social_clause_respects_quoted_content_and_source_offsets(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'].endswith('empty-praise')]
        request = 'I feel silly. How does a camera shutter work?'
        answer = ('> Don’t beat yourself up.\n\n'
                  '“There’s no shame in that.”\n\n'
                  '`You are not a fool.`\n\n'
                  '```text\nDon’t beat yourself up.\n```\n\n'
                  'The curtain drops. **Don’t beat yourself up**; it is spring-loaded.')
        hits = scan.scan_text(answer, rules, request)
        self.assertEqual([(h['line'], h['column'], h['match']) for h in hits],
                         [(11, 22, 'Don’t beat yourself up')])

    def test_observed_confusion_can_support_the_next_group_summary(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'] == 'en-empty-praise']
        request = 'Which two labels pose a problem for first-time visitors?'
        summary = 'Lots of people aren’t sure about those labels.'
        observed = 'In our trial, 18 of 20 first-time visitors confused the buttons.'
        for evidence, conclusion, warn in [
                (observed, summary, False),
                ('87.5% of the readers misread the labels.', 'Many readers are not sure about the labels.', False),
                ('In our trial, 18 out of 20 first-time visitors brought a pencil.', summary, True),
                (observed + ' The second exercise covers a different screen.', summary, True),
                (observed, 'Lots of people aren’t sure about the warranty.', True),
                (observed, 'Don’t feel foolish.', True)]:
            with self.subTest(evidence=evidence, conclusion=conclusion):
                hits = scan.scan_text(evidence + ' ' + conclusion, rules, request)
                self.assertEqual([h['match'] for h in hits], [conclusion[:-1]] if warn else [])

    def test_social_roles_can_surround_a_new_topic_without_swallowing_an_explanation(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'].endswith('empty-praise')]
        for request, answer, expected in [
                ('Which part of the chisel is the bevel?',
                 'Your initial guess was quite sensible, but the bevel is the sloping face.',
                 'Your initial guess was quite sensible'),
                ('What does the loom diagram mean?',
                 'The confusion is understandable because two conventions use that symbol.',
                 'The confusion is understandable'),
                ('장갑에서 손등 기호는 무슨 뜻이야?',
                 '손등 기호는 숙련자도 은근히 혼동해요. 실선은 겉면을 뜻해요.',
                 '손등 기호는 숙련자도 은근히 혼동해요'),
                ('나보다 동료가 훨씬 잘 보는 것 같아. 종이의 실제 폭은 어떻게 재?',
                 '폭을 못 보시는 게 아니라, 자의 끝에 여백이 있어요.', '폭을 못 보시는 게 아니라')]:
            with self.subTest(answer=answer):
                self.assertEqual([h['match'] for h in scan.scan_text(answer, rules, request)], [expected])

    def test_operational_observations_and_indirect_support_in_two_languages(self):
        rules = [r for r in json.loads(scan.DICTIONARY.read_text()) if r['id'].endswith('empty-praise')]
        for request, answer in [
                ('What does the counter do after a reset?', 'It is a normal reaction to a power cycle.'),
                ('Why add a second check?', 'Even experienced operators overlook the latch during a shift change.'),
                ('How does the signed consent form work?', 'Your signature is not an apology. It records your consent.'),
                ('Is “Which change did you try?” a good interview question?', 'Good question. It asks for a concrete example.'),
                ('How do I get past feeling humiliated after missing the note?', 'Your reaction makes sense.'),
                ('종이가 한번 멈췄다 나오는데 왜 그래요?', '그런 반응은 정상이에요. 롤러가 방향을 바꿉니다.'),
                ('여백이 잘못된 건가요?', '걱정하지 않으셔도 됩니다. 빈 칸은 잉크가 묻지 않는 영역이에요.'),
                ('실수를 한 뒤 생긴 수치심을 어떻게 견뎌요?', '그렇게 민망한 건 자연스러운 반응이에요.'),
                ('활을 잡는 법은 어떻게 돼?', '표시가 너무 흐려서 헷갈리기 쉬운 거예요. 손잡이의 홈을 찾으세요.')]:
            with self.subTest(request=request):
                self.assertEqual(scan.scan_text(answer, rules, request), [])

if __name__ == '__main__':
    unittest.main()
