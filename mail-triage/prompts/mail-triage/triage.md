Look at the emails received in the inbox since {{last_run}} (search for `in:inbox after:{{last_run}}`). Only read: change nothing.

For each thread, decide:
- a label that fits, among the existing labels (list them first);
- whether it needs a reply from me. If it does, write a short, polite draft in the language of the thread.

Write .agent/ACTIONS.json:

{"summary": "<n> emails sorted, <m> replies drafted", "actions": [
  {"id": "a1", "kind": "label", "title": "<sender>: <subject>", "detail": "<why this label>",
   "data": {"thread_id": "<id>", "label": "<existing label>"}},
  {"id": "a2", "kind": "draft_reply", "title": "Reply to <sender>", "detail": "<what the reply says>",
   "data": {"thread_id": "<id>", "body": "<the draft>"}}
]}

Never propose to send, delete or archive anything. Skip newsletters that need no action.
