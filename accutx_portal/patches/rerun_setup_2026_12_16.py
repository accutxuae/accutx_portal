"""Re-run the portal setup once.

Frappe Cloud only migrates a site when a release touches patches.txt, hooks.py or
a DocType's JSON; PR 6 (System Manager permission on the credit fields) changed
only .py files, so its setup step never ran on the live site. Adding this patch
makes the next update a Migrate. When a later change alters setup/install.py,
add a new patch line like this one for the same reason.
"""

from accutx_portal.setup.install import after_install


def execute():
    after_install()
