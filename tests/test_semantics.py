import unittest

from service.domain import semantics


def report(**changes):
    record = {'building': 'Cedar Square 12', 'lift': 'Lift A', 'certificate': 'cs-22',
              'from': '2026-10-01', 'until': '2027-01-01', 'inspected': '2026-09-29',
              'authority': 'Cedar District', 'status': 'passed'}
    out = semantics.clean_record(record | changes)
    return dict(out, id=out['certificate'], source_revision='morning')


class CertificateTests(unittest.TestCase):
    def test_reverse_dates_are_quarantined(self):
        with self.assertRaisesRegex(ValueError, 'certificate_dates_out_of_order'):
            report(inspected='2026-12-01')

    def test_future_correction_does_not_override_as_of_result(self):
        future = report(**{'certificate': 'cs-24', 'from': '2026-12-02', 'replaces': 'cs-22'})
        hits, issues = semantics.evaluate_lift([report(), future], '2026-11-01')
        self.assertEqual([row['certificate'] for row in hits], ['cs-22'])
        self.assertEqual(issues, [])

    def test_active_correction_marks_earlier_certificate_as_superseded(self):
        corrected = report(**{'certificate': 'cs-24', 'from': '2026-11-12', 'replaces': 'cs-22'})
        hits, _ = semantics.evaluate_lift([report(), corrected], '2026-11-18')
        self.assertEqual([row['certificate'] for row in hits], ['cs-24'])

    def test_expired_successor_does_not_restore_superseded_certificate(self):
        corrected = report(**{'certificate': 'cs-24', 'from': '2026-11-12',
                              'until': '2026-11-20', 'replaces': 'cs-22'})
        hits, issues = semantics.evaluate_lift([report(), corrected], '2026-11-21')
        self.assertEqual((hits, issues), ([], []))

    def test_missing_predecessor_disables_handoff(self):
        hits, issues = semantics.evaluate_lift([report(replaces='cs-18')], '2026-11-18')
        self.assertEqual(issues[0]['code'], 'invalid_predecessor')
        self.assertEqual(semantics.outcome(hits, {}), 'competing_or_incomplete_certificates')

    def test_cycle_and_expiry_do_not_manufacture_active_certificate(self):
        first = report(replaces='cs-24')
        second = report(certificate='cs-24', replaces='cs-22')
        hits, issues = semantics.evaluate_lift([first, second], '2026-11-18')
        self.assertTrue(any(item['code'] == 'inheritance_cycle' for item in issues))
        self.assertTrue(all(not item['lineage_complete'] for item in hits))
        self.assertEqual(semantics.evaluate_lift([first, second], '2027-01-01'), ([], []))

    def test_building_with_multiple_cars_requires_car_disambiguation(self):
        rows = [report(), report(lift='Lift B', certificate='cs-30')]
        result, context = semantics.select(rows, {'building': 'CEDAR-SQUARE 12', 'day': '2026-11-18'})
        self.assertEqual(context['coverage_gaps'], [])
        self.assertEqual(semantics.outcome(result, {}), 'specify_elevator_car')
