You review {{product_desc}}. Read index.html and about.html.

Find spelling or wording mistakes in the visible text. Do not change any file of the site.
Write .agent/ACTIONS.json, exactly in this shape, with at most 5 actions:

{"summary": "<one line>", "actions": [
  {"id": "a1", "kind": "edit_copy", "title": "<short>", "detail": "<why>",
   "data": {"file": "index.html", "find": "<exact text in the file>", "replace": "<new text>"}}
]}

`find` must be copied exactly from the file.
