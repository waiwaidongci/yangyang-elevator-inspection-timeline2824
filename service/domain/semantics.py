"""Reconstruct which public inspection certificate was in force on a given day."""
from collections import defaultdict
from datetime import date
import re
import unicodedata

ACTION = 'verify-elevator-certificate'
READY = 'verified_certificate'
STATUSES = ('passed', 'restricted', 'closed', 'pending')
CERT = re.compile(r'[a-z0-9][a-z0-9-]{1,45}\Z')


def locator(value):
    text = '-'.join(words(field(value, 'public building locator', 80)))
    if not text:
        raise ValueError('invalid_building_locator')
    return text


def certificate(value):
    result = folded(field(value, 'certificate reference', 46))
    if not CERT.fullmatch(result):
        raise ValueError('invalid_certificate_reference')
    return result


def clean_record(entry):
    from .notices import day
    building = locator(entry.get('building'))
    lift = locator(entry.get('lift'))
    identifier = certificate(entry.get('certificate'))
    inspected = day(entry.get('inspected'), 'inspected')
    start = day(entry.get('from'), 'from')
    end = day(entry.get('until'), 'until')
    if inspected > start or start >= end:
        raise ValueError('certificate_dates_out_of_order')
    status = enum(entry.get('status'), STATUSES, 'status')
    prior = entry.get('replaces')
    if prior is not None and certificate(prior) == identifier:
        raise ValueError('certificate_replaces_itself')
    return {'building': building, 'lift': lift, 'certificate': identifier, 'inspected': inspected,
            'from': start, 'until': end, 'status': status, 'replaces': certificate(prior) if prior else None,
            'authority': field(entry.get('authority'), 'public authority')}


def overlapping(row, when):
    return row['from'] <= when < row['until']


def evaluate_lift(rows, when):
    by_cert = defaultdict(list)
    for row in rows:
        by_cert[row['certificate']].append(row)
    applicable = sorted([row for row in rows if overlapping(row, when)],
                        key=lambda row: (row['from'], row['certificate'], row['id']))
    if not applicable:
        return [], []
    currently_applicable = {row['certificate'] for row in applicable}
    superseded = set()
    issues = []
    for row in sorted(rows, key=lambda item: (item['from'], item['certificate'], item['id'])):
        if row['from'] > when:
            break
        cur = row
        examined = {cur['certificate']}
        impact = set()
        problem = None
        while cur['replaces'] is not None:
            key = cur['replaces']
            choices = by_cert.get(key, [])
            if key in examined:
                problem = {'certificate': row['certificate'], 'code': 'inheritance_cycle', 'reference': key}
                break
            if len(choices) != 1 or choices[0]['from'] > cur['from']:
                problem = {'certificate': row['certificate'], 'code': 'invalid_predecessor', 'reference': key}
                break
            examined.add(key)
            impact.add(key)
            cur = choices[0]
        superseded.update(impact)
        if problem and (row['certificate'] in currently_applicable or examined & currently_applicable):
            issues.append(problem)
    authoritative = [row for row in applicable if row['certificate'] not in superseded]
    if not authoritative and not issues:
        return [], []
    if len(authoritative) != 1:
        issues.append({'code': 'no_unique_applicable_certificate', 'count': len(authoritative)})
    visible = [dict(row, lineage_complete=not issues,
                    days_remaining=(date.fromisoformat(row['until']) - date.fromisoformat(when)).days)
               for row in (authoritative or applicable)]
    return visible, issues


def select(rows, data):
    from .notices import day
    place = locator(data.get('building'))
    lift = locator(data['lift']) if data.get('lift') is not None else None
    when = day(data.get('day'))
    equipment = defaultdict(list)
    for row in rows:
        if row['building'] == place and (lift is None or row['lift'] == lift):
            equipment[row['lift']].append(row)
    found = []
    flags = {}
    no_certificate = []
    for item, event_rows in sorted(equipment.items()):
        visible, issues = evaluate_lift(event_rows, when)
        if not visible:
            no_certificate.append(item)
        found.extend(visible)
        if issues:
            flags[item] = issues
    found.sort(key=lambda row: (row['lift'], row['id']))
    return found, {'building': place, 'lift': lift, 'lineage_issues': flags, 'coverage_gaps': no_certificate}


def outcome(hits, data):
    if not hits:
        return 'certificate_coverage_gap'
    if len({item['lift'] for item in hits}) > 1:
        return 'specify_elevator_car'
    if len(hits) > 1 or not hits[0]['lineage_complete']:
        return 'competing_or_incomplete_certificates'
    if hits[0]['status'] != 'passed':
        return f'certificate_{hits[0]["status"]}'
    return READY


def certificate_timeline(db, data):
    from . import records, revisions
    revision = revisions.key(data.get('revision'))
    revisions.get(db, revision)
    place = locator(data.get('building'))
    lift = locator(data.get('lift'))
    items = [row for row in records.load(db, revision) if (row['building'], row['lift']) == (place, lift)]
    boundaries = sorted({row[k] for row in items for k in ('from', 'until')})
    if len(boundaries) > 120:
        raise ValueError('timeline contains too many events for one elevator')
    spans = []
    for start, end in zip(boundaries, boundaries[1:]):
        visible, issues = evaluate_lift(items, start)
        certs = [row['certificate'] for row in visible]
        if spans and spans[-1]['certificates'] == certs and spans[-1]['issues'] == issues:
            spans[-1]['until'] = end
        else:
            spans.append({'from': start, 'until': end, 'certificates': certs, 'issues': issues})
    return {'revision': revision, 'building': place, 'lift': lift, 'intervals': spans}


def field(value, label, max_length=100):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= max_length:
        raise ValueError(f'{label} must contain 1–{max_length} characters')
    if any(unicodedata.category(ch).startswith('C') for ch in value):
        raise ValueError(f'{label} contains disallowed control characters')
    return value.strip()



def folded(value):
    return unicodedata.normalize('NFKC', value).casefold()



def words(value):
    normalized = unicodedata.normalize('NFKD', folded(value))
    unmarked = ''.join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.findall(r'[^\W_]+', unmarked)



def enum(value, options, label):
    if value not in options:
        raise ValueError(f'{label} must be one of {", ".join(options)}')
    return value
