"""Operator actions and transaction-owned schema setup."""
from . import notices, receipts, records, revisions, semantics


def configure(db):
    revisions.configure(db)
    records.configure(db)
    notices.configure(db)
    receipts.configure(db)


ACTIONS = {
    'stage-inspection-corrections': records.stage,
    'publish-inspection-register': revisions.set_live,
    'restore-inspection-register': lambda db, data: revisions.set_live(db, data, restore=True),
    'verify-elevator-certificate': receipts.run,
    'issue-inspection-citation': receipts.issue,
    'show-certificate-timeline': semantics.certificate_timeline,
    'edition-history': revisions.history,
    'trace-edition': revisions.lineage,
    'browse-edition': records.browse,
    'review-quarantine': records.quarantine,
    'edition-changes': records.changes,
    'post-notice': notices.add,
    'close-notice': notices.close,
    'list-notices': notices.listing,
    'recheck-handoff': receipts.recheck,
    'show-handoff': receipts.details,
    'list-handoffs': receipts.recently_issued,
}

# Result handoffs and control-plane actions validate current versions before acting.
REPLAY_ACTIONS = set()
