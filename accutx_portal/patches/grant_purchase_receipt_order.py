from accutx_portal.setup.install import make_permissions


def execute():
    # Portal purchase users get Purchase Order and Purchase Receipt for the inbound e-invoice options.
    make_permissions()
