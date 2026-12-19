from accutx_portal.setup.install import make_permissions


def execute():
    # Listed in patches.txt so Frappe Cloud runs a full migrate for this release.
    make_permissions()
